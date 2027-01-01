"""Read bounded, gzip-compressed metadata from a new managed Vanilla world."""
import gzip
import io
import struct
import zlib
from pathlib import Path

from ..job import require
from ..versions import VanillaRelease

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


def _metadata(path):
    require(path.resolve() == path.absolute() and path.is_file() and path.stat().st_size <= MAX_BYTES,
            f"missing, linked or oversized {path.name}")
    with gzip.open(path, "rb") as stream:
        return decode(stream.read(MAX_BYTES + 1))


def level_data(world: Path, profile: VanillaRelease) -> dict:
    """Check the saved version before the JVM can convert an existing world."""
    try:
        data = _metadata(world / "level.dat")["Data"]
        require(type(data["DataVersion"]) is int and data["DataVersion"] == profile.data_version,
                f"expected Vanilla {profile.version} data")
        return data
    except (gzip.BadGzipFile, zlib.error, EOFError, KeyError, TypeError):
        raise ValueError("malformed managed level.dat") from None


def player_folders(world):
    """Check both layouts so a misplaced record cannot bypass a maintenance guard."""
    folders = [world / key for key in ("playerdata", "stats", "advancements")]
    players = world / "players"
    require(players.resolve() == players.absolute(), "linked player directory")
    if players.exists():
        require(players.is_dir(), "invalid players directory")
        for folder in players.iterdir():
            require(folder.name in {"data", "stats", "advancements"}, "unknown player storage")
            folders.append(folder)
    for folder in folders:
        require(folder.resolve() == folder.absolute() and (not folder.exists() or folder.is_dir()),
                "invalid player directory")
        if folder.exists():
            yield folder


def survey(world: Path, seed: int, profile: VanillaRelease, *, natural=False, generate_structures=None) -> dict:
    if generate_structures is None:
        generate_structures = natural
    require(type(generate_structures) is bool and (natural or not generate_structures),
            "invalid structure setting")
    dimension = world / profile.overworld
    require(dimension.resolve() == dimension.absolute() and dimension.is_dir(), "invalid Overworld directory")
    for folder in player_folders(world):
        require(not any(folder.iterdir()), "generation requires a pristine world without player records")
    try:
        data = level_data(world, profile)
        require("Player" not in data and "singleplayer_uuid" not in data, "expected unused Vanilla data")
        if not profile.separate_world_data:
            generation = data["WorldGenSettings"]
            structures = generation.get("generate_features", 1)
        else:
            settings_file = _metadata(world / "data/minecraft/world_gen_settings.dat")
            require(type(settings_file["DataVersion"]) is int and settings_file["DataVersion"] == profile.data_version
                    and "WorldGenSettings" not in data,
                    "world generation settings version mismatch")
            generation = settings_file["data"]
            structures = generation.get("generate_structures", 1)
        if profile.has_spawn_compound:
            location = data["spawn"]
            require(location["dimension"] == "minecraft:overworld" and type(location["pos"]) is tuple
                    and len(location["pos"]) == 3, "invalid Overworld spawn")
            spawn = list(location["pos"])
        else:
            spawn = [data["Spawn" + axis] for axis in "XYZ"]
        overworld = generation["dimensions"]["minecraft:overworld"]
        generator = overworld["generator"]
        settings = generator["settings"]
        require(type(generation["seed"]) is int and generation["seed"] == seed
                and structures == int(generate_structures) and not generation.get("bonus_chest", 0)
                and overworld["type"] == "minecraft:overworld",
                "unexpected world generation options")
        if natural:
            require(generator["type"] == "minecraft:noise" and settings == "minecraft:overworld",
                    "unexpected natural Overworld generator")
        else:
            require(generator["type"] == "minecraft:flat" and settings["layers"] == LAYERS
                    and settings.get("biome", "minecraft:plains") == "minecraft:plains"
                    and not settings.get("features", 0) and not settings.get("lakes", 0)
                    and settings.get("structure_overrides", []) == [], "unexpected flat baseline")
    except (gzip.BadGzipFile, zlib.error, EOFError, KeyError, TypeError, AttributeError):
        raise ValueError("malformed managed world metadata") from None
    x, y, z = spawn
    require(all(type(n) is int for n in spawn) and -64 <= y < 320
            and -30_000_000 <= x < 30_000_000 and -30_000_000 <= z < 30_000_000, "invalid world spawn")
    if natural:
        return {"data_version": profile.data_version, "generator": "minecraft:noise", "spawn": spawn}
    return {"data_version": profile.data_version, "generator": "minecraft:flat", "surface_y": 64, "spawn": spawn}
