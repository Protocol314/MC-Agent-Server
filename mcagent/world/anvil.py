import re
from struct import pack, unpack

from ..job import require

DATA_VERSION = 4438
BYTE, INT, LONG, STRING, LIST, COMPOUND, LONG_ARRAY = 1, 3, 4, 8, 9, 10, 12
END = b"\0"


def _text(value):
    return pack(">H", len(value)) + value.encode("ascii")


def _tag(kind, name, value):
    return bytes([kind]) + _text(name) + value


def _compound(name, *fields):
    return _tag(COMPOUND, name, b"".join(fields) + END)


def _list(name, kind, entries):
    return _tag(LIST, name, pack(">Bi", kind, len(entries)) + b"".join(entries))


def _packed(values, bits):
    if bits == 4 and len(values) == 4096:
        low = int.from_bytes(values[::2], "little")
        high = int.from_bytes(values[1::2], "little")
        pairs = (low | (high << 4)).to_bytes(2048, "little")
        return pack(">i256Q", 256, *unpack("<256Q", pairs))
    stride = 64 // bits
    words = []
    for start in range(0, len(values), stride):
        word = 0
        for value in reversed(values[start:start + stride]):
            word = (word << bits) | value
        words.append(word)
    return pack(f">i{len(words)}Q", len(words), *words)


def _state(name):
    fields = _tag(STRING, "Name", _text("minecraft:" + name))
    if name == "water":
        fields += _compound("Properties", _tag(STRING, "level", _text("0")))
    elif name == "grass_block":
        fields += _compound("Properties", _tag(STRING, "snowy", _text("false")))
    return fields + END


BIOMES = _compound("biomes", _list("palette", STRING, [_text("minecraft:plains")]))


def _section(y, cells, states):
    if cells.count(cells[0]) == 4096:
        palette = [cells[0]]
        data = b""
    else:
        palette = sorted(set(cells))
        indices = cells.translate(bytes.maketrans(bytes(palette), bytes(range(len(palette)))))
        data = _tag(LONG_ARRAY, "data", _packed(indices, max(4, (len(palette) - 1).bit_length())))
    require(palette[-1] < len(states), "unknown block index")
    names = _list("palette", COMPOUND, [states[i] for i in palette])
    return _tag(BYTE, "Y", pack(">b", y)) + _compound("block_states", names, data) + BIOMES + END


def _heightmaps(columns, blocks):
    surface = _packed([len(c.rstrip(b"\0")) for c in columns], 9)
    fluid = bytes(i for i, name in enumerate(blocks) if name in ("air", "water"))
    floor = _packed([len(c.rstrip(fluid)) for c in columns], 9)
    return _compound("Heightmaps", _tag(LONG_ARRAY, "WORLD_SURFACE", surface),
                     _tag(LONG_ARRAY, "OCEAN_FLOOR", floor),
                     _tag(LONG_ARRAY, "MOTION_BLOCKING", surface),
                     _tag(LONG_ARRAY, "MOTION_BLOCKING_NO_LEAVES", surface))


def chunk(cx: int, cz: int, columns: list[bytes], blocks: tuple[str, ...]) -> bytes:
    require(all(type(n) is int and -1_875_000 <= n < 1_875_000 for n in (cx, cz)),
            "chunk outside Overworld")
    require(len(columns) == 256 and all(isinstance(c, bytes) and len(c) <= 384 for c in columns),
            "expected 256 Overworld columns")
    require(1 <= len(blocks) <= 256 and blocks[0] == "air" and len(set(blocks)) == len(blocks)
            and all(re.fullmatch("[a-z0-9_]+", b) for b in blocks), "invalid block catalog")
    states = [_state(name) for name in blocks]
    height = (max(map(len, columns)) + 15) // 16 * 16
    vertical = b"".join(c.ljust(height, b"\0") for c in columns)
    sections = []
    for start in range(0, 384, 16):
        cells = (b"".join(vertical[y::height] for y in range(start, start + 16))
                 if start < height else bytes(4096))
        sections.append(_section(start // 16 - 4, cells, states))
    return _compound(
        "",
        _tag(INT, "DataVersion", pack(">i", DATA_VERSION)),
        _tag(INT, "xPos", pack(">i", cx)),
        _tag(INT, "yPos", pack(">i", -4)),
        _tag(INT, "zPos", pack(">i", cz)),
        _tag(STRING, "Status", _text("minecraft:full")),
        _tag(LONG, "LastUpdate", pack(">q", 0)),
        _tag(LONG, "InhabitedTime", pack(">q", 0)),
        _tag(BYTE, "isLightOn", b"\0"),
        _list("sections", COMPOUND, sections),
        _heightmaps(columns, blocks),
        _list("block_entities", COMPOUND, []),
        _list("block_ticks", COMPOUND, []),
        _list("fluid_ticks", COMPOUND, []),
        _list("PostProcessing", LIST, [pack(">Bi", 2, 0)] * 24),
        _compound("structures", _compound("starts"), _compound("References")),
    )
