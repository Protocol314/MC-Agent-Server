"""Version-specific, finite links between the existing maps and their integrations."""
from .. import border, gamepack, scenarios
from ..gamepack import give, message, xyz
from ..job import require
from ..versions import city_release
from . import plugins, recipes


def final_enemy(name, game, profile="original"):
    if name in scenarios.WAVES and "icy-foes" in recipes.recipe(name, game, profile)["projects"]:
        return "iceologermod:frost_emperor"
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


def _sales(g):
    """One ordinary item per request. Preserve an unresolved debit until the operator reconciles it."""
    g.trigger("mc_sell", "sell")
    for key in ("mc_due", "mc_sold", "mc_paid", "mc_wait"):
        g.objective(key)
        g.init.append(f"scoreboard players add @s {key} 0")
    g.slow.append("execute if score @s mc_wait matches 1.. run scoreboard players remove @s mc_wait 1")
    hold = message("Sale on hold. Contact the operator. / 정산 보류 중입니다. 운영자에게 문의하세요.")
    g.f["sell"].append("execute if score @s mc_due matches 1.. run " + hold)
    g.help.append(message("/balance  ·  /pay  ·  Sell one item / 한 번에 한 개 판매"))
    ids = {"tropicalfish": "tropical_fish", "oakplanks": "oak_planks"}
    for index, (sku, price) in enumerate(plugins.PRICES[g.name].items(), 1):
        item = ids.get(sku, sku)
        g.help.append(message(f"/trigger mc_sell set {index}  ·  {item}  +{price}"))
        g.f["sell"].append(f"execute if score @s mc_sell matches {index} if score @s mc_due matches 0 "
                           f"if score @s mc_wait matches 0 run function mcagent:sell/{index}")
        # The trigger chooses only a fixed SKU. It cannot supply an amount, beneficiary or command.
        g.f[f"sell/{index}"].extend([
            "scoreboard players set @s mc_wait 2",
            "scoreboard players set @s mc_paid 0",
            "scoreboard players set @s mc_sold 0",
            f"scoreboard players set @s mc_due {index}",
            "execute store result score @s mc_sold run clear @s "
            f"minecraft:{item}[!minecraft:custom_name,!minecraft:custom_data] 1",
            "execute unless score @s mc_sold matches 1 run scoreboard players set @s mc_due 0",
            "execute unless score @s mc_sold matches 1 run " + message("Item missing / 판매할 아이템이 없습니다."),
            "execute if score @s mc_sold matches 1 store result score @s mc_paid "
            f"run eco give @s[type=minecraft:player] {price}",
            "execute if score @s mc_paid matches 1.. run scoreboard players set @s mc_due 0",
            "execute if score @s mc_due matches 1.. run " + hold,
        ])


def files(spec, node=None, setup="original"):
    name, profile = spec["preset"], city_release(spec)
    recipe = recipes.recipe(name, profile.version, setup)
    projects = recipe["projects"]
    enemy = final_enemy(name, profile.version, setup)
    g, major, pack = gamepack.assemble(spec, enemy)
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
    if "griefprevention" in projects or ("griefprevention-3d" in projects and name != "canal_puzzle"):
        g.init.append(give("golden_shovel"))
        g.help.append(message("Claim two corners with a golden shovel / 금 삽으로 두 모서리를 선택하세요. /trust"))
    if "essentialsx" in projects:
        _prizes(g)
        g.help.append(message("/balance  ·  /pay  ·  /worth  ·  /sell hand"))
    if "ecobal" in projects:
        _prizes(g)
        _sales(g)
    if "claimmod" in projects:
        g.init.append(give("golden_shovel"))
        g.help.append(message("Golden shovel / 금 삽  ·  /claim trust  ·  /claim balance  ·  /claim buy"))
    elif name == "growing_farm":
        g.help.append(message("/buyclaimblocks"))
    if "shopshelves" in projects:
        g.init.extend([give("chest"), give("oak_shelf")])
        g.help.append(message(f"Sneak and place a shelf on a chest / 웅크리고 상자에 선반 설치  ·  {g.p['shops']}"))
    elif name == "market_district":
        g.help.append(message(f"/qs create  ·  Limit / 상점 한도 {g.p['shops']}"))
    if name in ("parkour_chain", "drop_course"):
        _records(g)
    if "techreborn" in projects:
        _machines(g)
    if "feeding-trough" in projects:
        g.init.append("loot give @s loot sft:trough")
    elif "animal_feeding_trough" in projects:
        g.init.append("give @s animal_feeding_trough:feeding_trough 1")
    if name in scenarios.WAVES:
        if name == "coop_defense":
            g.init.extend([give("bow"), give("arrow", 32)])
        g.help.append(message("Final wave / 마지막 웨이브  ·  " + enemy))
    return g.finish(major, pack)
