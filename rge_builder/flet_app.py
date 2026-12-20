"""Flet front end for the BRM5 JSON-to-RGE plan compiler."""

import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
import winsound

import flet as ft

from .compiler import compile_commands
from .automation import RGEAutomation
from .plan import PlanError, example_prompt, load_plan, parse_plan_text

BG = "#191919"
SURFACE = "#202020"
SURFACE_2 = "#292929"
TEXT = "#F2F2F2"
MUTED = "#A5A5A5"
ACCENT = "#12C8A0"
UUID_KEYS = ("part", "wedge", "corner", "ball", "cylinder")


class BuilderUI:
    def __init__(self, page: ft.Page):
        self.page = page
        self.page.title = "BRM5 RGE Builder"
        self.page.window.icon = str(Path(__file__).resolve().parents[1] / "icon.ico")
        self.page.window.width = 1120
        self.page.window.height = 650
        self.page.window.min_width = 900
        self.page.window.min_height = 620
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.fonts = {"Geist Sans": "/fonts/GeistSans-Regular.woff2"}
        self.page.bgcolor = BG
        self.page.padding = 0
        self.page.spacing = 0
        self.plan = None
        self.parts = []
        self.commands = []
        self.plan_path = None
        self.preview_path = None
        self.project_path = None
        self.queues = []
        self.selected_queue = None
        self.group_name = ft.TextField(
            label="Build group name", value="Untitled build", width=360, dense=True
        )
        self.queue_list = ft.Column(spacing=6)
        self.instruction_editor = ft.TextField(
            value="",
            multiline=True,
            expand=True,
            fit_parent_size=True,
            text_style=ft.TextStyle(font_family="Consolas", size=13, color=TEXT),
            color=TEXT,
            cursor_color=ACCENT,
            bgcolor="#000000",
            fill_color="#000000",
            filled=True,
            border={
                ft.ControlState.DEFAULT: ft.OutlineInputBorder(
                    border_radius=0, side=ft.BorderSide(color="#000000", width=0)
                ),
                ft.ControlState.FOCUSED: ft.OutlineInputBorder(
                    border_radius=0, side=ft.BorderSide(color=ACCENT, width=1)
                ),
            },
            content_padding=12,
        )
        self.world_field = ft.TextField(
            label="World ID",
            value="",
            width=150,
            height=54,
            keyboard_type=ft.KeyboardType.NUMBER,
            dense=True,
            hint_text="e.g. 4",
            on_change=self._save_settings,
        )
        self.origin_field = ft.TextField(
            label="Starting point (X, Y, Z)",
            value="",
            width=410,
            height=54,
            dense=True,
            hint_text="e.g. 6016.164, 197.755, 3811.626",
            on_change=self._save_settings,
        )
        self.uuid_fields = {
            key: ft.TextField(
                label=f"{key.title()} source UUID",
                width=380,
                height=54,
                dense=True,
                hint_text="Paste template UUID",
                on_change=self._save_settings,
            )
            for key in UUID_KEYS
        }
        app_data = Path(os.environ.get("APPDATA", Path.home() / ".config"))
        self.settings_path = app_data / "BRM5 RGE Builder" / "settings.json"
        self._load_settings()
        self.status = ft.Text("Instructions not loaded", size=15, color=MUTED)
        self.plan_name = ft.Text("No JSON instruction loaded", size=12, color=MUTED)
        self.summary = ft.Text(
            "Load a JSON plan to compile and review its RGE commands. Preview is WIP.",
            size=13,
            color=TEXT,
        )
        self.command_editor = ft.TextField(
            value="",
            multiline=True,
            expand=True,
            fit_parent_size=True,
            text_style=ft.TextStyle(font_family="Consolas", size=11, color=TEXT),
            color=TEXT,
            cursor_color=ACCENT,
            bgcolor="#000000",
            fill_color="#000000",
            filled=True,
            border={
                ft.ControlState.DEFAULT: ft.OutlineInputBorder(
                    border_radius=0,
                    side=ft.BorderSide(color="#000000", width=0),
                ),
                ft.ControlState.FOCUSED: ft.OutlineInputBorder(
                    border_radius=0,
                    side=ft.BorderSide(color=ACCENT, width=1),
                ),
            },
            content_padding=12,
        )
        self.preview_status = ft.Text(
            "Preview opens in its own window.", size=11, color=MUTED
        )
        self.sender_progress = ft.Text(
            "Arm a compiled command list, then switch to Roblox and press Run.",
            size=12,
            color=MUTED,
        )
        self.run_key = ft.TextField(label="Run", value="F6", width=140, dense=True)
        self.pause_key = ft.TextField(label="Pause", value="F10", width=140, dense=True)
        self.exit_key = ft.TextField(
            label="Exit / clear", value="F7", width=140, dense=True
        )
        self.automation = RGEAutomation(self._queue_status)
        self.content = ft.AnimatedSwitcher(
            content=ft.Container(expand=True, bgcolor=BG),
            duration=220,
            switch_in_curve=ft.AnimationCurve.EASE_OUT_CUBIC,
            switch_out_curve=ft.AnimationCurve.EASE_IN_CUBIC,
            transition=ft.AnimatedSwitcherTransition.FADE,
            expand=True,
        )
        self.rail = ft.NavigationRail(
            selected_index=0,
            label_type=ft.NavigationRailLabelType.SELECTED,
            min_width=66,
            bgcolor=SURFACE,
            indicator_color="#17443A",
            selected_label_text_style=ft.TextStyle(size=10, color=TEXT),
            unselected_label_text_style=ft.TextStyle(size=10, color=MUTED),
            destinations=[
                ft.NavigationRailDestination(
                    icon=ft.Icons.HOME_OUTLINED,
                    selected_icon=ft.Icons.HOME,
                    label="Main",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.EDIT_NOTE_OUTLINED,
                    selected_icon=ft.Icons.EDIT_NOTE,
                    label="Build Plan",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.FOLDER_OPEN_OUTLINED,
                    selected_icon=ft.Icons.FOLDER_OPEN,
                    label="Save/Load",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.SETTINGS_OUTLINED,
                    selected_icon=ft.Icons.SETTINGS,
                    label="Settings",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.INFO_OUTLINE,
                    selected_icon=ft.Icons.INFO,
                    label="Help",
                ),
            ],
            on_change=self._navigate,
        )
        self.page.add(
            ft.Row(
                expand=True,
                spacing=0,
                controls=[
                    ft.Column(
                        expand=True,
                        spacing=0,
                        controls=[
                            self._header(),
                            ft.Row(
                                expand=True,
                                spacing=0,
                                controls=[
                                    self.rail,
                                    ft.VerticalDivider(width=1, color="#333333"),
                                    self.content,
                                ],
                            ),
                        ],
                    ),
                ],
            )
        )
        self.page.window.prevent_close = True
        self.page.window.on_event = self._window_event
        self._show_main()

    def _window_event(self, event):
        if getattr(event, "data", "") == "close":
            self._confirm_close()

    def _confirm_close(self):
        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Close app?", size=22, weight=ft.FontWeight.BOLD, color=TEXT),
            bgcolor=SURFACE,
            shape=ft.RoundedRectangleBorder(radius=0),
            actions=[
                ft.TextButton(
                    "Cancel", style=ft.ButtonStyle(color=TEXT, shape=ft.RoundedRectangleBorder(radius=0)),
                    on_click=lambda _e: self._close_confirm_dialog(dialog),
                ),
                ft.TextButton(
                    "Close app", style=ft.ButtonStyle(color=ACCENT, shape=ft.RoundedRectangleBorder(radius=0)),
                    on_click=lambda _e: self._close_app(dialog),
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        self.page.show_dialog(dialog)

    def _close_confirm_dialog(self, dialog):
        dialog.open = False
        self.page.update()

    def _close_app(self, dialog):
        dialog.open = False
        self._save_settings()
        self.page.window.destroy()

    def _header(self):
        # Keep the window chrome area compact; live build status is shown in Main.
        return ft.Container(height=18, bgcolor=SURFACE)

    def _reset_settings(self, _e):
        self.world_field.value = ""
        self.origin_field.value = ""
        for field in self.uuid_fields.values():
            field.value = ""
        self._save_settings()
        self.page.update()

    def _origin_values(self):
        parts = [part.strip() for part in self.origin_field.value.split(",")]
        if len(parts) != 3 or any(not part for part in parts):
            raise ValueError("Starting point must contain X, Y, and Z separated by commas.")
        values = []
        for axis, part in zip(("X", "Y", "Z"), parts):
            try:
                value = float(part)
            except ValueError as exc:
                raise ValueError(f"Starting point {axis} must be a number.") from exc
            if not math.isfinite(value):
                raise ValueError(f"Starting point {axis} must be a finite number.")
            values.append(value)
        return values

    def _set_origin_fields(self, origin):
        if not isinstance(origin, (list, tuple)) or len(origin) != 3:
            raise ValueError("JSON origin must contain three coordinates.")
        self.origin_field.value = ", ".join(str(value) for value in origin)
        self._save_settings()

    def _save_settings(self, _e=None):
        payload = {
            "world_id": self.world_field.value.strip(),
            "origin": self.origin_field.value.strip(),
            "primitive_registry": {
                key: field.value.strip() for key, field in self.uuid_fields.items()
            },
        }
        try:
            self.settings_path.parent.mkdir(parents=True, exist_ok=True)
            self.settings_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _load_settings(self):
        try:
            payload = json.loads(self.settings_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(payload, dict):
            return
        self.world_field.value = str(payload.get("world_id", ""))
        self.origin_field.value = str(payload.get("origin", ""))
        registry = payload.get("primitive_registry", {})
        if isinstance(registry, dict):
            for key, field in self.uuid_fields.items():
                field.value = str(registry.get(key, ""))

    def _origin_is_zero(self, origin):
        try:
            return all(float(value) == 0 for value in origin)
        except (TypeError, ValueError):
            return False

    def _confirm_zero_origin(self, on_confirm):
        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Confirm starting point"),
            content=ft.Text(
                "This JSON uses [0, 0, 0] as the building origin. "
                "Use that world position as the starting point?"
            ),
            actions=[
                ft.TextButton(
                    "Edit origin",
                    on_click=lambda _e: self._close_origin_dialog(dialog),
                ),
                ft.TextButton(
                    "Use [0, 0, 0]",
                    on_click=lambda _e: self._accept_zero_origin(dialog, on_confirm),
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        self.page.show_dialog(dialog)

    def _close_origin_dialog(self, dialog):
        dialog.open = False
        self.page.update()

    def _accept_zero_origin(self, dialog, on_confirm):
        dialog.open = False
        on_confirm()
        self.page.update()

    def _queue_status(self, message):
        try:
            self.page.run_task(self._apply_queue_status, message)
        except Exception:
            pass

    async def _apply_queue_status(self, message):
        head, _, detail = message.partition(" · ")
        self.status.value = head
        self.sender_progress.value = detail or message
        if head == "Paused" or detail == "all commands sent":
            self._ding()
        if head == "Paused":
            self._notify(
                "Command sending paused",
                detail or "Queue is preserved. Focus Roblox and press the Run shortcut to resume.",
            )
        if head == "Instructions not loaded":
            self.commands = []
            self.command_editor.value = ""
            self.plan = None
            self.parts = []
            self.plan_path = None
            self.plan_name.value = "No JSON instruction loaded"
        self.page.update()

    def _ding(self):
        try:
            winsound.MessageBeep(winsound.MB_OK)
        except Exception:
            pass

    def _set_hotkeys(self, _e=None):
        try:
            self.automation.set_hotkeys(
                self.run_key.value, self.pause_key.value, self.exit_key.value
            )
            self.sender_progress.value = (
                "Shortcut keys saved. Use distinct F1–F12, Pause, or Esc keys."
            )
            self.page.update()
        except ValueError as exc:
            self._toast(str(exc))

    def _navigate(self, e):
        index = e.control.selected_index
        (
            self._show_main,
            self._show_build_plan,
            self._show_project,
            self._show_settings,
            self._show_help,
        )[index]()
        self.content.content.key = f"sidebar-page-{index}"
        self.page.update()

    def _title(self, title, subtitle):
        return ft.Column(
            spacing=3,
            controls=[
                ft.Text(title, size=21, weight=ft.FontWeight.BOLD, color=TEXT),
                ft.Text(subtitle, size=12, color=MUTED),
            ],
        )

    def _show_main(self):
        buttons = ft.Row(
            wrap=True,
            spacing=9,
            controls=[
                ft.Button(
                    "Execute",
                    icon=ft.Icons.PLAY_ARROW,
                    style=self._button_style(True),
                    on_click=self._arm_run,
                ),
                ft.Button(
                    "Pause",
                    icon=ft.Icons.PAUSE,
                    style=self._button_style(),
                    on_click=self._pause_run,
                ),
                ft.Button(
                    "Stop",
                    icon=ft.Icons.STOP_CIRCLE_OUTLINED,
                    style=self._button_style(),
                    on_click=self._stop_run,
                ),
                ft.Button(
                    "Restart",
                    icon=ft.Icons.REPLAY,
                    style=self._button_style(),
                    on_click=self._restart_run,
                ),
            ],
        )
        self.content.content = ft.Container(
            expand=True,
            padding=20,
            content=ft.Column(
                expand=True,
                spacing=14,
                controls=[
                    self._title("Main", ""),
                    buttons,
                    ft.Text(
                        "COMMAND QUEUE",
                        size=11,
                        color=MUTED,
                        weight=ft.FontWeight.BOLD,
                    ),
                    ft.Container(
                        expand=True,
                        bgcolor="#000000",
                        border_radius=8,
                        padding=0,
                        content=self.command_editor,
                    ),
                ],
            ),
        )

    def _show_build_plan(self):
        actions = ft.Row(
            wrap=True,
            spacing=9,
            controls=[
                ft.Button(
                    "Compile",
                    icon=ft.Icons.BUILD_OUTLINED,
                    style=self._button_style(True),
                    on_click=self._compile_editor,
                ),
                ft.Button(
                    "Load JSON file",
                    icon=ft.Icons.UPLOAD_FILE,
                    style=self._button_style(),
                    on_click=self._load_json,
                ),
                
                ft.Button(
                    "Copy AI format",
                    icon=ft.Icons.CONTENT_COPY,
                    style=self._button_style(),
                    on_click=self._copy_prompt,
                ),
                ft.Button(
                    "Preview (WIP)",
                    icon=ft.Icons.OPEN_IN_NEW,
                    style=self._button_style(),
                    on_click=self._open_preview,
                    disabled=True,
                ),
            ],
        )
        self.content.content = ft.Container(
            expand=True,
            padding=20,
            content=ft.Column(
                expand=True,
                spacing=12,
                controls=[
                    self._title(
                        "Build Instructions",
                        "Load or write JSON instructions, then compile into a RGE command queue.",
                    ),
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.START,
                        wrap=True,
                        spacing=16,
                        controls=[
                            actions,
                            ft.Container(
                                width=480,
                                height=88,
                                bgcolor=SURFACE,
                                border_radius=8,
                                padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                                content=ft.Column(
                                    spacing=4,
                                    controls=[
                                        self.plan_name,
                                        self.summary,
                                        self.preview_status,
                                    ],
                                ),
                            ),
                        ],
                    ),
                    ft.Text(
                        "SCRIPT",
                        size=11,
                        color=MUTED,
                        weight=ft.FontWeight.BOLD,
                    ),
                    ft.Container(
                        expand=True,
                        bgcolor="#000000",
                        border_radius=8,
                        padding=0,
                        content=self.instruction_editor,
                    ),
                ],
            ),
        )

    def _show_settings(self):
        uuid_rows = [
            ft.Row(
                spacing=12,
                controls=[
                    ft.Container(
                        width=90, content=ft.Text(key.title(), size=12, color=MUTED)
                    ),
                    field,
                ],
            )
            for key, field in self.uuid_fields.items()
        ]
        form = ft.Column(
            spacing=10,
            controls=[
                self._title(
                    "Build settings",
                    "",
                ),
                ft.Container(height=4),
                ft.Row(
                    wrap=True,
                    spacing=10,
                    controls=[self.world_field],
                ),
                ft.Text(
                    "START POSITION",
                    size=11,
                    color=MUTED,
                    weight=ft.FontWeight.BOLD,
                ),
                self.origin_field,
                ft.Text(
                    "Origin is the world X/Y/Z position where the first component starts. "
                    "Component offsets are relative to it.",
                    size=11,
                    color=MUTED,
                ),
                ft.Text(
                    "PRIMITIVE UUID REGISTRY",
                    size=11,
                    color=MUTED,
                    weight=ft.FontWeight.BOLD,
                ),
                *uuid_rows,
                ft.Text(
                    "UUIDs are optional for copying the AI format; empty entries are marked unavailable. A plan can compile only if every primitive it uses has a valid UUID.",
                    size=11,
                    color=MUTED,
                ),
                ft.Button(
                    "Clear World ID, origin & UUIDs",
                    icon=ft.Icons.RESTART_ALT,
                    style=self._button_style(),
                    on_click=self._reset_settings,
                ),
                ft.Text(
                    "KEYBOARD SHORTCUTS",
                    size=11,
                    color=MUTED,
                    weight=ft.FontWeight.BOLD,
                ),
                ft.Text(
                    "Run starts or resumes the RGE command queue, Pause stops after the current command, and Exit aborts and clears it.",
                    size=11,
                    color=MUTED,
                ),
                ft.Column(
                    spacing=8,
                    controls=[self.run_key, self.pause_key, self.exit_key],
                ),
                ft.Button(
                    "Apply shortcut keys",
                    icon=ft.Icons.KEYBOARD,
                    style=self._button_style(),
                    on_click=self._set_hotkeys,
                ),
            ],
        )
        self.content.content = ft.Container(
            expand=True,
            padding=20,
            content=ft.Column(scroll=ft.ScrollMode.AUTO, controls=[form]),
        )

    def _show_project(self):
        self.content.content = ft.Container(
            expand=True,
            padding=20,
            content=ft.Column(
                spacing=14,
                controls=[
                    ft.Text("Queue Grouping", size=21, weight=ft.FontWeight.BOLD, color=TEXT),
                    self.group_name,
                    ft.Row(
                        wrap=True,
                        controls=[
                            ft.Button("Run group", icon=ft.Icons.PLAY_ARROW, style=self._button_style(True), on_click=self._run_group),
                            ft.Button("Add current queue", icon=ft.Icons.ADD, style=self._button_style(), on_click=self._add_queue),
                        ],
                    ),
                    self.queue_list,
                    ft.Text("GROUP FILE", size=11, color=MUTED, weight=ft.FontWeight.BOLD),
                    ft.Row(
                        wrap=True,
                        controls=[
                            ft.Button("New group", icon=ft.Icons.NOTE_ADD_OUTLINED, style=self._button_style(), on_click=self._new_queue),
                            ft.Button(
                                "Save Group",
                                icon=ft.Icons.SAVE_OUTLINED,
                                style=self._button_style(True),
                                on_click=self._save_project,
                            ),
                            ft.Button(
                                "Load Group",
                                icon=ft.Icons.FOLDER_OPEN,
                                style=self._button_style(),
                                on_click=self._load_project,
                            ),
                        ],
                    ),
                    ft.Container(height=1, bgcolor="#414141"),
                    ft.Text(
                        self.project_path or "No project file loaded",
                        size=12,
                        color=MUTED,
                        selectable=True,
                    ),
                ],
            ),
        )
        self._render_queue_list()

    def _render_queue_list(self):
        if not hasattr(self, "queue_list"):
            return
        self.queue_list.controls = []
        for index, queue in enumerate(self.queues):
            name_field = ft.TextField(value=queue.get("name", f"Queue {index + 1}"), width=230, dense=True)
            name_field.on_change = lambda e, i=index: self._rename_queue(i, e.control.value)
            self.queue_list.controls.append(
                ft.Row(
                    spacing=6,
                    controls=[
                        ft.Text(f"{index + 1}.", size=12, color=MUTED), name_field,
                        ft.Text(f"{len(queue.get('commands', []))} commands", size=11, color=MUTED),
                        ft.Button("Open", on_click=lambda _e, i=index: self._select_queue(i)),
                        ft.Button("↑", on_click=lambda _e, i=index: self._move_queue(i, -1), disabled=index == 0),
                        ft.Button("↓", on_click=lambda _e, i=index: self._move_queue(i, 1), disabled=index == len(self.queues) - 1),
                        ft.Button("Remove", on_click=lambda _e, i=index: self._remove_queue(i)),
                    ],
                )
            )

    def _rename_queue(self, index, name):
        if 0 <= index < len(self.queues) and name.strip():
            self.queues[index]["name"] = name.strip()

    def _move_queue(self, index, direction):
        target = index + direction
        if 0 <= target < len(self.queues):
            self.queues[index], self.queues[target] = self.queues[target], self.queues[index]
            self._render_queue_list()
            self.page.update()

    def _remove_queue(self, index):
        if 0 <= index < len(self.queues):
            self.queues.pop(index)
            if self.selected_queue == index:
                self.selected_queue = None
                self.instruction_editor.value = ""
                self.command_editor.value = ""
            elif self.selected_queue is not None and self.selected_queue > index:
                self.selected_queue -= 1
            self._render_queue_list()
            self.page.update()

    def _select_queue(self, index):
        if not 0 <= index < len(self.queues):
            return
        self.selected_queue = index
        queue = self.queues[index]
        self.instruction_editor.value = queue.get("instruction_json", "")
        self.command_editor.value = "\n".join(queue.get("commands", []))
        self.rail.selected_index = 1
        self._show_build_plan()
        self.page.update()

    def _add_queue(self, _e=None):
        if not self.instruction_editor.value.strip():
            self._toast("Load or enter JSON and compile it before adding a queue.")
            return
        if not self.commands:
            self._toast("Compile the current instructions before adding a queue.")
            return
        name = f"Queue {len(self.queues) + 1}"
        self.queues.append({"name": name, "instruction_json": self.instruction_editor.value, "commands": list(self.commands)})
        self.selected_queue = len(self.queues) - 1
        self._render_queue_list()
        self._toast(f"Added {name} to the build group.")

    def _new_queue(self, _e=None):
        self.queues = []
        self.selected_queue = None
        self.group_name.value = "Untitled build"
        self.project_path = None
        self.instruction_editor.value = ""
        self.command_editor.value = ""
        self.plan = None
        self.commands = []
        self.plan_path = None
        self.plan_name.value = "New queue"
        self.summary.value = "Load or enter this queue's JSON instructions, then compile."
        self._render_queue_list()
        self.rail.selected_index = 1
        self._show_build_plan()
        self.page.update()

    def _run_group(self, _e=None):
        commands = [line for queue in self.queues for line in queue.get("commands", [])]
        if not commands:
            self._toast("Add compiled queues to the group first.")
            return
        try:
            self.automation.set_hotkeys(self.run_key.value, self.pause_key.value, self.exit_key.value)
            self.automation.arm(commands)
            self._notify("Ready to start", f"Group '{self.group_name.value}' is armed with {len(commands)} commands. Switch to Roblox and press {self.run_key.value.upper()}.")
        except ValueError as exc:
            self._toast(str(exc))

    def _show_help(self):
        def help_section(title, paragraphs):
            expanded = {"value": False}
            arrow = ft.Icon(ft.Icons.KEYBOARD_ARROW_DOWN, color=MUTED)
            details = ft.Container(
                visible=False,
                padding=ft.Padding.symmetric(horizontal=16, vertical=10),
                content=ft.Column(
                    spacing=8,
                    horizontal_alignment=ft.CrossAxisAlignment.START,
                    controls=[
                        ft.Text(
                            line,
                            size=15,
                            color=TEXT,
                            font_family="Geist Sans",
                            weight=ft.FontWeight.NORMAL,
                            text_align=ft.TextAlign.LEFT,
                        )
                        for line in paragraphs
                    ],
                ),
            )

            def toggle(_e):
                expanded["value"] = not expanded["value"]
                details.visible = expanded["value"]
                arrow.name = (
                    ft.Icons.KEYBOARD_ARROW_UP
                    if expanded["value"]
                    else ft.Icons.KEYBOARD_ARROW_DOWN
                )
                section.bgcolor = SURFACE_2 if expanded["value"] else SURFACE
                header.bgcolor = SURFACE_2 if expanded["value"] else SURFACE
                self.page.update()

            header = ft.Container(
                padding=ft.Padding.symmetric(horizontal=16, vertical=14),
                bgcolor=SURFACE,
                on_click=toggle,
                ink=True,
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(
                            title,
                            size=15,
                            color=TEXT,
                            font_family="Geist Sans",
                            weight=ft.FontWeight.NORMAL,
                            text_align=ft.TextAlign.LEFT,
                        ),
                        arrow,
                    ],
                ),
            )
            section = ft.Container(
                bgcolor=SURFACE,
                border=ft.Border(
                    top=ft.BorderSide(1, "#555555"),
                    bottom=ft.BorderSide(1, "#555555"),
                ),
                content=ft.Column(spacing=0, controls=[header, details]),
            )
            return section

        sections = ft.Column(
            spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                help_section(
                    "Build Plan tab",
                    [
                        "Load JSON or type/paste JSON instructions into the editor, then select Compile instructions.",
                        "Compilation checks the instruction structure and preset UUIDs, then creates the editable RGE command queue on Main.",
                        "Copy AI example format copies a starter template for an AI. Preview is marked WIP while its separate-window behavior is being reworked.",
                    ],
                ),
                help_section(
                    "Running a build",
                    [
                        "On Main, choose Run to arm the edited command queue. Switch to Roblox, place the pointer over the RGE command bar, and press the Run shortcut (F6 by default).",
                        "The sender copies one line, pastes it into the RGE command bar, presses Enter, and waits briefly before the next line.",
                        "Pause (F10) stops at the next command boundary. Run resumes. Exit / clear (F7) aborts and clears the queue.",
                        "Sending pauses if Roblox loses focus, moves, or the pointer leaves the command bar area. The loop waits between commands but does not read RGE success/error colors.",
                    ],
                ),
                help_section(
                    "Saving and loading projects",
                    [
                        "Open Save/Load in the left sidebar.",
                        "Save project stores the selected JSON path, World ID, and primitive UUIDs in a small .rgeproj file.",
                        "Load project restores the JSON text and build settings. The source JSON is embedded in the project file, so manual instructions are saved too.",
                    ],
                ),
                help_section(
                    "Settings",
                    [
                        "Enter the target World ID as a number.",
                        "Enter the starting point as X, Y, Z separated by commas. It is the absolute world position where the first component starts; offsets are calculated from it.",
                        "When a loaded JSON has origin [0, 0, 0], the builder asks you to confirm it before continuing. Choose Edit origin if that is only a placeholder.",
                        "Paste the source UUID for each primitive type your plan uses. These identify the template objects the builder duplicates.",
                        "When copying the AI format, empty UUID entries are marked unavailable so the AI avoids those primitives. Correct or clear malformed UUIDs. Compilation requires a valid UUID for every primitive used by the plan.",
                        "World ID, starting point, and UUIDs are remembered on this device. Clear World ID, origin & UUIDs removes those remembered values; it does not delete project files or alter loaded JSON.",
                    ],
                ),
                help_section(
                    "Keyboard shortcuts",
                    [
                        "Set the Run, Pause, and Exit keys in Settings. Defaults are F6, F10, and F7.",
                        "Arm the queue on Main, switch to Roblox, hover over the RGE command bar, and press Run. The sender validates Roblox focus and cursor position before each command.",
                        "Pause waits until the current command finishes. Run resumes at the next unsent command. Exit aborts and clears the queue.",
                        "The sender does not check RGE's green/error console result. Review the command queue and use a small build first.",
                    ],
                ),
            ],
        )
        self.content.content = ft.Container(
            expand=True,
            padding=20,
            content=ft.Column(
                expand=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=14,
                controls=[
                    self._title(
                        "Help",
                        "Quick guidance for the builder. Open a section to see its steps.",
                    ),
                    sections,
                ],
            ),
        )

    def _button_style(self, primary=False):
        return ft.ButtonStyle(
            bgcolor=ACCENT if primary else SURFACE_2,
            color="#FFFFFF" if primary else TEXT,
            shape=ft.RoundedRectangleBorder(radius=6),
            padding=ft.Padding.symmetric(horizontal=14, vertical=10),
        )

    def _notify(self, title, message):
        try:
            from winotify import Notification

            Notification(app_id="BRM5 RGE Builder", title=title, msg=message).show()
        except Exception:
            self.page.show_dialog(ft.SnackBar(ft.Text(f"{title}: {message}")))

    def _toast(self, message):
        self.page.show_dialog(ft.SnackBar(ft.Text(message)))

    async def _load_json(self, _e):
        files = await ft.FilePicker().pick_files(
            dialog_title="Load RGE JSON instructions",
            allow_multiple=False,
            allowed_extensions=["json"],
        )
        if not files:
            return
        path = files[0].path
        if not path:
            self._toast(
                "The selected file path is unavailable in this desktop session."
            )
            return
        try:
            raw = Path(path).read_text(encoding="utf-8-sig")
            loaded_data = json.loads(raw)
            if not isinstance(loaded_data, dict):
                raise ValueError("The JSON root must be an object.")
            loaded_origin = loaded_data.get("origin")
            if not isinstance(loaded_origin, list) or len(loaded_origin) != 3:
                raise ValueError('JSON "origin" must contain three coordinates.')
            self._set_origin_fields(loaded_origin)
        except OSError as exc:
            self._toast(f"Could not read JSON file: {exc}")
            return
        except (json.JSONDecodeError, ValueError, TypeError, KeyError) as exc:
            self._toast(f"Could not read the JSON origin: {exc}")
            return
        self.instruction_editor.value = raw
        self.plan_path = path
        self.plan_name.value = path
        self.summary.value = "Instructions loaded. Click Compile instructions to build the RGE command queue."
        self.rail.selected_index = 1
        self._show_build_plan()
        if self._origin_is_zero(loaded_origin):
            self._confirm_zero_origin(self.page.update)
        else:
            self.page.update()

    def _compile_editor(self, _e=None):
        self._compile_text(self.instruction_editor.value)

    def _compile_text(self, raw):
        try:
            plan, parts = parse_plan_text(raw)
            world_raw = self.world_field.value.strip()
            if not world_raw:
                raise ValueError("Choose a World ID in Settings before compiling.")
            if not world_raw.isdecimal() or int(world_raw) < 1:
                raise ValueError("World ID must be a positive whole number.")
            origin = self._origin_values()
            plan["origin"] = origin
            registry = {
                key: field.value.strip() for key, field in self.uuid_fields.items()
            }
            commands = compile_commands(plan, parts, int(world_raw), registry)
        except (PlanError, ValueError, TypeError, KeyError) as exc:
            self.summary.value = f"Plan needs fixes: {exc}"
            self.commands = []
            self.command_editor.value = ""
            self.status.value = "Failed to compile"
            self.rail.selected_index = 1
            self._show_build_plan()
            self.page.update()
            return
        self.plan = plan
        self.parts = parts
        self.commands = commands
        self.preview_path = str(
            Path(tempfile.gettempdir()) / "brm5_builder_current_plan.json"
        )
        Path(self.preview_path).write_text(
            json.dumps(plan, indent=2), encoding="utf-8"
        )
        self.plan_name.value = (
            Path(self.plan_path).name
            if self.plan_path
            else "Manually entered instructions"
        )
        self.summary.value = f"{plan.get('building_type', 'Building')}  ·  World {world_raw}  ·  {len(parts)} components  ·  {len(commands)} commands\nOrigin {plan['origin']}  ·  local offsets in studs"
        self.command_editor.value = "\n".join(commands)
        self.command_editor.text_style = ft.TextStyle(
            font_family="Consolas", size=11, color=TEXT
        )
        self.status.value = "Ready"
        self._ding()
        self.preview_status.value = "Preview is WIP and currently unavailable."
        if self.selected_queue is not None and self.selected_queue < len(self.queues):
            self.queues[self.selected_queue]["instruction_json"] = raw
            self.queues[self.selected_queue]["commands"] = list(commands)
            self.queues[self.selected_queue]["name"] = self.queues[self.selected_queue].get("name") or plan.get("building_type", "Queue")
        else:
            queue_name = str(plan.get("building_type", f"Queue {len(self.queues) + 1}"))
            self.queues.append({"name": queue_name, "instruction_json": raw, "commands": list(commands)})
            self.selected_queue = len(self.queues) - 1
            self.group_name.value = self.group_name.value.strip() or f"{queue_name} build"
        self.rail.selected_index = 0
        self._show_main()
        self.page.update()

    def _arm_run(self, _e=None):
        try:
            self.automation.set_hotkeys(
                self.run_key.value, self.pause_key.value, self.exit_key.value
            )
            commands = (
                [line for queue in self.queues for line in queue.get("commands", [])]
                if self.queues else self.command_editor.value.splitlines()
            )
            self.automation.arm(commands)
            self.status.value = "Ready"
            self.sender_progress.value = f"Armed {len([x for x in self.command_editor.value.splitlines() if x.strip()])} commands. Switch to Roblox, hover the RGE command bar, and press {self.run_key.value.upper()}."
            self.page.update()
            self._notify(
                "Ready to start",
                f"Switch to Roblox, point at the RGE command bar, then press {self.run_key.value.upper()} to begin sending commands.",
            )
        except ValueError as exc:
            self._toast(str(exc))

    def _pause_run(self, _e=None):
        self.automation.pause()

    def _stop_run(self, _e=None):
        # Stop sending while preserving the unsent queue for Run/F6 to resume.
        self.automation.pause()

    def _restart_run(self, _e=None):
        try:
            self.automation.restart()
        except ValueError as exc:
            self._toast(str(exc))

    async def _copy_prompt(self, _e):
        world = self.world_field.value.strip()
        if not world or not world.isdecimal():
            self.page.show_dialog(
                ft.SnackBar(ft.Text("Enter a World ID in Settings first."))
            )
            return
        try:
            origin = self._origin_values()
        except ValueError as exc:
            self._toast(str(exc))
            return

        plan_registry = {}
        editor_json = self.instruction_editor.value.strip()
        if editor_json:
            try:
                editor_plan = json.loads(editor_json)
                if isinstance(editor_plan, dict) and isinstance(
                    editor_plan.get("primitive_registry"), dict
                ):
                    plan_registry = editor_plan["primitive_registry"]
            except json.JSONDecodeError:
                pass

        def valid_uuid(value):
            return isinstance(value, str) and bool(
                re.fullmatch(
                    r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}",
                    value.strip(),
                )
            )

        settings_registry = {
            key: field.value.strip() for key, field in self.uuid_fields.items()
        }
        registry = {}
        invalid = []
        for key in UUID_KEYS:
            setting_uuid = settings_registry.get(key)
            editor_uuid = plan_registry.get(key)
            if valid_uuid(setting_uuid):
                registry[key] = setting_uuid.strip()
            elif valid_uuid(editor_uuid):
                registry[key] = editor_uuid.strip()
            else:
                registry[key] = None
                if (isinstance(setting_uuid, str) and setting_uuid.strip()) or (
                    isinstance(editor_uuid, str) and editor_uuid.strip()
                ):
                    invalid.append(key.title())

        if invalid:
            names = ", ".join(invalid)
            self._toast(
                f"Invalid UUIDs: {names}. Correct or clear these fields before copying the AI format."
            )
            return

        prompt = example_prompt(registry, int(world), origin)
        await ft.Clipboard().set(prompt)
        self._toast("Example format copied. Paste it into your AI chat.")

    async def _open_preview(self, _e):
        if not self.preview_path or not self.plan:
            self._toast("Compile valid instructions first.")
            return
        app_root = Path(__file__).resolve().parents[1]
        try:
            subprocess.Popen(
                [sys.executable, "-m", "rge_builder.preview_window", self.preview_path],
                cwd=app_root,
            )
        except OSError as exc:
            self._toast(f"Could not open the preview window: {exc}")

    async def _save_project(self, _e):
        if not self.instruction_editor.value.strip():
            self._toast("Enter or load JSON instructions first.")
            return
        target = await ft.FilePicker().save_file(
            dialog_title="Save RGE project",
            file_name="BRM5_Project.rgeproj",
            allowed_extensions=["rgeproj"],
        )
        if not target:
            return
        payload = {
            "format": "brm5-rge-project",
            "version": 1,
            "plan_path": self.plan_path,
            "instruction_json": self.instruction_editor.value,
            "world_id": self.world_field.value.strip(),
            "origin": self.origin_field.value.strip(),
            "primitive_registry": {
                k: v.value.strip() for k, v in self.uuid_fields.items()
            },
            "group_name": self.group_name.value.strip(),
            "queues": self.queues,
        }
        Path(target).write_text(json.dumps(payload, indent=2), encoding="utf-8")
        self.project_path = target
        self._show_project()
        self._toast("Project saved.")

    async def _load_project(self, _e):
        files = await ft.FilePicker().pick_files(
            dialog_title="Load RGE project",
            allow_multiple=False,
            allowed_extensions=["rgeproj"],
        )
        if not files or not files[0].path:
            return
        path = Path(files[0].path)
        try:
            project = json.loads(path.read_text(encoding="utf-8"))
            if project.get("format") != "brm5-rge-project":
                raise ValueError("This is not a BRM5 RGE project file.")
            self.group_name.value = project.get("group_name", "Untitled build")
            loaded_queues = project.get("queues")
            if isinstance(loaded_queues, list):
                self.queues = [
                    {"name": str(q.get("name", f"Queue {i + 1}")),
                     "instruction_json": str(q.get("instruction_json", "")),
                     "commands": list(q.get("commands", []))}
                    for i, q in enumerate(loaded_queues) if isinstance(q, dict)
                ]
            else:
                # Upgrade a legacy single-plan project into a one-queue group.
                legacy_json = project.get("instruction_json", "")
                self.queues = ([{"name": "Main build", "instruction_json": legacy_json, "commands": []}] if legacy_json else [])
            self.selected_queue = 0 if self.queues else None
            self.world_field.value = str(project.get("world_id", ""))
            saved_origin = project.get("origin")
            if saved_origin is not None:
                if isinstance(saved_origin, str):
                    self.origin_field.value = saved_origin
                else:
                    self._set_origin_fields(saved_origin)
            for key, field in self.uuid_fields.items():
                field.value = project.get("primitive_registry", {}).get(key, "")
            self._save_settings()
            self.project_path = str(path)
            self.plan_path = project.get("plan_path")
            if project.get("instruction_json"):
                self.instruction_editor.value = project["instruction_json"]
            elif self.plan_path:
                self.instruction_editor.value = Path(self.plan_path).read_text(
                    encoding="utf-8-sig"
                )
            else:
                raise ValueError("Project has no saved instruction JSON.")
            self._render_queue_list()
            self._show_build_plan()
            self._compile_text(self.instruction_editor.value)
        except Exception as exc:
            self._toast(f"Could not load project: {exc}")


def main(page: ft.Page):
    BuilderUI(page)


if __name__ == "__main__":
    ft.run(main, assets_dir="assets")
