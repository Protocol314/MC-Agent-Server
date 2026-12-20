"""Independently unpack each proposed chunk before admitting it to the writer."""
import struct

from ..job import require
from ..versions import VanillaRelease
from .survey import LongArray, decode

LOW = bytes(i & 15 for i in range(256))
HIGH = bytes(i >> 4 for i in range(256))
PROPERTIES = {"minecraft:grass_block": {"snowy": "false"}, "minecraft:water": {"level": "0"}}


def _unpack(words, bits, count):
    # Java pads each 64-bit word separately. The first value is in its low bits.
    width = 64 // bits
    require(isinstance(words, LongArray) and len(words) == (count + width - 1) // width,
            "invalid packed NBT long array")
    if bits == 4 and count == 4096:
        # Most mixed terrain sections fit into a 4-bit palette.
        packed = struct.pack("<256q", *words)
        values = bytearray(4096)
        values[0::2] = packed.translate(LOW)
        values[1::2] = packed.translate(HIGH)
        return values
    result = []
    mask = (1 << bits) - 1
    for word in words:
        word &= (1 << 64) - 1
        for _ in range(min(width, count - len(result))):
            result.append(word & mask)
            word >>= bits
        require(word == 0, "nonzero packed padding")
    return result


def _section(section, y, ids, profile):
    biome_keys = ("biomes", "noise_biomes") if profile.has_block_biomes else ("biomes",)
    require(section.keys() == {"Y", "block_states", *biome_keys} and section["Y"] == y
            and all(section[k] == {"palette": ["minecraft:plains"]} for k in biome_keys),
            "unexpected section, lighting or biome data")
    states = section["block_states"]
    palette = states["palette"]
    require(isinstance(palette, list) and 1 <= len(palette) <= len(ids), "invalid palette")
    codes = bytearray()
    identity, properties = ("id", "properties") if profile.has_block_state_ids else ("Name", "Properties")
    for state in palette:
        name = state[identity]
        require(name in ids and state.get(properties, {}) == PROPERTIES.get(name, {})
                and state.keys() <= {identity, properties}, "unexpected block state")
        codes.append(ids[name])
    require(len(set(codes)) == len(codes), "duplicate palette state")
    if len(codes) == 1:
        require(states.keys() == {"palette"}, "singleton with unexpected block data")
        return bytes(codes) * 4096
    require(states.keys() == {"palette", "data"}, "unexpected section fields")
    bits = max(4, (len(codes) - 1).bit_length())
    values = _unpack(states["data"], bits, 4096)
    require(max(values) < len(codes), "invalid palette index")
    return bytes(values).translate(codes.ljust(256, b"\0"))


def _water(columns, water):
    # Test the river bed and faces within this chunk. The caller owns seams.
    for i, column in enumerate(columns):
        start = column.find(water)
        if start < 0:
            continue
        end = column.rfind(water) + 1
        require(start > 0 and column[start - 1] and column.count(water) == end - start,
                "uncontained water column")
        for j in (i - 16, i + 16, i - 1, i + 1):
            if 0 <= j < 256 and (abs(i - j) == 16 or i // 16 == j // 16):
                require(len(columns[j]) >= end and 0 not in columns[j][start:end],
                        "open water face within chunk")


def validate_chunk(raw: bytes, cx: int, cz: int, columns: list[bytes], blocks: tuple[str, ...],
                   profile: VanillaRelease) -> None:
    require(len(columns) == 256 and all(0 < len(c) <= 384 and c[-1] for c in columns),
            "expected 256 columns ending at the highest block")
    ids = {"minecraft:" + name: i for i, name in enumerate(blocks)}
    require(1 <= len(ids) == len(blocks) <= 256 and blocks[0] == "air", "invalid block catalog")
    chunk = decode(raw)
    sections = chunk.pop("sections", None)
    heights = chunk.pop("Heightmaps", None)
    require(chunk == {
        "DataVersion": profile.data_version, profile.chunk_status_key: "minecraft:full",
        "xPos": cx, "zPos": cz, "yPos": -4,
        "LastUpdate": 0, "InhabitedTime": 0, "isLightOn": 0, "block_entities": [],
        "block_ticks": [], "fluid_ticks": [], "PostProcessing": [[]] * 24,
        "structures": {"starts": {}, "References": {}},
    }, "invalid chunk identity, status, lighting or side effects")
    require(isinstance(sections, list) and len(sections) == 24, "incomplete chunk sections")
    try:
        data = b"".join(_section(s, y, ids, profile) for y, s in enumerate(sections, -4))
    except (KeyError, AttributeError, TypeError):
        raise ValueError("malformed section") from None
    # NBT stores X fastest, then Z, then Y. Include every air block above the surface.
    require(all(data[i::256] == c.ljust(384, b"\0") for i, c in enumerate(columns)),
            "decoded blocks differ from proposed columns")
    surface = list(map(len, columns))
    floor = surface
    if "water" in blocks:
        water = bytes([blocks.index("water")])
        _water(columns, water)
        floor = [len(c.rstrip(water)) for c in columns]
    expected = {"WORLD_SURFACE": surface, "OCEAN_FLOOR": floor, "MOTION_BLOCKING": surface,
                "MOTION_BLOCKING_NO_LEAVES": surface}
    require(isinstance(heights, dict) and heights.keys() == expected.keys(), "missing heightmaps")
    for name, values in expected.items():
        require(_unpack(heights[name], 9, 256) == values, "heightmap differs from proposed terrain")
