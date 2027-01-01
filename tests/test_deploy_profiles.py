"""Exercise both deployment paths with simulated assets, JVM, world I/O and RCON."""
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mcagent import backup, catalog, daemon, deploy, installer, profiles, runtime, server
from mcagent.__main__ import arguments, main
from mcagent.job import digest
from mcagent.versions import RELEASES, city_release
from mcagent.world import generator, survey, writer
from tools.check_plan import ROOT

EXAMPLES = ROOT / "examples"


class DeploymentProfiles(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.active = self.home / "active.json"
        self.survival = generator.specification(EXAMPLES / "survival.json")
        self.quest = generator.specification(EXAMPLES / "quest.json")
        self.mock(runtime, "managed_home", return_value=self.home)
        self.mock(runtime, "capacity", return_value={"disk_free_mb": 8192, "available_mb": 4096})
        self.mock(runtime, "require_idle")
        self.mock(installer, "java_source", return_value="system")
        self.install = self.mock(installer, "install_assets", side_effect=lambda home, p: {
            "version": p.version, "sha256": p.sha256})
        self.configure = self.mock(runtime, "configure")
        self.mock(server, "check_ports")
        self.mock(server, "process", return_value=None)
        self.start = self.mock(server, "start")
        self.stop = self.mock(server, "stop")
        self.command = self.mock(server, "client").return_value.__enter__.return_value.command
        self.command.return_value = "Enabled: [vanilla], [file/mcagent_quest (world)]"
        self.spawn = self.mock(runtime, "_observe_spawn")
        self.survey = self.mock(survey, "survey", return_value={"spawn": [0, 65, 0]})
        self.mock(daemon, "control")
        self.mock(daemon, "status", return_value={"supervisor": True})
        # Keep real profile/settings manifests. No saves or server files are copied.
        self.mock(backup, "_release", return_value={})
        self.mock(backup, "_copy")
        self.verify = self.mock(backup, "verify_backup")
        self.mock(runtime, "world_files", side_effect=self.files)
        self.mock(backup, "copy_release", side_effect=self.candidate)
        self.mock(generator, "build", side_effect=lambda task: (task[1:], None))
        def mock_write(*args, **kwargs):
            if "prepare" in kwargs:
                kwargs["prepare"]({"region": "f"*64}, 12288)
            return {"region": "f"*64}
        self.region = self.mock(writer, "replace_region", side_effect=mock_write, return_value={"region":"f"*64})

    def mock(self, module, name, **options):
        return self.enterContext(patch.object(module, name, **options))

    def candidate(self, home, source):
        release = source.parent / ("c" * 32)
        (release / "world" / city_release(self.quest).overworld).mkdir(parents=True)
        return release

    def files(self, release):
        # Independent inventory of the candidate's simulated regions and real pack JSON.
        root = release / "world"
        if not root.exists():
            return {}
        overworld = root / city_release(self.quest).overworld
        regions = generator.regions(self.quest) if overworld.is_dir() and catalog.kind(self.quest) != "survival" else []
        result = {(overworld / "region" / f"r.{x}.{z}.mca").relative_to(root).as_posix(): "f"*64
                  for x, z in regions}
        for path in root.rglob("*"):
            if path.is_file():
                result[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        return result

    def simulate(self, spec):
        args = arguments(["deploy", "fixture", "--workers", "1"])
        args.accept_eula, args.approve = True, catalog.approval(spec)
        self.assertFalse(args.private_trial)
        return deploy.deploy(self.home, spec, args)

    def game_responses(self, spec, *, ticking=True):
        pulse = 0

        def answer(command):
            nonlocal pulse
            if command == "datapack list enabled":
                return "Enabled: [vanilla], [file/mcagent_quest (world)]"
            if command == "data get storage mcagent:game pulse":
                pulse += int(ticking)
                return f"Storage mcagent:game has the following contents: {pulse}"
            if command.endswith("worldborder center 0.0 0.0"):
                return "Nothing changed. The world border is already centered there"
            if command.endswith("worldborder get"):
                return f"The world border is currently {spec['play_border']['side_blocks']} block(s) wide"
            raise AssertionError(command)
        self.command.side_effect = answer
        self.mock(profiles.time, "sleep")

    def test_all_new_maps_use_normal_deploy_and_bind_backups(self):
        for name in sorted(catalog.SCENARIOS | catalog.ORIGINAL_V2):
            with self.subTest(name=name):
                # Keep fixtures short even when Windows supplies a long sandbox TEMP path.
                self.home = Path(self.enterContext(tempfile.TemporaryDirectory(prefix=""))).resolve()
                self.quest = catalog.template(name)
                self.game_responses(self.quest)
                preview = generator.design(self.quest)
                result = self.simulate(self.quest)
                settings = backup.manifest(self.home, result["backup"])["settings"]
                self.assertEqual(result["city_sha256"], preview["city_sha256"])
                self.assertEqual((result["stage"], result["access"]), ("managed", "private"))
                self.assertTrue(profiles.matches(settings, self.quest))
                self.assertEqual("spawn_block" in settings, self.quest["terrain"] == "managed_flat")
                if name in catalog.SCENARIOS:
                    self.assertEqual(result["gameplay"]["worlds"], 1)
                    self.assertEqual(settings["quest_pack_sha256"], preview["quest_pack"]["sha256"])
                    self.command.assert_any_call("data get storage mcagent:game pulse")
                    with (patch.object(backup, "restore", return_value=runtime.selected(self.home)),
                          patch.object(survey, "level_data")):
                        runtime.lifecycle(self.home, "restore", result["backup"])
                    self.assertTrue(profiles.matches(runtime.read(self.home / "active.json"), self.quest))
                self.command.reset_mock()

    def test_gameplay_tick_stale_and_backup_injection_fail_closed(self):
        self.quest = catalog.template("market_district")
        self.game_responses(self.quest, ticking=False)
        with self.assertRaisesRegex(ValueError, "not advancing"):
            self.simulate(self.quest)
        state = runtime.read(self.active)
        self.assertEqual((state["state"], state["desired"]), ("held", "stopped"))
        self.assertEqual(self.stop.call_count, 2)
        settings = backup.manifest(self.home, state["last_backup"])["settings"]
        for key in ("quest_pack_sha256", "game_revision", "max_players"):
            changed = {k:v for k,v in settings.items() if k != key}
            with (patch.object(backup, "manifest", return_value={"settings": changed}),
                  patch.object(backup, "restore", side_effect=AssertionError),
                  self.assertRaisesRegex(ValueError, "gameplay differs")):
                runtime.lifecycle(self.home, "restore", state["last_backup"])
            self.assertEqual(runtime.read(self.active), state)

    def test_modified_gameplay_cannot_start_or_be_backed_up(self):
        self.quest = catalog.template("solo_sky")
        self.game_responses(self.quest)
        result = self.simulate(self.quest)
        path = runtime.selected(self.home) / "world/datapacks/mcagent_quest"
        next(path.rglob("tick.mcfunction")).write_bytes(b"# changed")
        for action in ("start", "backup", "restore"):
            with (patch.object(survey,"level_data"),
                  patch.object(backup,"restore",return_value=runtime.selected(self.home)),
                  self.assertRaisesRegex(ValueError, "contents changed")):
                runtime.lifecycle(self.home, action, result["backup"])
        self.assertEqual(self.start.call_count, 2)

    def test_interrupted_frontier_only_completes_exact_files_before_boot(self):
        self.quest = spec = catalog.template("frontier")
        self.mock(server, "check_resume")
        self.game_responses(spec)
        with patch.object(backup, "backup", side_effect=OSError("interrupted")):
            with self.assertRaisesRegex(OSError, "interrupted"):
                self.simulate(spec)
        state = runtime.read(self.active)
        self.assertEqual(state["state"], "initializing")
        release = runtime.selected(self.home)
        folder = release / "world/datapacks/mcagent_quest"
        tick = next(folder.rglob("tick.mcfunction"))
        tick.write_bytes(b"# changed")
        args = arguments(["deploy", "fixture", "--dry-run"])
        self.assertIn("gameplay pack changed", str(deploy.deploy(self.home, spec, args)["blockers"]))
        with self.assertRaisesRegex(ValueError, "gameplay pack changed"):
            self.simulate(spec)
        self.start.assert_called_once()
        self.install.assert_called_once()
        self.assertEqual(runtime.read(self.active), state)
        tick.unlink()
        self.start.side_effect = lambda home, rel: profiles.verify_managed_pack(rel/"world", state)
        self.assertEqual(self.simulate(spec)["state"], "running")
        self.assertTrue(tick.is_file())

    def test_foreign_pack_is_rejected_before_resume_launch_snapshot_or_restore(self):
        self.quest = catalog.template("capture")
        self.game_responses(self.quest)
        with patch.object(server, "start", side_effect=RuntimeError("interrupted")):
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                self.simulate(self.quest)
        foreign = runtime.selected(self.home) / "world/datapacks/unreviewed.zip"
        foreign.parent.mkdir(parents=True)
        foreign.write_bytes(b"fixture")
        with (patch.object(server, "check_resume"), self.assertRaisesRegex(ValueError, "unexpected data pack")):
            self.simulate(self.quest)
        self.start.assert_not_called()
        foreign.unlink()
        with patch.object(server, "check_resume"):
            result = self.simulate(self.quest)
        release = runtime.selected(self.home)
        (release / "world/datapacks/other").mkdir()
        before = runtime.read(self.active)
        for action in ("start", "backup", "restore"):
            with (patch.object(survey, "level_data"), patch.object(backup, "restore", return_value=release),
                  self.assertRaisesRegex(ValueError, "unexpected data pack")):
                runtime.lifecycle(self.home, action, result["backup"])
            self.assertEqual(runtime.read(self.active), before)
        self.assertEqual(self.start.call_count, 2)

    def test_supervisor_defers_work_on_missing_gameplay_heartbeat(self):
        from mcagent import monitor, scheduler
        self.quest = catalog.template("solo_sky")
        self.game_responses(self.quest)
        self.simulate(self.quest)
        self.mock(scheduler, "initialize")
        self.mock(scheduler, "jobs", return_value={"backup": {"state": "ready", "due": 500}})
        self.mock(monitor, "observe", side_effect=lambda *unused: {
            "healthy": True, "empty": True, "running": True, **runtime.capacity(self.home)})
        self.assertEqual(daemon.cycle(self.home, None, 100)["state"], "monitoring")
        self.assertTrue(runtime.read(self.home / "health.json")["gameplay_active"])
        self.game_responses(self.quest, ticking=False)
        self.assertEqual(daemon.cycle(self.home, None, 501)["state"], "deferred")
        health = runtime.read(self.home / "health.json")
        self.assertFalse(health["healthy"] or health["gameplay_active"])
        self.assertEqual(self.start.call_count, 2)
        self.stop.assert_called_once()

    def test_managed_course_generates_and_checks_the_reviewed_pack(self):
        self.quest = catalog.template("forked_trail")
        preview = generator.design(self.quest)
        result = self.simulate(self.quest)
        settings = backup.manifest(self.home, result["backup"])["settings"]
        self.assertEqual(settings["server_type"], "quest")
        self.assertEqual(settings["quest_pack_sha256"], preview["quest_pack"]["sha256"])
        self.assertEqual(len(result["quest_pack"]["files"]), 12)
        self.command.assert_any_call("datapack list enabled")

    def test_three_dimension_border_is_pinned_and_restored_together(self):
        from mcagent.border import PILOT
        spec = dict(catalog.template("wild_no_structures"), play_border=PILOT)
        self.command.side_effect = [
            "Nothing changed. The world border is already centered there",
            "The world border is currently 59999968 block(s) wide",
            "Set the world border to 10000 blocks wide",
            "The world border is currently 10000 block(s) wide"]*3 + [
            "The world border is currently 10000 block(s) wide"]*3
        result = self.simulate(spec)
        state = runtime.read(self.active)
        self.assertEqual(state["play_border"],PILOT)
        self.assertEqual(state["border_observation"]["observed_side_blocks"],10000)
        settings = backup.manifest(self.home,result["backup"])["settings"]
        self.assertEqual(settings["play_border"],PILOT)
        with (patch.object(backup,"manifest",return_value={"settings":dict(settings,play_border=None)}),
              self.assertRaisesRegex(ValueError,"border differs")):
            runtime.lifecycle(self.home, "restore", result["backup"])

    def test_unconfirmed_private_border_fails_closed(self):
        from mcagent.border import PILOT
        spec = dict(catalog.template("wild_no_structures"), play_border=PILOT)
        self.command.return_value = ""
        with self.assertRaisesRegex(ValueError, "border center"):
            self.simulate(spec)
        self.assertEqual(runtime.read(self.active)["state"],"held")
        self.stop.assert_called_once()

    def test_managed_farm_retains_preset_and_protection_on_backup(self):
        self.quest = catalog.template("farmstead")
        result = self.simulate(self.quest)
        state = runtime.read(self.active)
        self.assertEqual(result["stage"], "managed")
        self.assertEqual(self.region.call_count, 2)
        self.assertEqual(state["server_type"], "settlement")
        self.assertEqual(state["spawn_block"], "grass_block")
        settings = backup.manifest(self.home, result["backup"])["settings"]
        self.assertTrue(profiles.matches(settings, self.quest))
        self.assertEqual(settings["protected_chunks"], self.quest["protected_chunks"])
        self.assertNotEqual(settings["city_sha256"], digest(self.quest))
        with self.assertRaisesRegex(ValueError, "unbuilt baseline"):
            runtime.lifecycle(self.home, "restore", state["baseline"])
        with (patch.object(backup, "manifest", return_value={"settings": dict(settings, preset="harbor")}),
              self.assertRaisesRegex(ValueError, "preset differs")):
            runtime.lifecycle(self.home, "restore", result["backup"])
        with (patch.object(backup, "restore", return_value=runtime.selected(self.home)),
              patch.object(survey, "level_data")):
            runtime.lifecycle(self.home, "restore", result["backup"])
        self.assertTrue(profiles.matches(runtime.read(self.active), self.quest))

    def test_no_structures_survival_uses_the_reviewed_generation_flag(self):
        spec = catalog.template("wild_no_structures")
        result = self.simulate(spec)
        self.survey.assert_called_once_with(runtime.selected(self.home) / "world", spec["seed"],
                                             city_release(spec), natural=True, generate_structures=False)
        self.region.assert_not_called()
        self.assertEqual(result["server_properties"]["generate-structures"], "false")
        self.assertEqual(result["server_properties"]["difficulty"], "hard")
        settings = backup.manifest(self.home, result["backup"])["settings"]
        self.assertIs(settings["generate_structures"], False)
        self.assertTrue(profiles.matches(settings, spec))
        self.assertFalse(profiles.matches(settings, self.survival))
        self.assertFalse(profiles.matches(settings, dict(spec, seed=43)))

    def test_cli_previews_bind_all_versions_without_writes(self):
        digests = set()
        for spec in (self.survival, self.quest):
            kind = spec["server_type"]
            for version, profile in RELEASES.items():
                with self.subTest(kind=kind, version=version), redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(main(["deploy", str(EXAMPLES / f"{kind}.json"),
                                           "--dry-run", "--version", version]), 0)
                    report = json.loads(out.getvalue())
                    self.assertEqual(report["city_sha256"], digest(dict(spec, minecraft_version=version)))
                    digests.add(report["city_sha256"])
                    self.assertEqual((report["version"], report["java"], report["blockers"]),
                                     (version, profile.java, []))
                    self.assertEqual(report["server_type"], kind)
                    actual = runtime._properties(spec["seed"], 25565, 25575, profile, profiles.identity(spec))
                    self.assertTrue(report["server_properties"].items() <= actual.items())
                    self.assertEqual("generator-settings" in actual, kind == "quest")
                    self.assertEqual("quest_pack" in report, kind == "quest")
                    self.assertEqual(report["chunks"], 252 if kind == "quest" else 0)
        self.assertEqual(len(digests), len(RELEASES) * 2)
        self.assertFalse(list(self.home.iterdir()))
        self.install.assert_not_called()
        self.start.assert_not_called()

    def test_reject_plans_mixed_profiles_and_missing_versions(self):
        for name in ("survival", "quest"):
            with self.assertRaisesRegex(ValueError, "work plans"):
                generator.specification(EXAMPLES / f"{name}-plan.json")
        path = self.home / "fixture.json"
        for spec in (dict(self.survival, difficulty="extreme"), dict(self.survival, size=256),
                     dict(self.survival, server_type="other"), dict(self.quest, difficulty="easy"),
                     dict(self.quest, protected_chunks=[[2, 0, 3, 1]]), dict(self.quest, size=128),
                     dict(self.quest, features=["roads"]), dict(self.quest, seed=True),
                     *({k: v for k, v in s.items() if k != "minecraft_version"}
                       for s in (self.survival, self.quest))):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                path.write_text(json.dumps(spec))
                generator.specification(path)
        with self.assertRaisesRegex(ValueError, "use deploy"):
            generator.regions(self.survival)

    def test_review_and_eula_required_before_any_installation(self):
        for spec in (self.survival, self.quest):
            args = arguments(["deploy", "fixture"])
            args.approve = digest(dict(spec, seed=43))
            with self.assertRaisesRegex(ValueError, "review --dry-run"):
                deploy.deploy(self.home, spec, args)
            args.approve = digest(spec)
            with self.assertRaisesRegex(ValueError, "accept-eula"):
                deploy.deploy(self.home, spec, args)
        self.install.assert_not_called()
        self.assertFalse(list(self.home.iterdir()))

    def test_java_rewritten_properties_must_preserve_gameplay(self):
        for spec in (self.survival, self.quest):
            settings = profiles.identity(spec)
            props = runtime._properties(spec["seed"], 25565, 25575, city_release(spec), settings)
            props["level-type"] = props["level-type"].replace(":", "\\:")
            props["rcon.password"] = "0" * 64  # In-memory parser fixture only.
            lines = "".join(f"{key}={value}\n" for key, value in props.items())
            with patch.object(Path, "read_text", return_value=lines):
                server.check_resume(self.home, settings, 25565, 25575)
            for key in ("gamemode", "difficulty", "level-type", "generate-structures", "force-gamemode"):
                changed = lines.replace(f"{key}={props[key]}\n", f"{key}=changed\n")
                with (self.subTest(kind=spec["server_type"], key=key),
                      patch.object(Path, "read_text", return_value=changed),
                      self.assertRaisesRegex(ValueError, "profile settings")):
                    server.check_resume(self.home, settings, 25565, 25575)

    def test_survival_baseline_becomes_service_without_flat_edits(self):
        spec = dict(self.survival, minecraft_version="1.20.1", difficulty="hard")
        with patch.object(generator, "generate", side_effect=AssertionError):
            result = self.simulate(spec)
        release = runtime.selected(self.home)
        self.survey.assert_called_once_with(release / "world", spec["seed"], RELEASES["1.20.1"], natural=True)
        self.spawn.assert_not_called()
        self.region.assert_not_called()
        self.command.assert_not_called()
        self.assertEqual(self.start.call_count, 2)
        self.assertEqual(self.configure.call_args.args[-1], profiles.identity(spec))
        state = runtime.read(self.active)
        self.assertEqual(state["state"], "serving")
        self.assertEqual(state["baseline"], result["backup"])
        self.verify.assert_called_once_with(self.home, state["baseline"])
        self.assertEqual(result["server_properties"]["gamemode"], "survival")
        self.assertEqual(result["server_properties"]["generate-structures"], "true")
        settings = backup.manifest(self.home, result["backup"])["settings"]
        self.assertTrue(profiles.matches(settings, spec))
        with self.assertRaisesRegex(ValueError, "fresh natural"):
            self.simulate(spec)

    def test_quest_stages_pack_in_candidate_and_retains_recovery_settings(self):
        result = self.simulate(self.quest)
        state = runtime.read(self.active)
        candidate = runtime.selected(self.home)
        self.assertEqual(self.region.call_count, 4)
        self.assertEqual(state["state"], "serving")
        self.assertEqual(state["world_sha256"], runtime.world_digest(candidate))
        self.assertEqual(state["quest_pack_sha256"], result["quest_pack"]["sha256"])
        self.assertEqual(result["server_properties"]["gamemode"], "adventure")
        self.spawn.assert_called_once_with(candidate, "grass_block", city_release(self.quest))
        self.command.assert_called_once_with("datapack list enabled")
        settings = backup.manifest(self.home, result["backup"])["settings"]
        self.assertTrue(profiles.matches(settings, self.quest))
        self.assertEqual(settings["quest_pack_sha256"], state["quest_pack_sha256"])
        with self.assertRaisesRegex(ValueError, "generated quest backup"):
            runtime.lifecycle(self.home, "restore", state["baseline"])
        pack = candidate / "world/datapacks/mcagent_quest"
        self.assertFalse((candidate.parent / state["previous"] / "world/datapacks").exists())
        expected = {}
        profiles.stage_quest(candidate / "world", city_release(self.quest), expected)
        self.assertEqual(len(expected), 4)
        (pack / "pack.mcmeta").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "checkpoint changed"):
            profiles.stage_quest(candidate / "world", city_release(self.quest), {})
        for action in ("start", "backup"):
            with self.assertRaisesRegex(ValueError, "pack contents changed"):
                runtime.lifecycle(self.home, action)
        self.assertEqual(runtime.read(self.active), state)
        self.assertEqual(self.start.call_count, 2)

    def test_disabled_or_similarly_named_quest_pack_holds_and_stops(self):
        self.command.return_value = "Enabled: [vanilla], [file/mcagent_quest_old]"
        with self.assertRaisesRegex(ValueError, "not enabled"):
            self.simulate(self.quest)
        state = runtime.read(self.active)
        self.assertEqual((state["state"], state["desired"]), ("held", "stopped"))
        self.stop.assert_called_with(self.home, runtime.selected(self.home))

    def test_restore_checks_profile_and_pack_before_selecting_release(self):
        ref = self.simulate(self.quest)["backup"]
        original = runtime.read(self.active)
        replacement = self.home / "releases" / ("e" * 32)
        replacement.mkdir()
        restore = self.mock(backup, "restore", return_value=replacement)
        self.mock(survey, "level_data")
        other = dict(profiles.identity(self.survival), version=original["version"])
        with (patch.object(backup, "manifest", return_value={"settings": other}),
              self.assertRaisesRegex(ValueError, "profile differs")):
            runtime.lifecycle(self.home, "restore", ref)
        restore.assert_not_called()
        with self.assertRaisesRegex(ValueError, "missing or linked quest pack"):
            runtime.lifecycle(self.home, "restore", ref)
        self.assertEqual(runtime.read(self.active), original)
        profiles.stage_quest(replacement / "world", city_release(self.quest), {})
        runtime.lifecycle(self.home, "restore", ref)
        self.assertEqual(runtime.selected(self.home), replacement)
        restored = runtime.read(self.active)
        self.assertEqual(restored["state"], "restored")
        self.assertTrue(profiles.matches(restored, self.quest))
        self.assertEqual(restored["quest_pack_sha256"], original["quest_pack_sha256"])

    def test_failed_survival_handoff_stops_and_keeps_baseline(self):
        self.start.side_effect = (None, RuntimeError("timeout"))
        with self.assertRaisesRegex(RuntimeError, "timeout"):
            self.simulate(self.survival)
        state = runtime.read(self.active)
        self.assertEqual((state["state"], state["desired"]), ("held", "stopped"))
        self.assertEqual(state["last_backup"], state["baseline"])
        self.assertEqual(self.stop.call_count, 2)

    def test_resuming_candidate_checks_requested_ports_before_generation(self):
        self.region.side_effect = RuntimeError("interrupted")
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            self.simulate(self.quest)
        self.assertEqual(runtime.read(self.active)["state"], "new")
        with patch.object(server, "_settings", return_value=(25566, 25575, None)):
            args = arguments(["deploy", "fixture", "--dry-run"])
            self.assertIn("installed game", str(deploy.deploy(self.home, self.quest, args)["blockers"]))
            with self.assertRaisesRegex(ValueError, "installed game"):
                self.simulate(self.quest)
        with patch.object(server, "_settings", return_value=(25565, 25575, None)):
            self.region.side_effect = None
            self.assertEqual(self.simulate(self.quest)["state"], "running")
        self.install.assert_called_once()

    def test_interrupted_install_does_not_switch_profile_or_difficulty(self):
        self.survey.side_effect = ValueError("unexpected generator")
        with self.assertRaisesRegex(ValueError, "unexpected generator"):
            self.simulate(self.survival)
        state = runtime.read(self.active)
        self.assertEqual(state["state"], "initializing")
        for spec in (self.quest, dict(self.survival, difficulty="peaceful"),
                     generator.specification(EXAMPLES / "city.json")):
            args = arguments(["deploy", "fixture", "--dry-run"])
            self.assertIn("profile differs", str(deploy.deploy(self.home, spec, args)["blockers"]))
            with self.assertRaisesRegex(ValueError, "initialization profile changed"):
                self.simulate(spec)
        self.assertEqual(runtime.read(self.active), state)
        self.install.assert_called_once()
