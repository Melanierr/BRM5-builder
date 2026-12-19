import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .compiler import compile_commands
from .plan import PlanError, example_prompt, load_plan
from .preview import PreviewWindow

BG = "#111419"
PANEL = "#1a1f27"
ACCENT = "#705cff"
UUID_KEYS = ("part", "wedge", "corner", "ball", "cylinder")


class RGEBuilderApp:
    def __init__(self, root):
        self.root = root
        root.title("BRM5 Builder • RGE workspace")
        root.geometry("1120x760")
        root.minsize(760, 500)
        root.configure(bg=BG)
        self.current_plan_path = None
        self.plan = self.components = None
        self.commands = []
        self.world = tk.StringVar(value="")
        self.registry = {key: tk.StringVar() for key in UUID_KEYS}
        self._style()
        self._layout()
        self.show_page("Main")

    def _style(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("TFrame", background=PANEL)
        s.configure("TLabel", background=PANEL, foreground="#e5e9f0", font=("Segoe UI", 10))
        s.configure("Dim.TLabel", foreground="#9aa4b4", font=("Segoe UI", 9))
        s.configure("TButton", background="#2b313c", foreground="#f3f5f8", padding=(11, 7), borderwidth=0)
        s.map("TButton", background=[("active", "#3d4655")])
        s.configure("Accent.TButton", background=ACCENT, foreground="white")
        s.configure("TNotebook", background=PANEL)

    def _layout(self):
        header = ttk.Frame(self.root, padding=(18, 12))
        header.pack(fill="x")
        ttk.Label(header, text="◆  BRM5 BUILDER", font=("Segoe UI Semibold", 15)).pack(side="left")
        self.status = ttk.Label(header, text="READY", style="Dim.TLabel")
        self.status.pack(side="right")
        shell = ttk.Frame(self.root)
        shell.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.sidebar = ttk.Frame(shell, padding=(8, 12), width=155)
        self.sidebar.pack(side="left", fill="y", padx=(0, 10))
        self.page_area = ttk.Frame(shell)
        self.page_area.pack(side="left", fill="both", expand=True)
        self.page_buttons = {}
        for name, icon in (("Main", "⌂"), ("Settings", "⚙"), ("Save/Load", "▣")):
            b = ttk.Button(self.sidebar, text=f"{icon}   {name}", command=lambda n=name: self.show_page(n))
            b.pack(fill="x", pady=4)
            self.page_buttons[name] = b
        self.pages = {}
        self._main_page()
        self._settings_page()
        self._save_page()

    def _page(self, name):
        frame = ttk.Frame(self.page_area, padding=16)
        self.pages[name] = frame
        return frame

    def show_page(self, name):
        for page in self.pages.values(): page.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        self.status.configure(text=f"{name.upper()}  •  {len(self.commands)} commands" if self.commands else name.upper())

    def _main_page(self):
        p = self._page("Main")
        ttk.Label(p, text="Build plan", font=("Segoe UI Semibold", 16)).pack(anchor="w")
        ttk.Label(p, text="Load a component JSON plan, review the generated RGE commands, then preview the layout in a separate window.", style="Dim.TLabel").pack(anchor="w", pady=(3, 12))
        toolbar = ttk.Frame(p)
        toolbar.pack(fill="x", pady=(0, 10))
        ttk.Button(toolbar, text="Load JSON…", command=self.load_json, style="Accent.TButton").pack(side="left", padx=(0, 7))
        ttk.Button(toolbar, text="Copy example format for AI", command=self.copy_example).pack(side="left", padx=7)
        ttk.Button(toolbar, text="Open separate preview", command=self.preview).pack(side="left", padx=7)
        self.plan_label = ttk.Label(p, text="No JSON plan loaded", style="Dim.TLabel")
        self.plan_label.pack(anchor="w", pady=(0, 8))
        split = ttk.Panedwindow(p, orient="vertical")
        split.pack(fill="both", expand=True)
        summary_frame = ttk.Frame(split, padding=10)
        commands_frame = ttk.Frame(split, padding=10)
        split.add(summary_frame, weight=1)
        split.add(commands_frame, weight=4)
        ttk.Label(summary_frame, text="PLAN SUMMARY", style="Dim.TLabel").pack(anchor="w")
        self.summary = ttk.Label(summary_frame, text="Select a JSON file to inspect its plan.")
        self.summary.pack(anchor="w", pady=7)
        ttk.Label(commands_frame, text="GENERATED COMMANDS  •  REVIEW BEFORE USE", style="Dim.TLabel").pack(anchor="w", pady=(0, 6))
        self.command_view = tk.Text(commands_frame, bg="#0c0f13", fg="#dce4ef", insertbackground="white", relief="flat", font=("Consolas", 9), wrap="none")
        self.command_view.pack(fill="both", expand=True)

    def _settings_page(self):
        p = self._page("Settings")
        ttk.Label(p, text="Build settings", font=("Segoe UI Semibold", 16)).pack(anchor="w")
        ttk.Label(p, text="World and source templates are applied when the JSON plan is compiled.", style="Dim.TLabel").pack(anchor="w", pady=(3, 14))
        row = ttk.Frame(p); row.pack(anchor="w", fill="x", pady=4)
        ttk.Label(row, text="World ID", width=18).pack(side="left")
        ttk.Combobox(row, textvariable=self.world, values=tuple(str(i) for i in range(1, 9)), state="readonly", width=12).pack(side="left")
        ttk.Label(p, text="Primitive UUID registry  •  paste the UUID of each source template to duplicate", style="Dim.TLabel").pack(anchor="w", pady=(15, 6))
        for key, var in self.registry.items():
            line = ttk.Frame(p); line.pack(fill="x", pady=4)
            ttk.Label(line, text=key.title(), width=18).pack(side="left")
            ttk.Entry(line, textvariable=var).pack(side="left", fill="x", expand=True)
        self.world.trace_add("write", lambda *_: self._recompile_loaded())
        for var in self.registry.values(): var.trace_add("write", lambda *_: self._recompile_loaded())
        ttk.Label(p, text="A plan fails validation if any component uses a primitive without a preset UUID.", style="Dim.TLabel").pack(anchor="w", pady=12)

    def _save_page(self):
        p = self._page("Save/Load")
        ttk.Label(p, text="Project", font=("Segoe UI Semibold", 16)).pack(anchor="w")
        ttk.Label(p, text="Save the selected plan path, World ID, and primitive UUIDs together so the project reopens with the same build setup.", style="Dim.TLabel", wraplength=700).pack(anchor="w", pady=(3, 14))
        ttk.Button(p, text="Save project…", command=self.save_project, style="Accent.TButton").pack(anchor="w", pady=4)
        ttk.Button(p, text="Load project…", command=self.load_project).pack(anchor="w", pady=4)
        ttk.Separator(p).pack(fill="x", pady=14)
        self.project_label = ttk.Label(p, text="No project file loaded", style="Dim.TLabel", wraplength=700)
        self.project_label.pack(anchor="w")

    def _registry_values(self):
        return {key: value.get().strip() for key, value in self.registry.items()}

    def _recompile_loaded(self):
        if self.current_plan_path and Path(self.current_plan_path).exists():
            self.load_json(self.current_plan_path)

    def load_json(self, path=None):
        path = path or filedialog.askopenfilename(title="Load RGE instruction JSON", filetypes=[("JSON instructions", "*.json")])
        if not path: return
        try:
            self.plan, self.components = load_plan(path)
            self.current_plan_path = str(Path(path).resolve())
            if not self.world.get():
                raise ValueError("Choose a World ID in Settings before loading a build plan.")
            self.commands = compile_commands(self.plan, self.components, int(self.world.get()), self._registry_values())
        except (PlanError, ValueError, TypeError, KeyError) as exc:
            self.plan = self.components = None
            self.commands = []
            self.command_view.delete("1.0", "end")
            self.summary.configure(text=f"Plan not ready: {exc}")
            self.plan_label.configure(text=str(path))
            self.status.configure(text="PLAN NEEDS FIXES")
            return
        self.plan_label.configure(text=self.current_plan_path)
        self.summary.configure(text=f"{self.plan.get('building_type', 'Building')}  •  World {self.world.get()}  •  {len(self.components)} components  •  {len(self.commands)} commands\nOrigin: {self.plan['origin']}  •  Components use local offsets from the JSON origin.")
        self.command_view.delete("1.0", "end")
        self.command_view.insert("1.0", "\n".join(self.commands))
        self.status.configure(text="PLAN READY FOR REVIEW")

    def copy_example(self):
        if not self.world.get():
            messagebox.showinfo("Choose World ID", "Select a World ID in Settings first; it will be included in the AI format.", parent=self.root)
            return
        self.root.clipboard_clear()
        preset_ids = dict(self.plan.get("primitive_registry", {}) if self.plan else {})
        preset_ids.update({k: v for k, v in self._registry_values().items() if v})
        self.root.clipboard_append(example_prompt(preset_ids, int(self.world.get())))
        self.status.configure(text="AI FORMAT EXAMPLE COPIED")
        messagebox.showinfo("Copied", "The example JSON format and generation instructions were copied. Fill in your primitive UUIDs before asking the AI to create a plan.", parent=self.root)

    def preview(self):
        if not self.plan or not self.components:
            messagebox.showinfo("Preview", "Load a valid JSON plan first.", parent=self.root); return
        PreviewWindow(self.root, self.plan, self.components)

    def save_project(self):
        if not self.current_plan_path:
            messagebox.showinfo("Save project", "Load a plan JSON first.", parent=self.root); return
        path = filedialog.asksaveasfilename(defaultextension=".rgeproj", filetypes=[("RGE Builder project", "*.rgeproj")])
        if not path: return
        data = {"format":"brm5-rge-project", "version":1, "plan_path":self.current_plan_path,
                "world_id":int(self.world.get()), "primitive_registry":self._registry_values()}
        Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
        self.project_label.configure(text=path)
        self.status.configure(text="PROJECT SAVED")

    def load_project(self):
        path = filedialog.askopenfilename(filetypes=[("RGE Builder project", "*.rgeproj")])
        if not path: return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if data.get("format") != "brm5-rge-project": raise ValueError("Unrecognized project format")
            self.world.set(str(data["world_id"]))
            for key, var in self.registry.items(): var.set(data.get("primitive_registry", {}).get(key, ""))
            plan_path = data["plan_path"]
            if not Path(plan_path).is_absolute(): plan_path = str(Path(path).parent / plan_path)
            self.load_json(plan_path)
            self.project_label.configure(text=path)
        except Exception as exc:
            messagebox.showerror("Load project", str(exc), parent=self.root)


def main():
    root = tk.Tk()
    RGEBuilderApp(root)
    root.mainloop()
