"""One local controller, one exclusive maintenance window, no automatic retries."""
import json
import secrets
import sqlite3
import time
from dataclasses import dataclass

from tools.check_plan import ROOT, overlaps

from .job import Job, compile_job, coordinates, digest, encode, identifier, require


@dataclass(frozen=True)
class Window:
    ticket: str
    job: Job
    policy: dict
    state: str

    def valid_now(self):
        return self.policy["issued"] <= time.time() < self.policy["expires"]

    def current(self):
        require(self.valid_now(),
                "window expired or clock moved back, revoke the ticket and reconcile")


def validate(job, policy):
    for key in ("build", "backup", "protection"):
        identifier(policy[key])
    require(1 <= policy["port"] <= 65535, "invalid local port")
    require(1 <= policy["limit"] <= 128 and len(job.placements) <= policy["limit"],
            "operator budget exceeded or outside 1..128")
    for box in policy["protected_chunks"]:
        x, z, end_x, end_z = coordinates(box, 4)
        require(x < end_x and z < end_z, "empty operator protection box")
        for task in job.source["plan"]["tasks"]:
            if task["stage"] == "live":
                require(not overlaps(task["chunks"], box), "operator protection intersects writer")


def open_ledger(home):
    if home is None:
        path = ":memory:"
    else:
        home = home.resolve()
        require(not home.is_relative_to(ROOT), "keep operator state outside the checkout")
        home.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = home / "ledger.sqlite3"
        require(not path.is_symlink(), "refusing a linked ledger")
    db = sqlite3.connect(path)
    try:
        db.row_factory = sqlite3.Row
        db.executescript("""
            PRAGMA synchronous=FULL;
            PRAGMA foreign_keys=ON;
            CREATE TABLE IF NOT EXISTS windows (
                ticket TEXT PRIMARY KEY, snapshot TEXT NOT NULL, baseline TEXT NOT NULL,
                state TEXT NOT NULL, closed INTEGER, outcome TEXT
            );
            CREATE UNIQUE INDEX IF NOT EXISTS exclusive_window
                ON windows((1)) WHERE closed IS NULL;
            CREATE TABLE IF NOT EXISTS receipts (
                ticket TEXT REFERENCES windows, step INTEGER, intent INTEGER NOT NULL,
                observed INTEGER, PRIMARY KEY(ticket, step)
            );
        """)
        return db
    except BaseException:
        db.close()
        raise


def prepare(db, job, *, build, backup, protection, protected_chunks, port=25575, limit=16):
    now = int(time.time())
    policy = dict(build=build, backup=backup, protection=protection,
                  protected_chunks=protected_chunks, limit=limit, port=port,
                  issued=now, expires=now + 1800, epoch=secrets.token_hex(16))
    validate(job, policy)
    snapshot = dict(profile="vanilla-v1", job=job.source, policy=policy)
    ticket = digest(snapshot)
    baseline = digest([job.target[k] for k in ("server_id", "world_id", "dimension", "base_revision")])
    with db:
        db.execute("BEGIN IMMEDIATE")
        require(not db.execute("SELECT 1 FROM windows WHERE closed IS NULL").fetchone(),
                "a window is already open, inspect status and reconcile first")
        # A single writer consumes this surveyed revision even on an ambiguous send.
        used = db.execute("""SELECT 1 FROM windows JOIN receipts USING(ticket)
                             WHERE baseline=? LIMIT 1""", (baseline,)).fetchone()
        require(not used, "baseline already charged, survey a fresh revision")
        db.execute("INSERT INTO windows(ticket,snapshot,baseline,state) VALUES(?,?,?,'prepared')",
                   (ticket, encode(snapshot), baseline))
    return Window(ticket, job, policy, "prepared")


def read_window(row):
    require(row is not None, "no active window, run prepare first")
    snapshot = json.loads(row["snapshot"])
    require(digest(snapshot) == row["ticket"] and snapshot["profile"] == "vanilla-v1",
            "snapshot digest or profile mismatch")
    job = compile_job(snapshot["job"])
    validate(job, snapshot["policy"])
    return Window(row["ticket"], job, snapshot["policy"], row["state"])


def active(db):
    return read_window(db.execute("SELECT * FROM windows WHERE closed IS NULL").fetchone())


def transition(db, ticket, before, after):
    with db:
        result = db.execute("""UPDATE windows SET state=?
                               WHERE ticket=? AND state=? AND closed IS NULL""", (after, ticket, before))
        require(result.rowcount == 1, "window closed or changed, inspect status")


def record(db, window, index, *, observed=False):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT state FROM windows WHERE ticket=? AND closed IS NULL",
                         (window.ticket,)).fetchone()
        require(row and row["state"] == "running", "writer fenced")
        if observed:
            db.execute("UPDATE receipts SET observed=? WHERE ticket=? AND step=?",
                       (int(time.time()), window.ticket, index))
        else:
            window.current()
            db.execute("INSERT INTO receipts(ticket,step,intent) VALUES(?,?,?)",
                       (window.ticket, index, int(time.time())))


def close_window(db, ticket, outcome):
    # Operator attests that the server-side marker is gone and all writers drained.
    with db:
        db.execute("BEGIN IMMEDIATE")
        window = active(db)
        require(window.ticket == ticket, "wrong ticket")
        if outcome == "reviewed":
            require(window.state == "verified", "run verify and obtain independent review first")
        elif outcome == "cancelled":
            require(window.state == "prepared", "only unused windows can be cancelled")
        else:
            require(outcome == "reconciled", "expected an explicit closure outcome")
        db.execute("UPDATE windows SET closed=?, outcome=? WHERE ticket=?",
                   (int(time.time()), outcome, ticket))
