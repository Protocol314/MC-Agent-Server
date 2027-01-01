"""Private border and recovery checks with synthetic inputs only."""
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from mcagent import backup, border, capacity, catalog, profiles, runtime, server
from mcagent.versions import RELEASES, resolve
from mcagent.world import anvil, generator, space, terrain
from mcagent.world.validator import validate_chunk
from tools.measure_generation import compare_borders, measure


class CapacityTests(unittest.TestCase):
    def test_border_is_not_an_edit_or_a_capacity_grant(self):
        first, second = compare_borders()
        self.assertEqual(first["edit"],second["edit"])
        self.assertEqual(first["edit"]["chunks"],4092)
        self.assertEqual(first["border"]["intersected_chunks"],626**2)
        self.assertEqual(second["border"]["intersected_chunks"],25000**2)
        self.assertEqual(first["chunk_boxes"],second["chunk_boxes"])
        self.assertLess(second["geometry_peak_bytes"],max(first["geometry_peak_bytes"]*2,65536))
        spec = catalog.template("three_centers")
        small = capacity.estimate(spec,baseline_bytes=20*capacity.MIB)
        self.assertGreater(small["free_required_mb"],4096)
        self.assertEqual(small["offline_writes"],16380)
        with self.assertRaisesRegex(ValueError,"recovery"):
            capacity.require_available(spec,4096)
        spec["build_areas"]=[dict(id="a", origin=[-4096,-4096],width=8192,depth=8192)]
        self.assertTrue(space.issues(spec))
        self.assertGreater(capacity.estimate(spec)["free_required_mb"],16384)
        spec["build_areas"][0].update(width=16384,depth=16384)
        self.assertTrue(catalog.blockers(spec))

    def test_pristine_acceleration_matches_independent_encoding(self):
        spec=catalog.template("farmstead")
        for release,profile in RELEASES.items():
            spec["minecraft_version"]=release
            for x,z in ((-256,255),(0,0),(12,-13)):
                _,encoded=generator.build((spec,x,z))
                raw=zlib.decompress(encoded)
                columns=[terrain.FLAT]*256
                self.assertEqual(raw,anvil.chunk(x,z,columns,terrain.BLOCKS,profile))
                validate_chunk(raw,x,z,columns,terrain.BLOCKS,profile)

    def test_worker_counts_and_offsets_reproduce_the_same_result(self):
        # Pool worker imports run via a real spawn on Windows, without a save.
        one=measure("sample",1)
        two=measure("sample",2)
        self.assertEqual(one["chunks"],36)
        self.assertEqual(one["result_sha256"],two["result_sha256"])
        self.assertEqual(one["bytes_in_memory_total"],two["bytes_in_memory_total"])
        self.assertFalse(two["runtime_observed"])

    def test_failed_verification_and_interrupted_restore_keep_the_last_good_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            home=Path(directory).resolve()
            release=home/"releases"/("a"*32)
            release.mkdir(parents=True)
            initial=dict(state="serving",release=release.name,backed_up_at=100,last_backup="b"*32)
            active=home/"active.json"
            runtime.store(active,initial)
            with (patch.object(runtime,"installed_profile",return_value=resolve("26.4.1")),
                  patch.object(server,"process",return_value=None),
                  patch.object(backup,"backup",return_value="c"*32),
                  patch.object(backup,"verify_backup",side_effect=ValueError("unverified")),
                  patch.object(backup,"manifest",return_value={"settings":{"version":"26.4.1"}}),
                  patch.object(backup,"restore",side_effect=OSError("interrupted"))):
                with self.assertRaisesRegex(ValueError,"unverified"):
                    runtime.snapshot(home,release)
                self.assertEqual(runtime.read(active),initial)
                with self.assertRaisesRegex(OSError,"interrupted"):
                    runtime.lifecycle(home,"restore","b"*32)
                self.assertEqual(runtime.read(active),initial)

    def test_schedule_distinguishes_last_success_from_due_date(self):
        state=dict(backed_up_at=1000,backup_hours=2)
        early=runtime.backup_status(state,8199)
        self.assertFalse(early["needs_attention"])
        late=runtime.backup_status(state,9000,queue_due=9999)
        self.assertEqual(late["last_success"],1000)
        self.assertEqual(late["due"],8200)
        self.assertTrue(late["needs_attention"])
        self.assertEqual(late["delay_seconds"],800)
        self.assertIsNone(runtime.backup_status({},1)["last_success"])


class BorderTests(unittest.TestCase):
    def test_release_selection_and_bound_settings(self):
        natural=catalog.template("wild_no_structures")
        for release,profile in RELEASES.items():
            spec=dict(natural,minecraft_version=release,play_border=border.PILOT)
            design=generator.design(spec)
            self.assertEqual(not design["blockers"],profile.data_version>=4554)
            self.assertEqual(design["chunks"],0)
            self.assertFalse(profiles.matches(profiles.identity(spec),natural))
            self.assertEqual(design["border_geometry"]["pre_generated_by_border"],0)
        for change in ({"center":[1,0]}, {"side_blocks":20000}, {"side_blocks":400000}):
            self.assertTrue(catalog.blockers(dict(natural,play_border={**border.PILOT,**change})))

    def test_no_rewrite_on_restart_and_no_ambiguous_success(self):
        release=resolve("26.4.1")
        replies=["Nothing changed. The world border is already centered there",
                 "The world border is currently 59999968 block(s) wide",
                 "Set the world border to 10000 blocks wide",
                 "The world border is currently 10000 block(s) wide"]
        with patch.object(server,"client") as factory:
            cmd=factory.return_value.__enter__.return_value.command
            cmd.side_effect=replies*3
            result=border.observe(None,release,border.PILOT,initialize=True)
            self.assertEqual(result["dimensions"],list(border.DIMENSIONS))
            for i,key in enumerate(border.DIMENSIONS):
                self.assertEqual(cmd.call_args_list[4*i+2].args[0],
                    f"execute in minecraft:{key} unless entity @a run worldborder set 10000")
            cmd.reset_mock()
            cmd.side_effect=[replies[-1]]*3
            border.observe(None,release,border.PILOT)
            self.assertEqual(cmd.call_count,3)
            self.assertTrue(all(call.args[0].endswith(" get") for call in cmd.call_args_list))
            for unexpected in ("", "Test failed", "10000", replies[1], "other "+replies[-1]):
                cmd.side_effect=[unexpected]
                with self.assertRaises(ValueError):
                    border.observe(None,release,border.PILOT)
            with self.assertRaises(ValueError):
                border.observe(None,resolve("1.20.1"),border.PILOT)

    def test_restart_holds_a_mismatched_border(self):
        with tempfile.TemporaryDirectory() as directory:
            home=Path(directory).resolve()
            runtime.store(home/"active.json",dict(release="a"*32,state="serving",play_border=border.PILOT))
            with (patch.object(runtime,"installed_profile",return_value=resolve("26.4.1")),
                  patch.object(server,"process",return_value=None),patch.object(server,"start"),
                  patch.object(server,"stop") as stop,patch.object(server,"client") as client):
                client.return_value.__enter__.return_value.command.return_value="Test failed"
                with self.assertRaises(ValueError):
                    runtime.launch(home,home)
                self.assertEqual(runtime.read(home/"active.json")["state"],"held")
                stop.assert_called_once()
