"""Check managed release selection without installing or starting anything."""
import io
import json
import tempfile
import unittest
import zlib
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import patch

from mcagent import __version__, backup, deploy, installer, runtime, server
from mcagent.__main__ import arguments, main
from mcagent.job import digest
from mcagent.rcon import RconError
from mcagent.versions import LEGACY, RELEASES, resolve
from mcagent.world import generator, survey, writer
from tools.check_plan import ROOT

EXAMPLE = ROOT / "examples/city.json"


class ProjectVersionTests(unittest.TestCase):
    def test_project_version_is_separate_from_minecraft_selection(self):
        with redirect_stdout(io.StringIO()) as output, self.assertRaises(SystemExit) as result:
            arguments(["--version"])
        self.assertEqual(result.exception.code, 0)
        self.assertEqual(output.getvalue().strip(), f"MC Agent Server v{__version__}")
        for command in (["install"], ["generate", str(EXAMPLE)], ["deploy", str(EXAMPLE)]):
            with self.subTest(command=command):
                self.assertEqual(arguments(command + ["--version", "1.20.1"]).version, "1.20.1")

    def test_release_links_match_project_version(self):
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")
        tag = f"v{__version__}"
        url = f"https://github.com/Protocol314/MC-Agent-Server/releases/tag/{tag}"
        for path in ("README.md", "docs/quickstart-ko.md", "index.html"):
            with self.subTest(path=path):
                text = (ROOT / path).read_text(encoding="utf-8")
                self.assertIn(url, text)
                self.assertIn(f"MC Agent Server {tag}", text)


class VersionTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.spec = generator.specification(EXAMPLE)
        self.enterContext(patch.object(server, "check_ports"))
        self.enterContext(patch.object(runtime, "capacity", return_value={
            "disk_free_mb": 8192, "available_mb": 4096}))
        self.java = self.enterContext(patch.object(installer, "java_source", return_value="system"))

    def preview(self, spec):
        args = arguments(["deploy", str(EXAMPLE), "--dry-run"])
        return deploy.deploy(self.home, spec, args)

    def test_new_and_versionless_previews_preserve_scope_and_bind_version(self):
        self.assertEqual(arguments(["install", "--dry-run"]).version, "26.4.1")
        self.assertEqual(self.spec["minecraft_version"], "26.4.1")
        hashes = set()
        versions = ["1.19.4", "1.20", *(f"1.20.{i}" for i in range(1, 7)),
                    "1.21", *(f"1.21.{i}" for i in range(1, 12)),
                    "26.1", "26.1.1", "26.1.2", "26.2", "26.3", "26.4", "26.4.1"]
        self.assertEqual(set(versions), RELEASES.keys())
        protocols = [762, 763, 763, 764, 765, 765, 766, 766, 767, 767, 768, 768, 769, 770, 771, 772,
                     772, 773, 773, 774, 775, 775, 775, 776, 777, 778, 779]
        for version, java, protocol in zip(versions, [17]*6 + [21]*14 + [25]*7, protocols, strict=True):
            spec = dict(self.spec, minecraft_version=version)
            report = self.preview(spec)
            self.assertEqual((report["version"], report["java"], report["protocol"]), (version, java, protocol))
            self.assertEqual((report["chunks"], report["protected"], report["regions"]), (4092, 4, 4))
            self.assertEqual(report["blockers"], [])
            self.assertEqual(report["server_sha256"], resolve(version).sha256)
            self.java.assert_called_with(resolve(version))
            hashes.add(report["city_sha256"])
            _, payload = generator.build((spec, -1, -2))
            self.assertEqual(survey.decode(zlib.decompress(payload))["DataVersion"], report["data_version"])
        self.assertEqual(len(hashes), len(versions))
        del self.spec["minecraft_version"]
        legacy = self.preview(self.spec)
        self.assertEqual(legacy["version"], LEGACY)
        self.assertEqual(legacy["city_sha256"], "7044e12f38e719319ce539ab125fb5b63c233f87d2994f6ed3d50570b027f2ba")
        self.assertEqual(list(self.home.iterdir()), [])

    def test_city_cli_override_binds_review_to_exact_version(self):
        before = EXAMPLE.read_bytes()
        for version in ("1.20.1", "1.21.1", "26.1", "26.1.1", "26.1.2", "26.2", "26.3"):
            expected = digest(dict(self.spec, minecraft_version=version))
            for command in ("deploy", "generate"):
                with (patch.object(runtime, "managed_home", return_value=self.home),
                      redirect_stdout(io.StringIO()) as output):
                    self.assertEqual(main([command, str(EXAMPLE), "--dry-run", "--version", version]), 0)
                result = json.loads(output.getvalue())
                self.assertEqual((result["version"], result["city_sha256"]), (version, expected))
                self.assertNotEqual(expected, digest(self.spec))
        self.assertEqual(EXAMPLE.read_bytes(), before)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_release_capabilities(self):
        for version, profile in RELEASES.items():
            parts = tuple(map(int, version.split(".")))
            self.assertEqual(profile.has_tick_query, parts >= (1, 20, 3))
            self.assertEqual(profile.can_pause_when_empty, parts >= (1, 21, 2))
            self.assertEqual(profile.has_spawn_chunks, parts < (1, 21, 9))
            self.assertEqual(profile.has_spawn_compound, parts >= (1, 21, 9))
            self.assertEqual(profile.overworld, "." if parts < (26, 1) else "dimensions/minecraft/overworld")
            self.assertEqual(profile.has_block_state_ids, parts >= (26, 3))
            self.assertEqual(profile.has_block_biomes, parts >= (26, 4))
            self.assertRegex(profile.server_object, "^[a-f0-9]{40}$")
            self.assertRegex(profile.sha256, "^[a-f0-9]{64}$")

    def test_reject_unpinned_versions_and_reused_digest(self):
        path = self.home / "city.json"
        for value in (26.4, None, [], "latest", "26.4-rc-1", "26.3.1", "1.19.3", "1.20.0", "1.21.12", "26.4.2"):
            path.write_text(json.dumps(dict(self.spec, minecraft_version=value)))
            with self.subTest(version=value), self.assertRaisesRegex(ValueError, "exact Vanilla|finite integer"):
                generator.specification(path)
        args = arguments(["deploy", str(EXAMPLE), "--approve", digest(self.spec)])
        with self.assertRaisesRegex(ValueError, "review --dry-run"):
            deploy.deploy(self.home, dict(self.spec, minecraft_version="26.4"), args)

    def installation(self, version):
        profile = resolve(version)
        state = {"release": "a" * 32, "seed": 42, "state": "new"}
        if version != LEGACY:
            state["version"] = version
        runtime.store(self.home / "active.json", state)
        assets = {"version": version, "sha256": profile.sha256, "memory_mb": 2048,
                  "java_version": str(profile.java), "java_sha256": "fixture",
                  "jar": str(EXAMPLE), "java": str(EXAMPLE)}
        runtime.store(self.home / "assets.json", assets)
        return state, assets

    def test_resume_and_restore_cannot_switch_releases(self):
        state, _ = self.installation(LEGACY)
        release = self.home / "releases" / state["release"]
        release.mkdir(parents=True)
        self.assertIn("no automatic migration", str(self.preview(self.spec)["blockers"]))
        with self.assertRaisesRegex(ValueError, "versions differ"):
            generator.generate(self.home, self.spec, digest(self.spec), 1)
        with (patch.object(server, "process", return_value=None),
              patch.object(backup, "manifest", return_value={"settings": {"version": "26.4"}}),
              patch.object(backup, "restore") as restore):
            with self.assertRaisesRegex(ValueError, "backup version"):
                runtime.lifecycle(self.home, "restore", "b" * 32)
            restore.assert_not_called()
        self.assertEqual(runtime.read(self.home / "active.json"), state)

    def test_launch_pins_survive_a_default_change(self):
        for profile in RELEASES.values():
            state, assets = self.installation(profile.version)
            with patch.object(server, "_sha256", side_effect=[profile.sha256, "fixture"]):
                self.assertIn("-jar", server._command(self.home, verify=True))
            runtime.store(self.home / "assets.json", dict(assets, java_version=str(profile.java - 1)))
            with self.assertRaisesRegex(ValueError, "requires Java"):
                server._command(self.home, verify=True)
            runtime.store(self.home / "assets.json", dict(assets, sha256="untrusted"))
            with self.assertRaisesRegex(ValueError, "assets"):
                runtime.installed_profile(self.home, state)
            with patch.object(server, "_sha256", return_value="untrusted"), self.assertRaisesRegex(ValueError, "JAR"):
                server._command(self.home, verify=True)

    def test_modern_checkpoint_and_new_region_use_the_same_overworld(self):
        state, _ = self.installation("26.4.1")
        spec = dict(self.spec, size=128)
        state.update(pristine=digest({}), baseline="b" * 32)
        runtime.store(self.home / "active.json", state)
        source = self.home / "releases" / state["release"]
        target = self.home / "releases" / ("c" * 32)
        dimension = Path("world/dimensions/minecraft/overworld")
        source.mkdir(parents=True)
        (target / dimension).mkdir(parents=True)
        runtime.store(self.home / "generation.json", {
            "candidate": target.name, "revision": generator.revision_for(state, spec),
            "completed": {"-1,-1": {"region": "old"}},
        })
        expected = digest({f"dimensions/minecraft/overworld/region/r.{x}.{z}.mca":
                           "old" if (x, z) == (-1, -1) else "new" for x, z in generator.regions(spec)})
        with (patch.object(server, "process", return_value=None),
              patch.object(backup, "verify_backup"),
              patch.object(runtime, "world_files", return_value={}),
              patch.object(runtime, "world_digest", side_effect=[state["pristine"], expected]),
              patch.object(survey, "survey", return_value={"spawn": [0, 65, 0]}),
              patch.object(writer, "hashes", return_value={"region": "old"}) as hashes,
              patch.object(writer, "replace_region", return_value={"region": "new"}) as replace):
            result = generator.generate(self.home, spec, digest(spec), 1)
        hashes.assert_called_once_with(target / dimension, -1, -1)
        self.assertEqual(replace.call_count, 3)
        for args, _ in replace.call_args_list:
            self.assertEqual(args[:2], (source / dimension, target / dimension))
            self.assertEqual(len(args[4]), 15)
        self.assertEqual(result["version"], "26.4.1")
        self.assertEqual(result["world_sha256"], expected)


class CrossingTests(unittest.TestCase):
    ready = "The game time is 20 tick(s)"
    added = "Marked chunk [0, 0] in minecraft:overworld to be force loaded"
    removed = "Unmarked chunk [0, 0] in minecraft:overworld for force loading"

    def setUp(self):
        connection = self.enterContext(patch.object(server, "client"))
        self.command = connection.return_value.__enter__.return_value.command

    def observe(self, *replies, version="26.4.1"):
        self.command.reset_mock()
        self.command.side_effect = replies
        runtime._observe_spawn(Path("fixture"), "grass_block", resolve(version))

    def test_temporary_load_is_bounded_and_cleaned_up_on_mismatch(self):
        for reply in (self.ready, "Test failed"):
            if reply == self.ready:
                self.observe("", self.added, self.ready, reply, self.removed)
            else:
                with self.assertRaisesRegex(ValueError, "crossing"):
                    self.observe("", self.added, self.ready, reply, self.removed)
            commands = [args[0] for args, _ in self.command.call_args_list]
            self.assertEqual(len(commands), 5)
            self.assertIn("unless entity @a run forceload add 0 0", commands[1])
            self.assertIn("if block 0 64 0 minecraft:grass_block", commands[3])
            self.assertTrue(commands[-1].endswith("forceload remove 0 0"))

    def test_no_unowned_unload_or_retry(self):
        for version in ("1.19.4", "1.20.1", "1.21.1", LEGACY, "1.21.8"):
            self.observe("The time is 1", version=version)
            self.assertEqual(self.command.call_count, 1)
        self.observe("The time is 1", "The time is 2", version="1.21.9")
        self.assertEqual(self.command.call_count, 2)
        self.observe(self.ready, self.ready)
        self.assertEqual(self.command.call_count, 2)
        self.observe("", "No chunks were marked for force loading", self.ready, self.ready)
        self.assertEqual(self.command.call_count, 4)
        with self.assertRaisesRegex(ValueError, "load check failed"):
            self.observe("unknown response")
        self.assertEqual(self.command.call_count, 1)
        with self.assertRaisesRegex(RuntimeError, "reconcile"):
            self.observe("", RconError())
        self.assertEqual(self.command.call_count, 2)
