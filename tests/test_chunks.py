"""Exercise Anvil encoding for each pinned release entirely in memory."""
import unittest

from mcagent.versions import RELEASES, resolve
from mcagent.world.anvil import chunk
from mcagent.world.survey import decode
from mcagent.world.validator import validate_chunk

BLOCKS = ("air", "stone", "grass_block", "water")
COLUMNS = [b"\x01" * 128 + bytes([2 + i % 2]) for i in range(256)]


class ChunkTests(unittest.TestCase):
    def test_release_fields_and_round_trip(self):
        for version, profile in RELEASES.items():
            with self.subTest(version=version):
                raw = chunk(-1, 2, COLUMNS, BLOCKS, profile)
                root = decode(raw)
                self.assertEqual(root["DataVersion"], profile.data_version)
                dual_biomes = version in {"26.4", "26.4.1"}
                self.assertEqual(root["status" if dual_biomes else "Status"], "minecraft:full")
                self.assertNotIn("Status" if dual_biomes else "status", root)
                self.assertEqual([s["Y"] for s in root["sections"]], list(range(-4, 20)))
                for section in root["sections"]:
                    plains = {"palette": ["minecraft:plains"]}
                    self.assertEqual(section["biomes"], plains)
                    if dual_biomes:
                        self.assertEqual(section["noise_biomes"], plains)
                    else:
                        self.assertNotIn("noise_biomes", section)
                use_ids = version in {"26.3", "26.4", "26.4.1"}
                name, props = ("id", "properties") if use_ids else ("Name", "Properties")
                self.assertEqual(root["sections"][8]["block_states"]["palette"], [
                    {name: "minecraft:air"},
                    {name: "minecraft:grass_block", props: {"snowy": "false"}},
                    {name: "minecraft:water", props: {"level": "0"}},
                ])
                validate_chunk(raw, -1, 2, COLUMNS, BLOCKS, profile)

    def test_reject_other_releases(self):
        for source in RELEASES.values():
            raw = chunk(-1, 2, COLUMNS, BLOCKS, source)
            for target in RELEASES.values():
                if source != target:
                    with self.subTest(source=source.version, target=target.version):
                        with self.assertRaises(ValueError):
                            validate_chunk(raw, -1, 2, COLUMNS, BLOCKS, target)

    def test_reject_relabeled_neighbor_formats_for_26_3(self):
        # 26.3 combines the newer block keys with the older section layout.
        target = resolve("26.3")
        for version in ("26.2", "26.4"):
            source = resolve(version)
            raw = chunk(-1, 2, COLUMNS, BLOCKS, source)
            relabeled = raw.replace(source.data_version.to_bytes(4), target.data_version.to_bytes(4), 1)
            self.assertEqual(decode(relabeled)["DataVersion"], target.data_version)
            with self.subTest(version=version), self.assertRaises(ValueError):
                validate_chunk(relabeled, -1, 2, COLUMNS, BLOCKS, target)

    def test_reject_mixed_or_corrupt_modern_data(self):
        profile = resolve("26.4.1")
        raw = chunk(-1, 2, COLUMNS, BLOCKS, profile)
        for old, new in ((b"status", b"Status"), (b"noise_biomes", b"noise_Biomes"),
                         (b"minecraft:plains", b"minecraft:desert"),
                         (b"\x00\x02id", b"\x00\x04Name"), (b"properties", b"Properties"),
                         (b"false", b"FALSE"), (b"minecraft:stone", b"minecraft:water")):
            with self.subTest(field=old), self.assertRaises(ValueError):
                validate_chunk(raw.replace(old, new, 1), -1, 2, COLUMNS, BLOCKS, profile)
        with self.assertRaisesRegex(ValueError, "decoded blocks"):
            validate_chunk(raw, -1, 2, COLUMNS[::-1], BLOCKS, profile)
