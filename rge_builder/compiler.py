import math
import re


def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"Expected a finite number, got {v!r}")
    return f"{v:.3f}".rstrip("0").rstrip(".") if v else "0"


def _vec(values, label):
    if not isinstance(values, (list, tuple)) or len(values) != 3:
        raise ValueError(f"{label} must be three numbers")
    return " ".join(_num(v) for v in values)


def _uuid_value(value):
    if not isinstance(value, str):
        return None
    value = value.strip()
    if re.fullmatch(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}", value):
        return value
    return None


def compile_commands(plan, components, world, registry):
    if not isinstance(world, int) or isinstance(world, bool) or world < 1:
        raise ValueError("World ID must be a positive whole number")
    origin = plan["origin"]
    settings_registry = registry if isinstance(registry, dict) else {}
    plan_registry = plan.get("primitive_registry", {})
    if not isinstance(plan_registry, dict):
        raise ValueError('"primitive_registry" in the JSON plan must be an object of primitive names to UUIDs')
    lines = []
    names = set()
    for i, c in enumerate(components, 1):
        name = c.get("name") or f"BuildPart{i:03d}"
        if not isinstance(name, str) or not name.isalnum() or not name[0].isalpha():
            raise ValueError(f"Component {i}: name must start with a letter and contain only letters/numbers")
        if name.lower() in names:
            raise ValueError(f"Duplicate component name: {name}")
        names.add(name.lower())
        primitive = c.get("primitive", "part")
        settings_uid = _uuid_value(settings_registry.get(primitive))
        plan_uid = _uuid_value(plan_registry.get(primitive))
        uid = settings_uid or plan_uid
        if uid is None:
            raise ValueError(
                f"Component {name}: missing or invalid UUID for primitive {primitive!r}. "
                "Add a valid UUID in Settings or in the JSON plan's primitive_registry."
            )
        size = c.get("size")
        offset = c.get("offset", [0, 0, 0])
        orientation = c.get("orientation", [0, 0, 0])
        pos = [float(a) + float(b) for a, b in zip(origin, offset)]
        lines.append(f"duplicate {world} {uid}")
        lines.append(f"rename {world} % {name}")
        lines.append(f"size {world} %{name} {_vec(size, 'size')}")
        lines.append(f"move {world} %{name} {_vec(pos, 'position')} {_vec(orientation, 'orientation')}")
        material = c.get("material") or c.get("surface", {}).get("material")
        if material:
            lines.append(f"material {world} %{name} {material}")
        color = c.get("color_rgb") or c.get("surface", {}).get("color_rgb")
        if color:
            lines.append(f"color {world} %{name} {_vec(color, 'color_rgb')}")
    return lines
