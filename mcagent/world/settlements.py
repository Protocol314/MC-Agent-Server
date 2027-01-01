"""Multi-district settlements on a surveyed flat baseline. Coordinates use feet Y in routes."""
from ..job import require
from . import space
from .structures import BLOCKS, template


def site(spec, min_width, min_depth, *, rotate=False):
    x, z, u, v = space.box(spec["build_areas"][0])
    turn = rotate and v-z > u-x
    width, depth = (v-z, u-x) if turn else (u-x, v-z)
    require(width >= min_width and depth >= min_depth,
            f"site needs at least {min_width} by {min_depth} blocks")
    require(x <= -2 and z <= -2 and u > 2 and v > 2, "include central spawn within the site")
    return (x+u)//2, (z+v)//2, width, depth, turn


def stamp(layout, kind, x, z, side, variant, floor, transform=None):
    for (dx, dz), run in template(kind, side, variant).items():
        a, b = x+dx, z+dz
        if transform:
            a, b = transform(a, b)
        layout.paint((a, b, a+1, b+1), kind, *(BLOCKS[index] for index in run), y=floor)


def street(layout, start, end, width=3, floor=64):
    x, z = start
    u, v = end
    r = width//2
    require(x == u or z == v, "a street must run along one axis")
    layout.paint((min(x,u)-r, min(z,v)-r, max(x,u)+r+1, max(z,v)+r+1), "road", "smooth_stone", y=floor)
    layout.walk((x,floor+1,z), (u,floor+1,v))


def road_link(layout, start, end, width):
    corner = (start[0], end[1])
    street(layout, start, corner, width)
    street(layout, corner, end, width)


def house(layout, name, left, top, north, floor):
    from .layout import variant
    # Each 24-block cell has a lane along its nearest edge. The door faces that lane.
    key = f"{name}:{left}:{top}"
    layout.reserve((left+6,top+6,left+18,top+19), name)
    stamp(layout, "houses", left+4, top+4, north, variant(layout.seed, key, 3), floor)
    x, z = left+12, top + (16 if north else 8)
    lane = top + (24 if north else 0)
    layout.paint((x-1, min(z,lane)+1, x+2, max(z,lane)), "path", "smooth_stone", y=floor)
    layout.walk((x, floor+1, lane), (x, floor+1, z))
    return [x, floor+1, z]


def districts(layout, spec):
    import re
    site(spec, 64, 64)
    bounds = space.box(spec["build_areas"][0])
    width = spec.get("options", {}).get("road_width", 3)
    nodes = {}
    reservations = []
    total = 0
    for d in spec["districts"]:
        name = d["id"]
        require(name not in nodes and re.fullmatch("[a-z][a-z0-9_]{0,31}", name), "duplicate or invalid district ID")
        x, z = d["center"]
        r = d["radius"]
        rect = (x-r, z-r, x+r, z+r)
        require(bounds[0] <= x-r and bounds[1] <= z-r and x+r <= bounds[2] and z+r <= bounds[3],
                f"{name} extends outside the site")
        require(not any(space.intersects(rect, prior) for prior in reservations), f"{name} overlaps another district")
        require(d["min_houses"] <= (2*(r//24))**2, f"{name} needs more room for houses")
        total += d["min_houses"]
        require(total <= 640, "at most 640 houses per candidate")
        reservations.append(rect)
        nodes[name] = (x,z)
    edges = set()
    graph = {name: set() for name in nodes}
    for a,b in spec["links"]:
        require(a in graph and b in graph and a != b, "link references an unknown district")
        key = tuple(sorted((a,b)))
        require(key not in edges, "duplicate road link")
        edges.add(key)
        graph[a].add(b)
        graph[b].add(a)
    start = next(iter(nodes))
    reached = {start}
    pending = [start]
    while pending:
        new = graph[pending.pop()] - reached
        pending.extend(new)
        reached.update(new)
    require(len(reached) == len(nodes), "disconnected district graph")
    road_link(layout, (0,0), nodes[start], width)
    for a,b in spec["links"]:
        road_link(layout, nodes[a], nodes[b], width)

    for d in spec["districts"]:
        name = d["id"]
        x,z = nodes[name]
        r = d["radius"] // 24
        lots = sorted(((i,j) for i in range(-r,r) for j in range(-r,r)),
                      key=lambda p: ((2*p[0]+1)**2 + (2*p[1]+1)**2, p[1], p[0]))
        lots = lots[:d["min_houses"]]
        reach = max(max(abs(i), i+1, abs(j), j+1) for i,j in lots) * 24 - 4
        street(layout, (x,z-reach), (x,z+reach), width)
        for row in sorted({j + int(j < 0) for _,j in lots}):
            lane = z + 24*row
            street(layout, (x-reach,lane), (x+reach,lane), width)
        doors = [house(layout, name, x+24*i, z+24*j, j < 0, 64) for i,j in lots]
        layout.landmarks.append({"id": name, "center": [x,65,z], "houses": len(doors), "entrances": doors})


def hillside(layout, spec):
    params = spec.get("options", {})
    levels = params.get("levels", 3)
    count = params.get("houses_per_level", 4)
    rise = params.get("rise", 4)
    x,z,_,_,_ = site(spec, (count+count%2)*24+24, levels*64+48)
    left = x-(count+count%2)*12
    route = (x,65,z)
    road_link(layout, (0,0), (x,z), 3)
    for level in range(1, levels+1):
        front = z-32*level
        floor = 64+rise*level
        name = f"terrace_{level}"
        footprint = (left-8, front-21, 2*x-left+8, front+8)
        layout.reserve(footprint, name)
        layout.paint(footprint, "slope", "grass_block", y=floor)
        for offset in range(3):
            for edge in (left-8+offset, 2*x-left+7-offset):
                layout.paint((edge,front-21,edge+1,front+8), "slope", "andesite", y=floor-3+offset)
        # A three-wide stair and the horizontal road connect every house to spawn.
        start = front+8+rise
        layout.reserve((x-1,front,x+2,start+1), name)
        for b in range(front, route[2]+1):
            height = floor-min(rise, max(0, b-(front+8)))
            layout.paint((x-1,b,x+2,b+1), "road", "smooth_stone", y=height)
        layout.walk(route, (x, floor-rise+1, start), (x, floor+1, front+8), (x, floor+1, front))
        route = (x, floor+1, front)
        street(layout, (left,front), (2*x-left,front), 3, floor)
        doors = [house(layout, name, left+24*(i+int(count%2 and i >= count//2)), front-24, True, floor) for i in range(count)]
        layout.landmarks.append({"id": name, "center": list(route), "houses": len(doors), "entrances": doors})


def harbor(layout, spec):
    from .layout import variant
    params = spec.get("options", {})
    count = params.get("piers", 3)
    length = params.get("pier_length", 28)
    cx, cz, width, depth, rotate = site(spec, 320, 224, rotate=True)

    def point(a, b):
        return (cx+b, cz+a) if rotate else (cx+a, cz+b)

    def feet(a, b):
        x,z = point(a,b)
        return [x,65,z]

    def rect(a, b, u, v):
        return (*point(a,b), *point(u,v))

    def paint(a, b, u, v, kind, *material, y=64):
        layout.paint(rect(a,b,u,v), kind, *material, y=y)

    edge = width//2-24
    crossings = [-edge+12, edge-12]
    layout.reserve(rect(-edge-3,16,edge+3,109), "harbor")
    road_link(layout, (0,0), (cx,cz), 3)
    paint(-edge-3, 35, edge+3, 106, "quay", "stone_bricks")
    paint(-edge, 40, edge, 102, "water", "andesite", "water", "water", y=60)
    paint(-edge, 33, edge, 38, "road", "smooth_stone")
    paint(-edge, 103, edge, 108, "road", "smooth_stone")
    paint(-1, 0, 2, 36, "road", "smooth_stone")
    layout.walk(feet(0,0), feet(0,35))
    layout.walk(feet(-edge,35), feet(edge-1,35))
    layout.walk(feet(-edge,105), feet(edge-1,105))
    for side in (-1,0):
        stamp(layout, "market", side*16, 16, side < 0, variant(layout.seed, f"stall{side}", 3), 64, point)
    piers = []
    for i in range(count):
        x = (i+1)*(edge*2)//(count+1) - edge
        # Planks at Y=64, with water retained underneath the deck.
        paint(x-2,40,x+3,40+length,"pier","andesite","water","water","air","spruce_planks",y=60)
        for post in (x-2,x+2):
            paint(post,39+length,post+1,40+length,"lamp","dark_oak_planks","dark_oak_planks","sea_lantern")
        piers.append(feet(x,39+length))
        layout.walk(feet(x,35), piers[-1])
    bridges = []
    for x in crossings:
        paint(x-3,40,x+4,102,"bridge","andesite","water","water","air","stone_bricks",y=60)
        for post in (x-3,x+3):
            paint(post,40,post+1,102,"bridge","stone_bricks","stone_bricks")
            for lantern in range(42,100,14):
                paint(post,lantern,post+1,lantern+1,"lamp","stone_bricks","stone_bricks","sea_lantern")
        bridges.append([feet(x,35), feet(x,105)])
        layout.walk(*bridges[-1])
    layout.landmarks.append({"id": "harbor", "piers": piers, "bridges": bridges,
                             "market": feet(0,24), "rotated": rotate})
