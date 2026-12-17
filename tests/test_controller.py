"""Controller and restart semantics on private temporary SQLite files."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mcagent import controller, ledger
from mcagent.adapters import AdapterError, Memory
from mcagent.job import load_job
from mcagent.rcon import RconError
from tools.check_plan import ROOT


class ControllerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.db = self.connect()
        self.job = load_job(ROOT / "examples/live")
        self.adapter = Memory(self.job.initial)
        self.params = dict(build="vanilla-1.21.7", protection="claims-42", backup="backup-42",
                           protected_chunks=[[-1, -1, 1, 1]])

    def connect(self):
        db = ledger.open_ledger(self.home)
        self.addCleanup(db.close)
        return db

    def prepare(self, **changes):
        return ledger.prepare(self.db, self.job, **{**self.params, **changes})

    def test_overlay_and_budget_are_independent(self):
        for extra in (dict(protected_chunks=[[1, -2, 2, -1]]), dict(protected_chunks=[[0, 0, 0, 0]]),
                      dict(limit=3), dict(limit=129), dict(backup=""), dict(port=0)):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.prepare(**extra)
        self.prepare(limit=4)

    def test_snapshot_and_state_persist_across_invocations(self):
        window = self.prepare()
        self.job.source["steps"].clear()
        fresh = ledger.active(self.connect())
        self.assertEqual(len(fresh.job.source["steps"]), 4)
        self.assertEqual(fresh.ticket, window.ticket)
        controller.apply(self.db, fresh, self.adapter, window.ticket)
        self.assertEqual(self.adapter.blocks, fresh.job.final)
        self.assertEqual(ledger.active(self.db).state, "review")
        with self.assertRaises(ValueError):
            ledger.close_window(self.db, window.ticket, "reviewed")
        controller.verify(self.db, ledger.active(self.db), self.adapter)
        ledger.close_window(self.db, window.ticket, "reviewed")
        self.assertEqual(self.db.execute("SELECT COUNT(observed) FROM receipts").fetchone()[0], 4)
        self.job = fresh.job
        with self.assertRaisesRegex(ValueError, "already charged"):
            self.prepare()

    def test_tampered_policy(self):
        self.prepare()
        snapshot = json.loads(self.db.execute("SELECT snapshot FROM windows").fetchone()[0])
        snapshot["policy"]["protected_chunks"] = []
        with self.db:
            self.db.execute("UPDATE windows SET snapshot=?", (json.dumps(snapshot),))
        with self.assertRaisesRegex(ValueError, "digest"):
            ledger.active(self.db)

    def test_stale_and_competing_workers(self):
        old = self.prepare()
        with self.assertRaisesRegex(ValueError, "already open"):
            self.prepare()
        ledger.close_window(self.db, old.ticket, "cancelled")
        current = self.prepare()
        self.assertNotEqual(current.ticket, old.ticket)
        with self.assertRaisesRegex(ValueError, "wrong ticket"):
            controller.apply(self.db, current, self.adapter, old.ticket)
        with self.assertRaisesRegex(ValueError, "closed or changed"):
            controller.apply(self.db, old, self.adapter, old.ticket)
        other = self.connect()
        ledger.transition(other, current.ticket, "prepared", "running")
        with self.assertRaisesRegex(ValueError, "closed or changed"):
            controller.apply(self.db, current, self.adapter, current.ticket)
        self.assertEqual(self.adapter.blocks, self.job.initial)
        self.assertEqual(ledger.active(self.connect()).state, "running")

    def test_conflict_at_last_site_prevents_all_writes(self):
        window = self.prepare()
        self.adapter.blocks[24, 68, -30] = "minecraft:chest"
        with self.assertRaisesRegex(AdapterError, "lamp-02-cap"):
            controller.apply(self.db, window, self.adapter, window.ticket)
        self.assertEqual(ledger.active(self.db).state, "prepared")
        self.assertNotIn((20, 66, -30), self.adapter.blocks)
        self.assertIsNone(self.db.execute("SELECT 1 FROM receipts").fetchone())

    def test_loss_after_send_is_durable_and_never_replayed(self):
        window = self.prepare()
        original = self.adapter.place
        other = self.connect()

        def lose_reply(*args):
            self.assertFalse(self.db.in_transaction)
            intent = other.execute("SELECT * FROM receipts WHERE step=0").fetchone()
            self.assertIsNone(intent["observed"])
            original(*args)
            raise RconError("lost reply")

        self.adapter.place = lose_reply
        with self.assertRaises(RconError):
            controller.apply(self.db, window, self.adapter, window.ticket)
        self.assertIn((20, 66, -30), self.adapter.blocks)
        recovered = ledger.active(other)
        self.assertEqual(recovered.state, "held")
        self.assertIsNone(other.execute("SELECT observed FROM receipts").fetchone()[0])
        with self.assertRaises(ValueError):
            controller.apply(other, recovered, self.adapter, recovered.ticket)
        ledger.close_window(other, recovered.ticket, "reconciled")
        with self.assertRaisesRegex(ValueError, "already charged"):
            self.prepare()

    def test_ack_without_effect_is_held(self):
        window = self.prepare()
        self.adapter.place = lambda *args: None
        with self.assertRaises(AdapterError):
            controller.apply(self.db, window, self.adapter, window.ticket)
        self.assertEqual(ledger.active(self.db).state, "held")

    def test_expiry_between_placements_stops_dispatch(self):
        window = self.prepare()
        original = self.adapter.place
        with patch("mcagent.ledger.time.time", return_value=window.policy["issued"]) as clock:
            def first(*args):
                original(*args)
                clock.return_value = window.policy["expires"]
            self.adapter.place = first
            with self.assertRaisesRegex(ValueError, "expired"):
                controller.apply(self.db, window, self.adapter, window.ticket)
        self.assertEqual(ledger.active(self.db).state, "held")
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0], 1)

    def test_verify_detects_later_edit_and_never_repairs(self):
        window = self.prepare()
        controller.apply(self.db, window, self.adapter, window.ticket)
        self.adapter.blocks[20, 66, -30] = "minecraft:oak_sign"
        before = self.adapter.blocks.copy()
        with self.assertRaises(AdapterError):
            controller.verify(self.db, ledger.active(self.db), self.adapter)
        self.assertEqual(ledger.active(self.db).state, "held")
        self.assertEqual(before, self.adapter.blocks)

    def test_final_reply_after_deadline_cannot_verify(self):
        window = self.prepare()
        controller.apply(self.db, window, self.adapter, window.ticket)
        original = self.adapter.check
        last = self.job.placements[-1].position
        with patch("mcagent.ledger.time.time", return_value=window.policy["issued"]) as clock:
            def delayed(cells):
                original(cells)
                if next(iter(cells)) == last:
                    clock.return_value = window.policy["expires"]
            self.adapter.check = delayed
            with self.assertRaisesRegex(ValueError, "expired"):
                controller.verify(self.db, ledger.active(self.db), self.adapter)
        self.assertEqual(ledger.active(self.db).state, "held")
