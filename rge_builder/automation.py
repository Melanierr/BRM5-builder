"""Guarded Windows sender for a reviewed RGE command queue."""

import ctypes
import threading
import time
from ctypes import wintypes


class RGEAutomation:
    VK = {**{f"F{i}": 0x6F + i for i in range(1, 13)}, "PAUSE": 0x13, "ESC": 0x1B}

    def __init__(self, on_status):
        self.on_status = on_status
        self.user32 = ctypes.windll.user32
        self.kernel32 = ctypes.windll.kernel32
        self.user32.GetForegroundWindow.restype = wintypes.HWND
        self.user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
        self.user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
        self.user32.GetClientRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
        self.user32.ClientToScreen.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.POINT))
        self.user32.GetCursorPos.argtypes = (ctypes.POINTER(wintypes.POINT),)
        self.user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
        self.user32.OpenClipboard.argtypes = (wintypes.HWND,)
        self.user32.EmptyClipboard.argtypes = ()
        self.user32.CloseClipboard.argtypes = ()
        self.user32.mouse_event.argtypes = (wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t)
        self.user32.keybd_event.argtypes = (wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t)
        self.kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        self.kernel32.GlobalAlloc.argtypes = (wintypes.UINT, ctypes.c_size_t)
        self.kernel32.GlobalLock.restype = ctypes.c_void_p
        self.kernel32.GlobalLock.argtypes = (wintypes.HGLOBAL,)
        self.kernel32.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
        self.kernel32.GlobalFree.argtypes = (wintypes.HGLOBAL,)
        self.user32.SetClipboardData.argtypes = (wintypes.UINT, wintypes.HANDLE)
        self.user32.SetClipboardData.restype = wintypes.HANDLE
        self.paused = threading.Event()
        self.stop = threading.Event()
        self.run_request = threading.Event()
        self.pause_request = threading.Event()
        self.exit_request = threading.Event()
        self.restart_request = threading.Event()
        self.restart_pending = threading.Event()
        self._hotkeys = ("F6", "F10", "F7")
        self._last = set()
        self._commands = []
        self._next_index = 0
        self._active = False
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    @classmethod
    def key_code(cls, value):
        key = value.strip().upper()
        if key not in cls.VK:
            raise ValueError("Use F1–F12, Pause, or Esc for a shortcut.")
        return cls.VK[key]

    def set_hotkeys(self, run, pause, exit_key):
        values = tuple(x.strip().upper() for x in (run, pause, exit_key))
        codes = [self.key_code(x) for x in values]
        if len(set(codes)) != 3:
            raise ValueError("Run, Pause, and Exit need different keys.")
        self._hotkeys = values

    def arm(self, commands):
        if self._active:
            raise ValueError("Pause or exit the current queue before arming a new one.")
        if not commands:
            raise ValueError("Compile a plan or enter commands before running.")
        clean = []
        allowed = {"duplicate", "rename", "size", "move", "material", "color"}
        for line in commands:
            line = line.strip()
            if not line:
                continue
            if "\n" in line or "\r" in line or line.split()[0] not in allowed:
                raise ValueError(f"Unsupported or malformed RGE command: {line[:80]}")
            clean.append(line)
        if not clean:
            raise ValueError("There are no commands to send.")
        self._commands = clean
        self._next_index = 0
        self.restart_request.clear()
        self.restart_pending.clear()
        self.stop.clear()
        self.paused.clear()
        self._emit(f"Ready · armed {len(clean)} commands. Switch to Roblox, hover the RGE bar, press Run.")

    def pause(self):
        self.pause_request.set()

    def exit(self):
        self.exit_request.set()

    def restart(self):
        if not self._commands:
            raise ValueError("There is no armed command queue to restart.")
        self.restart_request.set()

    def _emit(self, message):
        try:
            self.on_status(message)
        except Exception:
            pass

    def _loop(self):
        while True:
            time.sleep(0.025)
            self._read_hotkeys()
            if self.exit_request.is_set():
                self.exit_request.clear()
                self.stop.set()
                self.paused.clear()
                self.restart_request.clear()
                self.restart_pending.clear()
                if not self._active:
                    self._commands = []
                    self._next_index = 0
                    self.stop.clear()
                self._emit("Instructions not loaded")
            if self.pause_request.is_set():
                self.pause_request.clear()
                self.paused.set()
                self._emit("Paused")
            if self.restart_request.is_set():
                self.restart_request.clear()
                self.paused.set()
                if self._active:
                    self.restart_pending.set()
                    self._emit("Paused · Restart requested; resetting after the current command.")
                else:
                    self._next_index = 0
                    self._emit("Paused · Queue reset to command 1. Press Run to start again.")
            if self.run_request.is_set():
                self.run_request.clear()
                if self.restart_pending.is_set():
                    self._emit("Paused · Restart is waiting for the current command to finish.")
                else:
                    if self.paused.is_set():
                        self.paused.clear()
                        self._emit("Ready")
                    if not self.stop.is_set() and self._commands:
                        with self._lock:
                            if not self._active:
                                self._active = True
                                threading.Thread(target=self._send_queue, daemon=True).start()

    def _read_hotkeys(self):
        codes = {name: self.key_code(name) for name in self._hotkeys}
        down = {name for name, code in codes.items() if self.user32.GetAsyncKeyState(code) & 0x8000}
        pressed = down - self._last
        self._last = down
        if self._hotkeys[0] in pressed:
            self.run_request.set()
        if self._hotkeys[1] in pressed:
            self.pause_request.set()
        if self._hotkeys[2] in pressed:
            self.exit_request.set()

    def _window_and_cursor(self):
        hwnd = self.user32.GetForegroundWindow()
        if not hwnd:
            raise RuntimeError("No active window. Focus Roblox and the RGE command bar.")
        title = ctypes.create_unicode_buffer(512)
        self.user32.GetWindowTextW(hwnd, title, len(title))
        if "roblox" not in title.value.lower():
            raise RuntimeError("Roblox is not the active window. Focus the RGE command bar and resume.")
        rect = wintypes.RECT()
        if not self.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            raise RuntimeError("Could not read the Roblox window bounds.")
        point = wintypes.POINT()
        if not self.user32.GetCursorPos(ctypes.byref(point)):
            raise RuntimeError("Could not read the mouse position.")
        client = wintypes.RECT()
        origin = wintypes.POINT(0, 0)
        if not self.user32.GetClientRect(hwnd, ctypes.byref(client)) or not self.user32.ClientToScreen(hwnd, ctypes.byref(origin)):
            raise RuntimeError("Could not locate the Roblox command bar.")
        expected_y = origin.y + client.bottom - 57
        if not (rect.left + 3 < point.x < rect.right - 3 and abs(point.y - expected_y) <= 20):
            raise RuntimeError("Move the pointer over the RGE command bar, then press Run/Resume.")
        return hwnd, (rect.left, rect.top, rect.right, rect.bottom), point.x, point.y

    def _guard(self, expected):
        if self.stop.is_set():
            raise InterruptedError("Stopped by user.")
        hwnd, bounds, x, y = self._window_and_cursor()
        if hwnd != expected[0] or bounds != expected[1]:
            raise RuntimeError("Roblox lost focus or moved. Sending paused for safety.")
        if abs(y - expected[2]) > 20 or not (bounds[0] + 3 < x < bounds[2] - 3):
            raise RuntimeError("Pointer left the RGE command bar. Sending paused for safety.")
        return True

    def _key(self, vk, up=False, scan_code=0):
        self.user32.keybd_event(vk, scan_code, 0x0002 if up else 0, 0)

    def _shortcut(self, vk):
        self._key(vk)
        self._key(vk, True)

    def _clipboard(self, value):
        data = (value + "\0").encode("utf-16-le")
        if not self.user32.OpenClipboard(None):
            raise RuntimeError("Could not open the Windows clipboard.")
        try:
            self.user32.EmptyClipboard()
            handle = self.kernel32.GlobalAlloc(0x0002, len(data))
            if not handle:
                raise RuntimeError("Could not allocate clipboard memory.")
            ptr = self.kernel32.GlobalLock(handle)
            if not ptr:
                self.kernel32.GlobalFree(handle)
                raise RuntimeError("Could not lock clipboard memory.")
            ctypes.memmove(ptr, data, len(data))
            self.kernel32.GlobalUnlock(handle)
            if not self.user32.SetClipboardData(13, handle):
                self.kernel32.GlobalFree(handle)
                raise RuntimeError("Could not write to the Windows clipboard.")
        finally:
            self.user32.CloseClipboard()

    def _click(self):
        self.user32.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(0.04)
        self.user32.mouse_event(0x0004, 0, 0, 0, 0)

    def _reset_at_command_boundary(self):
        if not self.restart_pending.is_set():
            return False
        self._next_index = 0
        self.paused.set()
        # Keep restart_pending set until the worker has fully exited, so a quick
        # Run press cannot be consumed before the queue is ready again.
        return True

    def _send_queue(self):
        try:
            hwnd, bounds, x, y = self._window_and_cursor()
            expected = (hwnd, bounds, y)
            self._emit(f"Ready · {self._next_index}/{len(self._commands)} sent")
            while self._next_index < len(self._commands):
                while self.paused.is_set():
                    if self.stop.is_set():
                        raise InterruptedError("Stopped by user.")
                    if self._reset_at_command_boundary():
                        return
                    time.sleep(0.05)
                index = self._next_index
                line = self._commands[index]
                if not self._guard(expected):
                    continue
                self._clipboard(line)
                self._click()
                if not self._guard(expected):
                    continue
                self._key(0x11)  # Ctrl+A
                self._key(0x41)
                self._key(0x41, True)
                self._key(0x11, True)
                self._key(0x11)  # Ctrl+V
                self._key(0x56)
                self._key(0x56, True)
                self._key(0x11, True)
                time.sleep(0.10)
                if not self._guard(expected):
                    continue
                # Match the working blueprint sender: Roblox's command bar needs
                # Return's scan code and a sustained key-down to submit pasted text.
                time.sleep(0.40)
                self._key(0x0D, scan_code=0x1C)
                try:
                    time.sleep(0.095)
                finally:
                    self._key(0x0D, up=True, scan_code=0x1C)
                self._next_index = index + 1
                self._emit(f"Ready · {self._next_index}/{len(self._commands)} sent")
                # Allow RGE to apply each command before the next paste.
                for _ in range(10):
                    if self.stop.is_set() or self.paused.is_set():
                        break
                    time.sleep(0.05)
                if self._reset_at_command_boundary():
                    return
            if not self.stop.is_set():
                self._emit("Ready · all commands sent")
        except InterruptedError:
            self._emit("Instructions not loaded")
        except Exception as exc:
            self.paused.set()
            self._emit(f"Paused · {exc}")
        finally:
            reset_after_finish = False
            with self._lock:
                self._active = False
                if self.restart_pending.is_set():
                    self._next_index = 0
                    self.restart_pending.clear()
                    self.paused.set()
                    reset_after_finish = True
            if self.stop.is_set():
                self._commands = []
                self._next_index = 0
                self.stop.clear()
            elif reset_after_finish:
                self._emit("Paused · Queue reset to command 1. Press Run to start again.")
