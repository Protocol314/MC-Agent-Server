"""Input separation, review identity and capability boundaries for format 2."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mcagent import catalog, deploy, installer, runtime
from mcagent.__main__ import arguments, main
from mcagent.versions import RELEASES
from mcagent.world import generator
from tools.check_plan import ROOT, check


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = self.tmp / "input.json"
        self.spec = catalog.template("farmstead")

    def read(self, value):
        self.path.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")
        return generator.specification(self.path)

    def output(self, *args):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(list(args)), 0)
        return json.loads(out.getvalue())

    def test_registry_and_exports(self):
        catalog.VALIDATOR.check_schema(catalog.SCHEMA)
        listing = self.output("catalog")
        self.assertEqual(set(listing["versions"]), set(RELEASES))
        for name, meta in listing["presets"].items():
            with self.subTest(name=name):
                spec = self.output("catalog", name)
                self.assertEqual(spec, generator.specification(ROOT / "examples" / f"{name}.json"))
                if "revision" in meta:
                    self.assertEqual((spec["preset"], spec["preset_revision"]), (name, meta["revision"]))
        with self.assertRaises(ValueError):
            catalog.template("../examples/live/plan")

    def test_all_map_and_release_pairs_through_the_dry_run_cli(self):
        digests = set()
        with (patch.object(runtime, "managed_home", return_value=self.tmp),
              patch.object(runtime, "capacity", return_value={"disk_free_mb": 16384, "available_mb": 8192}),
              patch.object(installer, "java_source", return_value="fixture"),
              patch("mcagent.server.check_ports"), patch.object(runtime, "install", side_effect=AssertionError),
              patch.object(runtime, "locked", side_effect=AssertionError)):
            for name, meta in catalog.PRESETS.items():
                spec = catalog.template(name)
                path = str(ROOT / "examples" / f"{name}.json")
                for version, profile in RELEASES.items():
                    with self.subTest(name=name, version=version):
                        result = self.output("deploy", path, "--dry-run", "--version", version)
                        self.assertTrue(result["dry_run"])
                        self.assertEqual((result["version"], result["java"], result["blockers"]),
                                         (version, profile.java, []))
                        approval = catalog.approval(dict(spec, minecraft_version=version))
                        self.assertEqual(approval, result["city_sha256"])
                        digests.add(approval)
                        self.assertEqual(meta["stage"], "managed")
                        if "deployment_format" in spec:
                            self.assertFalse(result["requires_private_trial"])
                            self.assertFalse(result["runtime_observed"])
        self.assertEqual(len(digests), len(catalog.PRESETS) * len(RELEASES))
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_negative_examples_are_rejected_or_blocked(self):
        data = catalog.listing()
        self.assertEqual(data["counts"]["static_combinations"], {"managed": 972, "trial": 0})
        self.assertEqual(data["counts"]["candidates"], 36)
        for key, check_data in data["checks"].items():
            self.assertTrue((ROOT / check_data["evidence"]).is_file())
            spec = {**catalog.template(key), **check_data["reject"]}
            with self.subTest(key=key):
                try:
                    proposal = self.read(spec)
                except ValueError:
                    continue
                self.assertTrue(generator.design(proposal)["blockers"])

    def test_no_plan_or_legacy_field_smuggling(self):
        with self.assertRaises(ValueError):
            check(self.spec)
        for spec in (dict(self.spec, mode="plan-only"), dict(self.spec, schema_version=1),
                     dict(self.spec, size=256), dict(self.spec, features=[]), dict(self.spec, server_type="quest"),
                     dict(catalog.template("village"), deployment_format=2),
                     dict(catalog.template("survival"), preset="farmstead"),
                     {k: v for k, v in self.spec.items() if k != "deployment_format"}):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                self.read(spec)

    def test_limits_and_unknown_inputs(self):
        area = self.spec["build_areas"][0]
        for changes in ({"seed": 2**63}, {"seed": -2**63-1}, {"seed": False}, {"seed": 1.0},
                        {"preset": "city"}, {"preset_revision": 2}, {"minecraft_version": "latest"},
                        {"deployment_format": True}, {"protected_chunks": [[2, 0, 2, 1]]},
                        {"build_areas": [area]*65}, {"build_areas": [area, area]},
                        {"build_areas": [dict(area, width=-1)]}, {"build_areas": [dict(area, id="x\n")]},
                        {"backup_hours": 0}, {"backup_hours": 169}, {"options": {"command": "run"}},
                        {"options": {"beds_per_side": 7}}, {"play_border": {"center": [0, 0], "side_blocks": 400001}}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.read({**self.spec, **changes})
        for raw in ('{"seed":1,"seed":2}', " " * 65536, "[" * 2000 + "]" * 2000):
            with self.assertRaises(ValueError):
                self.read(raw)
        for seed in (-(2**63), 2**63-1):
            self.assertEqual(self.read(dict(self.spec, seed=seed))["seed"], seed)

    def test_approval_includes_config_and_generator(self):
        original = catalog.approval(self.spec)
        for change in ({"seed": 1}, {"options": {"beds_per_side": 3}}, {"protected_chunks": []},
                       {"minecraft_version": "1.21.7"}, {"backup_hours": 1}):
            self.assertNotEqual(original, catalog.approval(dict(self.spec, **change)))
        with patch.object(catalog, "GENERATOR_REVISION", 99):
            self.assertNotEqual(original, catalog.approval(self.spec))
        with patch.object(catalog, "content_hash", return_value="0"*64):
            self.assertNotEqual(original, catalog.approval(self.spec))

    def test_review_does_not_install_or_hide_preflight_blockers(self):
        path = str(ROOT / "examples/farmstead.json")
        with (patch.object(runtime, "managed_home", return_value=self.tmp),
              patch.object(installer, "java_source", return_value=None),
              patch.object(runtime, "locked") as lock):
            report = self.output("deploy", path, "--dry-run", "--version", "1.20.1")
            self.assertEqual(report["version"], "1.20.1")
            self.assertEqual(report["stage"], "managed")
            self.assertFalse(report["requires_private_trial"])
            self.assertFalse(report["runtime_observed"])
            self.assertTrue(any("JRE" in x for x in report["blockers"]))
            args = arguments(["deploy", path, "--approve", catalog.approval(self.spec)])
            with self.assertRaisesRegex(ValueError, "accept-eula"):
                deploy.deploy(self.tmp, self.spec, args)
            args.accept_eula = True
            args.private_trial = True
            with patch.dict(catalog.PRESETS["farmstead"], {"stage": "design"}), self.assertRaisesRegex(
                    ValueError, "design only"):
                deploy.deploy(self.tmp, self.spec, args)
            lock.assert_not_called()
        self.assertEqual(list(self.tmp.iterdir()), [])
