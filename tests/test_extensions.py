"""Offline checks for the provider matrix, generated settings and playable integration hooks."""
import io
import json
from pathlib import Path
import tempfile
import tomllib
import unittest

from mcagent import catalog, gamepack, opsdesign, opsmatrix, profiles, scenarios, versions
from mcagent.extensions import artifacts, config, fabricmods, gameplay, plugins, recipes, storage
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


def functions(spec, setup="original"):
    return {k.split("mcagent/")[1].split("/", 1)[1][:-11]: v.decode()
            for k, v in gameplay.files(spec, setup=setup).items() if k.endswith(".mcfunction")}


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


class FabricReleaseTests(unittest.TestCase):
    def test_all_target_versions_and_explicit_provider_families(self):
        index = recipes.listing()["scenarios"]
        self.assertEqual(len(recipes.BY_ID), len(recipes.PROJECTS))
        self.assertEqual(recipes.FABRIC_GAMES, ("26.4", "26.4.1"))
        for version, trials in (("26.4", 13), ("26.4.1", 12)):
            blocked, preview, clients = [], [], set()
            for name, row in index.items():
                if version in row["preview"]:
                    preview.append(name)
                elif version not in row["stable"]:
                    blocked.append(name)
                choice = recipes.components(name, version, "fabric")
                self.assertEqual(choice["backend"], "fabric")
                self.assertEqual(choice["server_java"], 25)
                self.assertFalse(choice["blockers"] or choice["preview"])
                self.assertEqual([s["name"] for s in choice["servers"]],
                                 ["velocity"] if row["platform"] == "velocity" else [])
                self.assertTrue(all(s["channel"] == "STABLE" for s in choice["servers"]))
                public = row["fabric"][version]
                self.assertEqual(public["components"], [p["project"] for p in choice["projects"]])
                self.assertEqual(public["included"], choice["included"])
                self.assertEqual(public["client_pack"], choice["client_pack"])
                self.assertIn("fabric-api", public["components"])
                if choice["client_pack"]:
                    clients.add(name)
                for artifact in choice["projects"]:
                    self.assertIn(version, artifact["games"])
                    self.assertEqual(recipes.PROJECTS[artifact["project"]]["platform"], "fabric")
                    self.assertNotIn("plugin", artifact)
            self.assertEqual((len(blocked), len(preview)), (9, trials))
            self.assertEqual(clients, {"tiered_isle", "growth_quarry", "guardian_raid", "coop_defense"}
                             | ({"seasonal_ranch"} if version == "26.4.1" else set()))

    def test_only_movement_release_profiles_include_local_permissions(self):
        movement = {"drop_course", "parkour_chain", "closing_ring"}
        for game in recipes.FABRIC_GAMES:
            for name in recipes.RECIPES:
                original = recipes.components(name, game)
                self.assertNotIn("luckperms", {p["project"] for p in original["projects"]})
                profile = recipes.components(name, game, "fabric")
                projects = {p["project"]: p for p in profile["projects"]}
                self.assertEqual("luckperms" in projects, name in movement)
                if name not in movement:
                    continue
                self.assertFalse(profile["client_pack"])
                self.assertEqual(projects["luckperms"]["id"], "gErlpuEF")
                self.assertEqual(projects["grimac-fabric"]["id"], "EL2HfjI0")
                files, _ = fabricmods.settings(example(name, game), projects)
                settings = json.loads(files["config/luckperms/luckperms.conf"])
                self.assertEqual(settings["storage-method"], "h2")
                self.assertEqual(settings["messaging-service"], "none")
                self.assertFalse(settings["auto-op"] or settings["debug-logins"] or settings["auto-push-updates"])
                self.assertEqual(settings["disable-luckperms-commands"], {"players": True, "console": False})
                with self.assertRaisesRegex(ValueError, "permissions provider"):
                    fabricmods.settings(example(name, game), set(projects) - {"luckperms"})

    def test_required_adapters_must_be_unambiguous_and_belong_to_the_pinned_parent(self):
        profile = recipes.components("drop_course", "26.4", "fabric")
        embedded = {p["project"]: p for p in profile["projects"] if "required_embedded" in p}
        api = next(p for p in profile["projects"] if p["project"] == "fabric-api")
        with self.assertRaisesRegex(ValueError, "missing approved Fabric mod file"):
            artifacts.verify_fabric_ids([api], [{"file": "another.jar!" + api["filename"], "id": "fabric-api"}])
        self.assertEqual(set(embedded), {"grimac-fabric", "luckperms"})
        self.assertEqual(embedded["luckperms"]["required_embedded"], {"fabric-permissions-api-v0": "0.7.2"})
        self.assertIn("grimac-fabric-mc264", embedded["grimac-fabric"]["required_embedded"])
        self.assertIn("packetevents-fabric-mc264", embedded["grimac-fabric"]["required_embedded"])
        for project in embedded.values():
            root = {"file": project["filename"], "id": project["mod_id"]}
            providers = [{"file": root["file"] + "!" + name + ".jar", "id": name, "version": version}
                         for name, version in project["required_embedded"].items()]
            artifacts.verify_fabric_ids([project], [root, *providers])
            for change in ({"id": "missing"}, {"version": None}, {"version": "other"},
                           {"file": "another.jar!lib.jar"}, {"file": "direct.jar"}):
                with self.assertRaisesRegex(ValueError, "embedded provider"):
                    artifacts.verify_fabric_ids([project], [root, {**providers[0], **change}, *providers[1:]])

    def test_sales_have_constant_beneficiary_amounts_inventory_and_hold(self):
        for name, prices in plugins.PRICES.items():
            scripts = functions(example(name, "26.4"), "fabric")
            for index, price in enumerate(prices.values(), 1):
                sale = scripts[f"sell/{index}"]
                self.assertIn(f"mc_sell matches {index} if score @s mc_due matches 0", scripts["sell"])
                self.assertIn(f"if score @s mc_wait matches 0 run function mcagent:sell/{index}", scripts["sell"])
                self.assertIn(f"mc_due {index}", sale)
                self.assertIn("[!minecraft:custom_name,!minecraft:custom_data] 1", sale)
                self.assertIn("if score @s mc_sold matches 1 store result score @s mc_paid "
                              f"run eco give @s[type=minecraft:player] {price}", sale)
                self.assertLess(sale.index("mc_sold 0"), sale.index("clear @s"))
                self.assertLess(sale.index("clear @s"), sale.index("eco give"))
                self.assertIn("mc_paid matches 1.. run scoreboard players set @s mc_due 0", sale)
                self.assertIn("Sale on hold", sale)
                self.assertEqual(sale.count("eco give"), 1)
        self.assertNotIn("sell", functions(example("fishing_isles")))

    def test_config_follows_edited_bounds_and_settings(self):
        def render(spec):
            row = recipes.components(spec["preset"], spec["minecraft_version"], "fabric")
            return config.render(spec, row, config.topology(spec, 25565))

        canal = example("canal_puzzle", "26.4")
        site = canal["build_areas"][0]
        site["origin"] = [-256, 96]
        files, _ = render(canal)
        region = files["server/" + fabricmods.GP + "ClaimData/1.yml"].decode()
        self.assertIn("world;-256;-64;96", region)
        self.assertIn(f"world;{site['width']-257};319;{site['depth']+95}", region)
        self.assertIn("Owner: ''", region)
        self.assertIn("Explosives Allowed: false", region)
        self.assertNotIn("golden_shovel", functions(canal, "fabric")["welcome"])
        _, farm = render(example("growing_farm", "26.4.1", width=63))
        self.assertEqual(farm["config/claimmod/config.yml"]["values"]["starting_claim_blocks"], 3969)
        self.assertEqual(farm["config/claimmod/config.yml"]["values"]["buy_blocks.price_per_block"], 1)
        _, market = render(example("market_district", "26.4", shops=7))
        self.assertEqual(market["config/shopshelves/config.yml"]["values"]["default_player_shelf_limit"], 7)
        self.assertEqual(market["config/ecobal/message_formatting.yml"]["values"]["starting_balance"], 100)
        mine = render(example("layer_mine", "26.4", ore=11))[0]
        self.assertEqual(json.loads(mine["server/config/Veinminer/settings.json"])["maxChain"], 22)
        _, grim = render(example("parkour_chain", "26.4"))
        rule = grim["config/GrimAC/config.yml"]
        self.assertIn("check-for-updates", rule["values"])
        with self.assertRaisesRegex(ValueError, "unexpected Fabric"):
            fabricmods.configure(io.BytesIO(), {**rule, "nested":["unapproved.jar"]})
        with self.assertRaisesRegex(ValueError, "invalid Fabric"):
            fabricmods.configure(io.BytesIO(b"unreadable"), rule)

    def test_final_boss_and_ranch_items_are_target_specific(self):
        for version in recipes.FABRIC_GAMES:
            for name in scenarios.WAVES:
                spec = example(name, version, waves=4)
                scripts = functions(spec, "fabric")
                self.assertNotIn("adventurez:", "".join(scripts.values()))
                for i in range(spec["options"].get("instances", 1)):
                    self.assertEqual(scripts[f"spawn/{i}"].count("summon iceologermod:frost_emperor"), 1)
                    self.assertIn(f"iceologermod:frost_emperor,tag=mc_raid{i},distance=..42", scripts[f"arena/{i}"])
                if name == "coop_defense":
                    self.assertIn("iceologermod:frost_emperor,tag=mc_raid0,distance=..42", scripts["timeout/0"])
            item = "loot give @s loot sft:trough" if version == "26.4" else "animal_feeding_trough:feeding_trough"
            self.assertIn(item, functions(example("seasonal_ranch", version), "fabric")["welcome"])

    def test_operator_evidence_for_fabric_and_velocity_remains_separate(self):
        plain = {"distribution":"fabric", "build":recipes.LOCK["fabric_loader"], "content_sha256":"a"*64}
        runtime = {**plain, "profile":"fabric", "integration_sha256":"b"*64, "java_version":"25.0.1"}
        design = opsdesign.design("market_district", "26.4")
        old = opsdesign.design("market_district", "26.3")
        for d, r in ((old, runtime), (design, {**runtime, "build":"0.1.0"}),
                     (design, {k:v for k,v in runtime.items() if k != "profile"})):
            with self.assertRaises(ValueError):
                opsmatrix.matrix(d, r)
        def state(matrix):
            return {"matrix":matrix, "matrix_sha256":"c"*64, "evidence":{}}

        board = state(opsmatrix.matrix(design, runtime))
        self.assertIn("mods", board["matrix"]["features"])
        self.assertNotIn("mods", opsdesign.review(design)["features"])
        event = {"matrix_sha256":"c"*64, "phase":"boot", "proofs":{"boot":"d"*64}}
        with self.assertRaises(ValueError):
            opsmatrix.observe(board, event, None)
        witness = {**plain, "minecraft_version":"26.4", "java_version":"25.0.1", "boot_sha256":"d"*64}
        opsmatrix.observe(board, event, witness)
        proxy = recipes.LOCK["velocity"]
        network = {**runtime, "distribution":"velocity", "build":f"{proxy['version']}+{proxy['build']}",
                   "content_sha256":proxy["sha256"], "backend":plain}
        design = opsdesign.design("adventure_region", "26.4.1")
        for bad in ({"content_sha256":"0"*64}, {"backend":{**plain, "distribution":"paper"}},
                    {"backend":{**plain, "build":"0.1.0"}}):
            with self.assertRaises(ValueError):
                opsmatrix.matrix(design, {**network, **bad})
        board = state(opsmatrix.matrix(design, network))
        with self.assertRaises(ValueError):
            opsmatrix.observe(board, event, None)
        event["proofs"]["backend_boot"] = "e"*64
        with self.assertRaises(ValueError):
            opsmatrix.observe(board, event, witness)
        opsmatrix.observe(board, event, None)
        self.assertTrue({"reconnect", "direct_login_rejected", "fallback", "travel"} <=
                        set(opsmatrix.next_checks(board)["required"]))
