"""Synthetic manifests only. No launcher, game files or network."""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from mcagent import modpack


class ModpackTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.curse = {"manifestType": "minecraftModpack", "manifestVersion": 1,
                      "minecraft": {"version": "1.20.1",
                                    "modLoaders": [{"id": "forge-47.2.0", "primary": True}]}}
        self.index = {"formatVersion": 1, "game": "minecraft", "name": "untrusted text",
                      "dependencies": {"minecraft": "1.21.1", "fabric-loader": "0.16.9"}}

    def loose(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return modpack.inspect_pack(path)

    def test_loose_and_archived_versions_match(self):
        for name, data, suffix, loader, version, game, java in (
            ("manifest.json", self.curse, ".zip", "forge", "47.2.0", "1.20.1", 17),
            ("modrinth.index.json", self.index, ".mrpack", "fabric", "0.16.9", "1.21.1", 21),
        ):
            with self.subTest(name=name):
                path = self.root / ("example" + suffix)
                with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
                    archive.writestr(name, json.dumps(data))
                    archive.writestr("overrides/manifest.json", "ignore")
                with patch("socket.create_connection", side_effect=AssertionError):
                    report = modpack.inspect_pack(path)
                self.assertFalse((self.root / "overrides").exists())
                self.assertEqual(report, self.loose(name, data))
                self.assertEqual((report["loader"], report["loader_version"]), (loader, version))
                self.assertEqual((report["minecraft_version"], report["vanilla_java_minimum"]), (game, java))
                self.assertTrue(report["vanilla_profile"])
                self.assertFalse(report["managed_modpack_install"] or report["runtime_verified"])
                self.assertNotIn("untrusted text", json.dumps(report))

    def test_java_25_profiles_do_not_certify_modpack_compatibility(self):
        for version in ("26.1", "26.1.1", "26.1.2", "26.2", "26.3"):
            with self.subTest(version=version):
                self.index["dependencies"]["minecraft"] = version
                report = self.loose("modrinth.index.json", self.index)
                self.assertTrue(report["vanilla_profile"])
                self.assertEqual(report["vanilla_java_minimum"], 25)
                self.assertFalse(report["managed_modpack_install"] or report["runtime_verified"])

    def test_early_neoforge_game_prefix(self):
        self.curse["minecraft"]["modLoaders"][0]["id"] = "neoforge-1.20.1-47.1.106"
        self.index["dependencies"] = {"minecraft": "1.20.1", "neoforge": "47.1.106"}
        for name, data in (("manifest.json", self.curse), ("modrinth.index.json", self.index)):
            self.assertEqual(self.loose(name, data)["loader_version"], "47.1.106")

    def test_other_loaders_and_unknown_release(self):
        self.curse["minecraft"]["modLoaders"][0]["id"] = "neoforge-20.2.1-beta"
        report = self.loose("manifest.json", self.curse)
        self.assertEqual((report["loader"], report["loader_version"]), ("neoforge", "20.2.1-beta"))
        self.index["dependencies"] = {"minecraft": "1.18.2", "quilt-loader": "0.18.1"}
        report = self.loose("modrinth.index.json", self.index)
        self.assertEqual(report["loader"], "quilt")
        self.assertFalse(report["vanilla_profile"])
        self.assertIsNone(report["vanilla_java_minimum"])

    def test_reject_inexact_ambiguous_and_malformed_metadata(self):
        for change in ({"formatVersion": True}, {"game": "other"}, {"dependencies": []},
                       {"dependencies": {"minecraft": "latest", "forge": "47.2.0"}},
                       {"dependencies": {"minecraft": "1.21", "fabric-loader": "0.16.x"}},
                       {"dependencies": {**self.index["dependencies"], "forge": "52.0.1"}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.loose("modrinth.index.json", {**self.index, **change})
        for change in ({"manifestVersion": 2}, {"minecraft": None}, {"minecraft": {"modLoaders": []}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.loose("manifest.json", {**self.curse, **change})
        path = self.root / "manifest.json"
        path.write_bytes(b'{"sensitive":1,"sensitive":2}')
        with self.assertRaisesRegex(ValueError, "unique keys") as failure:
            modpack.inspect_pack(path)
        self.assertNotIn("sensitive", str(failure.exception))

    def test_reject_invalid_archive_or_multiple_root_manifests(self):
        path = self.root / "pack.zip"
        path.write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "invalid modpack archive"):
            modpack.inspect_pack(path)
        for names in (["nested/manifest.json"], ["manifest.json", "modrinth.index.json"]):
            with zipfile.ZipFile(path, "w") as bundle:
                for name in names:
                    bundle.writestr(name, json.dumps(self.curse))
            with self.assertRaisesRegex(ValueError, "exactly one"):
                modpack.inspect_pack(path)

    @patch.object(modpack, "MAX_MANIFEST", 32)
    def test_size_bounds_apply_to_loose_and_compressed_manifests(self):
        with self.assertRaises(ValueError):
            self.loose("manifest.json", self.curse)
        path = self.root / "pack.zip"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr("manifest.json", json.dumps(self.curse))
        with self.assertRaisesRegex(ValueError, "oversized"):
            modpack.inspect_pack(path)
