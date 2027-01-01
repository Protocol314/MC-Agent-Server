"""Freeze the 92c10a4 deployment handoff before introducing a second format."""
import unittest

from mcagent.job import digest
from mcagent.versions import LEGACY, RELEASES
from mcagent.world import generator
from tools.check_plan import ROOT

# Columns are 1.20.1, 1.21.7, 26.4, 26.4.1, then the omitted-version case if allowed.
APPROVALS = {
    "city": (
        "a6a908977e80362b04e4d6a454e8fe3515526053e3a7e2f5fae1224c07c64fa4",
        "12078bc720eb6395cdeff5a84cbc4fd347e838b3796b35ffb34aebbbc1be1857",
        "345cdc3dbdebe25fceb90d7a04221eece2c3fe834ebb8d43ee5af1d38783fdd7",
        "850eaa5d8498ea60d39efa172f97bc8e3c1a27c7791dba28c803f3ad1c0e3a0e",
        "7044e12f38e719319ce539ab125fb5b63c233f87d2994f6ed3d50570b027f2ba"),
    "village": (
        "756b3bd45cb3fb51cfa4b6e7530a909cb944bcf1f56b758c6b71b1adada70f2b",
        "5caf32c3cab17d67bda4bcd2b3eea9d3cc3d572cf742f181a0075241e6eaa287",
        "04b75d84755755857c7ab623f8868971ea4dba79c18960f2f9f3ae01c742c63d",
        "4510efc50112e9261ea6a3289e9766dc7cabc59d07b866ca90f2fca9aa400e9c",
        "eaa8228ac414ef546a756f9dba7eb60b91a38daaee518098c1a9a06d77d20934"),
    "survival": (
        "5b0d0caf098c1f22e906b4093bf0375d5b1a91c366a5a558ad21b477285e24ef",
        "ca66ad265d38d717e50f21dddc2b1ed2519e72e2d23ce48b50eebcbd1c71b01c",
        "94ddabf574e406f9cb0fea9664e7a142b103fcb4327aaf21a09cbeb1df8eb100",
        "0d7410faf2b9ca9e96ac02a681dff25fc93254a91e24695063a28624c55a4cc5"),
    "quest": (
        "e9d60636b1f1ae1908e8be90f6052d0258eccf800b059396be6bf0a76278714d",
        "bf6b5b523448789dc159df4e84d1e47be7abb12c759107af7ed76abe3c548eec",
        "46e01697c8e0c5cfe1a68e96a2413880085bd2449364b07611a990d99e4f836c",
        "023466fc978bf1261790b64088a7366dcb5b637cfadd537314fe7a1ae98ac5b2")
}

# Includes every entrance, road, protected center and quest coordinate.
LAYOUTS = {
    "city": (4092, "cd18b7fe9f338961cc4cef485ecbe3402c02607c74b01038ef5316053cb28e29"),
    "village": (60, "9af2460d019aa9b8dd13438c0c9ec4df5f7177c8739e4c27a3cff06b18d4f715"),
    "survival": (0, "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945"),
    "quest": (252, "80c49ade4959dc4c985b88cac1e66e669b3de1203b8adeac180459b8def0bdb4")
}


class OriginalDeployments(unittest.TestCase):
    def test_legacy_matrix(self):
        self.assertEqual(LEGACY, "1.21.7")
        pins = ("1.20.1", "1.21.7", "26.4", "26.4.1")
        for name, approvals in APPROVALS.items():
            spec = generator.specification(ROOT / "examples" / f"{name}.json")
            self.assertEqual(spec["minecraft_version"], "26.4.1")
            for version in RELEASES:
                with self.subTest(name=name, version=version):
                    report = generator.design(dict(spec, minecraft_version=version))
                    self.assertEqual(report["version"], version)
                    self.assertEqual((report["chunks"], digest(report["districts"])), LAYOUTS[name])
                    if version in pins:
                        self.assertEqual(report["city_sha256"], approvals[pins.index(version)])
            if name in ("city", "village"):
                del spec["minecraft_version"]
                result = generator.design(spec)
                self.assertEqual((result["version"], result["city_sha256"]), (LEGACY, approvals[-1]))
