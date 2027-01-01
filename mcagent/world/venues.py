"""Fixed, command-free geometry for fresh managed Vanilla scenarios.

Every stamp belongs to one surveyed rectangle. The dry entrance, teleport
destinations and route markers are probed again after the final paint pass.
"""
from math import isqrt

from .. import scenarios
from ..job import require
from . import space
from .layout import isolated_areas, variant
from .structures import INDEX, template
from .terrain import BASE, FLAT

LIGHT = "sea_lantern"
PATH = "smooth_stone"
WOOD = "oak_planks"
GOLD = "yellow_wool"
STONE = "stone_bricks"
COLOURS = ("red_wool", "blue_wool", "green_wool", "purple_wool")
ORES = ("coal_ore", "copper_ore", "iron_ore", "gold_ore", "diamond_ore", "emerald_ore")
FLOOR = bytes([INDEX["bedrock"]])


def square(x, z, radius):
    return x-radius, z-radius, x+radius+1, z+radius+1


def ring(rect):
    x, z, u, v = rect
    return ((x,z,u,z+1), (x,v-1,u,v), (x,z+1,x+1,v-1), (u-1,z+1,u,v-1))


def floating(y, *blocks):
    return FLOOR + bytes(y+63) + bytes(INDEX[b] for b in blocks)


class Site:
    def __init__(self, layout, spec):
        self.layout = layout
        self.name, self.opt = spec["preset"], spec["options"]
        scenarios.validate(self.name, self.opt)
        (_, rect), = isolated_areas(spec)
        self.box = rect
        left, top, right, bottom = rect
        require(not space.intersects(rect, (-16,-16,16,16)), "leave a 32 by 32 clear spawn square")
        w, d, self.columns, self.pitch = scenarios.footprint(self.name, self.opt)
        require(w+32 <= right-left and d+32 <= bottom-top,
                f"site needs at least {w+32} x {d+32} blocks including margins")
        self.w, self.d = w, d
        self.x, self.z = (left+right-w)//2, (top+bottom-d)//2
        self.center = ((left+right)//2, (top+bottom)//2)
        self.game = layout.game = {"destinations": [], "steps": [], "optional": []}
        self.entrance = (left+4, 65, self.center[1])
        self.fill(square(left+4, self.center[1], 2), PATH)
        self.marker(self.entrance, LIGHT)
        self.layout.walk(self.entrance, (left+6, 65, self.center[1]))

    def check(self, rect):
        x, z, u, v = self.box
        a, b, c, d = rect
        require(x <= a < c <= u and z <= b < d <= v, "required structure leaves the reviewed site")

    def cell(self, i):
        return (self.x + (self.w - (self.columns-1)*self.pitch)//2 + i%self.columns*self.pitch,
                self.z + (self.w - (self.columns-1)*self.pitch)//2 + i//self.columns*self.pitch)

    def fill(self, rect, block, y=64, kind="path"):
        self.check(rect)
        self.layout.paint(rect, kind, block, y=y)

    def stamp(self, rect, column, kind):
        self.check(rect)
        self.layout.stamp(rect, kind, column)

    def lantern(self, x, z, y=64):
        self.fill((x,z,x+1,z+1), LIGHT, y+3, "lamp")

    def marker(self, position, block=GOLD):
        x, y, z = position
        self.fill((x,z,x+1,z+1), block, y-1, "marker")

    def goal(self, pos, optional=False):
        self.game["optional" if optional else "steps"].append(pos)

    def gate(self, pos, **details):
        destinations = self.game["destinations"]
        destinations.append(pos)
        self.layout.landmarks.append({"id": f"gate_{len(destinations)}", "entrance": list(pos), **details})

    def finish(self):
        require(self.game["destinations"], "missing scenario entrance")
        for group in ("destinations", "steps", "optional"):
            for i, (x, y, z) in enumerate(self.game[group]):
                self.check((x,z,x+1,z+1))
                self.layout.walk((x,y,z), (x,y,z))
                if group != "destinations":
                    col = self.layout.columns(x//16,z//16)[16*(z%16)+x%16]
                    expected = "blue_wool" if group == "optional" else GOLD
                    if self.name == "canal_puzzle" and i%2:
                        expected = "orange_wool"
                    require(col[y+63:y+64] == bytes([INDEX[expected]]), "overwritten route marker")

    def random(self, label, count):
        return variant(self.layout.seed, label, count)

    def building(self, kind, x, z, key, h=64):
        floor = BASE if h == 64 else floating(h-3,"stone","dirt","dirt")
        for (a,b), run in template(kind, True, self.random(key,3)).items():
            self.stamp((x+a-8,z+b-8,x+a-7,z+b-7), floor+run, kind)


def islands(s):
    p = s.opt
    fishing = s.name == "fishing_isles"
    bounds = (s.x, s.z, s.x+s.w, s.z+s.d)
    if fishing:
        # Solid shore, an open three-block-deep lake and plank decks at Y64.
        s.layout.paint(bounds, "water", "stone", "water", "water", "water", y=60)
    else:
        # Keep Y=-64 sealed. The void is finite and never touches the protected spawn.
        s.stamp(bounds, FLOOR, "void")
    for i in range(p.get("islands", p.get("stages"))):
        x, z = s.cell(i)
        side = 29 if fishing else (15 if s.name == "solo_sky" and i else p.get("width", 37))
        h = 64 if fishing else 88 + (5*i if s.name == "tiered_isle" else 0)
        a, b = x - side//2, z - side//2
        area = (a, b, a+side, b+side)
        if fishing:
            s.fill(area, "grass_block", kind="island")
            s.fill((x-1,z-2,x+2,z+14), WOOD)
            s.fill((a+1,z+11,a+side-1,z+14), WOOD)
            s.building("houses",x-6,z-8,f"house_{i}")
            s.building("market",x+7,z-7,f"market_{i}")
            s.layout.walk((x-6,65,z-4), (x-6,65,z), (x,65,z), (x,65,z+12))
            for j in range(p["piers"]):
                u = a + (j+1)*side//(p["piers"]+1)
                s.layout.paint((u-1,z+13,u+2,z+27), "pier", "stone", "water", "water", "water", WOOD, y=60)
                s.lantern(u+1,z+26)
                s.layout.walk((u,65,z+13), (u,65,z+26))
            s.marker((x,65,z), LIGHT)
        else:
            s.stamp(area, floating(h-3, "stone", "dirt", "dirt", "grass_block"), "island")
            for j in range(side//5):
                cut = side//5-j
                for left in (a,a+side-cut):
                    for top in (b+j,b+side-j-1):
                        s.stamp((left,top,left+cut,top+1), FLOOR, "void")
            if side >= 37:
                s.building("houses", x, b+8, f"lodge_{i}", h)
            for j in range(4):
                u, v = x+(-4 if j%2 else 4), z+(-4 if j<2 else 4)
                ore = ORES[(s.random(f"ore_{i}", len(ORES))+j+i) % len(ORES)]
                s.stamp(square(u,v,1), floating(h-3,"stone",ore,ore,ore), "ore")
            s.stamp(square(x,z,1), floating(h-3,"stone","stone",STONE,LIGHT), "marker")
            s.stamp(square(x,z+4,1), floating(h-3,"stone","stone",STONE,GOLD), "marker")
            if s.name != "coop_isles":
                s.goal((x,h+1,z+4))
        s.gate((x,h+1,z), bounds=list(area), piers=p.get("piers", 0), surface_y=h)


def farmland(s):
    p = s.opt
    ranch = s.name == "seasonal_ranch"
    side = p.get("width", 22)
    wall = "spruce_planks" if ranch else "stone_bricks"
    for i in range(p.get("plots", p.get("pens"))):
        x, z = s.cell(i)
        a, b = x-side//2, z-side//2
        u, v = a+side, b+side
        area = (a,b,u,v)
        s.fill((a-4,b-4,u+4,v+4), PATH, kind="road")
        s.fill(area, "grass_block" if ranch else "dirt", kind="bed")
        if ranch:
            for edge in ring(area):
                s.fill(edge, wall, 66, "wall")
            s.fill((x-2,b-1,x+3,b+1), WOOD, 65, "stair")
            s.fill((x-2,b+1,x+3,b+2), WOOD, 64, "stair")
            s.fill((a+2,b+3,a+4,v-3), "water", kind="canal")
            s.fill((u-6,b+3,u-2,v-3), "yellow_terracotta", kind="bed")
            s.layout.walk((x,65,b-3), (x,65,b-2), (x,66,b-1), (x,66,b), (x,65,b+1), (x,65,z))
        else:
            for j in range(a+4,u-1,9):
                s.fill((j,b+1,j+1,v-1), "water", kind="canal")
            s.fill((x-1,b,x+2,v), WOOD)
            s.fill((a,z-1,u,z+2), WOOD)
            if i == 0:
                # Numbered stations run along the outside lane, leaving the soil intact.
                for j in range(p["stages"]):
                    col = j % 4
                    row = j // 4
                    point = (a+1+col*((side-3)//3), 65, (b-3, z, v+2)[row])
                    s.marker(point)
                    s.goal(point)
        s.lantern(a-1,b-1)
        s.gate((x,65,b-3), bounds=list(area), plot_width=side)


def plots(s):
    p = s.opt
    n = p["width"]
    shops = p.get("shops", 0)
    stride = isqrt(shops-1)+1 if shops else 0
    require(3*stride <= n, "each stall needs a 3 by 3 cell")
    for i in range(p["plots"]):
        x, z = s.cell(i)
        a, b = x-n//2, z-n//2
        u, v = a+n, b+n
        # Five blocks on either side of the lot form continuous public streets.
        s.fill((a-5,b-5,u+5,v+5), PATH, kind="road")
        s.fill((a,b,u,v), "grass_block", kind="plot")
        if s.name == "town_alliance":
            for edge in ring((a-1,b-1,u+1,v+1)):
                s.fill(edge, STONE, 67, "wall")
            for j in (b-1,v):
                s.fill((x-2,j,x+3,j+1), WOOD)
            for c in (a-2,u+1):
                for d in (b-2,v+1):
                    s.fill((c-1,d-1,c+2,d+2), "deepslate_bricks", 69, "tower")
        for j in range(shops):
            c = a + ((2*(j%stride)+1)*n//(2*stride))-1
            d = b + ((2*(j//stride)+1)*n//(2*stride))-1
            roof = COLOURS[s.random(f"stall_{i}_{j}",4)]
            s.layout.paint((c,d,c+3,d+3), "market", WOOD,"air","air","air",roof)
            s.fill((c,d,c+1,d+1), WOOD, 68, "pillar")
            s.fill((c+2,d,c+3,d+1), WOOD, 68, "pillar")
            s.layout.paint((c+1,d,c+2,d+1), "market", WOOD, WOOD,"air","air",roof)
        s.lantern(a-2,b-2)
        s.marker((x,65,b-3), COLOURS[i%4])
        s.layout.walk((x,65,b-3), (x,65,b-1))
        s.gate((x,65,b-3), bounds=[a,b,u,v], stalls=shops)


def road(s):
    p = s.opt
    # A 480-block straight and a 16-block connector per row, including partial rows.
    def point(distance):
        row, step = divmod(distance, 496)
        dx = min(480, step)
        return s.x+8+(480-dx if row%2 else dx), 65, s.z+8+row*16+max(0,step-480)

    walked = 0
    while walked < p["span"]:
        end = min(p["span"], walked + (480 if walked%496 == 0 else 16))
        x, _, z = point(walked)
        u, _, v = point(end)
        s.fill((min(x,u)-2,min(z,v)-2,max(x,u)+3,max(z,v)+3), PATH, kind="road")
        s.layout.walk(point(walked), point(end))
        walked = end
    s.gate(point(0), distance=walked)
    # A side bay at a hairpin branches outward. Lay the main markers last.
    for group, count in ((1,p["optional"]), (0,p["goals"])):
        for j in range(count):
            distance = (j+1)*walked//count
            x, _, z = point(distance)
            if group:
                if x <= s.x+13 or x >= s.x+483:
                    tip = s.x+2 if x <= s.x+13 else s.x+494
                    s.fill((min(x,tip),z-1,max(x,tip)+1,z+2), WOOD)
                    x = tip
                else:
                    z += 6
                    s.fill((x-1,z-5,x+2,z+1), WOOD)
            s.fill(square(x,z,1), "blue_wool" if group else GOLD, kind="marker")
            s.goal((x,65,z), bool(group))


def canal(s):
    p = s.opt
    for i in range(p["floors"]):
        z, h = s.z+20+i*40, 57-8*i
        drop = 65-h
        first, last = s.x+80, s.x+80+24*(p["rooms"]-1)
        start, end = s.x+10, last+22

        def tunnel(rect, block=STONE, *, water=False):
            # A single sealed channel is visible through glass. All other air is dry.
            col = bytearray(FLAT)
            at = h+64
            if water:
                col[at-2] = INDEX["water"]
            col[at-1] = INDEX[block]
            col[at:at+4] = bytes(4)
            col[at+4] = INDEX[STONE]
            s.stamp(rect, bytes(col), "tunnel")

        for j in range(drop+1):
            s.fill((start+j,z-2,start+j+1,z+3), PATH, 64-j, "stair")
            s.fill((end+j,z-2,end+j+1,z+3), PATH, h-1+j, "stair")
        tunnel((start+drop+1,z-2,end,z+3))
        for j in range(p["rooms"]):
            x = first + j*24
            tunnel((x-7,z-8,x+8,z+9))
            tunnel((x-6,z+4,x+7,z+5), "glass", water=True)
            tunnel((x-6,z-6,x-5,z-5), LIGHT)
            tunnel((x+5,z+5,x+6,z+6), LIGHT)
        for j in range(p["keys"]):
            x = first + j*p["rooms"]//p["keys"]*24
            side = 5 if s.random(f"key_{i}_{j}", 2) else -5
            tunnel(square(x,z+side,1), GOLD)
            tunnel((x+9,z-1,x+12,z+2), "orange_wool")
            s.goal((x,h,z+side))
            s.goal((x+10,h,z))
            s.layout.walk((x,h,z), (x,h,z+side), (x,h,z))
        s.layout.walk((start,65,z), (start+drop,h,z), (end,h,z), (end+drop,65,z))
        s.gate((start,65,z), rooms=p["rooms"], floor_y=h-1, keys=p["keys"], exit=[end+drop,65,z])


def jumps(s):
    p = s.opt
    if s.name == "parkour_chain":
        z = s.center[1]
        for i in range(p["goals"]+1):
            x = s.x+6+i*(p["gap"]+5)
            s.stamp(square(x,z,2), floating(74,STONE,WOOD), "platform")
            s.stamp(square(x,z,1), floating(74,STONE,GOLD if i else LIGHT), "marker")
            if i:
                s.goal((x,76,z))
            else:
                s.gate((x,76,z), gap=p["gap"], jumps=p["goals"])
        return
    for i in range(p["goals"]):
        x, z = s.cell(i)
        height = 65+p["drop"]
        s.layout.paint(square(x,z,4), "water", "stone", "water", "water", "water", "water", y=60)
        # The runway ends at x-6, leaving the entire water column open.
        for edge in ring(square(x,z,6)):
            s.stamp(edge, FLAT + bytes(p["drop"]//2) + bytes([INDEX[LIGHT]]), "ring")
        s.stamp((x-14,z-3,x-5,z+4), FLAT + bytes(p["drop"]-2) + bytes([INDEX[STONE], INDEX[GOLD]]),
                "platform")
        s.gate((x-12,height,z), landing=[x,65,z], drop=p["drop"])
        s.game.setdefault("pools", []).append((x,63,z))


def mines(s):
    p = s.opt
    if s.name == "layer_mine":
        require(p["depth"] * p["layers"] <= 120, "mine descent exceeds 120 blocks")
        base, z = s.x+8, s.center[1]
        for i in range(p["layers"]):
            depth = p["depth"]
            h = 64 - (i+1)*depth
            x = base + (depth+24)*i
            for j in range(depth+1):
                s.fill((x+j,z-2,x+j+1,z+3), PATH, h+depth-j, "stair")
            s.fill((x+depth,z-2,x+depth+25,z+3), PATH, h)
            s.layout.walk((x,h+depth+1,z), (x+depth,h+1,z), (x+depth+24,h+1,z))
            vein(s, i, x+depth+2, z+3, h, depth, p["ore"])
        return
    for i in range(p.get("stages",4)):
        x, z = s.cell(i)
        h = 64 - (min(16, 6+2*i) if "stages" in p else 12)
        s.fill(square(x,z,12), PATH, h)
        for j in range(65-h):
            s.fill((x-12+j,z-12,x-11+j,z-9), PATH, 64-j, "stair")
        s.layout.walk((x-12,65,z-11), (x-12+64-h,h+1,z-11), (x+10,h+1,z-11))
        vein(s, i, x-10, z-9, h, 64-h, p.get("ore", 8+i))


def vein(s, i, a, b, h, depth, ore):
    """Exactly 4 * ore cells per 400-block level. No per-voxel objects."""
    ore_id = ORES[i % len(ORES)]
    offset = s.random(f"vein_{i}", 400)
    floor = BASE[:h+64] + bytes([INDEX[STONE]])
    for j in range(400):
        x, z = a+j%20, b+j//20
        blocks = bytes(INDEX[ore_id] if (j*137 + k*61 + offset)%400 < 4*ore
                       else INDEX["stone"] for k in range(depth))
        s.stamp((x,z,x+1,z+1), floor+blocks, "ore")
    s.marker((a+10,h+1,b-1), LIGHT)
    s.gate((a+10,h+1,b-1), bounds=[a,b,a+20,b+20], ore=ore_id,
           ore_blocks=4*ore*depth, depth=depth, ore_percent=ore)


def arenas(s):
    p = s.opt
    for i in range(p.get("instances",1)):
        x, z = s.cell(i) if s.name in scenarios.WAVES else s.center
        r = 26 if s.name in scenarios.WAVES else s.w//2-3
        s.fill(square(x,z,r), "polished_andesite", kind="arena")
        for edge in ring(square(x,z,r)):
            s.fill(edge, "deepslate_bricks", 70, "wall")
        s.fill(square(x,z,4), GOLD, kind="marker")
        if s.name in scenarios.WAVES:
            for a in (-1,1):
                for b in (-1,1):
                    s.fill(square(x+11*a,z+11*b,2), STONE, 67, "tower")
                    s.lantern(x+13*a,z+13*b)
                    s.fill(square(x+18*a,z+18*b,1), "red_wool", kind="marker")
            s.gate((x,65,z), waves=p["waves"], radius=r)
            continue
        s.game["center"] = (x,65,z)
        if "diameter" in p:
            for rad in range(p["diameter"]//2, p["diameter"]//2+17, 4):
                for edge in ring(square(x,z,rad)):
                    s.fill(edge, LIGHT, kind="ring")
        distance = p["diameter"]//2+12 if "diameter" in p else r-5
        for j, (a,b) in enumerate([(1,0),(-1,0),(0,1),(0,-1)][:p["teams"]]):
            u, v = x+a*distance, z+b*distance
            s.fill(square(u,v,3), COLOURS[j], kind="marker")
            s.layout.walk((u,65,v), (x,65,z))
            s.gate((u,65,v), center_distance=distance, team=j+1)


def hubs(s):
    p = s.opt
    for i in range(p["worlds"]):
        x, z = s.cell(i)
        s.fill(square(x,z,32), ("snow_block", "grass_block", "andesite", "yellow_terracotta")[i%4],
               kind="district")
        s.fill((x-2,z-32,x+3,z+33), PATH, kind="road")
        s.fill((x-32,z-2,x+33,z+3), PATH, kind="road")
        count = p.get("channels", p.get("instances"))
        # Unused gate pads become small lodges or trading posts, off the central roads.
        for j in range(count,16):
            if (i+j)%3 == 1:
                continue
            a, b = x-24+16*(j%4), z-24+16*(j//4)
            s.building("houses" if j%2 else "market",a,b,f"outpost_{i}_{j}")
        for j in range(count):
            a, b = x-24+16*(j%4), z-24+16*(j//4)
            s.fill(square(a,b,4), WOOD, kind="gate")
            s.fill((a-3,b,a-2,b+1), STONE, 69, "tower")
            s.fill((a+3,b,a+4,b+1), STONE, 69, "tower")
            s.layout.paint((a-2,b,a+3,b+1), "gate", GOLD,"air","air","air","air",LIGHT)
            if "instances" in p:
                s.goal((a,65,b))
            else:
                destination = (i+1+j%(p["worlds"]-1)) % p["worlds"] + 1
                s.game.setdefault("portals", []).append(((a,65,b), destination))
        if s.name == "build_hub" and i%2:
            for j in range(4):
                s.fill((x+5+j*5,z+29,x+10+j*5,z+32), ORES[j], 67, "ore")
        s.marker((x,65,z), LIGHT)
        s.gate((x,65,z), portals=count)
        s.layout.walk((x,65,z-32), (x,65,z+32))


def build(layout, spec):
    site = Site(layout, spec)
    builders = {"fishing_isles": islands, "trade_route": road, "canal_puzzle": canal,
                "growing_farm": farmland, "seasonal_ranch": farmland,
                "commons": plots, "town_alliance": plots, "market_district": plots,
                "drop_course": jumps, "parkour_chain": jumps,
                "resource_cycle": mines, "layer_mine": mines, "growth_quarry": mines,
                "build_hub": hubs, "adventure_region": hubs, "season_network": hubs,
                **dict.fromkeys(scenarios.SKY, islands),
                **dict.fromkeys(scenarios.WAVES | scenarios.BATTLES, arenas)}
    require(site.name in builders, "missing managed layout")
    builders[site.name](site)
    site.finish()
