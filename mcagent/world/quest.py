"""A marked eastbound trail from the central green to the ruined sun gate."""
from random import Random

from ..job import coordinates, require
from .structures import INDEX

WAYPOINTS = (24, 56, 88)
RUINS_X = 104
CORRIDOR = (1, -1, 8, 1)  # Half-open chunk bounds, excluding the central green.
COLORS = ("red_wool", "blue_wool", "yellow_wool")


def validate_route(spec):
    size = spec.get("size")
    require(type(size) is int and 256 <= size <= 4096 and size % 32 == 0,
            "quest route requires a side of 256..4096 blocks in multiples of 32")
    features = spec.get("features")
    require(isinstance(features, list) and len(features) == 3
            and all(key in features for key in ("mountains", "roads", "quest_route")),
            "quest route requires exactly mountains, roads and quest_route")
    boxes = spec.get("protected_chunks")
    require(isinstance(boxes, list), "invalid quest protection map")
    west, north, east, south = CORRIDOR
    for box in boxes:
        x0, z0, x1, z1 = coordinates(box, 4)
        require(x1 <= west or z1 <= north or x0 >= east or z0 >= south,
                "protected chunks overlap the quest route")


def route_plots(seed):
    """Build y=64 floor runs on both sides of z=0. All pillars flank a clear aisle."""
    plots = {}
    light, carved, trim = "sea_lantern", "chiseled_stone_bricks", "deepslate_bricks"
    stone, paving = "stone_bricks", "polished_andesite"

    def put(x, z, *blocks):
        tile = plots.setdefault((x // 16, z // 16), {})
        tile[x % 16, z % 16] = bytes(INDEX[name] for name in blocks)

    # Footlights lead east along the main road.
    for x in range(16, RUINS_X):
        put(x, 0, light if x % 8 == 0 else "smooth_stone")
        for z in (-1, 1):
            put(x, z, paving if x % 4 else carved)

    # One, two and three colored bands distinguish the waypoints by height too.
    for step, (x, color) in enumerate(zip(WAYPOINTS, COLORS), 1):
        shaft = ("dark_oak_planks", trim, stone)[step - 1]
        for sign in (-1, 1):
            for dx in range(-2, 3):
                put(x + dx, sign * (3 - abs(dx)), color)
            for dx in (-1, 1):
                put(x + dx, sign * 3, paving, stone, carved)
            put(x, sign * 3, paving, stone, carved, *([shaft, color] * step), light, trim)
        # The red camp entrance has a striped canopy hung from its two pillars.
        if step == 1:
            for z, floor in enumerate((paving, "smooth_stone", light, "smooth_stone", paving), -2):
                put(x, z, floor, *(["air"] * 5), color if z % 2 else "white_wool")

    # A sunburst in the plaza and a low broken colonnade frame the destination.
    rng = Random(f"sun-gate-v1:{seed}")
    for dx in range(-8, 9):
        for z in range(-8, 9):
            ring = abs(dx) + abs(z)
            floor = paving
            if ring == 0:
                floor = light
            elif ring == 3:
                floor = "yellow_terracotta"
            elif ring == 5:
                floor = light if not dx or not z else trim
            put(RUINS_X + dx, z, floor)
        for sign in (-1, 1):
            height = rng.randrange(1, 4)
            put(RUINS_X + dx, sign * 8, trim, *([stone] * height), "cobblestone")
            if dx in (-5, 0, 5):
                height = rng.randrange(3, 7)
                put(RUINS_X + dx, sign * 6, paving, carved, *([stone] * height), light, trim)

    # Stepped arch, paired buttresses and an illuminated keystone above the road.
    for x in (RUINS_X - 8, RUINS_X - 7):
        for z in range(-7, 8):
            width = abs(z)
            if width <= 3:
                gap = 6 - max(0, width - 1)
                put(x, z, paving, *(["air"] * gap), light if z == 0 else carved,
                    *([stone] * (7 - gap)), trim)
            else:
                height = 9 if width == 4 else rng.randrange(3, 8)
                put(x, z, paving, trim, *([stone] * (height - 2)), carved, trim)
    return plots
