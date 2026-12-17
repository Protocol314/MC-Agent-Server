"""Read the bounded, gzip-compressed Vanilla 1.21.7 world metadata."""
import gzip
import io
import struct
import zlib
from pathlib import Path

from ..job import require

DATA_VERSION = 4438
MAX_BYTES = 4 << 20
LAYERS = [{"block": "minecraft:" + name, "height": height} for name, height in (
    ("bedrock", 1), ("stone", 124), ("dirt", 3), ("grass_block", 1))]


class LongArray(tuple):
    """Keep packed NBT longs distinct from an ordinary list of numbers."""


class _Reader:
    def __init__(self, data):
        self.stream = io.BytesIO(data)
        self.remaining = 100_000

    def number(self, fmt):
        return struct.unpack(">" + fmt, self.stream.read(struct.calcsize(">" + fmt)))[0]

    def string(self):
        size = self.number("H")
        raw = self.stream.read(size)
        require(len(raw) == size, "truncated NBT string")
        if raw.isascii():
            return raw.decode("ascii")
        # Java modified UTF-8 uses a two-byte NUL and UTF-16 surrogate pairs.
        text = raw.replace(b"\xc0\x80", b"\0").decode("utf-8", "surrogatepass")
        return text.encode("utf-16-be", "surrogatepass").decode("utf-16-be")

    def value(self, kind, depth=0):
        self.remaining -= 1
        require(depth <= 48 and self.remaining >= 0, "NBT complexity limit exceeded")
        if 1 <= kind <= 6:
            return self.number("bhiqfd"[kind - 1])
        if kind == 8:
            return self.string()
        if kind == 10:
            fields = {}
            while child := self.number("B"):
                key = self.string()
                require(key not in fields, "duplicate NBT field")
                fields[key] = self.value(child, depth + 1)
            return fields
        if kind == 9:
            child, count = self.number("B"), self.number("i")
            require(0 <= count <= self.remaining and child <= 12 and (child or not count),
                    "invalid NBT list")
            return [self.value(child, depth + 1) for _ in range(count)]
        require(kind in (7, 11, 12), "invalid NBT tag")
        count = self.number("i")
        require(0 <= count <= 262144, "invalid NBT array length")
        if kind == 7:
            raw = self.stream.read(count)
            require(len(raw) == count, "truncated NBT byte array")
            return raw
        fmt = f">{count}" + ("i" if kind == 11 else "q")
        values = struct.unpack(fmt, self.stream.read(struct.calcsize(fmt)))
        return LongArray(values) if kind == 12 else values


def decode(data: bytes) -> dict:
    require(len(data) <= MAX_BYTES, "NBT input too large")
    reader = _Reader(data)
    try:
        require(reader.number("B") == 10, "expected root NBT compound")
        reader.string()
        root = reader.value(10)
        require(not reader.stream.read(1), "trailing NBT data")
        return root
    except (struct.error, UnicodeError):
        raise ValueError("malformed NBT input") from None


def survey(world: Path, seed: int) -> dict:
    path = world / "level.dat"
    require(path.resolve() == path.absolute() and path.is_file() and path.stat().st_size <= MAX_BYTES,
            "missing, linked or oversized level.dat")
    for directory in ("players", "playerdata", "stats", "advancements"):
        folder = world / directory
        require(folder.resolve() == folder.absolute() and
                (not folder.exists() or (folder.is_dir() and not any(folder.iterdir()))),
                "generation requires a pristine world without player records")
    try:
        with gzip.open(path, "rb") as stream:
            data = decode(stream.read(MAX_BYTES + 1))["Data"]
        generation = data["WorldGenSettings"]
        overworld = generation["dimensions"]["minecraft:overworld"]
        generator = overworld["generator"]
        settings = generator["settings"]
        spawn = [data["Spawn" + axis] for axis in "XYZ"]
        require(data["DataVersion"] == DATA_VERSION and "Player" not in data,
                "expected unused Vanilla 1.21.7 data")
        require(type(generation["seed"]) is int and generation["seed"] == seed
                and generation["generate_features"] == 0 and not generation.get("bonus_chest", 0),
                "unexpected world generation options")
        require(overworld["type"] == "minecraft:overworld" and generator["type"] == "minecraft:flat"
                and settings["layers"] == LAYERS and settings.get("biome", "minecraft:plains") == "minecraft:plains"
                and not settings.get("features", 0) and not settings.get("lakes", 0)
                and settings.get("structure_overrides", []) == [], "unexpected flat baseline")
    except (gzip.BadGzipFile, zlib.error, EOFError, KeyError, TypeError, AttributeError):
        raise ValueError("malformed managed level.dat") from None
    x, y, z = spawn
    require(all(type(n) is int for n in spawn) and -64 <= y < 320
            and -30_000_000 <= x < 30_000_000 and -30_000_000 <= z < 30_000_000, "invalid world spawn")
    return {"data_version": DATA_VERSION, "generator": "minecraft:flat", "surface_y": 64, "spawn": spawn}
