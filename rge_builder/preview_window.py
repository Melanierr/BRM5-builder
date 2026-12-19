"""Standalone footprint preview launched from the Flet workspace."""
import sys
import tkinter as tk
from tkinter import ttk

from rge_builder.plan import load_plan


def main(path):
    plan, parts = load_plan(path)
    root = tk.Tk()
    root.title(f"BRM5 Plan Preview • {plan.get('building_type', 'Building')}")
    root.geometry("860x680")
    root.minsize(480, 380)
    root.configure(bg="#111419")
    ttk.Label(root, text=f"TOP-DOWN PREVIEW  ·  {plan.get('building_type', 'Building')}", background="#111419", foreground="#E7EAF0", font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=14, pady=12)
    canvas = tk.Canvas(root, bg="#0B0E12", highlightthickness=0)
    canvas.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def draw(_event=None):
        canvas.delete("all")
        comps = [x for x in parts if isinstance(x.get("size"), list) and len(x["size"]) == 3]
        if not comps:
            canvas.create_text(20, 20, anchor="nw", text="No sized components to display", fill="#dce4ef")
            return
        def offset(item): return item.get("offset", [0, 0, 0])
        ex = max(abs(float(offset(x)[0])) + abs(float(x["size"][0]))/2 for x in comps) or 1
        ez = max(abs(float(offset(x)[2])) + abs(float(x["size"][2]))/2 for x in comps) or 1
        w, h = canvas.winfo_width(), canvas.winfo_height()
        scale = min((w-60)/(2*ex), (h-60)/(2*ez))
        ox, oz = w/2, h/2
        for x in comps:
            dx, _, dz = offset(x); sx, _, sz = x["size"]
            col = x.get("color_rgb") or x.get("surface", {}).get("color_rgb") or [64, 76, 91]
            color = "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in col)
            canvas.create_rectangle(ox+(dx-sx/2)*scale, oz+(dz-sz/2)*scale,
                                    ox+(dx+sx/2)*scale, oz+(dz+sz/2)*scale,
                                    fill=color, outline="#aeb8c8", width=1)
        canvas.create_text(12, 12, anchor="nw", text=f"{len(comps)} components  ·  local X/Z offsets  ·  origin {plan['origin']}", fill="#aab5c5")

    canvas.bind("<Configure>", draw)
    root.mainloop()


if __name__ == "__main__" and len(sys.argv) > 1:
    main(sys.argv[1])
