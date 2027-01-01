"""Synthetic boards, mock receipts and deliberately interrupted local transactions."""
import io
import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stdout, redirect_stderr
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from mcagent import catalog, operations, opsdemo, opsdesign, opsworlds
from mcagent.__main__ import main
from mcagent.job import digest, encode
from mcagent.versions import RELEASES
from mcagent.world import generator
from tools.check_plan import ROOT, check


def event(name, action, **data):
    return {"event": name, "action": action, "data": data}


def setup(name="build_hub"):
    return event("setup", "open", **opsdemo.opening(opsdesign.design(name)))


def cli(*args, code=0):
    with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
        result = main(list(map(str, args)))
    if result != code:
        raise AssertionError(err.getvalue() or out.getvalue())
    return json.loads(out.getvalue()) if not code else err.getvalue()


class DesignTests(unittest.TestCase):
    def test_review_files_remain_inert_alongside_managed_maps(self):
        listed = cli("designs")
        self.assertEqual(len(listed["cards"]), 24)
        self.assertFalse(listed["deployable"])
        self.assertEqual(len(set(listed["cards"]) | catalog.PRESETS.keys()), 36)
        counts = catalog.listing()["counts"]
        self.assertEqual((counts["operations_designs"], counts["candidates"]), (24, 36))
        for name in ("build_hub", "capture"):
            example = ROOT / "examples" / "designs" / f"{name}.review.json"
            self.assertEqual(opsdesign.read_input(example), opsdesign.design(name))
        self.assertEqual({v["group"] for v in listed["cards"].values()},
                         {"life", "build", "explore", "contest", "network"})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "case.json"
            for name in listed["cards"]:
                with self.subTest(name=name):
                    spec = opsdesign.design(name)
                    for version in RELEASES:
                        report = opsdesign.review(dict(spec, minecraft_version=version))
                        self.assertFalse(report["deployable"] or report["admission"] or report["runtime_observed"])
                        self.assertEqual(report["minimum_java"], RELEASES[version].java)
                    path.write_text(encode(spec), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        generator.specification(path)
                    with self.assertRaises(ValueError):
                        check(spec)
                    deployment = catalog.template(name)
                    self.assertEqual((deployment["preset"], deployment["deployment_format"]), (name,2))
                    self.assertFalse(deployment.keys() & {"operations_format","review_only","parameters"})
                    with self.assertRaises(ValueError):
                        opsdesign.review(deployment)

    def test_synthetic_rehearsals_are_isolated_and_replay_safe(self):
        with patch("socket.create_connection", side_effect=AssertionError), \
             patch("subprocess.Popen", side_effect=AssertionError), \
             patch.object(operations, "_path", side_effect=AssertionError):
            for name in opsdesign.CARDS:
                with self.subTest(name=name):
                    result = opsdemo.exercise(opsdesign.design(name))
                    self.assertTrue(result["synthetic"])
                    self.assertFalse(result["runtime_observed"] or result["admission"])
                    self.assertEqual(result["events"], result["idempotent_replays"])

    def test_bounds_and_closed_formats(self):
        for name, card in opsdesign.CARDS.items():
            original = opsdesign.design(name)
            for key, (lo, _, hi) in card["controls"].items():
                for value in (lo-1, hi+1, "1", True, None):
                    invalid = deepcopy(original)
                    invalid["parameters"][key] = value
                    with self.assertRaises(ValueError):
                        opsdesign.review(invalid)
            for extra in ({"review_only": False}, {"revision": True}, {"runtime_observed": True},
                          {"deployment_format": 2}, {"parameters": {}}, {"minecraft_version": "1.20.x"}):
                with self.assertRaises(ValueError):
                    opsdesign.review({**original, **extra})

    def test_cli_design_and_inert_rehearsal(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "review.json"
            spec = cli("designs", "capture")
            path.write_text(encode(spec), encoding="utf-8-sig")
            self.assertEqual(cli("design-check", path), opsdesign.review(spec))
            self.assertTrue(cli("ops-rehearse", path)["synthetic"])
            for bad in (b'{"a":0,"a":1}', b'{"a":1.0}', b'{"a":NaN}', b" " * 65536, b"[\xff]"):
                path.write_bytes(bad)
                self.assertIn("Stopped", cli("design-check", path, code=1))


class BoardTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(closing(sqlite3.connect(":memory:")))
        self.db.executescript(operations.SCHEMA)
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError))

    def send(self, request, **options):
        report = operations.process(self.db, "practice", request, **options)
        return operations.process(self.db, "practice", request, approve=report["ops_sha256"], **options)

    def status(self):
        return operations.process(self.db, "practice")

    def reject(self, request, **options):
        before = self.status()
        with self.assertRaises(ValueError):
            self.send(request, **options)
        self.assertEqual(before, self.status())

    def test_pinned_requests_conflicts_and_duplicate_replies(self):
        base = setup()
        old = self.send(base)
        a = event("north", "claim", owner="p1", bounds=[10, 0, 61, 51])
        preview = operations.process(self.db, "practice", a)
        self.assertFalse(preview["recorded"])
        self.assertEqual(self.status()["revision"], 1)
        self.send(event("east", "claim", owner="p2", bounds=[100, 100, 151, 151]))
        with self.assertRaisesRegex(ValueError, "stale"):
            operations.process(self.db, "practice", a, approve=preview["ops_sha256"])
        self.assertTrue(operations.process(self.db, "practice", base, approve=old["ops_sha256"])["replayed"])
        self.assertEqual(self.status()["revision"], 2)
        self.reject(setup("commons"))
        self.reject({**base, "event": "other"})
        self.reject({**a, "amount": 300})
        self.reject(event("evil", "grant_op", player="p2"))
        self.reject(event("evil", "start_round"))
        self.reject(event("evil", "claim", owner="p1", bounds=[True, 1, 2, 3]))
        with self.assertRaises(ValueError):
            operations.process(self.db, "other")

    def test_sql_rollback_and_corrupt_or_missing_records(self):
        self.send(setup())
        self.db.execute("CREATE TRIGGER block BEFORE UPDATE ON boards BEGIN SELECT RAISE(ABORT, 'stop'); END")
        with self.assertRaises(sqlite3.Error):
            self.send(event("a", "claim", owner="p1", bounds=[16, 16, 67, 67]))
        self.assertEqual(self.status()["revision"], 1)
        self.db.execute("DROP TRIGGER block")
        self.send(event("a", "claim", owner="p1", bounds=[16, 16, 67, 67]))
        self.db.execute("UPDATE boards SET snapshot='{}' WHERE board=?", ("practice",))
        self.db.commit()
        with self.assertRaisesRegex(ValueError, "snapshot"):
            self.status()
        self.db.execute("DELETE FROM events WHERE board=? AND revision=1", ("practice",))
        self.db.commit()
        with self.assertRaisesRegex(ValueError, "journal"):
            self.status()

    def test_cli_dry_run_persistence_concurrent_writers_and_replay(self):
        with tempfile.TemporaryDirectory() as where, patch.object(Path, "home", return_value=Path(where).resolve()):
            path = Path(where) / "event.json"
            path.write_text(encode(setup()), encoding="utf-8")
            cmd = ("ops", "sample", path)
            report = cli(*cmd, "--dry-run")
            cli(*cmd, "--approve", "0"*64, code=1)
            self.assertFalse(operations._path().exists())
            recorded = cli(*cmd, "--approve", report["ops_sha256"])
            self.assertTrue(recorded["recorded"])
            initial = operations._path().read_bytes()
            self.assertTrue(cli(*cmd, "--approve", report["ops_sha256"])["replayed"])
            self.assertFalse(cli("ops-status", "sample")["admission"])
            self.assertEqual(operations._path().read_bytes(), initial)
            first = event("one", "claim", owner="p1", bounds=[20, 0, 71, 51])
            second = event("two", "claim", owner="p2", bounds=[120, 0, 171, 51])
            approvals = [operations.local("sample", req)["ops_sha256"] for req in (first, second)]

            def competing(i):
                try:
                    return operations.local("sample", (first, second)[i], approve=approvals[i])["recorded"]
                except ValueError as exc:
                    self.assertIn("stale", str(exc))
                    return False

            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(competing, range(2)))
            self.assertEqual(sum(results), 1)
            self.assertEqual(cli("ops-status", "sample")["revision"], 2)
            i = results.index(True)
            access = cli("ops-status", "sample", "--access", ("one", "two")[i], ("p1", "p2")[i])
            self.assertTrue(access["can_edit"])
            self.assertFalse(access["server_permission_changed"])

    def test_private_previous_snapshot_survives_interruption_and_active_damage(self):
        with tempfile.TemporaryDirectory() as where, patch.object(Path, "home", return_value=Path(where).resolve()):
            def submit(req):
                review = operations.local("sample", req)
                return operations.local("sample", req, approve=review["ops_sha256"])

            submit(setup())
            submit(event("quay", "claim", owner="p1", bounds=[16, 16, 67, 67]))
            first = cli("ops-status", "sample", "--previous")
            self.assertTrue(first["previous"])
            self.assertEqual(first["revision"], 1)
            self.assertEqual(first["state"]["plots"], {})
            member = event("join", "membership", plot="quay", owner="p1", player="p2", role="editor")
            with closing(sqlite3.connect(operations._path())) as db:
                db.execute("CREATE TRIGGER stop BEFORE UPDATE ON boards BEGIN SELECT RAISE(ABORT,'pause'); END")
                with self.assertRaises(sqlite3.IntegrityError):
                    submit(member)
                self.assertEqual(cli("ops-status", "sample", "--previous"), first)
                self.assertEqual(cli("ops-status", "sample")["revision"], 2)
                db.execute("DROP TRIGGER stop")
                submit(member)
                db.execute("UPDATE boards SET snapshot='{}' WHERE board=?", ("sample",))
                db.commit()
                self.assertIn("snapshot", cli("ops-status", "sample", code=1))
                previous = cli("ops-status", "sample", "--previous")
                self.assertEqual(previous["revision"], 2)
                self.assertIn("quay", previous["state"]["plots"])
                self.assertEqual(previous["state"]["plots"]["quay"]["members"], {})
                with self.assertRaises(ValueError):
                    operations.local("sample", member, previous=True)

    def test_stale_pair_cannot_confirm_access_or_overwrite_a_newer_receipt(self):
        with tempfile.TemporaryDirectory() as where, patch.object(Path, "home", return_value=Path(where).resolve()):
            base = setup()
            approval = operations.local("sample", base)["ops_sha256"]
            operations.local("sample", base, approve=approval)
            with closing(sqlite3.connect(operations._path(True))) as db:
                db.execute("UPDATE anchors SET tip=? WHERE board=?", (digest("stale"), "sample"))
                db.commit()
            with self.assertRaisesRegex(ValueError, "retained receipt"):
                operations.local("sample", base, approve=approval)
            self.assertIn("retained receipt", cli("ops-status", "sample", code=1))

    def test_road_protection_adjacency_access_and_revocation(self):
        self.send(setup("commons"))
        plot = event("one", "claim", owner="p1", bounds=[16, 0, 67, 51])
        self.send(plot)
        for bad in ([-10, 0, 41, 51], [-96, -96, -45, -45], [16, 0, 67, 51],
                    [67, 51, 118, 102], [1024, 0, 1075, 51], [67, 0, 117, 51]):
            self.reject(event("two", "claim", owner="p1", bounds=bad))
        self.send(event("two", "claim", owner="p1", bounds=[67, 0, 118, 51]))
        self.reject(event("bad", "membership", plot="one", owner="p2", player="p1", role="editor"))
        self.reject(event("bad", "membership", plot="one", owner="p1", player="p3", role="editor"))
        for role in ("visitor", "editor", "remove"):
            self.send(event(role, "membership", plot="one", owner="p1", player="p2", role=role))
            access = operations.process(self.db, "practice", access=("one", "p2"))
            self.assertEqual(access["can_edit"], role == "editor")
            self.assertEqual(access["can_visit"], role != "remove")
            self.assertFalse(operations.process(self.db, "practice", access=("two", "p2"))["can_edit"])

    def test_freeze_partial_transfers_restoration_and_successful_swap(self):
        self.send(setup())
        old = {"player": "p1", "inventory_sha256": digest("inventory"), "return_sha256": digest("return")}
        out = event("out", "depart", source="base", destination="field", **old)
        self.send(out)
        self.reject({**out, "event": "clone"})
        arrive = event("arrived", "arrive", world="field", ticket="out", receipt_sha256=digest("arrive"), **old)
        self.reject({**arrive, "data": {**arrive["data"], "inventory_sha256": digest("different")}})
        self.send(arrive)
        self.assertTrue(self.send(arrive)["replayed"])
        self.reject({**arrive, "event": "clone"})
        self.reject(event("swap", "notice", current="field", next="base", notice_sha256=digest(1)))
        self.send(event("swap", "notice", current="field", next="new", notice_sha256=digest(2)))
        self.reject(event("blocked", "depart", source="base", destination="field", **{**old, "player": "p2"}))
        backup = {key: digest(key) for key in opsworlds.SNAPSHOT}
        stage = {"swap": "swap", "home": "base", "current": "field", "players": 0, "in_flight": 0,
                 "evacuation_sha256": digest("away"), "backup": backup, "candidate_sha256": digest("new")}
        self.reject(event("stage", "stage_swap", **stage))
        self.send(event("back", "depart", source="field", destination="base", **old))
        self.reject(event("stage", "stage_swap", **stage))
        self.reject(event("home", "arrive", world="base", ticket="back", receipt_sha256=digest("arrive"), **old))
        self.send(event("home", "arrive", world="base", ticket="back", receipt_sha256=digest(9), **old))
        for bad in ({"players": 1}, {"players": False}, {"in_flight": 1}, {"backup": {}}, {"current": "wrong"}):
            self.reject(event("stage", "stage_swap", **{**stage, **bad}))
        self.send(event("stage", "stage_swap", **stage))
        changed = dict(backup, inventory=digest("other"))
        self.reject(event("restore", "rollback", swap="swap", backup=changed))
        self.send(event("restore", "rollback", swap="swap", backup=backup))
        self.reject(event("ok", "confirm_swap", swap="swap", home="base", resource="field",
                          observed=changed, check_sha256=digest("wrong")))
        self.assertEqual(self.status()["swap_lock"], "swap")
        self.send(event("ok", "confirm_swap", swap="swap", home="base", resource="field",
                        observed=backup, check_sha256=digest("old")))
        self.assertEqual(self.status()["state"]["resource"], "field")
        self.reject(event("again", "notice", current="field", next="new", notice_sha256=digest(3)))
        self.send(event("again", "notice", current="field", next="other", notice_sha256=digest(4)))
        self.send(event("candidate", "stage_swap", **{**stage, "swap": "again", "candidate_sha256": digest("c")}))
        self.send(event("switch", "confirm_swap", swap="again", home="base", resource="other",
                        observed=dict(backup, resource=digest("c")), check_sha256=digest("other")))
        self.assertIsNone(self.status()["swap_lock"])
        self.assertEqual(self.status()["state"]["resource"], "other")
        self.reject({**out, "event": "bad"})

    def test_competitive_balance_and_no_repeat_grants(self):
        policy = setup("capture")
        policy["data"]["design"]["parameters"]["team_size"] = 1
        self.send(policy)
        players = {f"p{i}": {"team": i, "eligible_sha256": digest(i),
                             "return_sha256": digest(["point", i])} for i in (1, 2)}
        kit = digest("kit")
        courses = {str(i): {"start": f"gate{i}", "walk_steps": 16, "kit_sha256": kit} for i in (1, 2)}
        data = {"players": players, "courses": courses, "template_sha256": digest("original")}
        for bad in ({"start": "gate1"}, {"kit_sha256": digest("extra")}, {"walk_steps": 17}):
            change = {**courses, "2": {**courses["2"], **bad}}
            self.reject(event("match", "start_round", **{**data, "courses": change}))
        self.reject(event("match", "start_round", **{**data, "players": {"p1": players["p1"]}}))
        self.send(event("match", "start_round", **data))
        self.reject(event("second", "start_round", **data))
        progress = event("capture", "complete", round="match", player="p1", objective=1,
                         observation_sha256=digest("win"))
        info = self.send(progress)
        self.assertEqual(len(info["pending_awards"]), 1)
        self.assertTrue(self.send(progress)["replayed"])
        self.reject(event("draw", "complete", round="match", player="p2", objective=1,
                          observation_sha256=digest("simultaneous")))
        self.reject(event("close", "end_round", round="match", returns={}, outcome="finished"))
        self.send(event("close", "end_round", round="match", outcome="finished",
                        returns={p: v["return_sha256"] for p, v in players.items()}))
        self.assertEqual(self.status()["pending_awards"], info["pending_awards"])
        award = event("delivered", "reconcile", round="match", intent=info["pending_awards"][0],
                      outcome="delivered", receipt_sha256=digest("proof"))
        self.send(award)
        self.assertTrue(self.send(award)["replayed"])
        self.reject({**award, "event": "again"})
        self.assertEqual(self.status()["pending_awards"], [])

    def test_cooperation_disconnect_and_independent_recipients(self):
        self.send(setup("guardian_raid"))
        players = {f"p{i}": {"team": 1, "eligible_sha256": digest(i),
                             "return_sha256": digest(["home", i])} for i in (1, 2)}
        form = {"players": players, "courses": {}, "template_sha256": digest("template")}
        self.send(event("raid", "start_round", **form))
        self.reject(event("parallel", "start_round", **form))
        self.send(event("pause", "pause_round", round="raid", roster_sha256=digest(players)))
        hit = event("wave", "complete", round="raid", objective=1, player="p2", observation_sha256=digest(50))
        self.reject(hit)
        self.reject(event("resume", "resume_round", round="raid", roster_sha256=digest({})))
        self.send(event("resume", "resume_round", round="raid", roster_sha256=digest(players)))
        self.reject(event("skip", "complete", round="raid", objective=2, player="p1", observation_sha256=digest(51)))
        pending = self.send(hit)["pending_awards"]
        self.assertEqual(len(set(pending)), 2)
        self.reject(event("dup", "complete", round="raid", objective=1, player="p1", observation_sha256=digest(52)))
        self.send(event("one", "reconcile", round="raid", intent=pending[0], outcome="void", receipt_sha256=digest(8)))
        self.reject(event("two", "reconcile", round="raid", intent=pending[1], outcome="void", receipt_sha256=digest(8)))
        self.assertEqual(self.status()["pending_awards"], pending[1:])

    def test_matrix_is_exact_revocable_and_separate_from_admission(self):
        config = setup("build_hub")
        key = self.send(config)["matrix_sha256"]
        for change in ({"java_version": "25.0.2+1"}, {"content_sha256": digest("b")},
                       {"integration_sha256": digest("a")}, {"build": "2.0.0"}):
            data = deepcopy(config["data"])
            data["runtime"].update(change)
            self.assertNotEqual(operations.transition("practice", None, event("setup", "open", **data))
                                ["matrix_sha256"], key)
        self.reject(event("early", "observe", matrix_sha256=key, phase="play", proofs={}))
        self.reject(event("other", "observe", matrix_sha256=digest("x"), phase="boot", proofs={"boot": digest(1)}))
        for phase in ("boot", "play", "restore"):
            need = self.status()["next_observation"]
            self.assertEqual(need["phase"], phase)
            self.send(event(phase, "observe", matrix_sha256=key, phase=phase,
                            proofs={k: digest([phase, k]) for k in need["required"]}))
        report = self.status()
        self.assertTrue(report["private_evidence_complete"])
        self.assertFalse(report["admission"] or report["deployable"] or report["dispatch_enabled"])
        self.send(event("withdraw", "withdraw", matrix_sha256=key))
        self.assertEqual(self.status()["next_observation"]["phase"], "boot")
        self.assertFalse(self.status()["private_evidence_complete"])

    def test_modpack_requires_live_inventory_comparison(self):
        policy = setup("guardian_raid")
        key = self.send(policy)["matrix_sha256"]
        proof = digest("synthetic probe")
        boot = event("boot", "observe", phase="boot", matrix_sha256=key, proofs={"boot": proof})
        self.reject(boot)
        runtime = policy["data"]["runtime"]
        witness = {"boot_sha256": proof, "minecraft_version": "26.4.1",
                   **{k: v for k, v in runtime.items() if k != "integration_sha256"}}
        self.reject(boot, witness=dict(witness, build="2.0.0"))
        self.send(boot, witness=witness)
        self.assertEqual(self.status()["next_observation"]["phase"], "play")
