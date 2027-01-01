"""Compare the browser's surface samples to the offline generator, without a save."""
import json
import shutil
import subprocess
import unittest
from itertools import product

from mcagent.world import generator, terrain
from mcagent.world.structures import BLOCKS
from tools.check_plan import ROOT

NODE = shutil.which("node")
SAMPLE = """
if (!globalThis.crypto) globalThis.crypto = require('crypto').webcrypto;
require('./assets/map-random.js');
require('./assets/map-catalog.js');
require('./assets/map-terrain.js');
const {spec, chunks, landmarks} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
MCMapTerrain.build(spec).then(map => {
  const surfaces = chunks.map(([cx, cz]) => Array.from({length: 256}, (_, i) => {
    const {y, block} = map.at(cx * 16 + i % 16, cz * 16 + Math.floor(i / 16));
    return [y, block];
  }));
  const kinds = landmarks.map(([x, z]) => map.at(x, z).kind);
  process.stdout.write(JSON.stringify({size: map.size, blocks: MCMapTerrain.blocks, surfaces, kinds}));
}).catch(error => { console.error(error); process.exitCode = 1; });
"""


@unittest.skipUnless(NODE, "Node.js is needed for offline web preview parity checks")
class MapPreviewTests(unittest.TestCase):
    def test_browser_loads_preview_assets_in_order(self):
        page = (ROOT / "index.html").read_text(encoding="utf-8")
        offset = 0
        assets = ("map-random", "map-catalog", "map-terrain", "map-space", "map-model",
                  "map-venues", "map-layout", "map-preview", "map-editor", "operation-plans", "site")
        for asset in assets:
            src = f"assets/{asset}.js"
            offset = page.index(f'<script src="{src}"></script>', offset)
        # Parse all the local scripts in one process without executing the DOM code.
        syntax = """for(const src of process.argv.slice(1))
            new (require("node:vm").Script)(require("node:fs").readFileSync(src,"utf8"),{filename:src});"""
        subprocess.run([NODE, "-e", syntax, *(f"assets/{a}.js" for a in assets)],
                       cwd=ROOT, timeout=60, check=True)
        site = (ROOT / src).read_text(encoding="utf-8")
        self.assertIn("MCMapEditor(example)", site)
        self.assertIn("MCOperations.mount", site)
        self.assertNotIn("<script>", page)
        self.assertIn("connect-src 'none'", page)
        self.assertIn("script-src 'self'", page)
        editor = (ROOT / "assets" / "map-editor.js").read_text(encoding="utf-8")
        self.assertIn("MCMapPreview.update(spec,current,report.map)", editor)

    def compare(self, spec, chunks, landmarks=None):
        chunks = list(chunks)
        landmarks = landmarks or {}
        # The editor keeps seeds as decimal strings even beyond Number.MAX_SAFE_INTEGER.
        request = {"spec": dict(spec, seed=str(spec["seed"])), "chunks": chunks,
                   "landmarks": list(landmarks)}
        result = subprocess.run([NODE, "-e", SAMPLE], cwd=ROOT, timeout=60, encoding="utf-8",
                                input=json.dumps(request), capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        preview = json.loads(result.stdout)
        self.assertEqual(preview["size"], spec["size"])
        self.assertEqual(preview["blocks"], list(BLOCKS))
        self.assertEqual(preview["kinds"], list(landmarks.values()))
        for (cx, cz), samples in zip(chunks, preview["surfaces"], strict=True):
            columns = terrain.columns(spec, cx, cz)
            for i, (column, actual) in enumerate(zip(columns, samples, strict=True)):
                surface = column.rstrip(b"\0")  # Air is palette index zero. The first block is at Y=-64.
                expected = [len(surface) - 65, BLOCKS[surface[-1]]]
                self.assertEqual(actual, expected, (cx * 16 + i % 16, cz * 16 + i // 16))

    def test_small_maps_and_feature_toggles(self):
        village = generator.specification(ROOT / "examples/village.json")
        for features in (village["features"], [], ["river"], ["mountains"], ["houses", "castle"]):
            with self.subTest(features=features):
                self.compare(dict(village, features=features, seed=-5), product(range(-4, 4), repeat=2))

    def test_city_structures_bridges_ridges_and_edges(self):
        city = generator.specification(ROOT / "examples/city.json")
        landmarks = {(0, 0): "protected", (-32, 0): "road", (-24, -24): "houses",
                     (0, -24): "castle", (8, 21): "market", (56, 1): "bridge", (56, 8): "river"}
        for size, seed in ((1024, 42), (4096, -(2**63)), (4096, 2**63 - 1)):
            with self.subTest(size=size, seed=seed):
                n = size // 32
                axis = (-n, -n + 2, -7, -2, -1, 0, 1, 2, 3, 4, 6, n - 2, n - 1)
                self.compare(dict(city, size=size, seed=seed), product(axis, repeat=2), landmarks)

    def test_quest_markers_gate_and_ruins(self):
        quest = generator.specification(ROOT / "examples/quest.json")
        landmarks = {(x, 0): "quest_route" for x in (24, 56, 88, 96, 104)}
        self.compare(quest, product(range(-8, 8), repeat=2), landmarks)
        self.compare(dict(quest, size=352, seed=-(2**63)), product(range(1, 8), (-1, 0)), landmarks)
