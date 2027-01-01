"""Produce bounded Vanilla functions from trusted recipes and surveyed positions.

No user text, file paths, player identities or operator commands enter a function.
Only this pack on a fresh managed world owns its mc_ objectives and team names.
"""
from collections import defaultdict
from functools import lru_cache
import json
import re

from . import catalog, questpack, scenarios
from .job import encode, require
from .versions import resolve
from .world.layout import compile_layout


def message(text, target="@s"):
    # This quoted subset is both a JSON component and an SNBT compound.
    return f"tellraw {target} " + json.dumps({"text": text}, ensure_ascii=False, separators=(",", ":"))


def xyz(point):
    x, y, z = point
    require(all(type(n) is int for n in point) and -64 <= y < 320
            and max(abs(x), abs(z)) <= 400000, "invalid game target")
    return f"{x+0.5} {y} {z+0.5}"


def teleport(point, player="@s"):
    return f"teleport {player} {xyz(point)} -90 0"


def give(item, amount=1):
    return f"give @s minecraft:{item} {amount}"


def when(score, value, command):
    return f"execute if score @s {score} matches {value} run {command}"


def occupants(point, mode, radius):
    x, _, z = point
    return (f"@a[gamemode={mode},x={x-radius},y=-64,z={z-radius},"
            f"dx={radius*2},dy=383,dz={radius*2}]")


HOME = (0, 65, 0)
KITS = {
    "fishing_isles": ("fishing_rod", "oak_boat"),
    "frontier": ("compass", "stone_axe", "stone_pickaxe"),
    "growing_farm": ("iron_hoe", "wheat_seeds", "water_bucket"),
    "seasonal_ranch": ("cow_spawn_egg", "sheep_spawn_egg", "lead", "wheat"),
    "commons": ("iron_axe", "iron_pickaxe", "oak_sapling"),
    "town_alliance": ("iron_pickaxe", "oak_sapling", "stone_bricks"),
    "market_district": ("crafting_table", "oak_planks", "wheat"),
    "build_hub": ("iron_pickaxe", "iron_axe", "oak_sapling"),
    "season_network": ("iron_pickaxe", "oak_sapling", "compass"),
    **dict.fromkeys(scenarios.SKY, ("oak_sapling", "water_bucket", "lava_bucket", "bone_meal", "dirt")),
    **dict.fromkeys(("resource_cycle", "growth_quarry", "layer_mine"), ("iron_pickaxe", "oak_planks")),
    **dict.fromkeys(scenarios.WAVES | scenarios.BATTLES, ("iron_sword", "shield")),
}
QUANTITIES = {"oak_sapling": 3, "wheat_seeds": 16, "dirt": 32, "bone_meal": 8, "oak_planks": 32,
              "cow_spawn_egg": 2, "sheep_spawn_egg": 2, "lead": 4, "wheat": 12, "stone_bricks": 32}


class Game:
    def __init__(self, spec):
        self.name, self.p = spec["preset"], spec["options"]
        self.meta = catalog.PRESETS[self.name]
        self.mode = "adventure" if catalog.kind(spec) == "quest" else "survival"
        self.site = None
        self.map = {}
        if spec["terrain"] == "managed_flat":
            self.site = spec["build_areas"][0]
            self.layout = compile_layout(spec)
            self.map = self.layout.game
        self.f = defaultdict(list)
        self.objectives = {}
        self.triggers = {}
        self.setup = self.f["setup"]
        self.init = self.f["welcome"]
        self.player = self.f["player"]
        self.seconds = self.f["second"]
        self.slow = self.f["per_second"]
        self.help = self.f["guide"]
        self.objective("mc_clock")
        self.objective("mc_step")
        self.objective("mc_cool")
        self.trigger("mc_hint", "guide")
        self.f["load"].append("execute unless data storage mcagent:game initialized run function mcagent:setup")
        self.f["tick"].extend([
            "scoreboard players add #tick mc_clock 1",
            "execute if score #tick mc_clock matches 20.. run function mcagent:second",
            f"execute as @a[gamemode={self.mode}] at @s if dimension minecraft:overworld run function mcagent:player",
        ])
        self.seconds.extend([
            "scoreboard players set #tick mc_clock 0",
            "execute unless score #busy mc_clock matches -1 store result storage mcagent:game pulse int 1 "
            "run scoreboard players add #pulse mc_clock 1",
            f"execute as @a[gamemode={self.mode}] at @s if dimension minecraft:overworld run function mcagent:per_second",
        ])
        self.player.append("execute unless score @s mc_step matches 0.. run function mcagent:welcome")
        self.slow.append("execute if score @s mc_cool matches 1.. run scoreboard players remove @s mc_cool 1")
        self.init.extend(["scoreboard players set @s mc_step 0", "scoreboard players set @s mc_cool 0",
                          message(self.meta["name"] + " / " + self.meta["ko"])])
        for item in KITS.get(self.name, ()):
            self.init.append(give(item, QUANTITIES.get(item, 1)))
        if self.name in KITS:
            self.init.append(give("bread", 16))
        self.init.append("function mcagent:guide")
        self.help.extend([message(line) for line in self.meta["play"]])
        self.help.append(message("/trigger mc_hint  ·  Guide / 안내"))
        if self.site:
            self.trigger("mc_home", "home")
            self.trigger("mc_go", "go")
            self.f["home"].append(teleport(HOME))
            self.help.append(message("/trigger mc_home  ·  Spawn / 귀환"))
            self.help.append(message(f"/trigger mc_go set 1  ·  Destination / 이동 번호 1..{len(self.map['destinations'])}"))

    def objective(self, name, criterion="dummy"):
        self.objectives[name] = criterion

    def trigger(self, name, action):
        self.objective(name, "trigger")
        self.triggers[name] = action

    def finish(self, major, pack):
        # Register a complete, fixed function graph. Untrusted trigger scores only
        # select finite branches. A negative, huge or concurrent value grants nothing.
        self.f["setup"] = [f"scoreboard objectives add {n} {v}" for n,v in self.objectives.items()] + self.setup
        self.f["setup"].append("data modify storage mcagent:game initialized set value 1b")
        for key, action in self.triggers.items():
            self.slow.append(f"scoreboard players enable @s {key}")
            self.player.append(f"execute unless score @s {key} matches 0 run function mcagent:input/{key}")
            self.f["input/"+key].extend([
                f"execute if score @s mc_cool matches 0 if score @s {key} matches 1.. run function mcagent:{action}",
                f"execute if score @s {key} matches 1.. run scoreboard players set @s mc_cool 1",
                f"scoreboard players set @s {key} 0",
                f"scoreboard players enable @s {key}",
            ])
        folder = "function" if major >= 48 else "functions"
        data = {"pack.mcmeta": encode({"pack": pack}).encode("ascii")}
        for tag in ("load", "tick"):
            data[f"data/minecraft/tags/{folder}/{tag}.json"] = encode({"values": ["mcagent:"+tag]}).encode("ascii")
        for name, lines in self.f.items():
            require(lines and re.fullmatch(r"[a-z][a-z0-9_/]*", name), "invalid gameplay function")
            for line in lines:
                require(0 < len(line) < 1024 and "\n" not in line and "\r" not in line,
                        "invalid gameplay instruction")
                if match := re.search(r"(?:^| run )function mcagent:([a-z0-9_/]+)$", line):
                    require(match[1] in self.f, "missing gameplay function")
            data[f"data/mcagent/{folder}/{name}.mcfunction"] = ("\n".join(lines)+"\n").encode("utf-8")
        require(len(data) <= 256 and sum(map(len, data.values())) <= 512*1024, "gameplay pack exceeds budget")
        return data


def transfers(g):
    """Expose reviewed gates. Reapply the unlock check on every request."""
    p, name = g.p, g.name
    if not g.site or name in scenarios.BATTLES:
        return
    if name == "parkour_chain":
        # A fall returns the player to the last platform, never to an unearned one.
        for i, point in enumerate(g.map["destinations"]+g.map["steps"]):
            g.f["go"].append(when("mc_step", i, teleport(point)))
        return
    for i, pos in enumerate(g.map["destinations"], 1):
        gate = f"execute if score @s mc_go matches {i}"
        if name in ("solo_sky", "tiered_isle"):
            gate += f" if score @s mc_step matches {i-1}.."
        if name == "growth_quarry":
            gate += f" if score @s mc_mined matches {(i-1)*p['quota']}.."
        if name == "canal_puzzle":
            gate += f" if score @s mc_step matches {(i-1)*2*p['keys']}.."
        if name == "drop_course":
            gate += f" if score @s mc_step matches {i-1}"
        if name in scenarios.WAVES or name == "coop_isles":
            select = occupants(pos,g.mode,25 if name in scenarios.WAVES else 18)
            g.f["go"].append(f"execute positioned {xyz(pos)} store result score #size mc_clock if entity {select}")
            gate += f" if score #size mc_clock matches ..{p['party']-1}"
        if g.mode == "survival":
            g.f["go"].append(gate + f" run scoreboard players set @s mc_req {i}")
            continue
        if name == "drop_course":
            gate += " store success score @s mc_flight"
        g.f["go"].append(gate + " run " + teleport(pos))


def guarded_transfers(g):
    """Serialize survival travel to mutable terrain. Own at most one short load.

    A scoreboard ticket binds the single waiting player to a trusted coordinate.
    Even a disconnect or failed check goes through the same release path.
    """
    from .world.structures import BLOCKS

    g.objective("mc_warp")
    g.objective("mc_req")
    g.setup.extend(["scoreboard players set #busy mc_clock 0", "scoreboard players set #token mc_clock 0"])
    g.f["home"] = ["scoreboard players set @s mc_req 1000", "function mcagent:queue"]
    g.f["go"].insert(0, "scoreboard players set @s mc_req 0")
    g.f["go"].append("execute if score @s mc_req matches 1.. run function mcagent:queue")
    g.f["queue"].extend([
        "execute if score #busy mc_clock matches 1.. run " + message("Gate busy / 잠시 후 다시 시도하세요."),
        "execute if score #busy mc_clock matches -1 run " + message("Gate held / 임시 로드를 점검하세요."),
        "execute if score #busy mc_clock matches 0 run function mcagent:reserve",
    ])
    g.f["tick"].append("execute in minecraft:overworld if score #busy mc_clock matches 1.. run function mcagent:wait")
    ready = g.f["reserve"]
    ready.extend(["scoreboard players add #token mc_clock 1", "scoreboard players operation @s mc_warp = #token mc_clock",
                  "scoreboard players operation #busy mc_clock = @s mc_req",
                  "scoreboard players set #own mc_clock 0", "scoreboard players set #wait mc_clock 60"])
    check = g.f["wait"]
    check.extend(["scoreboard players remove #wait mc_clock 1", "scoreboard players set #ok mc_clock 0"])
    finish = g.f["release"]
    finish.append("scoreboard players set #removed mc_clock 0")
    select = ("execute as @a[gamemode=survival,distance=0..] if score @s mc_warp = #token mc_clock ")
    for i, point in [*enumerate(g.map["destinations"],1),(1000, HOME)]:
        x,y,z = point
        col = g.layout.columns(x//16,z//16)[16*(z%16)+x%16]
        material = BLOCKS[col[y+63]]
        here = f"execute if score #busy mc_clock matches {i} positioned {xyz(point)} "
        ready.append(here+"unless loaded ~ ~ ~ store success score #own mc_clock "
                     f"run forceload add {x} {z}")
        check.append(here+f"if loaded ~ ~ ~ if block ~ ~-1 ~ minecraft:{material} "
                     "if block ~ ~ ~ minecraft:air if block ~ ~1 ~ minecraft:air run function mcagent:arrive")
        check.append(here+"if loaded ~ ~ ~ run scoreboard players set #wait mc_clock 0")
        finish.append(f"execute if score #busy mc_clock matches {i} if score #own mc_clock matches 1 "
                      f"store success score #removed mc_clock run forceload remove {x} {z}")
    check.append("execute if score #wait mc_clock matches ..0 run function mcagent:release")
    g.f["arrive"].append(select+"store success score #ok mc_clock run teleport @s ~ ~ ~ -90 0")
    if g.name in scenarios.SKY:
        g.f["arrive"].append(select+"if score #ok mc_clock matches 1 unless score #busy mc_clock matches 1000 "
                             "run scoreboard players operation @s mc_isle = #busy mc_clock")
    finish.extend([select+"if score #ok mc_clock matches 0 run " +
                   message("Unsafe or unloaded landing / 도착 지점을 확인할 수 없습니다."),
                   "execute if score #own mc_clock matches 1 unless score #removed mc_clock matches 1 "
                   "run function mcagent:hold",
                   "execute unless score #busy mc_clock matches -1 run scoreboard players set #busy mc_clock 0"])
    # A missing acknowledgement is ambiguous. Never blindly remove the same ticket again.
    g.f["hold"].extend(["scoreboard players operation #held_gate mc_clock = #busy mc_clock",
                         "scoreboard players set #busy mc_clock -1",
                         message("Travel suspended / 임시 로드 해제를 확인하세요.", "@a")])
    if "portals" in g.map:
        g.help.append(message("Walk under a gold gate to travel. / 금색 관문 아래로 걸어가세요."))
        g.slow.append("execute if score @s mc_cool matches 0 if block ~ ~-1 ~ minecraft:yellow_wool "
                      "run function mcagent:gate")
        for point, destination in g.map["portals"]:
            g.f["gate"].append(f"execute positioned {xyz(point)} if entity @s[distance=..2.6] "
                               f"run scoreboard players set @s mc_req {destination}")
        g.f["gate"].insert(0,"scoreboard players set @s mc_req 0")
        g.f["gate"].extend([when("mc_req","1..","function mcagent:queue"),
                            when("mc_req","1..","scoreboard players set @s mc_cool 3")])


def progression(g):
    """One current waypoint per player. The ordered check is independent of display."""
    steps = g.map["steps"]
    if steps:
        g.help.append(message("Pause on each marker / 각 발판 위에서 잠시 멈추세요."))
        g.player.append("function mcagent:route")
        for i in reversed(range(len(steps))):
            point = steps[i]
            colour = "orange_wool" if g.name == "canal_puzzle" and i%2 else "yellow_wool"
            # Allow only the selected player's standing position on the actual block.
            g.f["route"].append(
                f"execute if score @s mc_step matches {i} positioned {xyz(point)} if entity @s[distance=..1.7] "
                f"if block ~ ~-1 ~ minecraft:{colour} run function mcagent:step/{i}")
            next_marker = "  ·  " + str(steps[i+1]) if i+1 < len(steps) else "  ·  Complete / 완료"
            action = g.f[f"step/{i}"]
            action.extend([f"scoreboard players set @s mc_step {i+1}", message(f"{i+1}/{len(steps)}"+next_marker)])
            g.help.append(when("mc_step", i, message(f"Next / 다음 XYZ {point}")))
            if g.name == "growing_farm":
                action.append(give(("carrot", "potato", "beetroot_seeds", "pumpkin_seeds")[i%4], 4))
        g.help.append(when("mc_step", len(steps), message("Complete / 완료")))
    for i, point in enumerate(g.map["optional"]):
        g.slow.append(f"execute unless entity @s[tag=mc_side{i}] positioned {xyz(point)} "
                      f"if entity @s[distance=..2] run function mcagent:side/{i}")
        g.f[f"side/{i}"].extend([f"tag @s add mc_side{i}", message(f"Detour / 샛길 {i+1}")])


def courses(g):
    p = g.p
    g.trigger("mc_reset", "reset")
    g.help.append(message("/trigger mc_reset  ·  Restart course / 코스 다시 시작"))
    g.f["reset"].append("scoreboard players set @s mc_step 0")
    if g.name == "parkour_chain":
        g.objective("mc_time")
        limit = p["minutes"] * 60
        g.init.append("scoreboard players set @s mc_time 0")
        g.f["reset"].append("scoreboard players set @s mc_time 0")
        g.f["go"].insert(0, when("mc_time", 0, f"scoreboard players set @s mc_time {limit}"))
        g.slow.extend([
            f"execute if score @s mc_step matches ..{p['goals']-1} if score @s mc_time matches 1 "
            "run function mcagent:reset",
            f"execute if score @s mc_step matches ..{p['goals']-1} if score @s mc_time matches 1.. "
            "run scoreboard players remove @s mc_time 1",
        ])
        g.help.append(message(f"Time limit / 제한 시간 {p['minutes']} min"))
        g.f["reset"].append(teleport(HOME))
    else:
        g.objective("mc_deaths", "deathCount")
        g.objective("mc_flight")
        g.f["home"].append("scoreboard players set @s mc_flight 0")
        g.init.append("scoreboard players set @s mc_deaths 0")
        g.f["reset"].extend(["scoreboard players set @s mc_deaths 0", "function mcagent:home"])
        g.player.append(when("mc_deaths", f"{p['lives']}..", "function mcagent:reset"))
        g.help.append(message(f"Lives / 목숨 {p['lives']}"))
        for i, point in enumerate(g.map["pools"]):
            x, _, z = point
            y = 65 + p["drop"]//2
            g.help.append(when("mc_step", i, message(f"/trigger mc_go set {i+1}")))
            g.player.append(
                f"execute if score @s mc_step matches {i} if score @s mc_flight matches 1 "
                f"if entity @s[x={x-5},y={y},z={z-5},dx=10,dy=5,dz=10] "
                "run scoreboard players set @s mc_flight 2")
            g.player.append(
                f"execute if score @s mc_step matches {i} if score @s mc_flight matches 2 if block ~ ~ ~ minecraft:water "
                f"positioned {xyz(point)} if entity @s[distance=..6] run function mcagent:land/{i}")
            hint = f"/trigger mc_go set {i+2}" if i+1 < p["goals"] else "Complete / 완료"
            g.f[f"land/{i}"].extend(["scoreboard players set @s mc_flight 0",
                                     "scoreboard players add @s mc_step 1", message(hint)])
        x,z = g.site["origin"]
        g.player.append("execute if score @s mc_flight matches 2 unless block ~ ~ ~ minecraft:water "
                        "unless block ~ ~-1 ~ minecraft:air unless block ~ ~-1 ~ minecraft:water "
                        "run scoreboard players set @s mc_flight 0")
        g.player.append(f"execute if score @s mc_flight matches 1.. unless block ~ ~ ~ minecraft:water "
                        f"unless entity @s[x={x},y=66,z={z},dx={g.site['width']-1},dy=253,dz={g.site['depth']-1}] "
                        "run scoreboard players set @s mc_flight 0")


def residents(g):
    """A persistent limited sign-up list, never a permission or protection system."""
    count = g.p.get("plots", g.p.get("pens"))
    g.objective("mc_plot")
    g.trigger("mc_join", "join")
    g.trigger("mc_leave", "leave")
    g.init.append("scoreboard players set @s mc_plot 0")
    g.help.extend([message(f"/trigger mc_join set 1  ·  Register / 주민 등록 1..{count}"),
                   message("/trigger mc_leave  ·  Withdraw / 주민 탈퇴")])
    for i in range(1, count+1):
        seat = f"#lot{i} mc_plot"
        g.setup.append(f"scoreboard players set {seat} 0")
        g.f["join"].append(f"execute if score @s mc_plot matches 0 if score @s mc_join matches {i} "
                           f"if score {seat} matches ..{g.p['members']-1} run function mcagent:join/{i}")
        g.f[f"join/{i}"].extend([f"scoreboard players add {seat} 1", f"scoreboard players set @s mc_plot {i}",
                                 message(f"Registered / 등록 {i}")])
        g.f["leave"].append(when("mc_plot", i, f"scoreboard players remove {seat} 1"))
        g.help.append(when("mc_plot", i, message(f"Resident / 등록 필지 {i}")))
    g.f["leave"].extend(["scoreboard players set @s mc_plot 0", message("Roster cleared / 주민 등록 해제")])


def cycles(g):
    # A cycle counts occupied Overworld play time, not the server's wall clock.
    # Changing a season never wipes a build, a world, a player or an inventory.
    p = g.p
    limit = p["days"]*1200
    g.objective("mc_season")
    g.setup.extend(["scoreboard players set #season mc_clock 1", "scoreboard players set #elapsed mc_clock 0"])
    g.seconds.extend([
        f"execute if entity @a[gamemode={g.mode},distance=0..] run scoreboard players add #elapsed mc_clock 1",
        f"execute if score #elapsed mc_clock matches {limit}.. run function mcagent:new_cycle",
    ])
    g.f["new_cycle"].extend(["scoreboard players add #season mc_clock 1",
                             "scoreboard players set #elapsed mc_clock 0"])
    g.slow.append("execute unless score @s mc_season = #season mc_clock run function mcagent:season")
    action = g.f["season"]
    action.append("scoreboard players operation @s mc_season = #season mc_clock")
    g.help.append(message(f"Cycle / 주기 {p['days']} × 20 min"))
    if g.name == "growth_quarry":
        g.objective("mc_mined", "minecraft.mined:minecraft.stone")
        action.extend(["scoreboard players set @s mc_mined 0",
                       message(f"Mine stone / 돌 채광 목표 {p['quota']} × {p['stages']-1}")])
        g.init.append("scoreboard players set @s mc_mined 0")
        for i in range(p["stages"]):
            lo, hi = i*p["quota"], (i+1)*p["quota"]-1
            g.help.append(when("mc_mined", f"{lo}.."+(str(hi) if i+1 < p["stages"] else ""),
                               message(f"Quarry / 이동 가능한 광구 1..{i+1}")))
        return
    ranch = g.name == "seasonal_ranch"
    count = 4 if ranch else len(g.map["destinations"])
    g.setup.append("scoreboard players set #featured mc_clock 1")
    g.f["new_cycle"].extend(["scoreboard players add #featured mc_clock 1",
                             f"execute if score #featured mc_clock matches {count+1}.. "
                             "run scoreboard players set #featured mc_clock 1"])
    for i in range(count):
        test = f"execute if score #featured mc_clock matches {i+1} run "
        if ranch:
            action.append(test + give(("wheat", "carrot", "beetroot", "hay_block")[i], 8))
        else:
            tip = test + message(f"Featured / 추천  ·  /trigger mc_go set {i+1}")
            action.append(tip)
            g.help.append(tip)


def recovery(g):
    g.objective("mc_isle")
    g.objective("mc_rescue")
    g.init.append("scoreboard players set @s mc_isle 1")
    x, z = g.site["origin"]
    dx, dz = g.site["width"]-1, g.site["depth"]-1
    g.slow.append("execute if score @s mc_rescue matches 1.. run scoreboard players remove @s mc_rescue 1")
    g.player.append(f"execute unless score @s mc_rescue matches 1.. if entity @s[x={x},y=-64,z={z},"
                    f"dx={dx},dy=96,dz={dz}] run function mcagent:catch")
    g.f["catch"].extend(["effect give @s minecraft:slow_falling 6 0 true",
                         "scoreboard players set #saved mc_clock 0"])
    for i, point in enumerate(g.map["destinations"],1):
        g.f["catch"].append(f"execute if score @s mc_isle matches {i} positioned {xyz(point)} "
                            "if loaded ~ ~ ~ if block ~ ~-1 ~ minecraft:sea_lantern "
                            "if block ~ ~ ~ minecraft:air if block ~ ~1 ~ minecraft:air "
                            "store success score #saved mc_clock run " + teleport(point))
    # If the island is damaged, use the same checked landing path as manual travel.
    g.f["catch"].extend(["execute if score #saved mc_clock matches 0 run function mcagent:home",
                         "scoreboard players set @s mc_rescue 5"])


def waves(g, final_enemy=None):
    """Independent arenas, only live occupants start or advance a wave."""
    p = g.p
    require(final_enemy in (None, "adventurez:stone_golem", "adventurez:blackstone_golem",
                            "adventurez:blaze_guardian", "iceologermod:frost_emperor"), "unexpected final enemy")
    for i, (x,y,z) in enumerate(g.map["destinations"]):
        unit = f"mc_raid{i}"
        wave, rest, elapsed = [f"#{key}{i} mc_clock" for key in ("wave","rest","age")]
        players = occupants((x,y,z), g.mode, 25)
        foes = f"@e[type=minecraft:husk,tag={unit},distance=..42]"
        absent = f"unless entity {foes}"
        if final_enemy:
            boss = f"@e[type={final_enemy},tag={unit},distance=..42]"
            absent += f" unless entity {boss}"
        g.setup.extend([f"scoreboard players set {key} 0" for key in (wave,rest,elapsed)])
        g.seconds.append(f"execute positioned {xyz((x,y,z))} if entity {players} run function mcagent:arena/{i}")
        arena = g.f[f"arena/{i}"]
        arena.extend([f"scoreboard players add {elapsed} 1",
                      f"execute if score {rest} matches 1.. run scoreboard players remove {rest} 1"])
        clear = f"execute if score {rest} matches 0 {absent}"
        arena.append(f"{clear} if score {wave} matches {p['waves']} run function mcagent:win/{i}")
        if "minutes" in p:
            arena.append(f"execute if score {elapsed} matches {p['minutes']*60}.. run function mcagent:timeout/{i}")
            g.f[f"timeout/{i}"].extend([message("Time up / 시간 종료", players),
                                        f"kill {foes}",
                                        f"function mcagent:finish/{i}"])
            if final_enemy:
                g.f[f"timeout/{i}"].insert(2, f"kill {boss}")
        arena.append(f"{clear} if score {wave} matches ..{p['waves']-1} run function mcagent:spawn/{i}")
        spawn = g.f[f"spawn/{i}"]
        spawn.extend([f"scoreboard players add {wave} 1",f"scoreboard players set {rest} 6"])
        for j in range(p["waves"]):
            spawn.append(f"execute if score {wave} matches {j+1} run " +
                         message(f"Wave / 공격 {j+1}/{p['waves']}", players))
        prefix = "execute "
        if final_enemy:
            spawn.append(f"execute if score {wave} matches {p['waves']} positioned {xyz((x-18,y,z-18))} "
                         f"summon {final_enemy} run tag @s add {unit}")
            prefix += f"unless score {wave} matches {p['waves']} "
        for j in range(min(p["party"],8)):
            a, b = (18 if j%2 else -18), (18 if j%4<2 else -18)
            if j >= 4:
                a //= 2
            spawn.append(f"{prefix}positioned {xyz((x+a,y,z+b))} summon minecraft:husk run tag @s add {unit}")
        # Do not award a wave if the world rejected every summon.
        spawn.append(f"execute {absent} run scoreboard players remove {wave} 1")
        g.f[f"win/{i}"].extend([message("Cleared / 방어 성공", players), f"function mcagent:finish/{i}"])
        g.f[f"finish/{i}"].extend([f"scoreboard players set {wave} 0", f"scoreboard players set {rest} 10",
                                   f"scoreboard players set {elapsed} 0", teleport(HOME, players)])


def battles(g):
    """Timed, repeatable team rounds. No global border or player inventory rewrites."""
    p = g.p
    ring = g.name == "closing_ring"
    duration = 300 if ring else 60*p["minutes"]
    for key in ("mc_side","mc_match","mc_points","mc_seen"):
        g.objective(key)
    g.setup.extend(["scoreboard players set #round mc_clock 1", "scoreboard players set #left mc_clock 0",
                    "scoreboard objectives setdisplay sidebar mc_points"])
    g.init.append("scoreboard players set @s mc_side 0")
    # Reconcile session gaps before processing any new requests. Slots count
    # connected participants only. A reconnect never evicts their replacement.
    g.f["tick"][:0] = [
        "execute as @a[gamemode=adventure,scores={mc_side=1..}] at @s if dimension minecraft:overworld "
        "unless score @s mc_seen = #now mc_clock run function mcagent:depart",
        "scoreboard players add #now mc_clock 1",
        "scoreboard players operation @a[gamemode=adventure] mc_seen = #now mc_clock",
    ]
    g.help.append(message("Two teams start the round. / 두 팀 이상 참가하면 시작합니다."))
    g.player.append("execute if score @s mc_side matches 1.. unless score @s mc_match = #round mc_clock "
                    "run function mcagent:depart")
    g.f["depart"].extend(["team leave @s", "scoreboard players set @s mc_side 0", teleport(HOME)])
    g.f["home"].insert(0, "function mcagent:leave_team")
    g.f["leave_team"].append("execute if score @s mc_side matches 1.. run team leave @s")
    g.seconds.append(f"execute positioned {xyz(g.map['center'])} run function mcagent:round")
    active = g.f["round"]
    active.extend(["scoreboard players set #teams mc_clock 0", "scoreboard players set #holders mc_clock 0"])
    tick = g.f["contest"]
    end = g.f["finish"]
    end.append("scoreboard players set #best mc_clock 0")
    colours = ["red", "blue", "green", "dark_purple"]
    for i, point in enumerate(g.map["destinations"], 1):
        team = f"mc_s{i}"
        points = f"{colours[i-1].title()} mc_points"
        count = f"#size{i} mc_clock"
        players = f"@a[gamemode=adventure,team={team}]"
        g.setup.extend([f"team add {team}", f"team modify {team} color {colours[i-1]}",
                        f"team modify {team} friendlyFire false", f"scoreboard players set {count} 0"])
        g.f["go"].extend([
            f"execute store result score {count} if entity {players}",
            f"execute if score @s mc_go matches {i} if score @s mc_side matches 0 "
            f"if score #left mc_clock matches 0 if score {count} matches ..{p['team_size']-1} "
            f"run function mcagent:team/{i}",
            f"execute if score @s mc_go matches {i} if score @s mc_side matches {i} run " + teleport(point)])
        g.f[f"team/{i}"].extend([f"team join {team} @s", f"scoreboard players set @s mc_side {i}",
                                 "scoreboard players operation @s mc_match = #round mc_clock"])
        active.append(f"execute if entity {players} run scoreboard players add #teams mc_clock 1")
        g.f["start"].append(f"scoreboard players set {points} 0")
        if ring:
            for j in range(5):
                radius = p["diameter"]/2 + (4-j)*4
                phase = f"execute if score #left mc_clock matches {241-j*60}..{300-j*60}"
                prefix = f"@a[gamemode=adventure,team={team},distance="
                tick.append(f"{phase} if entity {prefix}..{radius}] run scoreboard players add {points} 1")
                tick.append(f"{phase} run effect give {prefix}{radius+0.01}..] minecraft:wither 2 1 true")
        else:
            here = f"if entity @a[gamemode=adventure,team={team},distance=..5]"
            active.append(f"execute {here} run scoreboard players add #holders mc_clock 1")
            tick.append(f"execute if score #holders mc_clock matches 1 {here} run scoreboard players add {points} 1")
        end.extend([f"scoreboard players operation #best mc_clock > {points}", f"scoreboard players set {count} 0"])
    g.f["leave_team"].append("scoreboard players set @s mc_side 0")
    active.extend(["execute if score #teams mc_clock matches 2.. if score #left mc_clock matches 0 "
                   "run function mcagent:start",
                   "execute if score #left mc_clock matches 1.. run function mcagent:contest"])
    g.f["start"].extend([f"scoreboard players set #left mc_clock {duration}",
                         message("Round started / 경기 시작", "@a")])
    tick.extend(["scoreboard players remove #left mc_clock 1",
                 "execute if score #teams mc_clock matches ..1 run scoreboard players set #left mc_clock 0",
                 "execute if score #left mc_clock matches 0 run function mcagent:finish"])
    for colour in colours[:p["teams"]]:
        end.append(f"execute if score {colour.title()} mc_points = #best mc_clock run " +
                   message("Top score / 최고 득점 " + colour, "@a"))
    end.extend(["scoreboard players add #round mc_clock 1",
                "execute as @a[scores={mc_side=1..}] at @s if dimension minecraft:overworld "
                "run function mcagent:depart"])


def assemble(spec, final_enemy=None):
    """Start a fresh function graph. Never mutate the cached Vanilla pack."""
    catalog.validate(spec)
    name = spec["preset"]
    require(name in catalog.SCENARIOS, "unknown gameplay preset")
    major, pack = questpack.metadata(resolve(spec["minecraft_version"]), catalog.PRESETS[name]["name"])
    g = Game(spec)
    if name == "frontier":
        r = g.p["safe_radius"]
        g.slow.append(f"execute if entity @s[x={-r},y=-64,z={-r},dx={2*r-1},dy=383,dz={2*r-1}] "
                      "run effect give @s minecraft:resistance 3 2 true")
    else:
        transfers(g)
        if g.mode == "survival":
            guarded_transfers(g)
        progression(g)
        if name in scenarios.SKY:
            recovery(g)
        if name in ("drop_course", "parkour_chain"):
            courses(g)
        if "members" in g.p:
            residents(g)
        if "days" in g.p:
            cycles(g)
        if name in scenarios.WAVES:
            waves(g, final_enemy)
        if name in scenarios.BATTLES:
            battles(g)
    return g, major, pack


@lru_cache(maxsize=16)
def _render(raw):
    g, major, pack = assemble(json.loads(raw))
    return tuple(g.finish(major, pack).items())


def files(profile, spec):
    require(profile == resolve(spec["minecraft_version"]), "mismatched gameplay pack version")
    return dict(_render(encode(spec)))
