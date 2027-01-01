"""The generated columns must still support every advertised walkway."""
import unittest
from itertools import product

from mcagent import catalog
from mcagent.world import generator, terrain
from mcagent.world.layout import compile_layout
from mcagent.world.structures import INDEX


def settings(name, **changes):
    return catalog.validate(dict(catalog.template(name), **changes))


def ground(spec, x, z):
    return terrain.columns(spec, x//16, z//16)[x % 16 + 16*(z%16)]


class Settlements(unittest.TestCase):
    def test_five_profiles_all_supported_versions(self):
        for name in ("farmstead", "harbor", "three_centers", "hillside", "wild_no_structures"):
            for version in catalog.RELEASES:
                with self.subTest(name=name, version=version):
                    design = generator.design(settings(name, minecraft_version=version))
                    self.assertEqual(design["blockers"], [])
                    self.assertFalse(design["runtime_observed"])
                    self.assertEqual(design["stage"], "managed")
                    self.assertEqual(design["server_properties"]["generate-structures"], "false")
                    self.assertEqual(design["chunks"] == 0, name == "wild_no_structures")
                    if name != "wild_no_structures":
                        self.assertEqual(generator.crossing_block(settings(name)), "grass_block")

    def test_connections_and_entrances(self):
        for name, total in (("three_centers",144), ("hillside",12)):
            spec = settings(name)
            layout = compile_layout(spec)
            doors = [tuple(p) for d in layout.landmarks for p in d["entrances"]]
            self.assertEqual(len(set(doors)), total)
            self.assertGreater(layout.walk_steps, total)
            self.assertEqual(len({y for x,y,z in doors}), 3 if name == "hillside" else 1)
            for x,y,z in doors:
                col = ground(spec, x, z)
                self.assertEqual(col[y+63], INDEX["oak_planks"])
                self.assertFalse(any(col[y+64:y+66]))
            # Exercise real encoding of an occupied cell in every district.
            for d in layout.landmarks:
                x, _, z = d["entrances"][0]
                generator.build((spec, x//16, z//16))

    def test_links_must_be_valid_and_connected(self):
        spec = settings("three_centers")
        for links in ([], [["west","unknown"]], [["west","north"],["north","west"]]):
            with self.subTest(links=links):
                self.assertTrue(generator.design(dict(spec, links=links))["blockers"])
        for field, value in (("center",[0,-512]), ("radius",24), ("id","north"),
                             ("center",[99999,0]), ("center",[0,0])):
            s = settings("three_centers")
            s["districts"][0][field] = value
            if value == [0,0]:
                s["protected_chunks"] = [[-20,-20,20,20]]
            with self.subTest(field=field, value=value):
                self.assertTrue(generator.design(s)["blockers"])

    def test_harbor_rotation_and_shoreline(self):
        spec = settings("harbor")
        rotated = settings("harbor", build_areas=[dict(id="site", origin=[-192,-384], width=384, depth=768)])
        for s in (spec, rotated):
            layout = compile_layout(s)
            site = layout.landmarks[0]
            self.assertEqual(len(site["bridges"]), 2)
            self.assertEqual(len(site["piers"]), 3)
            self.assertEqual(site["rotated"], s == rotated)
            for x,y,z in site["piers"]:
                col = ground(s, x, z)
                self.assertEqual(col[-1], INDEX["spruce_planks"])
                self.assertIn(INDEX["water"], col)
            for x, z in product((-362,-348,-180,0,180,348,361), (39,41,67,101,103)):
                a, b = (z,x) if s == rotated else (x,z)
                self.assertEqual(ground(spec,x,z), ground(s,a,b))
                generator.build((s, a//16, b//16))

    def test_inputs_affect_layout_or_fail_before_installation(self):
        for name, options, expected in (
                ("harbor", dict(piers=5, pier_length=48), 5),
                ("hillside", dict(levels=3, houses_per_level=3, rise=6), 9),
                ("farmstead", dict(beds_per_side=3), 9)):
            spec = settings(name, options=options)
            report = generator.design(spec)
            self.assertEqual(report["blockers"], [])
            self.assertEqual(sum(m.get("houses",m.get("beds",len(m.get("piers", []))))
                                 for m in report["districts"]), expected)
        for name in ("harbor","three_centers","hillside","farmstead"):
            for key in ("size","difficulty","generate_structures","server_type"):
                with self.subTest(name=name, key=key), self.assertRaises(ValueError):
                    settings(name, **{key: False})
            report = generator.design(settings(name, build_areas=[dict(id="site", origin=[-3,-3], width=6, depth=6)]))
            self.assertTrue(report["blockers"])
        natural = settings("wild_no_structures")
        with self.assertRaises(ValueError):
            generator.regions(natural)
        for change in ({"generate_structures": True}, {"options": {}}, {"difficulty": "impossible"},
                       {"build_areas": settings("farmstead")["build_areas"]}):
            with self.assertRaises(ValueError):
                settings("wild_no_structures", **change)
