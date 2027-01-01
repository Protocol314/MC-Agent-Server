"""Version-specific, finite links between the existing maps and their integrations."""
from .. import border, gamepack, scenarios
from ..gamepack import give, message, xyz
from ..job import require
from ..versions import city_release
from .recipes import RECIPES


def final_enemy(name, game):
    if name == "guardian_raid":
        return "adventurez:stone_golem" if game == "1.20" else "adventurez:blackstone_golem"
    if name == "coop_defense":
        return "adventurez:blaze_guardian"


def node_names(spec):
    """Only these generated names may become folders, proxy destinations or chat hints."""
    prefix = {"build_hub": "resource", "adventure_region": "expedition", "season_network": "camp"}
    name = spec["preset"]
    if name not in prefix:
        return ["server"]
    return ["home"] + [prefix[name] + str(i) for i in range(2, spec["options"]["worlds"] + 1)]


def _proxy(g, nodes, current):
    g.help[:len(g.meta["play"])] = []
    g.help.append(message("Current server / 현재 서버  ·  " + current))
    g.help.append(message("/server " + " | ".join(key for key in nodes if key != current)))
    g.help.append(message("Separate inventories per server / 서버마다 소지품이 다릅니다."))
    if "portals" not in g.map:
        return
    g.help.remove(message("Walk under a gold gate to travel. / 금색 관문 아래로 걸어가세요."))
    g.help.append(message("Gold gates show a transfer command. / 금색 관문에서 이동 명령을 확인하세요."))
    gate = g.f["gate"]
    gate.clear()
    for point, target in g.map["portals"]:
        destination = nodes[target-1]
        if destination == current:
            destination = nodes[target % len(nodes)]
        gate.append(f"execute positioned {xyz(point)} if entity @s[distance=..2.6] run " +
                    message("/server " + destination))
    gate.append("scoreboard players set @s mc_cool 3")


def _records(g):
    g.objective("mc_record")
    g.setup.append("scoreboard objectives setdisplay sidebar mc_record")
    g.init.append("scoreboard players set @s mc_record 0")
    best = "scoreboard players operation @s mc_record > @s "
    if g.name == "parkour_chain":
        g.f[f"step/{g.p['goals']-1}"].append(best + "mc_time")
        g.help.append(message("Best seconds left at finish / 완주 시 남은 초의 최고 기록"))
    else:
        for i in range(g.p["goals"]):
            g.f[f"land/{i}"].append(best + "mc_step")
        g.help.append(message("Most landings / 최다 착지 기록"))


def _prizes(g):
    if g.name == "trade_route":
        g.f[f"step/{len(g.map['steps'])-1}"].append(give("emerald"))
    elif g.name == "capture":
        for i, colour in enumerate(["Red", "Blue", "Green", "Dark_Purple"][:g.p["teams"]], 1):
            # Before the base game disbands the teams. A scoreless draw earns nothing.
            g.f["finish"].insert(-2, f"execute if score #best mc_clock matches 1.. "
                                 f"if score {colour} mc_points = #best mc_clock run give "
                                 f"@a[gamemode=adventure,team=mc_s{i},scores={{mc_side={i}}}] minecraft:emerald 1")


def _machines(g):
    g.init.append("give @s techreborn:rubber_sapling 1")
    prize = "give @s techreborn:tin_ingot 2"
    if g.name == "tiered_isle":
        for i in range(len(g.map["steps"])):
            g.f[f"step/{i}"].append(prize)
        return
    g.objective("mc_tier")
    g.f["season"].append("scoreboard players set @s mc_tier 0")
    for i in range(1, g.p["stages"]):
        g.slow.append(f"execute if score @s mc_tier matches {i-1} if score @s mc_mined matches "
                      f"{i*g.p['quota']}.. run function mcagent:tier/{i}")
        g.f[f"tier/{i}"].extend([f"scoreboard players set @s mc_tier {i}", prize])


def files(spec, node=None):
    name, profile = spec["preset"], city_release(spec)
    recipe = RECIPES[name]
    projects = recipe["projects"]
    g, major, pack = gamepack.assemble(spec, final_enemy(name, profile.version))
    if "play_border" in spec:
        require(border.supported(spec), "unsupported border")
        for dimension in border.DIMENSIONS if profile.has_dimension_borders else ("overworld",):
            command = f"execute in minecraft:{dimension} run worldborder "
            g.setup.extend([command + "center 0.0 0.0", command + f"set {spec['play_border']['side_blocks']}"])
    nodes = node_names(spec)
    require(node is None or node in nodes, "unexpected game server")
    if len(nodes) > 1:
        _proxy(g, nodes, node or nodes[0])
    for line in recipe["included"]:
        g.help.append(message(line))
    if "griefprevention" in projects:
        g.init.append(give("golden_shovel"))
        g.help.append(message("Claim two corners with a golden shovel / 금 삽으로 두 모서리를 선택하세요. /trust"))
    if "essentialsx" in projects:
        _prizes(g)
        g.help.append(message("/balance  ·  /pay  ·  /worth  ·  /sell hand"))
    if name == "growing_farm":
        g.help.append(message("/buyclaimblocks"))
    if name == "market_district":
        g.help.append(message(f"/qs create  ·  Limit / 상점 한도 {g.p['shops']}"))
    if name in ("parkour_chain", "drop_course"):
        _records(g)
    if "techreborn" in projects:
        _machines(g)
    if name == "seasonal_ranch":
        g.init.append("give @s animal_feeding_trough:feeding_trough 1")
    if name in scenarios.WAVES:
        if name == "coop_defense":
            g.init.extend([give("bow"), give("arrow", 32)])
        g.help.append(message("Final wave / 마지막 웨이브  ·  " + final_enemy(name, profile.version)))
    return g.finish(major, pack)
