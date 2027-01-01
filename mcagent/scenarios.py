"""Build new Vanilla deployments from validated operational parameters.

No board state, platform code, approvals or player data are imported. A site has a
16-block margin on every side. Layout, preview and export use the same dimensions.
"""
from math import isqrt

from .job import require

BORDERS = {"frontier", "resource_cycle"}
SKY = {"solo_sky", "coop_isles", "tiered_isle"}
WAVES = {"guardian_raid", "coop_defense"}
BATTLES = {"capture", "closing_ring"}


def grid(count, side, stride=None):
    """Return a compact near-square footprint and the number of cells per row."""
    n = isqrt(count - 1) + 1
    spacing = stride or side
    return side + (n - 1)*spacing, side + ((count - 1)//n)*spacing, n, spacing


def footprint(name, p):
    """Interior width/depth and, for a grid, its row length and center spacing."""
    if name == "fishing_isles":
        return grid(p["islands"], 80, p["spacing"])
    if name == "trade_route":
        return 496, 32 + (p["span"]//496)*16, 1, 0
    if name == "canal_puzzle":
        return 160 + p["rooms"]*24, p["floors"]*40, 1, 0
    if name in WAVES:
        return grid(p.get("instances", 1), 64)
    if name == "seasonal_ranch":
        return grid(p["pens"], 32)
    if name in ("commons", "town_alliance", "growing_farm", "market_district"):
        return grid(p["plots"], p["width"]+10)
    if name == "drop_course":
        return grid(p["goals"], 32)
    if name == "parkour_chain":
        return 12 + p["goals"]*(p["gap"]+5), 32, 1, 0
    if name == "solo_sky":
        return grid(p["stages"], p["width"]+16, p["spacing"])
    if name == "coop_isles":
        return grid(p["islands"], 64, p["spacing"])
    if name == "tiered_isle":
        return grid(p["stages"], p["width"]+24)
    if name == "resource_cycle":
        return grid(4, 48)
    if name == "growth_quarry":
        return grid(p["stages"], 48)
    if name == "layer_mine":
        return 64 + p["layers"]*(p["depth"]+24), 64, 1, 0
    if name in BATTLES:
        side = max(88, p.get("diameter", 32)+56)
        return side, side, 1, 0
    if name in ("build_hub", "season_network", "adventure_region"):
        return grid(p["worlds"], 80)
    raise ValueError("missing Vanilla site dimensions")


def validate(name, options):
    # This independent boundary protects callers outside the CLI, including the pack renderer.
    from .opsdesign import card, number
    rules = card(name)["controls"]
    require(options.keys() == rules.keys() - {"border"}, "unexpected Vanilla scenario options")
    for key, n in options.items():
        low, _, high = rules[key]
        number(n, low, high)


def player_limit(name, p):
    if name in BATTLES:
        return p["teams"] * p["team_size"]
    if name in ("guardian_raid", "coop_isles"):
        return p["party"] * p.get("instances", p.get("islands"))
    if name == "solo_sky":
        return 1
    return p.get("party")


def from_design(design):
    """Translate only the reviewed controls. The caller must review the resulting map."""
    from . import catalog, opsdesign
    opsdesign.review(design)
    name = design["scenario"]
    entry = catalog.PRESETS[name]
    require(entry.get("scenario") and entry["stage"] == "managed", "no managed Vanilla counterpart")
    options = dict(design["parameters"])
    natural = name == "frontier"
    spec = {"deployment_format": 2, "preset": name, "preset_revision": entry["revision"],
            "minecraft_version": design["minecraft_version"], "seed": 42,
            "terrain": "natural" if natural else "managed_flat",
            "difficulty": "peaceful" if entry["family"] == "quest" and name not in WAVES else "normal",
            "build_areas": [], "protected_chunks": [] if natural else [[-1, -1, 1, 1]],
            "options": options, "backup_hours": 12}
    if name in BORDERS:
        spec["play_border"] = {"center": [0, 0], "side_blocks": options.pop("border")}
    if natural:
        spec["generate_structures"] = True
    else:
        w, d, _, _ = footprint(name, options)
        width, depth = ((n + 47)//16*16 for n in (w, d))
        spec["build_areas"].append({"id": "site", "origin": [32, -depth//2],
                                    "width": width, "depth": depth})
    return catalog.validate(spec)
