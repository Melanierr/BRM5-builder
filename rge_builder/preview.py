import tkinter as tk
from tkinter import ttk


class PreviewWindow:
    def __init__(self, master, plan, components):
        self.plan, self.components = plan, components
        self.top = tk.Toplevel(master)
        self.top.title(f"Preview • {plan.get('building_type', 'RGE plan')}")
        self.top.geometry("760x620")
        self.top.minsize(440, 360)
        self.top.configure(bg="#151920")
        ttk.Label(self.top, text="TOP-DOWN PLAN PREVIEW", font=("Segoe UI Semibold", 13)).pack(anchor="w", padx=14, pady=10)
        self.canvas = tk.Canvas(self.top, bg="#0d1116", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.canvas.bind("<Configure>", lambda _e: self.draw())

    def draw(self):
        c = self.canvas; c.delete("all")
        comps = [x for x in self.components if isinstance(x.get("size"), list) and len(x["size"]) == 3 and isinstance(x.get("offset", [0,0,0]), list)]
        if not comps: c.create_text(25, 25, anchor="nw", text="No component footprints to preview", fill="#dce4ef"); return
        ext_x = max(abs(float(x.get("offset", [0,0,0])[0])) + abs(float(x["size"][0]))/2 for x in comps) or 1
        ext_z = max(abs(float(x.get("offset", [0,0,0])[2])) + abs(float(x["size"][2]))/2 for x in comps) or 1
        w, h = c.winfo_width(), c.winfo_height()
        scale = min((w-50)/(2*ext_x), (h-50)/(2*ext_z))
        ox, oz = w/2, h/2
        for part in comps:
            x, _, z = part.get("offset", [0,0,0]); sx, _, sz = part["size"]
            x0, x1 = ox+(x-sx/2)*scale, ox+(x+sx/2)*scale
            z0, z1 = oz+(z-sz/2)*scale, oz+(z+sz/2)*scale
            color = "#353c48"
            rgb = part.get("color_rgb") or part.get("surface", {}).get("color_rgb")
            if rgb and len(rgb) == 3:
                color = "#%02x%02x%02x" % tuple(max(0,min(255,int(v))) for v in rgb)
            c.create_rectangle(x0,z0,x1,z1,fill=color,outline="#9da9ba",width=1)
        c.create_text(12, 12, anchor="nw", text=f"{len(comps)} displayed components • local X/Z offsets", fill="#aab5c5")
