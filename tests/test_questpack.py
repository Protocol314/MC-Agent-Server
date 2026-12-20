"""Check the Vanilla quest data entirely in memory, without running Minecraft."""
import json
import unittest
from dataclasses import replace

from mcagent.questpack import files
from mcagent.versions import RELEASES, resolve


class QuestPackTests(unittest.TestCase):
    def test_exact_pack_versions_and_paths(self):
        # Expected data pack formats by ascending Vanilla DataVersion.
        formats = [12, 15, 15, 18, 26, 26, 41, 41, 48, 48, 57, 57, 61, 71, 80, 81, 81,
                   [88, 0], [88, 0], [94, 1], [101, 1], [101, 1], [101, 1], [107, 1],
                   [121, 0], [129, 0], [129, 0]]
        profiles = sorted(RELEASES.values(), key=lambda profile: profile.data_version)
        for profile, expected in zip(profiles, formats, strict=True):
            with self.subTest(version=profile.version):
                release = tuple(map(int, profile.version.split(".")))
                output = files(profile)
                self.assertEqual(output, files(profile))
                self.assertTrue(all(isinstance(data, bytes) for data in output.values()))
                pack = json.loads(output.pop("pack.mcmeta"))["pack"]
                self.assertIn("Sun Gate", pack.pop("description"))
                if release < (1, 21, 9):
                    self.assertEqual(pack, {"pack_format": expected})
                else:
                    self.assertEqual(pack, {"min_format": expected, "max_format": expected})
                folder = "advancements" if release < (1, 21) else "advancement"
                self.assertEqual(set(output), {f"data/mcagent/{folder}/{name}.json"
                                               for name in ("guide", "ruins", "return")})
                for path, data in output.items():
                    entry = json.loads(data)
                    self.assertNotIn("rewards", entry)
                    display = entry["display"]
                    self.assertFalse(display["announce_to_chat"])
                    self.assertTrue(display["show_toast"])
                    icon = "item" if release < (1, 20, 5) else "id"
                    self.assertTrue(display["icon"][icon].startswith("minecraft:"))
                    if path.endswith("/guide.json"):
                        self.assertNotIn("parent", entry)
                        self.assertEqual(entry["criteria"], {"start": {"trigger": "minecraft:tick"}})
                        self.assertEqual(display["background"].endswith(".png"), release < (1, 21, 5))
                    else:
                        self.assertNotIn("background", display)

    def test_every_stop_and_return_are_enforced_per_player_across_releases(self):
        for version, profile in RELEASES.items():
            with self.subTest(version=version):
                release = tuple(map(int, version.split(".")))
                entries = {path.split("/")[-1]: json.loads(data) for path, data in files(profile).items()}
                ruins, home = entries["ruins.json"], entries["return.json"]
                self.assertEqual(ruins["parent"], "mcagent:guide")
                self.assertEqual(home["parent"], "mcagent:ruins")
                stops = {"marker_1": 24, "marker_2": 56, "marker_3": 88, "sun_gate": 104}
                self.assertEqual(ruins["requirements"], [[key] for key in stops])
                self.assertEqual(home["requirements"], [["home"]])
                self.assertEqual(ruins["criteria"].keys(), stops.keys())
                self.assertEqual(home["criteria"].keys(), {"home"})
                for name, x in {**stops, "home": 0}.items():
                    criterion = (ruins if x else home)["criteria"][name]
                    self.assertEqual(criterion["trigger"], "minecraft:location")
                    player = criterion["conditions"]["player"]
                    if release < (26, 3):
                        [player] = player
                        self.assertEqual(player["condition"], "minecraft:entity_properties")
                    else:
                        self.assertEqual(player["type"], "minecraft:entity_properties")
                    self.assertEqual(player["entity"], "this")
                    predicate = player["predicate"]
                    location = predicate.pop("location" if release < (26, 2) else "minecraft:location")
                    self.assertEqual(location["dimension"], "minecraft:overworld")
                    r = 3 if x else 8
                    self.assertEqual(location["position"], {
                        "x": {"min": x - r, "max": x + r},
                        "y": {"min": 65, "max": 67}, "z": {"min": -r, "max": r},
                    })
                    if x:
                        self.assertEqual(predicate, {})
                    else:
                        progress = {"advancements": {"mcagent:ruins": True}}
                        if release < (26, 2):
                            expected = {"type_specific": {"type": "minecraft:player", **progress}}
                        else:
                            expected = {"minecraft:type_specific/player": progress}
                        self.assertEqual(predicate, expected)

    def test_reject_unknown_or_inconsistent_profile(self):
        profile = resolve("26.4.1")
        for changed in (replace(profile, version="latest"), replace(profile, data_version=0)):
            with self.assertRaises(ValueError):
                files(changed)
