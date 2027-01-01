"""Interpret only our generated JSON predicates. No player, server or file access."""
import json
import unittest
from unittest.mock import patch

from mcagent import catalog, questpack
from mcagent.versions import city_release
from mcagent.world import generator
from mcagent.world.adventures import HOME, verify_route
from mcagent.world.layout import compile_layout
from mcagent.world.structures import INDEX


COURSES = ("forked_trail", "courtyard_maze", "roof_walk")


def predicates(files):
    for path, raw in files.items():
        if path.endswith(("pack.mcmeta", "/guide.json")):
            continue
        data = json.loads(raw)
        assert "rewards" not in data
        condition, = data["criteria"].values()
        check = condition["conditions"]["player"]
        pred = (check[0] if isinstance(check, list) else check)["predicate"]
        before = pred.get("type_specific", pred.get("minecraft:type_specific/player"))
        assert before["advancements"] == {data["parent"]: True}
        location = pred.get("location", pred.get("minecraft:location"))
        assert location["dimension"] == "minecraft:overworld"
        yield path.rsplit("/", 1)[1][:-5], data["parent"][8:], location["position"]


def step(rules, position, earned):
    for name, parent, box in rules:
        if parent in earned and all(box[axis]["min"] <= n <= box[axis]["max"]
                                    for axis, n in zip("xyz", position)):
            earned.add(name)


class CourseTests(unittest.TestCase):
    def test_all_releases_use_the_walked_route_and_player_predicate(self):
        for name, mandatory, optional in zip(COURSES, (6, 5, 5), (3, 2, 0)):
            spec = catalog.template(name)
            course = compile_layout(spec).course
            self.assertEqual(len(course.required), mandatory)
            self.assertEqual(len(course.visits), mandatory+optional)
            for version, profile in catalog.RELEASES.items():
                with self.subTest(name=name, version=version):
                    spec["minecraft_version"] = version
                    report = generator.design(spec)
                    self.assertEqual(report["blockers"], [])
                    self.assertFalse(report["runtime_observed"])
                    self.assertEqual(report["server_properties"]["gamemode"], "adventure")
                    rules = list(predicates(questpack.files(profile, spec)))
                    self.assertEqual(len(rules), mandatory+optional+1)
                    first, second = {"guide"}, {"guide"}
                    step(rules, HOME, first)
                    step(rules, course.visits["step_2"], first)
                    self.assertEqual(first, {"guide"})
                    for key in course.required:
                        step(rules, course.visits[key], first)
                        self.assertIn(key, first)
                        if key == "step_2":
                            first = set(json.loads(json.dumps(sorted(first))))
                            step(rules, HOME, first)
                            self.assertNotIn("return", first)
                            self.assertEqual(second, {"guide", "step_1"})
                        step(rules, course.visits[key], second)
                    for state in (first, second):
                        step(rules, HOME, state)
                        step(rules, HOME, state)
                        self.assertEqual(state, set(course.required) | {"guide", "return"})
                    for point in course.visits.values():
                        step(rules, point, first)
                    self.assertEqual(len(first), mandatory+optional+2)

    def test_floor_headroom_and_region_encoding_at_all_goals(self):
        for name in COURSES:
            spec = catalog.template(name)
            layout = compile_layout(spec)
            for x, y, z in layout.course.visits.values():
                column = layout.columns(x//16, z//16)[x%16 + (z%16)*16]
                self.assertEqual(column[y+63:], bytes([INDEX["sea_lantern"]]))
                generator.build((spec, x//16, z//16))
            self.assertGreater(layout.walk_steps, 150)
        self.assertEqual(len(layout.landmarks[0]["stairs"]), 2)
        self.assertEqual(compile_layout(catalog.template(COURSES[1])).landmarks[0]["rooms"], 7)

    def test_same_seed_short_and_full_paths_and_every_stair_width(self):
        trail = catalog.template("forked_trail")
        short = dict(trail, options=dict(required_stops=3, side_trails=0))
        for spec, count in ((short, 3), (trail, 9)):
            course = compile_layout(catalog.validate(spec)).course
            self.assertEqual(len(course.visits), count)
            self.assertEqual(len(questpack.files(city_release(spec), spec)), count+3)
        for height in (2, 3):
            for width in (3, 5, 7):
                spec = dict(catalog.template("roof_walk"), options=dict(height=height, path_width=width))
                self.assertFalse(catalog.blockers(spec))

    def test_missing_return_and_key_behind_its_own_door(self):
        for edges in ([("home", "goal", None)], [("home", "goal", "goal"), ("goal", "home", None)]):
            with self.assertRaisesRegex(ValueError, "locked or disconnected"):
                verify_route(["goal"], {"goal"}, edges)
        with self.assertRaisesRegex(ValueError, "detour"):
            verify_route(["a"], {"a", "b"}, [("home", "a", None), ("a", "home", None), ("a", "b", None)])

    def test_variants_and_protected_or_small_sites(self):
        for name, options in zip(COURSES, (dict(path_width=7, side_trails=0),
                                         dict(room_radius=10, corridor_width=7),
                                         dict(height=2, path_width=7))):
            spec = catalog.template(name)
            self.assertFalse(generator.design(dict(spec, options=options))["blockers"])
            with self.assertRaises(ValueError):
                catalog.validate(dict(spec, options={"rewards": True}))
            x, _, z = compile_layout(spec).course.visits["step_1"]
            for change in (dict(protected_chunks=[[x//16,z//16,x//16+1,z//16+1]]),
                           dict(build_areas=[dict(id="site",origin=[-5,-5],width=10,depth=10)])):
                report = generator.design(dict(spec, **change))
                self.assertTrue(report["blockers"])
                self.assertNotIn("quest_pack", report)
            previous = catalog.approval(spec)
            files = questpack.files(city_release(spec), spec)
            with patch.object(questpack, "files", return_value={**files, "pack.mcmeta": b"other"}):
                self.assertNotEqual(catalog.approval(spec), previous)
