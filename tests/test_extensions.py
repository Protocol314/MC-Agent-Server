"""Offline checks for the provider matrix, generated settings and playable integration hooks."""
import json
from pathlib import Path
import tempfile
import tomllib
import unittest

from mcagent import catalog, gamepack, opsdesign, profiles, scenarios, versions
from mcagent.extensions import config, gameplay, plugins, recipes, storage
from mcagent.world import writer
from tools.check_plan import ROOT


def example(name, game="26.3", **controls):
    source = opsdesign.design(name, game)
    source["parameters"].update(controls)
    return scenarios.from_design(source)


def settings(name, game="26.3", **controls):
    spec = example(name, game, **controls)
    versions = recipes.components(name, game)
    assert not versions["blockers"]
    return config.render(spec, versions, config.topology(spec, 25565))


def functions(spec):
    return {k.split("mcagent/")[1].split("/", 1)[1][:-11]: v.decode()
            for k, v in gameplay.files(spec).items() if k.endswith(".mcfunction")}


class RecipeTests(unittest.TestCase):
    def test_closed_matrix(self):
        index = recipes.listing()
        self.assertEqual(set(index["scenarios"]), catalog.SCENARIOS)
        self.assertEqual(set(index["names"]), set(recipes.PROJECTS))
        counts = [0, 0, 0]
        for name, row in index["scenarios"].items():
            self.assertTrue({"1.20.1", "26.3"}.issubset(row["stable"]))
            for version in versions.RELEASES:
                with self.subTest(name=name, version=version):
                    selected = recipes.components(name, version)
                    status = 2 if selected["blockers"] else int(selected["preview"])
                    counts[status] += 1
                    self.assertEqual(status == 0, version in row["stable"])
                    self.assertEqual(status == 1, version in row["preview"])
                    if status == 2:
                        self.assertNotIn(version, row["components"])
                        continue
                    self.assertEqual(row["components"][version], [p["project"] for p in selected["projects"]])
                    ids = {p["project_id"] for p in selected["projects"]}
                    for p in selected["projects"]:
                        self.assertIn(version, p["games"])
                        self.assertLessEqual(p.get("entry_java", 0), selected["server_java"])
                        self.assertTrue(set(p["requires"]) <= ids | ({"3NCrJdj3"} if p["project"]=="techreborn" else set()))
                    if selected["platform"] != "modpack":
                        self.assertEqual(selected["servers"][0]["version"], version)
                        self.assertEqual(index["paper"][version]["java"], selected["server_java"])
        self.assertEqual(counts, [355, 84, 209])

    def test_every_design_and_map_can_render_without_changing_vanilla(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in recipes.RECIPES:
            design = directory / (name+".review.json")
            design.write_text(json.dumps(opsdesign.design(name)), encoding="utf-8")
            for version in ("1.20.1", "26.3"):
                with self.subTest(name=name, version=version):
                    spec, recipe, source = recipes.source(design, version)
                    self.assertEqual(source["format"], "design")
                    self.assertEqual(spec, recipes.source(ROOT / "examples" / (name+".json"), version)[0])
                    profile = versions.resolve(version)
                    self.assertEqual(recipe, opsdesign.design(name, version))
                    original = gamepack.files(profile, spec)
                    data = gameplay.files(spec)
                    self.assertNotEqual(data, original)
                    self.assertEqual(gamepack.files(profile, spec), original)
                    files, edits = settings(name, version)
                    self.assertFalse(any("eula.txt" in k for k in files))
                    props = [k for k in files if k.endswith("server.properties")]
                    self.assertEqual(len(props), spec["options"].get("worlds", 1))
                    for path in props:
                        value = files[path].decode()
                        for key in ["server-ip=127.0.0.1", "white-list=true", "enforce-whitelist=true",
                                    "enable-rcon=false", "enable-query=false", "management-server-enabled=false"]:
                            self.assertIn(key+"\n", value)
                        self.assertNotIn("rcon.password", value)
                        self.assertIn("online-mode=" + ("false" if len(props)>1 else "true") + "\n", value)
                        prefix = path.split("/")[0] + "/world/datapacks/" + profiles.PACK + "/"
                        self.assertEqual({k[len(prefix):]:v for k,v in files.items() if k.startswith(prefix)},
                                         gameplay.files(spec, path.split("/")[0]))

    def test_market_prices_claims_and_config_keys(self):
        files, edits = settings("market_district", shops=7)
        values = edits["plugins/QuickShop-Hikari/config.yml"]["values"]
        self.assertEqual(values["limits.default"], 7)
        self.assertTrue(values["limits.use"])
        self.assertFalse(values["database.mysql"] or values["auto-report-errors"])
        self.assertEqual(edits["plugins/Essentials/config.yml"]["values"]["min-money"], 0)
        self.assertIn(b"quickshop.create.sell: true", files["server/permissions.yml"])
        self.assertNotIn(b"admin", files["server/permissions.yml"])
        self.assertIn(b"salmon: 8.0", settings("fishing_isles")[0]["server/plugins/Essentials/worth.yml"])
        farm = settings("growing_farm", width=63)[0]["server/plugins/GriefPreventionData/config.yml"]
        self.assertIn(b"InitialBlocks: 3969", farm)
        self.assertIn(b"ClaimBlocksPurchaseCost: 1", farm)
        changes = {"limits.default": 4, "limits.use": True}
        self.assertEqual(plugins.configure(b"limits:\r\n  default: 10\r\n  use: false\nother: 5", changes),
                         b"limits:\n  default: 4\n  use: true\nother: 5\n")
        for raw in (b"other: true", b"limits:\n  default: 0\n  default: 1\n  use: true"):
            with self.assertRaises(ValueError):
                plugins.configure(raw, changes)

    def test_guarded_site_ore_grants_and_records(self):
        spec = example("canal_puzzle")
        spec["build_areas"][0]["origin"] = [256, 128]
        files, _ = config.render(spec, recipes.components("canal_puzzle", "26.3"), config.topology(spec, 33445))
        self.assertIn(b"{x: 256, y: -64, z: 128}", files["server/plugins/WorldGuard/worlds/world/regions.yml"])
        miner = settings("layer_mine", ore=11)[0]["server/plugins/Veinminer/settings.json"]
        self.assertEqual(json.loads(miner)["maxChain"], 22)
        self.assertIn("give @s minecraft:emerald 1", functions(example("trade_route", goals=8))["step/7"])
        prizes = functions(example("capture", teams=4))["finish"]
        self.assertEqual(prizes.count("minecraft:emerald"), 4)
        self.assertLess(prizes.rindex("minecraft:emerald"), prizes.index("mcagent:depart"))
        self.assertIn("if score #best mc_clock matches 1..", prizes)
        self.assertIn("mc_record > @s mc_step", functions(example("drop_course"))["land/0"])
        self.assertIn("mc_record > @s mc_time", functions(example("parkour_chain", goals=9))["step/8"])
        self.assertIn("animal_feeding_trough:feeding_trough", functions(example("seasonal_ranch"))["welcome"])
        self.assertIn("techreborn:tin_ingot", functions(example("tiered_isle"))["step/0"])
        quarry = functions(example("growth_quarry", quota=123))
        self.assertIn("mc_mined matches 246..", quarry["per_second"])
        self.assertIn("mc_tier 0", quarry["season"])
        for game, count in (("1.20.1", 1), ("26.3", 3)):
            border = functions(example("frontier", game, border=7777))["setup"]
            self.assertEqual(border.count("worldborder set 7777"), count)

    def test_final_wave_is_one_versioned_enemy_per_arena(self):
        for name in scenarios.WAVES:
            for game in recipes.listing()["scenarios"][name]["stable"]:
                spec = example(name, game, waves=4)
                scripts = functions(spec)
                enemy = gameplay.final_enemy(name, game)
                if name == "guardian_raid":
                    self.assertEqual(enemy, "adventurez:stone_golem" if game=="1.20" else "adventurez:blackstone_golem")
                else:
                    self.assertIn("kill @e[type=adventurez:blaze_guardian,tag=mc_raid0,distance=..42]", scripts["timeout/0"])
                    self.assertIn("minecraft:arrow 32", scripts["welcome"])
                for i in range(spec["options"].get("instances", 1)):
                    wave = scripts[f"spawn/{i}"]
                    self.assertEqual(wave.count("summon "+enemy), 1)
                    self.assertIn(f"if score #wave{i} mc_clock matches 4 positioned", wave)
                    self.assertIn(f"unless score #wave{i} mc_clock matches 4 positioned", wave)
                    selector = f"unless entity @e[type={enemy},tag=mc_raid{i},distance=..42]"
                    self.assertIn(selector + " run scoreboard players remove", wave)
                    self.assertIn(selector + f" if score #wave{i} mc_clock matches 4 run function mcagent:win/{i}",
                                  scripts[f"arena/{i}"])
        with self.assertRaises(ValueError):
            gamepack.assemble(example("guardian_raid"), "minecraft:husk run kill @a")

    def test_proxy_routes_and_port_limits(self):
        for name, prefix in (("build_hub","resource"),("season_network","camp"),("adventure_region","expedition")):
            files, _ = settings(name, "1.20.1", worlds=4)
            proxy = tomllib.loads(files["proxy/velocity.toml"].decode())
            names = ["home", prefix+"2", prefix+"3", prefix+"4"]
            self.assertEqual(proxy["servers"]["try"], names)
            self.assertEqual(proxy["servers"][names[-1]], "127.0.0.1:25569")
            self.assertTrue(proxy["online-mode"])
            self.assertEqual(proxy["player-info-forwarding-mode"], "modern")
            self.assertFalse(proxy["advanced"]["bungee-plugin-message-channel"])
            self.assertFalse(proxy["enable-player-address-logging"])
            self.assertFalse(proxy["metrics"]["enabled"] or proxy["query"]["enabled"])
            budget = config.process_budget("velocity", config.topology(example(name, worlds=4), 25565))
            self.assertEqual(budget["maximum_heap_mib"], 4*4096 + 1024)
            self.assertFalse(budget["ports_checked"] or budget["memory_checked"])
            game = functions(example(name, worlds=4))
            self.assertIn(prefix+"4", game["guide"])
            if name != "adventure_region":
                self.assertIn("/server "+prefix+"2", game["gate"])
                self.assertNotIn("mcagent:queue", game["gate"])
                for node in names:
                    gate = next(v.decode() for k,v in files.items()
                                if k.startswith(node + "/") and k.endswith("/gate.mcfunction"))
                    self.assertNotIn(f'"/server {node}"', gate)
        for port in (80, True, 65536, 65535, 65533):
            with self.assertRaises(ValueError):
                config.topology(example("build_hub"), port)

    def test_real_region_encoder_stays_in_memory(self):
        self.assertEqual(list(storage.regions(example("frontier"))), [])
        for game, prefix in (("1.20.1", "world/region/"), ("26.3", "world/dimensions/minecraft/overworld/region/")):
            spec = example("drop_course", game, goals=1)
            path, raw = next(storage.regions(spec))
            self.assertTrue(path.startswith(prefix))
            self.assertTrue(writer.parse(raw))
            self.assertTrue(all(value[1].startswith(b"\x02") for value in writer.parse(raw).values()))
