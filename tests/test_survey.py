"""Exercise managed world metadata in memory, with empty directory trees only."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

from mcagent import maintenance
from mcagent.versions import RELEASES, resolve
from mcagent.world import survey


class SurveyTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.world = self.root / "world"
        self.world.mkdir()
        self.metadata = self.enterContext(patch.object(survey, "_metadata"))
        generator = {"type": "minecraft:flat", "settings": {"layers": survey.LAYERS}}
        dimension = {"type": "minecraft:overworld", "generator": generator}
        self.generation = {"seed": 42, "dimensions": {"minecraft:overworld": dimension}}

    def modern(self, version=5141):
        (self.world / "dimensions/minecraft/overworld").mkdir(parents=True, exist_ok=True)
        self.generation["generate_structures"] = 0
        self.level = {"DataVersion": version,
                      "spawn": {"dimension": "minecraft:overworld", "pos": (1, 65, -2)}}
        self.settings = {"DataVersion": version, "data": self.generation}
        files = {self.world / "level.dat": {"Data": self.level},
                 self.world / "data/minecraft/world_gen_settings.dat": self.settings}
        self.metadata.side_effect = files.__getitem__

    def test_inline_generation_before_and_after_spawn_change(self):
        self.generation["generate_features"] = 0
        axes = {"SpawnX": 1, "SpawnY": 65, "SpawnZ": -2}
        nested = {"spawn": {"dimension": "minecraft:overworld", "pos": (1, 65, -2)}}
        for version, profile in RELEASES.items():
            if not version.startswith("1."):
                continue
            with self.subTest(version=version):
                self.metadata.reset_mock()
                spawn = nested if version in {"1.21.9", "1.21.10", "1.21.11"} else axes
                level = {"DataVersion": profile.data_version, "WorldGenSettings": self.generation}
                self.metadata.return_value = {"Data": {**level, **spawn}}
                result = survey.survey(self.world, 42, profile)
                self.assertEqual(result["spawn"], [1, 65, -2])
                self.metadata.assert_called_once_with(self.world / "level.dat")
                self.metadata.return_value = {"Data": {**level, **(axes if spawn is nested else nested)}}
                with self.assertRaises(ValueError):
                    survey.survey(self.world, 42, profile)

    def test_modern_layout(self):
        for version, data_version in (("26.1", 4786), ("26.1.1", 4788), ("26.1.2", 4790),
                                      ("26.2", 4903), ("26.3", 5023), ("26.4", 5136), ("26.4.1", 5141)):
            with self.subTest(version=version):
                self.modern(data_version)
                self.metadata.reset_mock()
                result = survey.survey(self.world, 42, resolve(version))
                self.assertEqual(result["spawn"], [1, 65, -2])
                self.assertEqual(result["data_version"], data_version)
                self.assertEqual(self.metadata.call_args_list, [
                    call(self.world / "level.dat"), call(self.world / "data/minecraft/world_gen_settings.dat")])

    def test_natural_world_requires_vanilla_noise_settings_and_structures(self):
        generator = self.generation["dimensions"]["minecraft:overworld"]["generator"]
        generator.update(type="minecraft:noise", settings="minecraft:overworld")
        for version in ("1.20.1", "26.4.1"):
            profile = resolve(version)
            if profile.separate_world_data:
                self.modern(profile.data_version)
                flag = "generate_structures"
            else:
                self.metadata.return_value = {"Data": {
                    "DataVersion": profile.data_version, "WorldGenSettings": self.generation,
                    "SpawnX": 112, "SpawnY": 81, "SpawnZ": -90}}
                flag = "generate_features"
            self.generation[flag] = 1
            with self.subTest(version=version):
                result = survey.survey(self.world, 42, profile, natural=True)
                self.assertEqual(result["generator"], "minecraft:noise")
                with self.assertRaisesRegex(ValueError, "generation options"):
                    survey.survey(self.world, 42, profile, natural=True, generate_structures=False)
                with patch.dict(self.generation, {flag: 0}):
                    self.assertEqual(survey.survey(self.world, 42, profile, natural=True,
                                                   generate_structures=False), result)
                with self.assertRaises(ValueError):
                    survey.survey(self.world, 42, profile)
                for target, changes in ((self.generation, {flag: 0}), (self.generation, {"seed": 5}),
                                        (generator, {"settings": "minecraft:amplified"}),
                                        (generator, {"type": "minecraft:flat"})):
                    with patch.dict(target, changes), self.assertRaises(ValueError):
                        survey.survey(self.world, 42, profile, natural=True)

    def test_reject_mixed_or_invalid_metadata(self):
        self.modern()
        for target, values in (
            (self.level, {"DataVersion": 5136, "Player": {}, "singleplayer_uuid": (), "WorldGenSettings": {}}),
            (self.settings, {"DataVersion": 5136, "data": None}),
            (self.generation, {"generate_structures": 1, "seed": 43, "dimensions": {}}),
            (self.level["spawn"], {"dimension": "minecraft:the_end", "pos": (0, 320, 0)}),
            (self.level["spawn"], {"pos": survey.LongArray((1, 65, -2))}),
        ):
            for key, value in values.items():
                with self.subTest(key=key, value=value), patch.dict(target, {key: value}), self.assertRaises(ValueError):
                    survey.survey(self.world, 42, resolve("26.4.1"))

    def test_both_player_layouts_guard_generation_and_maintenance(self):
        self.modern()
        profile = resolve("26.4.1")
        self.enterContext(patch.object(Path, "is_file", lambda p: p.name in {"ops.json", "whitelist.json"}))
        self.enterContext(patch.object(maintenance.runtime, "read", return_value=[]))
        for name in ("players/data", "players/stats", "players/advancements",
                     "playerdata", "stats", "advancements"):
            with self.subTest(folder=name):
                baseline = maintenance._players(self.root)
                folder = self.world / name
                folder.mkdir(parents=True)
                survey.survey(self.world, 42, profile)
                self.assertNotEqual(maintenance._players(self.root), baseline)
                with tempfile.TemporaryDirectory(dir=folder):
                    with self.assertRaisesRegex(ValueError, "player records"):
                        survey.survey(self.world, 42, profile)
                    with self.assertRaisesRegex(ValueError, "unexpected player record"):
                        maintenance._players(self.root)
        (self.world / "players/unknown").mkdir()
        with self.assertRaisesRegex(ValueError, "unknown player storage"):
            maintenance._players(self.root)
