"""Build peaceful, reward-free courses. All coordinates are feet positions."""
from collections import defaultdict

from ..job import require
from . import space

HOME = (0, 65, 0)


def verify_route(required, visits, edges):
    """Prove the ordered route without optional keys, and a way home from each detour."""
    nodes = set(visits)
    require(required and set(required) <= nodes and len(set(required)) == len(required)
            and "home" not in nodes, "invalid required markers")
    nodes.add("home")
    adjacency = defaultdict(list)
    for source, target, key in edges:
        require({source, target} <= nodes and (key is None or key in visits), "unknown route edge")
        adjacency[source].append((target, key))

    def reachable(start, keys):
        seen = {start}
        todo = [start]
        while todo:
            for target, key in adjacency[todo.pop()]:
                if target not in seen and (key is None or key in keys):
                    todo.append(target)
                    seen.add(target)
        return seen

    at, collected = "home", set()
    for target in [*required, "home"]:
        require(target in reachable(at, collected), f"locked or disconnected route to {target}")
        collected.add(target)
        at = target
    for target in nodes.difference(collected):
        require(target in reachable("home", collected) and "home" in reachable(target, collected),
                "unreachable detour or missing return")


def extents(spec, width, north):
    x, z, u, v = space.box(spec["build_areas"][0])
    half = min(-x, u-1)
    require(half >= width and -z >= north and v > 4, "extend the site around central spawn")
    return half, -z, v-1


def lane(layout, points, width, material="smooth_stone"):
    r = width//2
    for (x,y,z), (u,h,v) in zip(points, points[1:]):
        require(y == h, "use a stair between levels")
        layout.paint((min(x,u)-r, min(z,v)-r, max(x,u)+r+1, max(z,v)+r+1), "path", material, y=y-1)


def marker(layout, name, point, optional):
    from .layout import variant
    x, y, z = point
    rect = (x-4,z-4,x+5,z+5)
    layout.reserve(rect, name)
    accent = "blue_wool" if optional else "yellow_wool"
    stone = ("deepslate_bricks", "bricks", "stone_bricks")[variant(layout.seed, name, 3)]
    layout.paint(rect, "marker", stone, y=y-1)
    layout.paint((x-3,z-3,x+4,z+4), "marker", accent, y=y-1)
    layout.paint((x-2,z-2,x+3,z+3), "marker", "smooth_stone", y=y-1)
    layout.paint((x-1,z-1,x+2,z+2), "marker", "sea_lantern", y=y-1)
    for a in (x-4, x+4):
        for b in (z-4, z+4):
            layout.paint((a,b,a+1,b+1), "lamp", stone, stone, accent, "sea_lantern", y=y-1)


class Course:
    def __init__(self, layout, required, optional=()):
        self.layout = layout
        self.visits = {f"step_{i}": p for i, p in enumerate(required, 1)}
        self.required = list(self.visits)
        self.visits.update({f"side_{i}": p for i, p in enumerate(optional, 1)})
        self.edges = []
        self.targets = [{"id": key, "feet": list(point), "optional": key not in self.required}
                        for key, point in self.visits.items()]
        layout.course = self

    def connect(self, src, dst, width, *turns):
        start = HOME if src == "home" else self.visits[src]
        end = HOME if dst == "home" else self.visits[dst]
        points = (start, *turns, end)
        if width:
            lane(self.layout, points, width)
        self.layout.walk(*points)
        self.edges.extend(((src, dst, None), (dst, src, None)))

    def finish(self, **info):
        verify_route(self.required, self.visits, self.edges)
        for name, point in self.visits.items():
            marker(self.layout, name, point, name not in self.required)
        self.layout.landmarks.append({**info, "markers": self.targets, "return": list(HOME)})


def trail(layout, spec):
    opts = spec.get("options", {})
    width, count = opts.get("path_width", 5), opts.get("side_trails", 3)
    half, north, south = extents(spec, 64, 72)
    x, z = half-10, (min(north, south)-10)//2
    require(z >= 28, "extend the southern trail")
    main = [(0,65,-z), (x,65,-z), (x,65,z), (-x,65,z), (-x,65,-z), (-(x//2),65,-z)]
    short = opts.get("required_stops", 6) == 3
    if short:
        main = main[:3]
    sides = [(x,65,-2*z), (x,65,2*z), (0 if short else -x,65,-2*z)][:count]
    route = Course(layout, main, sides)
    previous = "home"
    for name in route.required:
        route.connect(previous, name, width)
        previous = name
    if short:
        route.connect("step_3", "home", width, (0,65,z))
    else:
        route.connect("step_6", "step_1", width)
    for i, start in enumerate((2, 3, 1 if short else 5)[:count], 1):
        route.connect(f"step_{start}", f"side_{i}", 3)
    # Light the long straight approaches, leaving a clear central lane.
    for a in range((0 if short else -x)+16, x-10, 24):
        if abs(a) > 6 and abs(a+x//2) > 6:
            for b in (-z-5, z+5):
                layout.paint((a,b,a+1,b+1), "lamp", "stone_bricks", "oak_planks", "sea_lantern")
    route.finish(id="trail", branches=count)


def maze(layout, spec):
    opts = spec.get("options", {})
    w, r = opts.get("corridor_width", 3), opts.get("room_radius", 8)
    half, north, _ = extents(spec, 64, 104)
    a = min((north-r-2)//4, (half-r-2)//2)
    require(a >= 2*r+5, "extend the maze to separate rooms")
    rooms = [(0,65,-a), (-2*a,65,-a), (-2*a,65,-3*a), (2*a,65,-3*a), (2*a,65,-a)]
    branches = [(-2*a,65,-4*a), (2*a,65,-4*a)]
    route = Course(layout, rooms, branches)
    bounds = (-2*a-r-2,-4*a-r-2,2*a+r+3,-a+r+3)
    layout.reserve(bounds, "maze")
    # Carve an open-air labyrinth out of a continuous four-high wall mass.
    layout.paint(bounds, "wall", *["stone_bricks"]*4, "chiseled_stone_bricks")
    for x, _, z in rooms + branches:
        layout.paint((x-r,z-r,x+r+1,z+r+1), "room", "polished_andesite")
        layout.paint((x-r+1,z-r+1,x+r,z+r), "room", "andesite")
    route.connect("home", "step_1", w)
    route.connect("step_1", "step_2", w)
    route.connect("step_2", "step_3", w)
    route.connect("step_3", "step_4", w, (-a,65,-3*a), (-a,65,-2*a), (a,65,-2*a), (a,65,-3*a))
    route.connect("step_4", "step_5", w)
    route.connect("step_5", "step_1", w)
    route.connect("step_3", "side_1", w)
    route.connect("step_4", "side_2", w)
    route.finish(id="maze", rooms=7, branches=2, floors=1)


def roof(layout, spec):
    opts = spec.get("options", {})
    w, h = opts.get("path_width", 3), opts.get("height", 3)
    half, north, _ = extents(spec, 56, 42)
    a, z = (half-10)//2, 10-north
    points = [(i*a,65+h,z) for i in range(-2,3)]
    route = Course(layout, points)
    layout.reserve((-2*a-6,z-6,2*a+7,z+7+h), "roof walk")
    for x, _, _ in points:
        layout.paint((x-6,z-6,x+7,z+7), "roof", "bricks", *(["oak_planks"]*h))
    for i in range(1, 5):
        route.connect(f"step_{i}", f"step_{i+1}", w)
    stairs = []
    for name in ("step_1", "step_5"):
        x, _, _ = route.visits[name]
        base = z+6+h
        stairs.append([x,65,base])
        lane(layout, (HOME, (x,65,0)), w)
        # A wide landing must end at the foot of the steps, not cut into the roof.
        layout.paint((x-w//2,base,x+w//2+1,1), "path", "smooth_stone")
        for i in range(1, h+1):
            layout.paint((x-w//2,base-i,x+w//2+1,base-i+1), "stair", "oak_planks", y=64+i)
        route.connect("home", name, None, (x,65,0), (x,65,base), (x,65+h,z+6))
    route.finish(id="roofs", stairs=stairs, climb=h)
