import json
import math
from pathlib import Path


class PlanError(ValueError):
    pass


def load_plan(path):
    try:
        raw = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, json.JSONDecodeError) as exc:
        raise PlanError(f"Could not read plan JSON: {exc}") from exc
    return parse_plan_text(raw)


def parse_plan_text(raw):
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise PlanError(f"Invalid JSON: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("components"), list):
        raise PlanError('Expected a JSON object with a "components" list.')
    origin = data.get("origin")
    if not isinstance(origin, list) or len(origin) != 3:
        raise PlanError('"origin" must contain three coordinates.')
    if any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        for value in origin
    ):
        raise PlanError('"origin" coordinates must be finite numbers.')
    flat = []
    def add(item, parent=None):
        if not isinstance(item, dict):
            raise PlanError("Every component must be a JSON object.")
        part = dict(item)
        if parent:
            part.setdefault("primitive", parent.get("primitive", "part"))
            part.setdefault("material", parent.get("surface", {}).get("material"))
        flat.append(part)
        for child in item.get("edge_markings", []):
            add(child, item)
        for child in item.get("segments", []):
            add(child, item)
    for component in data["components"]:
        add(component)
    if not flat:
        raise PlanError("The plan has no components.")
    return data, flat


def example_prompt(registry=None, world=4, origin=None):
    registry = registry or {}
    origin = origin if origin is not None else [0, 0, 0]
    values = {key: registry.get(key) or None for key in ("part", "wedge", "corner", "ball", "cylinder")}
    template = '''Create a BRM5 RGE instruction JSON in this exact format. Output JSON only, without markdown fences or commentary. Never invent UUIDs. In primitive_registry, a UUID means that primitive is available; null means it is unavailable and must not be used. Use only primitives with UUIDs in the registry, and set each component's primitive accordingly. The origin is the absolute world X/Y/Z position where the first component starts; every component offset is local to that origin. Do not replace the origin with a building dimension or invent a different coordinate system. Keep sizes in studs and preserve the selected world and coordinate convention. Include primitive, size, offset, and orientation on every component; include color_rgb/material where needed.\n\n{
  "building_type": "example_building",
  "schema_version": 1,
  "world": __WORLD__,
  "origin": __ORIGIN__,
  "dimensions": {"width": 36, "length": 54, "deck_surface_y": 0},
  "coordinate_system": {"offset_reference": "origin", "offset_units": "studs", "north": "-Z", "east": "+X"},
  "primitive_registry": __REGISTRY__,
  "components": [
    {"name": "ExampleFloor", "type": "floor", "primitive": "part", "size": [36, 0.5, 54], "offset": [0, 0, 0], "orientation": [0, 0, 0], "material": "BRM5/metal_painted", "color_rgb": [90, 100, 110]}
  ]
}
\nRules: names unique; offsets relative to origin; size is [X,Y,Z]; orientation is [X,Y,Z] degrees. Give every component a primitive type. Never assume ship heading.'''
    return (
        template.replace("__WORLD__", str(world))
        .replace("__ORIGIN__", json.dumps(origin))
        .replace("__REGISTRY__", json.dumps(values))
    )
