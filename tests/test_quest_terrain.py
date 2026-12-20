"""Walk the proposed quest in memory. Never create a world or run the game."""
import unittest
import zlib

from mcagent.versions import RELEASES
from mcagent.world import generator, quest, terrain
from mcagent.world.structures import INDEX
from mcagent.world.survey import decode
from tools.check_plan import ROOT, load_plan


class QuestTerrainTests(unittest.TestCase):
    def setUp(self):
        self.spec = load_plan(ROOT / "examples/quest.json")

    def test_route_fits_and_never_omits_a_protected_landmark(self):
        for size in (256, 4096):
            quest.validate_route(dict(self.spec, size=size))
        for change in ({"size": 224}, {"size": 257}, {"size": 4128},
                       {"features": ["mountains", "roads"]},
                       {"features": ["roads", "quest_route", "river"]},
                       {"features": self.spec["features"] + ["houses"]},
                       {"protected_chunks": [[1, -1, 2, 0]]},
                       {"protected_chunks": [[7, 0, 8, 1]]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                quest.validate_route(dict(self.spec, **change))
        adjacent = [[-1, -1, 1, 1], [1, 1, 5, 4], [4, -4, 8, -1]]
        extra = dict(self.spec, protected_chunks=adjacent)
        for cx, cz in ((0, 0), (1, 1), (7, -2)):
            self.assertEqual(terrain.columns(extra, cx, cz), [terrain.FLAT] * 256)

    def test_round_trip_and_lit_waypoints(self):
        brief = next(item for item in terrain.districts(self.spec) if item["id"] == "quest_route")
        self.assertEqual(brief["chunks"], [1, -1, 8, 1])
        self.assertEqual(brief["waypoints"], [[24, 65, 0], [56, 65, 0], [88, 65, 0]])
        self.assertEqual(brief["ruins"], [104, 65, 0])
        self.assertEqual(brief["return_to"], [0, 65, 0])
        self.assertEqual(generator.crossing_block(self.spec), "grass_block")
        for size, seed in ((256, 42), (256, -5), (4096, 0)):
            spec = dict(self.spec, size=size, seed=seed)
            tiles = {(x, z): terrain.columns(spec, x, z) for x in range(8) for z in (-1, 0)}

            def column(x, z):
                return tiles[x // 16, z // 16][(z % 16) * 16 + x % 16]

            for x in range(113):
                for z in (-1, 0, 1):
                    run = column(x, z)
                    self.assertNotIn(run[128], (INDEX["air"], INDEX["water"]))
                    self.assertEqual(run.ljust(133, b"\0")[129:133], bytes(4), (size, seed, x, z))
            for x in (24, 56, 88, 104):
                self.assertEqual(column(x, 0)[128], INDEX["sea_lantern"])
            for i, color in enumerate(("red_wool", "blue_wool", "yellow_wool"), 1):
                for z in (-3, 3):
                    pylon = column(quest.WAYPOINTS[i - 1], z)[129:]
                    self.assertEqual(pylon.count(INDEX[color]), i)
                    self.assertIn(INDEX["sea_lantern"], pylon)
            self.assertGreater(len(column(96, 4)), 136)  # Ruined gate buttress
            self.assertEqual(column(96, 0)[135], INDEX["sea_lantern"])

    def test_deterministic_plots_inside_reserved_corridor(self):
        plots = quest.route_plots(42)
        self.assertEqual(plots, quest.route_plots(42))
        self.assertNotEqual(plots, quest.route_plots(43))
        self.assertEqual(set(plots), {(x, z) for x in range(1, 8) for z in (-1, 0)})

    def test_route_chunks_pass_the_validator_for_each_release(self):
        for version, profile in RELEASES.items():
            spec = dict(self.spec, minecraft_version=version)
            for cx, cz in ((1, -1), (3, 0), (5, -1), (6, 0), (7, -1)):
                with self.subTest(version=version, cx=cx, cz=cz):
                    # build validates the exact blocks, heightmaps and empty entity lists.
                    _, compressed = generator.build((spec, cx, cz))
                    chunk = decode(zlib.decompress(compressed))
                    self.assertEqual(chunk["DataVersion"], profile.data_version)
                    self.assertEqual(chunk["block_entities"], [])
