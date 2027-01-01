"""Original, block-only building templates on a sixteen-block street grid."""
from functools import lru_cache

BLOCKS = (
    "air", "bedrock", "stone", "dirt", "grass_block", "water", "stone_bricks",
    "andesite", "cobblestone", "polished_andesite", "smooth_stone", "spruce_planks",
    "dark_oak_planks", "oak_planks", "white_terracotta", "yellow_terracotta",
    "red_terracotta", "bricks", "glass", "sea_lantern", "red_wool", "white_wool",
    "blue_wool", "yellow_wool", "deepslate_bricks", "chiseled_stone_bricks",
    "snow_block", "calcite", "tuff",
    "coal_ore", "iron_ore", "copper_ore", "gold_ore", "diamond_ore", "emerald_ore",
    "green_wool", "purple_wool", "orange_wool", "lime_wool", "cyan_wool",
)
INDEX = {block: i for i, block in enumerate(BLOCKS)}


def _house(x, z, variant):
    u = abs(x - 8)
    if u <= 1 and 2 <= z < 4:
        return ["smooth_stone"]
    if u > 5 or not 3 <= z <= 13:
        return []
    roof = ("bricks", "deepslate_bricks", "spruce_planks")[variant]
    plaster = ("white_terracotta", "yellow_terracotta", "red_terracotta")[variant]
    beam = "dark_oak_planks"
    blocks = ["grass_block"] + ["air"] * (9 - u)
    if u <= 4 and 4 <= z <= 12:
        blocks[0] = "oak_planks"
        if u == 4 or z in (4, 12):
            blocks[1:5] = ["cobblestone", plaster, plaster, beam]
            if z == 4 and u == 0:
                blocks[1:4] = ["air"] * 3
            elif (z in (4, 12) and u in (1, 4)) or (u == 4 and z == 8):
                blocks[1:4] = [beam] * 3
            elif (z in (4, 12) and u == 2) or (u == 4 and z in (6, 10)):
                blocks[2:4] = ["glass"] * 2
            if z in (4, 12):
                blocks[5:] = [beam if u == 0 else plaster] * (5 - u)
                if u == 0:
                    blocks[5] = "sea_lantern"
        elif u == 0 and z == 8:
            blocks[0] = "sea_lantern"
        elif u <= 2 and z == 11:
            blocks[1] = "spruce_planks"
    if u < 5 and blocks[-2] == "air":
        blocks[-2] = "spruce_planks"
    blocks[-1] = roof
    return blocks


def _market(x, z, variant):
    if not (2 <= x <= 14 and 2 <= z <= 14):
        return []
    blocks = ["polished_andesite"]
    front = min(z, 16 - z)
    if not (4 <= x <= 12 and 3 <= front <= 6):
        return blocks
    color = ("red_wool", "blue_wool", "yellow_wool")[(variant + (z > 8)) % 3]
    if x in (4, 12) and front in (3, 6):
        blocks.extend(["dark_oak_planks"] * 3)
    elif front == 6 and 6 <= x <= 10:
        blocks.extend(["oak_planks", "air", "air"])
    else:
        blocks.extend(["air"] * 3)
    blocks.append("white_wool" if x % 2 else color)
    if front in (4, 5):
        blocks.append("sea_lantern" if x == 8 else color)
    return blocks


def _castle(x, z):
    u, v = abs(x), abs(z - 8)
    if u > 12 or v > 6:
        return []
    stone, trim = "stone_bricks", "deepslate_bricks"
    tower = u >= 8 and v >= 2
    gate = u <= 1 and v >= 5
    if tower:
        blocks = ["polished_andesite"] + [stone] * 10
        if 8 < u < 12 and 2 < v < 6:
            blocks[1:10] = ["air"] * 9
            blocks[0] = "sea_lantern" if (u, v) == (10, 4) else "oak_planks"
        elif (u, v) == (10, 2):
            blocks[1:4] = ["air"] * 3
        elif (u, v) in ((10, 6), (12, 4), (8, 4)):
            blocks[6:9] = ["glass"] * 3
        blocks[10] = trim
        if (u in (8, 12) or v in (2, 6)) and (u + v) % 2 == 0:
            blocks.append("chiseled_stone_bricks")
        return blocks
    if v >= 5 or u >= 11:
        blocks = ["smooth_stone"] + [stone] * 6 + [trim]
        if gate:
            blocks[1:5] = ["air"] * 4
            if u == 0:
                blocks[5] = "sea_lantern"
        elif u in (2, 3):
            blocks[1:6] = ["chiseled_stone_bricks"] * 5
            blocks.extend([stone] * 2)
        if (v == 6 and u % 2 == 0) or (u == 12 and v == 0):
            blocks.append(stone)
        return blocks
    if (u, v) == (5, 0):
        return ["stone_bricks", trim, "chiseled_stone_bricks", "sea_lantern"]
    return ["smooth_stone" if u <= 1 or v <= 1 else "grass_block"]


@lru_cache(maxsize=32)
def template(kind, side, variant):
    """Each nonempty run starts at the floor, y=64."""
    result = {}
    for z in range(2, 15):
        for x in range(16):
            if kind == "castle":
                blocks = _castle(x - 16 if side else x, z)
            elif kind == "market":
                blocks = _market(x, z, variant)
            else:
                blocks = _house(x, 16 - z if side else z, variant)
            if blocks:
                result[x, z] = bytes(INDEX[name] for name in blocks)
    return result
