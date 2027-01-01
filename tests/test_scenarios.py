"""In-memory release, geometry, progression and installation boundaries."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mcagent import border, catalog, deploy, gamepack, opsdesign, profiles, questpack, scenarios
from mcagent.__main__ import arguments, main
from mcagent.versions import RELEASES, city_release
from mcagent.world import generator, space
from mcagent.world.layout import compile_layout
from mcagent.world.structures import INDEX
from mcagent.world.terrain import FLAT


PRE_PROMOTION = {
    "city": "850eaa5d8498ea60d39efa172f97bc8e3c1a27c7791dba28c803f3ad1c0e3a0e",
    "village": "4510efc50112e9261ea6a3289e9766dc7cabc59d07b866ca90f2fca9aa400e9c",
    "survival": "0d7410faf2b9ca9e96ac02a681dff25fc93254a91e24695063a28624c55a4cc5",
    "quest": "023466fc978bf1261790b64088a7366dcb5b637cfadd537314fe7a1ae98ac5b2",
    "farmstead": "93605ffd541d336fcb8cc7ec27e00de92df27fda94bb79f4e2c78ece0e956d3c",
    "harbor": "448e7839f7f8b884d1de13391051b3edb6dd8e3466182609b4a17212a93a41db",
    "three_centers": "0fd5d86ef53699aae7832dff51bd0abb7308c21a2de0f3acd5283eea718ec828",
    "hillside": "e4ca51cb4f2b767ec03bcdd4b50d46bfed967357c4860d93179db61f49289d5a",
    "wild_no_structures": "8b2a2e1bfb76e631c85352ccb4103e1f4b6230b5b88300104da121ec6bd66d0a",
    "forked_trail": "c7e1797fae27acc1d1f02347a51938b5eb7c912c15a1c469f08bd00f0ef64da6",
    "courtyard_maze": "494ce3c2c9e123b6e05fd433a467beafaffec7f5ade2318a3e6854ec728be77a",
    "roof_walk": "5bcf316f98513c7ebb3b71c20ef3066be1501d66193dcfe5c93ce81ae1c34d03",
}


def column(layout, x, z):
    return layout.columns(x//16,z//16)[z%16*16+x%16]


def commands(name):
    spec = catalog.template(name)
    return "\n".join(v.decode() for k,v in gamepack.files(city_release(spec),spec).items()
                     if k.endswith(".mcfunction"))


class Scenarios(unittest.TestCase):
    def test_existing_approval_and_resume_pins_unchanged(self):
        for name, fingerprint in PRE_PROMOTION.items():
            self.assertEqual(catalog.approval(catalog.template(name)), fingerprint, name)

    def test_every_derivative_is_distinct_from_its_review_and_keeps_controls(self):
        self.assertEqual(catalog.SCENARIOS, opsdesign.CARDS.keys())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"design.review.json"
            for name in sorted(catalog.SCENARIOS):
                with self.subTest(name=name):
                    design = opsdesign.design(name)
                    report = opsdesign.review(design)
                    spec = scenarios.from_design(design)
                    self.assertEqual(spec, catalog.template(name))
                    self.assertNotEqual(catalog.approval(spec), report["design_sha256"])
                    path.write_text(json.dumps(design))
                    with self.assertRaises(ValueError):
                        generator.specification(path)
                    with redirect_stdout(io.StringIO()) as out:
                        self.assertEqual(main(["catalog","--from-design",str(path)]), 0)
                    self.assertEqual(json.loads(out.getvalue()), spec)
                    target = path.parent / (name+".json")
                    self.assertEqual(main(["catalog","--from-design",str(path),"--output",str(target)]),0)
                    self.assertEqual(generator.specification(target),spec)
                    with redirect_stdout(io.StringIO()):
                        with self.assertRaises(FileExistsError):
                            from mcagent.__main__ import run
                            run(arguments(["catalog","city","--output",str(target)]))
                    self.assertEqual(generator.specification(target),spec)
                    args = arguments(["deploy","fixture","--accept-eula","--approve",report["design_sha256"]])
                    with self.assertRaisesRegex(ValueError, "review --dry-run"):
                        deploy.deploy(path.parent, spec, args)
                    args.approve, args.accept_eula = catalog.approval(spec), False
                    with self.assertRaisesRegex(ValueError, "accept-eula"):
                        deploy.deploy(path.parent,spec,args)
                    for k, (lo, _, hi) in opsdesign.CARDS[name]["controls"].items():
                        changed = {**design, "minecraft_version":"1.20.1",
                                   "parameters":dict(design["parameters"],**{k:hi})}
                        result = scenarios.from_design(changed)
                        self.assertEqual(result["minecraft_version"], "1.20.1")
                        self.assertEqual(result["play_border"]["side_blocks"] if k == "border" else
                                         result["options"][k], hi)
                        for bad in (lo-1, hi+1, True, "2\nop", 2.5):
                            changed["parameters"][k] = bad
                            with self.assertRaises(ValueError):
                                scenarios.from_design(changed)

    def test_reject_invalid_combinations_early(self):
        for name, values, error in (("layer_mine",{"layers":12,"depth":24},"descent"),
                                    ("market_district",{"shops":10,"width":9},"stall"),
                                    ("coop_isles",{"islands":32,"spacing":2048},"capacity")):
            review = opsdesign.design(name)
            review["parameters"].update(values)
            spec = scenarios.from_design(review)
            result = generator.design(spec)
            self.assertIn(error, " ".join(result["blockers"]))
            self.assertNotIn("quest_pack", result)
        flat = catalog.template("parkour_chain")
        for updates in ({"protected_chunks":[[2,0,4,2]]},
                        {"build_areas":[dict(flat["build_areas"][0],width=10)]},
                        {"build_areas":[dict(flat["build_areas"][0],origin=[-16,0])],"protected_chunks":[]}):
            self.assertTrue(catalog.blockers(dict(flat,**updates)))
        for name in catalog.SCENARIOS:
            spec = catalog.template(name)
            for changes in ({"command": "say test"}, {"options": dict(spec["options"],cmd="say")},
                            {"operations_format": 1}, {"review_only": True}, {"options": {}}):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    catalog.validate(dict(spec, **changes))
            with patch.dict(catalog.PRESETS[name], stage="unknown"):
                self.assertTrue(catalog.blockers(spec))

    def test_all_pack_versions_are_bounded_and_self_contained(self):
        for name in sorted(catalog.SCENARIOS):
            sample = catalog.template(name)
            for version, profile in RELEASES.items():
                spec = dict(sample, minecraft_version=version)
                pack = gamepack.files(profile,spec)
                major = questpack._FORMATS[version][0]
                folder = "function" if major >= 48 else "functions"
                header = json.loads(pack["pack.mcmeta"])["pack"]
                self.assertEqual(major, header.get("pack_format") or header["min_format"][0])
                for tag in ("load","tick"):
                    root = f"data/minecraft/tags/{folder}/{tag}.json"
                    self.assertEqual(json.loads(pack[root])["values"], ["mcagent:"+tag])
                    self.assertIn(f"data/mcagent/{folder}/{tag}.mcfunction",pack)
            script = commands(name)
            self.assertNotRegex(script, r"(?m)(?:^| run )(?:op|deop|ban|kick|stop|fill|setblock|worldborder) ")
            for line in script.splitlines():
                if "kill " in line:
                    self.assertEqual(name, "coop_defense")
                    self.assertEqual(line, "kill @e[type=minecraft:husk,tag=mc_raid0,distance=..42]")
            self.assertIn("storage mcagent:game pulse",script)
            self.assertIn("if dimension minecraft:overworld",script)
            spec = catalog.template(name)
            files = profiles.preview_pack(spec,city_release(spec))
            review = profiles.description(spec, city_release(spec))["gameplay"]
            self.assertIn("/trigger mc_hint", review["triggers"])
            self.assertEqual("/trigger mc_go" in review["triggers"], name != "frontier")
            self.assertEqual(review["temporary_load_ticks"], 60 if catalog.kind(spec) == "settlement" else 0)
            approval = catalog.approval(spec)
            with patch.object(gamepack,"files",return_value={**files,"pack.mcmeta":b"changed"}):
                self.assertNotEqual(approval,catalog.approval(spec))
            altered = {**spec,"options":dict(spec["options"],player="@a")}
            with self.assertRaises(ValueError):
                gamepack.files(city_release(spec),altered)

    def test_actual_crossings_entrances_and_markers(self):
        for name in sorted(catalog.SCENARIOS - {"frontier"}):
            with self.subTest(name=name):
                spec = catalog.template(name)
                layout = compile_layout(spec)
                self.assertEqual(generator.crossing_block(spec), "grass_block")
                self.assertEqual(column(layout,0,0),FLAT)
                self.assertEqual(column(layout,36,0)[-1], INDEX["sea_lantern"])
                self.assertTrue(layout.landmarks and layout.walk_steps)
                self.assertEqual([m["entrance"] for m in layout.landmarks],
                                 [list(p) for p in layout.game["destinations"]])
                self.assertEqual(len(set(layout.game["steps"])), len(layout.game["steps"]))
                for i,(x,y,z) in enumerate(layout.game["steps"]):
                    block = "orange_wool" if name == "canal_puzzle" and i%2 else "yellow_wool"
                    self.assertEqual(column(layout,x,z)[y+63], INDEX[block])
                for x,y,z in layout.game["destinations"]:
                    col = column(layout,x,z)
                    self.assertNotIn(col[y+63],(0,INDEX["water"]))
                    self.assertFalse(any(col[y+64:y+66]))
                for profile in RELEASES:
                    x,_,z = layout.game["destinations"][0]
                    generator.build((dict(spec,minecraft_version=profile), x//16, z//16))

    def test_water_seams_and_all_default_chunk_round_trips(self):
        for name in sorted(catalog.SCENARIOS-{"frontier"}):
            spec = catalog.template(name)
            seen = set()
            for _, coords in space.scope(spec).items():
                for cx,cz in coords:
                    self.assertNotIn((cx,cz), seen)
                    seen.add((cx,cz))
                    generator.build((spec,cx,cz))
            self.assertEqual(len(seen), space.scope(spec).summary()["chunks"])

    def test_raised_water_tunnels_jumps_and_ores_are_physical(self):
        for name in scenarios.SKY:
            layout = compile_layout(catalog.template(name))
            for x,y,z in layout.game["destinations"]:
                self.assertEqual(column(layout,x,z)[1:y+60], bytes(y+59))
                self.assertEqual(column(layout,x,z)[-1],INDEX["sea_lantern"])
        canal = compile_layout(catalog.template("canal_puzzle"))
        for x,y,z in canal.game["steps"]:
            col = column(canal,x,z)
            self.assertEqual(col[-1],INDEX["grass_block"])
            self.assertEqual(col[y+64:y+68],bytes(4))
        drop = compile_layout(catalog.template("drop_course"))
        for x,_,z in drop.game["pools"]:
            self.assertEqual(column(drop,x,z)[-4:],bytes([INDEX["water"]])*4)
        parkour = compile_layout(catalog.template("parkour_chain"))
        a,y,z = parkour.game["destinations"][0]
        for x,h,b in parkour.game["steps"]:
            self.assertEqual((h,b),(y,z))
            self.assertEqual(x-a,7)
            self.assertTrue(all(column(parkour,i,z)==FLAT for i in range(a+3,x-2)))
            a=x
        for name in ("layer_mine","growth_quarry","resource_cycle"):
            mine = compile_layout(catalog.template(name))
            for m in mine.landmarks:
                x,z,u,v = m["bounds"]
                ore = bytes([INDEX[m["ore"]]])
                chunks = {(a,b):mine.columns(a,b) for a in range(x//16,(u-1)//16+1)
                          for b in range(z//16,(v-1)//16+1)}
                actual = sum(chunks[i//16,j//16][16*(j%16)+i%16].count(ore)
                             for i in range(x,u) for j in range(z,v))
                self.assertEqual(actual, m["ore_blocks"])

    def test_distinct_gameplay_configuration_and_commands(self):
        for n, proof in {
            "fishing_isles":"minecraft:fishing_rod", "frontier":"minecraft:resistance",
            "trade_route":"mc_side2", "canal_puzzle":"minecraft:orange_wool",
            "guardian_raid":"mc_raid2", "coop_defense":"mcagent:timeout",
            "growing_farm":"minecraft:iron_hoe", "seasonal_ranch":"minecraft:cow_spawn_egg",
            "parkour_chain":"mc_time", "drop_course":"deathCount",
            "commons":"#lot16", "town_alliance":"#lot64", "market_district":"minecraft:crafting_table",
            "growth_quarry":"minecraft.mined:minecraft.stone", "capture":"#holders",
            "closing_ring":"minecraft:wither", "adventure_region":"mcagent:step/15",
        }.items():
            self.assertIn(proof,commands(n))
        for n in scenarios.SKY:
            self.assertIn("mcagent:catch",commands(n))
        for n in ("season_network","resource_cycle","build_hub"):
            self.assertIn("#featured",commands(n))
        for n in scenarios.WAVES:
            spec = catalog.template(n)
            self.assertEqual(profiles.properties(profiles.identity(spec))["difficulty"], "normal")
            with self.assertRaises(ValueError):
                catalog.validate(dict(spec,difficulty="peaceful"))

    def test_hairpin_preserves_mandatory_route_and_optional_markers(self):
        review = opsdesign.design("trade_route")
        review["parameters"].update(span=523,goals=13,optional=12)
        site = compile_layout(scenarios.from_design(review))
        for group, block in (("steps","yellow_wool"), ("optional","blue_wool")):
            for x,_,z in site.game[group]:
                self.assertEqual(column(site,x,z)[-1],INDEX[block])

    def test_gates_descent_corners_disconnects_and_timeouts(self):
        script = commands("drop_course")
        self.assertIn("store success score @s mc_flight run teleport",script)
        self.assertIn("if score @s mc_flight matches 1 if entity @s[",script)
        self.assertIn("if score @s mc_flight matches 2 if block ~ ~ ~ minecraft:water",script)
        self.assertIn("unless block ~ ~-1 ~ minecraft:air",script)
        for key in scenarios.WAVES:
            spec = catalog.template(key)
            for gate in compile_layout(spec).game["destinations"]:
                selector = gamepack.occupants(gate,"adventure",25)
                self.assertIn("dx=50,dy=383,dz=50",selector)
                self.assertGreaterEqual(commands(key).count(selector),4)
        for name in scenarios.BATTLES:
            match = commands(name)
            self.assertIn("store result score #size1 mc_clock if entity @a[gamemode=adventure,team=mc_s1]",match)
            self.assertIn("unless score @s mc_seen = #now mc_clock run function mcagent:depart",match)
            self.assertNotIn("players add #size1",match)
        for name in ("build_hub","season_network"):
            self.assertIn("run function mcagent:gate",commands(name))
        for name in scenarios.SKY:
            text = commands(name)
            self.assertIn("if loaded ~ ~ ~ if block ~ ~-1 ~ minecraft:sea_lantern",text)
            self.assertIn("if block ~ ~1 ~ minecraft:air run function mcagent:arrive",text)
            self.assertIn("unless loaded ~ ~ ~ store success score #own mc_clock run forceload add",text)
            self.assertIn("if score #own mc_clock matches 1 store success score #removed mc_clock run forceload remove",text)
            self.assertIn("unless score #removed mc_clock matches 1 run function mcagent:hold",text)
            self.assertIn("unless score #busy mc_clock matches -1 store result storage", text)
            self.assertIn("if score #saved mc_clock matches 0 run function mcagent:home",text)
            self.assertNotIn(gamepack.teleport(gamepack.HOME),text)
            self.assertIn("if score #wait mc_clock matches ..0 run function mcagent:release",text)

    def test_only_bounded_border_profiles_expand_the_existing_pilot(self):
        for name in scenarios.BORDERS:
            for version, profile in RELEASES.items():
                spec = dict(catalog.template(name),minecraft_version=version)
                self.assertTrue(border.supported(spec))
                with patch("mcagent.server.client") as factory:
                    command = factory.return_value.__enter__.return_value.command
                    width = spec["play_border"]["side_blocks"]
                    repeats = 3 if profile.has_dimension_borders else 1
                    command.side_effect = ["Nothing changed. The world border is already centered there",
                                           "World border is currently 59999968 blocks wide","ok",
                                           f"World border is currently {width} blocks wide"]*repeats
                    result = border.observe(None, profile, spec["play_border"], initialize=True, preset=name)
                    self.assertEqual(result["observed_side_blocks"],width)
                    self.assertEqual(command.call_count, 4*repeats)
        with self.assertRaises(ValueError):
            border.observe(None,city_release(spec),{"center":[0,0],"side_blocks":True},preset=name)
