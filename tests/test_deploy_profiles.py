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
        result = {(overworld / "region" / f"r.{x}.{z}.mca").relative_to(root).as_posix(): "f"*64
                  for x, z in generator.regions(self.quest)}
        for path in root.rglob("*"):
            if path.is_file():
                result[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        return result

    def simulate(self, spec):
        args = arguments(["deploy", "fixture", "--workers", "1"])
        args.accept_eula, args.approve = True, catalog.approval(spec)
        args.private_trial = "deployment_format" in spec
        return deploy.deploy(self.home, spec, args)

    def test_trial_generates_and_checks_the_reviewed_pack(self):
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

    def test_farm_trial_retains_preset_and_protection_on_backup(self):
        self.quest = catalog.template("farmstead")
        result = self.simulate(self.quest)
        state = runtime.read(self.active)
        self.assertEqual(result["stage"], "trial")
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
