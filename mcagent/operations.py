"""Private operations journal. No adapter here can contact a server or dispatch an award."""
import json
import os
from pathlib import Path
import sqlite3
import stat
from contextlib import closing

from tools.check_plan import ROOT
from . import opsmatrix, opsround, opsrules, opsworlds
from .job import digest, encode, fields, require
from .opsdesign import MAX_INPUT, fingerprint, slug

FEATURE = {
    "claim": "plots", "membership": "plots",
    **dict.fromkeys(("start_round", "pause_round", "resume_round", "complete", "reconcile", "end_round"), "rounds"),
    **dict.fromkeys(("depart", "arrive", "return_transfer"), "travel"),
    **dict.fromkeys(("notice", "cancel_notice", "stage_swap", "rollback", "confirm_swap"), "rotation"),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS boards(
    board TEXT PRIMARY KEY, revision INTEGER NOT NULL, tip TEXT NOT NULL, snapshot TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events(
    board TEXT NOT NULL, revision INTEGER NOT NULL, event TEXT NOT NULL, request TEXT NOT NULL,
    snapshot_sha256 TEXT NOT NULL, approval TEXT NOT NULL,
    PRIMARY KEY (board,revision), UNIQUE (board,event)
);
"""
EMPTY = digest(None)


def transition(board, state, request, witness=None):
    fields(request, "event", "action", "data")
    event, action, data = slug(request["event"]), slug(request["action"]), request["data"]
    require(isinstance(data, dict), "expected event data")
    require(witness is None or action == "observe", "unexpected pack report")
    if action == "open":
        require(state is None, "policy is pinned, use a new board for a changed configuration")
        return opsrules.open_board(board, data)
    require(state is not None, "open the board first")
    if action == "observe":
        require(not state["lock"] and not state["transfers"] and not opsround.unsettled(state),
                "finish reconciliation before recording evidence")
        opsmatrix.observe(state, data, witness)
    elif action == "withdraw":
        fields(data, "matrix_sha256")
        require(data["matrix_sha256"] == state["matrix_sha256"], "wrong evidence combination")
        state["evidence"] = {}
    else:
        feature = FEATURE.get(action)
        require(feature in state["matrix"]["features"], "action not enabled for this design")
        if feature == "plots":
            require(state["lock"] is None, "plot changes locked during a world replacement")
            if action == "claim":
                opsrules.claim(state, event, data)
            else:
                opsrules.membership(state, data)
        elif feature == "rounds":
            opsround.step(state, event, action, data)
        elif feature == "travel":
            opsworlds.transfer(state, event, action, data)
        else:
            opsworlds.rotation(state, event, action, data)
    return state


def _seal(board, revision, previous, request, snapshot_hash):
    return digest(["ops-v1", board, revision, previous, request, snapshot_hash])


def _read(db, board):
    head = db.execute("SELECT revision,tip,snapshot FROM boards WHERE board=?", (board,)).fetchone()
    revision, tip = 0, EMPTY
    for seq, event, body, check, approval in db.execute(
            "SELECT revision,event,request,snapshot_sha256,approval FROM events WHERE board=? ORDER BY revision",
            (board,)):
        request = json.loads(body)
        require(seq == revision + 1 and isinstance(request, dict) and request.get("event") == event
                and _seal(board, seq, tip, request, check) == approval, "journal mismatch, hold for recovery")
        revision, tip = seq, approval
    if not head:
        require(not revision, "missing operations snapshot")
        return None, revision, tip
    require(revision > 0 and head[:2] == (revision, tip), "journal head mismatch, hold for recovery")
    state = json.loads(head[2])
    require(digest(state) == check and state["board"] == board, "damaged snapshot, hold for recovery")
    return state, revision, tip


def status(state):
    pending = opsround.unsettled(state)
    checks = opsmatrix.next_checks(state)
    return {"matrix_sha256": state["matrix_sha256"], "next_observation": checks,
            "private_evidence_complete": checks is None, "pending_awards": pending,
            "dispatch_enabled": False, "deployable": False, "admission": False,
            "transfer_holds": list(sorted(state["transfers"])), "swap_lock": state["lock"],
            "rosters": {k: digest(v["players"]) for k, v in state["rounds"].items()
                        if v["phase"] in ("active", "paused")}}


def _retain(db, board, revision, next_tip):
    """Maintain a second, board-scoped image one transaction behind the live state."""
    if revision:
        # Move just the last immutable event. A missing or stale backup fails closed.
        old = db.execute("SELECT revision,tip FROM prior.boards WHERE board=?", (board,)).fetchone()
        expected = db.execute("SELECT revision,approval FROM events WHERE board=? AND revision=?",
                              (board, revision-1)).fetchone()
        require(old == expected, "prior snapshot mismatch, keep both records")
        db.execute("INSERT INTO prior.events SELECT * FROM main.events WHERE board=? AND revision=?",
                   (board, revision))
        db.execute("INSERT OR REPLACE INTO prior.boards SELECT * FROM main.boards WHERE board=?", (board,))
    db.execute("INSERT OR REPLACE INTO prior.anchors VALUES (?,?)", (board, next_tip))


def process(db, board, request=None, *, approve=None, witness=None, access=None, retain=False):
    """Call only on an isolated connection. Approval is an input check, never authentication."""
    slug(board)
    if approve is not None:
        fingerprint(approve)
        require(request is not None, "no event to record")
    with db:
        db.execute("BEGIN IMMEDIATE" if approve else "BEGIN")
        state, revision, tip = _read(db, board)
        if retain:
            anchor = db.execute("SELECT tip FROM prior.anchors WHERE board=?", (board,)).fetchone()
            require(anchor == ((tip,) if revision else None), "journal differs from retained receipt, reconcile")
        if request is None:
            require(state is not None, "no such board")
            if access is not None:
                return opsrules.access(state, *access)
            return {"revision": revision, "tip": tip, "state": state, **status(state)}
        fields(request, "event", "action", "data")
        body = encode(request)
        require(len(body) < MAX_INPUT, "event too large")
        event = slug(request["event"])
        old = db.execute("SELECT request,approval,revision FROM events WHERE board=? AND event=?",
                         (board, event)).fetchone()
        if old:
            require(old[0] == body and approve in (None, old[1]), "event ID already used or wrong approval")
            return {"board": board, "event": event, "revision": old[2], "ops_sha256": old[1],
                    "replayed": True, "recorded": True, "dispatch_enabled": False}
        next_state = transition(board, state, request, witness)
        snapshot = encode(next_state)
        require(len(snapshot) <= 4 << 20, "board capacity exceeded")
        revision += 1
        check = digest(next_state)
        seal = _seal(board, revision, tip, request, check)
        if approve is not None:
            require(approve == seal, "stale approval, review the current event again")
            if retain:
                _retain(db, board, revision-1, seal)
            db.execute("INSERT INTO events VALUES (?,?,?,?,?,?)", (board, revision, event, body, check, seal))
            if revision == 1:
                db.execute("INSERT INTO boards VALUES (?,?,?,?)", (board, revision, seal, snapshot))
            else:
                result = db.execute("UPDATE boards SET revision=?,tip=?,snapshot=? WHERE board=? AND tip=?",
                                    (revision, seal, snapshot, board, tip))
                require(result.rowcount == 1, "changed board, review again")
        return {"board": board, "event": event, "action": request["action"], "revision": revision,
                "review": request, "previous_tip": tip,
                "ops_sha256": seal, "replayed": False, "recorded": approve is not None, **status(next_state)}


def _path(previous=False):
    private = Path.home().resolve() / ".mcagent"
    directory = private / "operations"
    path = directory / ("previous.sqlite3" if previous else "records.sqlite3")
    require(not path.is_relative_to(ROOT), "keep records outside the checkout")
    for item in (private, directory, path):
        if os.path.lexists(item):
            meta = item.lstat()
            require(not getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                    and (stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 if item == path
                         else stat.S_ISDIR(meta.st_mode)), "unsafe operations path")
            if os.name != "nt":
                require(meta.st_uid == os.geteuid() and not meta.st_mode & (0o077 if item != private else 0o022),
                        "operations records require private ownership and permissions")
    return path


def _connect(path, write):
    if write:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.touch(mode=0o600, exist_ok=True)
    exists = path.exists()
    target = path.as_uri() + ("?mode=rw" if write else "?mode=ro") if exists else ":memory:"
    db = sqlite3.connect(target, uri=True, timeout=3)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        if write or not exists:
            db.execute("PRAGMA synchronous=FULL")
            db.executescript(SCHEMA)
        if not write:
            db.execute("PRAGMA query_only=ON")
        return db
    except BaseException:
        db.close()
        raise


def local(board, request=None, *, approve=None, witness=None, access=None, previous=False):
    # An invalid first approval must not even create a file. Recheck after locking the writer.
    require(not previous or (request is None and approve is None and access is None),
            "the previous snapshot is read only")
    path = _path(previous)
    prior = _path(previous=True)
    require(previous or not path.exists() or prior.exists(), "missing retained journal, reconcile")
    with closing(_connect(path, False)) as db:
        check_prior = not previous and prior.exists()
        if check_prior:
            db.execute("ATTACH DATABASE ? AS prior", (prior.as_uri()+"?mode=ro",))
        result = process(db, board, request, witness=witness, access=access, retain=check_prior)
    if previous:
        return {**result, "previous": True}
    if approve is None:
        return result
    require(request is not None and approve == result["ops_sha256"], "stale approval, review the current event again")
    if result["replayed"]:
        return result
    with closing(_connect(prior, True)) as saved:
        saved.execute("CREATE TABLE IF NOT EXISTS anchors(board TEXT PRIMARY KEY,tip TEXT NOT NULL)")
    with closing(_connect(path, True)) as db:
        db.execute("ATTACH DATABASE ? AS prior", (prior.as_uri()+"?mode=rw",))
        # Both local files use rollback journals, so SQLite commits them together.
        require(db.execute("PRAGMA main.journal_mode").fetchone() == ("delete",)
                and db.execute("PRAGMA prior.journal_mode").fetchone() == ("delete",),
                "operations records require SQLite rollback journals")
        db.execute("PRAGMA prior.synchronous=FULL")
        return process(db, board, request, approve=approve, witness=witness, retain=True)
