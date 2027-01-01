"""Deterministic column stamps for new, surveyed managed-flat candidates."""
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
import struct

from ..job import encode, require
from . import adventures, settlements, space
from .structures import INDEX
from .terrain import BASE, FLAT

TILE = 64
MAX_STAMPS = 150_000
MAX_TILE_REFS = 350_000


@dataclass(frozen=True)
class Stamp:
    rect: space.Box
    column: bytes
    kind: str


@lru_cache(maxsize=512)
def stack(y, names):
    require(-63 <= y and y + len(names) <= 320 and names and names[-1] != "air", "invalid stamp height")
    prefix = BASE[:y + 64] + bytes([INDEX["stone"]]) * max(0, y - 64)
    return prefix + bytes(INDEX[name] for name in names)


def variant(seed, key, count):
    """Stable per-feature color choices, mirrored with 32-bit arithmetic in the editor."""
    value = (seed ^ (seed >> 32)) & 0xffffffff
    for byte in key.encode("ascii"):
        value = ((value ^ byte) * 16777619) & 0xffffffff
    return value % count


class Layout:
    def __init__(self, spec):
        self.scope = space.scope(spec)
        self.seed = spec["seed"]
        self.tiles = {}
        self.stamps = 0
        self.references = 0
        self.landmarks = []
        self.course = None
        self.game = None
        self.geometry = hashlib.sha256()
        self.walks = []
        self.walk_steps = 0
        self.protected = [tuple(n*16 for n in b) for b in spec["protected_chunks"]]

    def reserve(self, rect, name):
        require(not any(space.intersects(rect, p) for p in self.protected),
                f"{name} touches protected chunks, move the site")

    def walk(self, *points):
        """Reserve a connected route of inclusive, axis-aligned foot positions."""
        for (x,y,z), (u,h,v) in zip(points, points[1:]):
            distance = abs(x-u) + abs(z-v)
            require((x == u or z == v) and abs(y-h) <= distance, "impassable route segment")
            self.walk_steps += distance + 1
            require(self.walk_steps <= 120000, "route budget exceeded, split the project")
        self.walks.append(points)

    def check_walks(self):
        # Independently inspect final block columns after the last building is painted.
        columns = lru_cache(maxsize=64)(self.columns)
        for path in self.walks:
            for (x,y,z), (u,h,v) in zip(path, path[1:]):
                steps = abs(x-u) + abs(z-v)
                n = max(1, steps)
                for i in range(steps+1):
                    a, b = x + (u-x)*i//n, z + (v-z)*i//n
                    feet = y + (h-y)*i//n + 64
                    col = columns(a//16, b//16)[16*(b%16) + a%16]
                    require(0 < feet <= len(col) and col[feet-1] not in (0, INDEX["water"])
                            and not any(col[feet:feet+2]), f"blocked walkway at {a}, {feet-64}, {b}")
        columns.cache_clear()

    def paint(self, rect, kind, *blocks, y=64):
        self.stamp(rect, kind, stack(y, blocks))

    def stamp(self, rect, kind, column):
        x, z, u, v = rect
        require(x < u and z < v, f"empty {kind} footprint")
        require(isinstance(column, bytes) and 0 < len(column) <= 384 and column[-1],
                "invalid stamp column")
        stamp = Stamp(rect, column, kind)
        if self.game is not None:
            # Bind the ordered, pre-clipping block recipe without expanding a world.
            self.geometry.update(struct.pack(">iiiiH", *rect, len(column)))
            self.geometry.update(column)
        self.stamps += 1
        a, b, c, d = space.project(rect, TILE)
        self.references += (c-a) * (d-b)
        require(self.stamps <= MAX_STAMPS and self.references <= MAX_TILE_REFS,
                "layout exceeds object budget, split the project")
        for iz in range(b, d):
            for ix in range(a, c):
                self.tiles.setdefault((ix, iz), []).append(stamp)

    def columns(self, cx, cz):
        x, z = cx * 16, cz * 16
        result = [FLAT] * 256
        for stamp in self.tiles.get((x // TILE, z // TILE), ()):
            a, b, c, d = stamp.rect
            start, end = max(a, x)-x, min(c, x+16)-x
            if start < end:
                for row in range(max(b, z)-z, min(d, z+16)-z):
                    result[16*row+start:16*row+end] = [stamp.column] * (end-start)
        return self.scope.apply(cx, cz, [FLAT] * 256, result)


def isolated_areas(spec):
    occupied = []
    protected = [tuple(16 * n for n in p) for p in spec["protected_chunks"]]
    for area in spec["build_areas"]:
        rect = space.box(area)
        require(not any(space.intersects(rect, p) for p in protected),
                f"{area['id']} touches protected chunks, move the site")
        require(not any(space.intersects(rect, p) for p in occupied), f"{area['id']} overlaps a required site")
        occupied.append(rect)
        yield area["id"], rect


def farmstead(layout, spec):
    count = spec.get("options", {}).get("beds_per_side", 2)
    for name, (x, z, u, v) in isolated_areas(spec):
        minimum = count * 6 + 4
        require(min(u-x, v-z) >= minimum, f"{name} needs at least {minimum} blocks per side")
        require(not space.intersects((x, z, u, v), (-2, -2, 3, 3)), "leave central spawn clear")
        paint = layout.paint
        paint((x, z, u, v), "path", "smooth_stone")
        # A solid ring encloses source water. Beds use inert soil, not simulated crops.
        paint((x+1, z+1, u-1, v-1), "canal", "water")
        paint((x+2, z+2, u-2, v-2), "path", "oak_planks")
        for i in range(count):
            for j in range(count):
                a = x + 3 + (u-x-4) * i // count
                b = z + 3 + (v-z-4) * j // count
                c = x + 1 + (u-x-4) * (i+1) // count
                d = z + 1 + (v-z-4) * (j+1) // count
                paint((a, b, c, d), "bed", "dirt")
                paint((a, (b+d)//2, c, (b+d)//2+1), "canal", "water")
        mid = (z + v) // 2
        paint((x, mid-1, x+3, mid+2), "path", "oak_planks")
        accent = ("bricks", "stone_bricks", "cobblestone")[variant(layout.seed, name, 3)]
        for a in (x, u-1):
            for b in (z, v-1):
                paint((a, b, a+1, b+1), "lamp", accent, accent, accent, "sea_lantern")
        layout.landmarks.append({"id": name, "bounds": [x, z, u, v], "beds": count ** 2,
                                 "entrance": [x, 65, mid]})


BUILDERS = {"farmstead": farmstead, "three_centers": settlements.districts,
            "harbor": settlements.harbor, "hillside": settlements.hillside,
            "forked_trail": adventures.trail, "courtyard_maze": adventures.maze,
            "roof_walk": adventures.roof}


@lru_cache(maxsize=2)
def _compiled(raw):
    spec = json.loads(raw)
    problems = space.issues(spec)
    require(not problems, ", ".join(problems))
    layout = Layout(spec)
    if spec["preset"] in BUILDERS:
        BUILDERS[spec["preset"]](layout, spec)
    else:
        from .venues import build
        build(layout, spec)
    layout.check_walks()
    return layout


def compile_layout(spec):
    # The release changes NBT and advancement formats, never the approved column geometry.
    return _compiled(encode({k: v for k, v in spec.items() if k not in ("minecraft_version", "backup_hours")}))
