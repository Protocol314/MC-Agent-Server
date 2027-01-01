"""Seeded relief, a contained river and a town on the managed flat world."""
from copy import deepcopy
from functools import lru_cache
from math import sin, tau
from random import Random

from . import quest
from .structures import BLOCKS, INDEX, template

BASE = bytes([INDEX["bedrock"]]) + bytes([INDEX["stone"]]) * 124 + bytes([INDEX["dirt"]]) * 3
FLAT = BASE + bytes([INDEX["grass_block"]])
WATER_Y = 62


@lru_cache(maxsize=128)
def _soil(y):
    if y == 64:
        return FLAT
    if y < 64:
        bed = BASE[:y + 64] + bytes([INDEX["tuff"] if y < WATER_Y else INDEX["andesite"]])
        return bed + bytes([INDEX["water"]]) * max(0, WATER_Y - y)
    stone = BASE[:125] + bytes([INDEX["stone"]]) * (y - 64)
    if y >= 85:
        cap = "snow_block" if y >= 99 else "calcite" if y >= 93 else "andesite"
        return stone + bytes([INDEX["stone"]]) * 3 + bytes([INDEX[cap]])
    return stone + FLAT[-4:]


def _wave(size, rng, scale, amplitude):
    phase = rng.random() * tau
    return [round(amplitude * sin(i / scale + phase)) for i in range(size)]


class _Terrain:
    def __init__(self, size, seed, features, protected):
        self.half = size // 2
        self.protected = tuple((16*a, 16*b, 16*c, 16*d) for a, b, c, d in protected)
        self.roads = "roads" in features
        self.quest = "quest_route" in features
        self.mountains = "mountains" in features
        self.river = "river" in features
        radius = min(6, 1 + size // 128)
        east = max(3, radius) if self.river else radius
        self.radius, self.east = radius * 16, east * 16
        self.river_x = 16 * (radius // 2) + 8
        self.fade = min(48, size // 12)
        self.ramp = [t*t*(3-2*t) for t in (i/self.fade for i in range(self.fade + 1))]
        self.plots, self.briefs = {}, []
        self._layout(seed, features, radius, east)

        # The central reach fits in one chunk. Beyond town it bends into the valley.
        rng = Random(f"river-v1:{seed}")
        phase = rng.random() * tau
        reach = min(64, size // 9)
        self.channel = []
        for z in range(-self.half, self.half):
            bend = min(1, max(0, (abs(z) - self.radius - 6) / reach))
            wave = sin(z / 21 + phase) + 0.4 * sin(z / 9 + phase)
            self.channel.append(max(10, self.river_x + round((1 + bend * reach / 3) * wave)))
        if self.mountains:
            rng = Random(f"ridges-v1:{seed}")
            strength = min(42, 6 + size / 10)
            scale = min(1, size / 512)
            self.rise = round(strength / 2)
            self.north = _wave(size, rng, 38 * scale, strength * 0.34)
            self.eastward = _wave(size, rng, 65 * scale, strength * 0.48)
            self.diagonal = _wave(size * 2, rng, 22 * scale, strength * 0.31)
            self.spurs = _wave(size * 2, rng, 10 * scale, strength * 0.14)

    def _layout(self, seed, features, radius, east):
        n = self.half // 16

        def brief(name, box, text, **details):
            self.briefs.append(dict(id=name, chunks=box, brief=text, **details))

        brief("spawn", [-1, -1, 1, 1], "Keep the central green open at y=64.")
        if self.mountains:
            brief("mountains", [-n, -n, n, n], "Inspect ridge seams around the trail and protected land."
                  if self.quest else "Inspect ridge seams around the town and protected land.")
        if self.quest:
            self.plots = quest.route_plots(seed)
            brief("roads", [-n, -n, n, n], "Walk both main axes. The marked trail heads east at z=0.")
            brief("quest_route", list(quest.CORRIDOR),
                  "Follow red, blue and yellow markers through the sun gate, then return to the central green.",
                  waypoints=[[x, 65, 0] for x in quest.WAYPOINTS],
                  ruins=[quest.RUINS_X, 65, 0], return_to=[0, 65, 0])
            return
        if self.river:
            reach = min(64, self.half * 2 // 9) // 2 + 8
            brief("river", [(self.river_x-reach)//16, -n, (self.river_x+reach)//16+1, n],
                  "Check the banks and the y=62 waterline along the eastern channel.")
        if self.roads:
            brief("roads", [-n, -n, n, n], "Walk the two main axes and the town grid at y=64.")
            if self.river:
                cx = self.river_x // 16
                brief("bridges", [cx, -radius-1, cx+1, radius+1],
                      "Check east-west crossings and clear headroom over the deck.")

        for name, cz, text in (
            ("castle", -2, "Inspect the paired gates at x=0 and the four corner towers."),
            ("market", 1, "Check four stalls and the open cross aisle at z=24."),
        ):
            if name not in features:
                continue
            if self.blocked(-1, cz) or self.blocked(0, cz):
                brief(name, [-1, cz, 1, cz+1], "Omitted because the site touches protected land.")
                continue
            for cx in (-1, 0):
                self.plots[cx, cz] = template(name, cx < 0, (seed + cx) % 3)
            brief(name, [-1, cz, 1, cz+1], text)
        if "houses" in features:
            for cz in range(-radius, radius):
                homes = []
                for cx in range(-radius, east):
                    if ((cx, cz) in self.plots or self.blocked(cx, cz)
                            or (self.river and cx == self.river_x // 16)
                            or (-1 <= cx <= 0 and -1 <= cz <= 0)):
                        continue
                    style = Random(f"house-v1:{seed}:{cx}:{cz}").randrange(3)
                    self.plots[cx, cz] = template("houses", cz < 0, style)
                    homes.append([16*cx+8, 65, 16*cz+(12 if cz < 0 else 4)])
                if homes:
                    brief(f"houses-{cz+radius}", [-radius, cz, east, cz+1],
                          "Check the approach and two clear blocks at each doorway.", entrances=homes)

    def blocked(self, cx, cz):
        return any(a <= cx*16 < c and b <= cz*16 < d for a, b, c, d in self.protected)

    def nearby(self, cx, cz):
        x, z, f = cx * 16, cz * 16, self.fade + 2
        return [(a, b, c, d) for a, b, c, d in self.protected
                if a < x+16+f and b < z+16+f and c > x-f and d > z-f]

    def ground(self, x, z, nearby):
        half = self.half
        edge = min(half+x, half+z, half-1-x, half-1-z)
        for a, b, c, d in nearby:
            edge = min(edge, max(a-x, b-z, x-c+1, z-d+1))
        if edge <= 1:
            return 64
        if self.river:
            bank = abs(x - self.channel[z+half]) - 7
            if bank < 0:
                return 64 - min(-bank, edge-1)
            edge = min(edge, bank+1)
        if not self.mountains:
            return 64
        margin = max(-self.radius-x, x-self.east, abs(z)-self.radius) - 2
        if self.roads:
            margin = min(margin, min(abs(x), abs(z))-3)
        if self.quest:
            # Taper ridges outside the ruins and waypoints, never through them.
            margin = min(margin, max(16 - x, x - quest.RUINS_X - 12, abs(z) - 10))
        if margin <= 0:
            return 64
        ridge = (self.rise + self.north[z+half] + self.eastward[x+half]
                 + self.diagonal[x+z+2*half] + self.spurs[x-z+2*half])
        return 64 + round(max(0, ridge) * self.ramp[min(margin, edge-1, self.fade)])

    def street(self, x, z, y):
        dx, dz = abs(x), abs(z)
        if not self.quest and -self.radius-1 <= x <= self.east+1 and dz <= self.radius+2:
            dx = abs((x+8) % 16 - 8)
            dz = abs((z+8) % 16 - 8)
        if self.river and abs(x-self.river_x) <= 6 and dz <= 2:
            pier = abs(x-self.river_x) in (0, 6) and dz == 2
            if pier or y >= 63:
                base = BASE
            else:
                base = _soil(y) + bytes(1)
            deck = "stone_bricks" if pier else "spruce_planks"
            rail = bytes([INDEX["stone_bricks"]]) if dz == 2 else b""
            return base + bytes([INDEX[deck]]) + rail
        if min(dx, dz) <= 1:
            surface = "smooth_stone" if min(dx, dz) == 0 else "stone_bricks"
            return BASE + bytes([INDEX[surface]])
        return _soil(y)


@lru_cache(maxsize=4)
def _terrain(size, seed, features, protected):
    return _Terrain(size, seed, features, protected)


def _map(spec):
    if "quest_route" in spec["features"]:
        quest.validate_route(spec)
    return _terrain(spec["size"], spec["seed"], frozenset(spec["features"]),
                    tuple(map(tuple, spec["protected_chunks"])))


def districts(spec: dict) -> list[dict]:
    return deepcopy(_map(spec).briefs)


def height(spec: dict, x: int, z: int) -> int:
    """Solid terrain height before water, roads, bridge piers and buildings."""
    terrain = _map(spec)
    return terrain.ground(x, z, terrain.nearby(x // 16, z // 16))


def columns(spec: dict, cx: int, cz: int) -> list[bytes]:
    if "deployment_format" in spec:
        from .layout import compile_layout
        return compile_layout(spec).columns(cx, cz)
    terrain = _map(spec)
    if terrain.blocked(cx, cz):
        return [FLAT] * 256
    nearby = terrain.nearby(cx, cz)
    plot = terrain.plots.get((cx, cz))
    result = []
    half = terrain.half
    for z in range(cz * 16, cz * 16 + 16):
        for x in range(cx * 16, cx * 16 + 16):
            if not (-half < x < half-1 and -half < z < half-1):
                column = FLAT
            elif plot and (run := plot.get((x % 16, z % 16))):
                column = BASE + run
            else:
                y = terrain.ground(x, z, nearby)
                column = terrain.street(x, z, y) if terrain.roads else _soil(y)
            result.append(column)
    return result
