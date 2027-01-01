"""Offline mask arithmetic, synthetic partial records and browser parity."""
import json
import random
import shutil
import subprocess
import unittest
import zlib

from mcagent import catalog
from mcagent.versions import RELEASES, city_release
from mcagent.world import anvil, generator, partial, space, terrain
from mcagent.world.layout import compile_layout
from mcagent.world.structures import BLOCKS, INDEX
from tools.check_plan import ROOT


def region(x, z, w, d, name="zone"):
    return {"id": name, "origin": [x, z], "width": w, "depth": d}


def spec(*areas, protected=()):
    return dict(catalog.template("farmstead"), build_areas=list(areas), protected_chunks=list(protected))


def random_cases():
    rng = random.Random(42)
    for _ in range(32):
        areas = [region(rng.randint(-40, 40), rng.randint(-40, 40),
                        rng.randint(1, 48), rng.randint(1, 48), f"zone{i}")
                 for i in range(rng.randint(1, 5))]
        yield spec(*areas, protected=[[-1,-1,1,1], [0,-1,2,2]])


class Scopes(unittest.TestCase):
    def test_small_exhaustive_cross_check(self):
        for s in random_cases():
            bounds = space.scope(s)
            columns = {(x, z) for a in s["build_areas"] for l, t, r, b in [space.box(a)]
                       for x in range(l, r) for z in range(t, b)}
            editable = {(x, z) for x, z in columns if not any(
                l <= x//16 < r and t <= z//16 < b for l,t,r,b in s["protected_chunks"])}
            chunks = {(x//16, z//16) for x, z in editable}
            summary = bounds.summary()
            self.assertEqual((summary["columns_requested"], summary["columns"], summary["chunks"]),
                             (len(columns), len(editable), len(chunks)))
            self.assertEqual(set(bounds), {(x//32, z//32) for x, z in chunks})
            visited = set()
            for (rx, rz), batch in bounds.items():
                self.assertTrue(0 < len(batch) <= 1024)
                for cx, cz in batch:
                    self.assertEqual((cx//32, cz//32), (rx, rz))
                    self.assertNotIn((cx, cz), visited)
                    visited.add((cx, cz))
                    mask = bounds.mask(cx, cz)
                    self.assertEqual(bytes((16*cx + i%16, 16*cz + i//16) in editable
                                           for i in range(256)), mask)
            self.assertEqual(visited, chunks)

    def test_boundary_values(self):
        for size in (20, 51, 375, 501, 1001, 4096, 10000, 400000):
            a = region(-(size//2), -(size//2), size, size)
            summary = space.scope(spec(a)).summary()
            self.assertEqual(summary["columns"], size**2)
            self.assertEqual(summary["chunks"], ((size-size//2+15)//16 + (size//2+15)//16)**2)
        central = space.scope(spec(region(-5000, -5000, 10000, 10000))).summary()
        self.assertEqual((central["chunks"], central["regions"]), (626**2, 400))
        self.assertEqual(central["minimum_bytes"], 626**2*4096 + 400*8192)
        for i in (-513, -512, -17, -16, -1, 0, 15, 16, 511, 512):
            a = space.scope(spec(region(i, i, 1, 1)))
            self.assertEqual(list(a.items()), [((i//512, i//512), [(i//16, i//16)])])
        self.assertEqual(space.scope(spec(region(-25, -25, 51, 51))).summary()["columns_preserved"], 1495)

    def test_border_size_is_not_work_area(self):
        small = spec(region(-512, -512, 1024, 1024), protected=[[-1,-1,1,1]])
        for side in (10000, 400000):
            request = dict(small, play_border={"center": [0,0], "side_blocks": side})
            self.assertEqual(space.scope(request).summary()["chunks"], 4092)
            self.assertIs(space.scope(request), space.scope(small))
        border = {"center": [1024,0], "side_blocks": 256}
        self.assertEqual(len(space.issues(dict(small, play_border=border))), 2)
        self.assertTrue(space.issues(spec(region(-25,-25,51,51), protected=[[-3,-3,3,3]])))
        self.assertTrue(space.issues(spec(region(0,0,16384,16384))))
        # Never iterate a huge request to decide that it cannot run.
        self.assertTrue(catalog.review(spec(region(0,0,400000,400000)))["blockers"])

    def test_union_and_conflicting_landmarks(self):
        a = region(32,32,64,64)
        s = spec(a, region(64,32,64,64,"extra"))
        self.assertEqual(space.scope(s).summary()["columns"], 96*64)
        with self.assertRaisesRegex(ValueError, "overlaps"):
            compile_layout(s)
        for protected in ([[2,2,3,3]], [[1,1,6,6]]):
            with self.assertRaisesRegex(ValueError, "protected"):
                compile_layout(spec(a, protected=protected))
        disjoint = spec(a, region(96,32,64,64,"extra"))
        self.assertEqual(len(compile_layout(disjoint).landmarks), 2)

    @unittest.skipUnless(shutil.which("node"), "requires Node.js")
    def test_browser_and_python_totals(self):
        cases = list(random_cases()) + [catalog.template("farmstead"),
            spec(region(-200000,-200000,400000,400000)), spec(region(-5000,-5000,10000,10000))]
        script = """require('./assets/map-space.js');
        const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));
        process.stdout.write(JSON.stringify(cases.map(MCMapSpace.summary)));"""
        out = subprocess.run(["node", "-e", script], cwd=ROOT, check=True, capture_output=True,
                             input=json.dumps(cases), text=True, timeout=30)
        self.assertEqual(json.loads(out.stdout), [space.scope(s).summary() for s in cases])


class PartialChunks(unittest.TestCase):
    def setUp(self):
        self.spec = catalog.template("farmstead")
        self.profile = city_release(self.spec)
        self.scope = space.scope(self.spec)

    def test_four_beds_and_preserved_neighbors(self):
        summary = generator.design(self.spec)
        self.assertEqual((summary["columns"], summary["columns_preserved"]), (2601, 1495))
        self.assertEqual(summary["districts"][0]["beds"], 4)
        for (rx, rz), coords in generator.regions(self.spec).items():
            for cx, cz in coords:
                slot, payload = generator.build((self.spec, cx, cz))
                mask = self.scope.mask(cx, cz)
                self.assertEqual(slot, cx % 32 + cz % 32*32)
                partial.guard("region", None, payload, self.profile, cx, cz, mask)
                for i, col in enumerate(terrain.columns(self.spec, cx, cz)):
                    if not mask[i]:
                        self.assertEqual(col, terrain.FLAT)
        self.assertEqual(terrain.columns(self.spec, 0, 0), [terrain.FLAT]*256)
        self.assertEqual(terrain.columns(self.spec, 800, -900), [terrain.FLAT]*256)

    def test_rejects_foreign_columns_corruption_or_side_effects(self):
        cx, cz = 2, -2
        mask = self.scope.mask(cx, cz)
        proposed = generator.build((self.spec, cx, cz))[1]
        initial = [terrain.FLAT] * 256
        raw = anvil.chunk(cx, cz, initial, BLOCKS, self.profile)
        safe = b"\x02" + zlib.compress(raw)
        partial.guard("region", safe, proposed, self.profile, cx, cz, mask)
        initial[0] = terrain.BASE + bytes([INDEX["stone"]])
        other = anvil.chunk(cx, cz, initial, BLOCKS, self.profile)
        for bad in [safe[:-5], safe+b"?", b"\x04", b"\x03"+other, b"\x03"+raw.replace(b"block_ticks",b"other_ticks")]:
            with self.assertRaises(ValueError):
                partial.guard("region", bad, proposed, self.profile, cx, cz, mask)
        for store in ("entities", "poi"):
            with self.assertRaises(ValueError):
                partial.guard(store, safe, proposed, self.profile, cx, cz, mask)
        with self.assertRaises(ValueError):
            partial.guard("region", safe, proposed, self.profile, cx, cz, bytes(256))
        with self.assertRaises(ValueError):
            partial.guard("region", safe, zlib.compress(other), self.profile, cx, cz, mask)

    def test_all_releases_flat_edge(self):
        for version, profile in RELEASES.items():
            s = dict(self.spec, minecraft_version=version)
            with self.subTest(version=version):
                payload = generator.build((s, 2, -2))[1]
                partial.guard("region", None, payload, profile, 2, -2, self.scope.mask(2,-2))
