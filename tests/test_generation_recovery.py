"""Fault-inject synthetic region containers in a disposable directory. No Minecraft save."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib

from mcagent import backup, runtime
from mcagent.world import writer
from mcagent.world.journal import Journal


class RecoveryTests(unittest.TestCase):
    def fixture(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        source = home/"releases"/("a"*32)
        candidate = home/"releases"/("b"*32)
        self.source, self.target, self.home = source, candidate, home
        for root in (source,candidate):
            for name in ("region","entities","poi"):
                folder = root/name
                folder.mkdir(parents=True)
                fixture = (1, b"\x02"+zlib.compress(name.encode()))
                (folder/"r.0.0.mca").write_bytes(writer.serialize({0:fixture,1:fixture}))
        self.before=writer.hashes(source,0,0)
        self.original=writer.parse((source/"region/r.0.0.mca").read_bytes())
        self.enterContext(patch.object(backup,"copy_release",return_value=candidate))
        self.revision="a"*64
        return self.resume()

    def resume(self):
        return Journal(self.home,self.source,self.revision,[(0,0)])

    def commit(self,journal,check=lambda size:None):
        return journal.write(self.source,self.target,0,0,{0:zlib.compress(b"new")},
                             scope=None,profile=None,before=self.before,check_room=check)

    def test_interrupt_before_and_after_every_file_swap(self):
        fingerprints = []
        for after in (False,True):
            for index in range(1,4):
                with self.subTest(index=index,after=after):
                    log=self.fixture()
                    replace=os.replace
                    seen=[]
                    def interrupt(src,dst):
                        if str(dst).endswith(".mca"):
                            seen.append(dst)
                            if index==len(seen):
                                if after:
                                    replace(src,dst)
                                raise OSError("simulated interruption")
                        return replace(src,dst)
                    with patch.object(writer.os,"replace",side_effect=interrupt), self.assertRaises(OSError):
                        self.commit(log)
                    log=self.resume()
                    actual=writer.hashes(self.target,0,0)
                    if not log.check("0,0",self.before,actual):
                        self.commit(log)
                    self.assertTrue(self.resume().check("0,0",self.before,writer.hashes(self.target,0,0)))
                    self.assertEqual(writer.hashes(self.source,0,0),self.before)
                    fingerprints.append(writer.hashes(self.target,0,0))
                    self.assertFalse(list(self.home.glob("mcagent-region-*")))
                    records=writer.parse((self.target/"region/r.0.0.mca").read_bytes())
                    self.assertEqual(records[1],self.original[1])
                    self.assertEqual(zlib.decompress(records[0][1][1:]),b"new")
        self.assertTrue(all(v==fingerprints[0] for v in fingerprints))

    def test_no_space_and_failed_completion_record(self):
        journal=self.fixture()
        def no_room(_size):
            raise ValueError("disk full")
        with self.assertRaisesRegex(ValueError,"disk full"):
            self.commit(journal,no_room)
        self.assertEqual(writer.hashes(self.target,0,0),self.before)
        with patch.object(journal,"finish",side_effect=OSError("lost completion")),self.assertRaises(OSError):
            self.commit(journal)
        resumed=self.resume()
        actual=writer.hashes(self.target,0,0)
        self.assertTrue(resumed.check("0,0",self.before,actual))
        self.assertEqual(resumed.data["pending"],{})
        self.assertEqual(resumed.data["completed"]["0,0"]["after"],actual)

    def test_unreviewed_changes_corruption_and_unknown_output_are_held(self):
        journal=self.fixture()
        with self.assertRaisesRegex(ValueError,"different generation"):
            Journal(self.home,self.source,"b"*64,[(0,0)])
        self.assertFalse(journal.hold.exists())
        journal.path.write_text('{"pending":',encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"quarantined"):
            self.resume()
        self.assertTrue(journal.hold.is_file())
        for pending in (True,False):
            journal=self.fixture()
            if pending:
                with patch.object(journal,"finish",side_effect=OSError),self.assertRaises(OSError):
                    self.commit(journal)
            else:
                self.commit(journal)
            (self.target/"region/r.0.0.mca").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"quarantined"):
                self.resume().check("0,0",self.before,writer.hashes(self.target,0,0))
            self.assertEqual(writer.hashes(self.source,0,0),self.before)
            self.assertTrue(journal.hold.is_file())
            with self.assertRaisesRegex(ValueError,"quarantined"):
                self.resume()
