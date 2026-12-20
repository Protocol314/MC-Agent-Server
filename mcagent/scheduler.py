"""Single-host queue. Reserve work on disk before any server call."""
import json
import sqlite3

from .job import encode, require


def connect(home):
    db = sqlite3.connect(home / "operations.sqlite3")
    db.row_factory = sqlite3.Row
    db.executescript("""
        PRAGMA synchronous=FULL;
        CREATE TABLE IF NOT EXISTS jobs(
            release TEXT, kind TEXT, due INTEGER, state TEXT, result TEXT,
            PRIMARY KEY(release,kind)
        );
        CREATE TABLE IF NOT EXISTS audit(
            id INTEGER PRIMARY KEY, release TEXT, kind TEXT, at INTEGER, outcome TEXT
        );
    """)
    return db


def jobs(db, release):
    rows = db.execute("SELECT * FROM jobs WHERE release=?", (release,))
    return {row["kind"]: {"due": row["due"], "state": row["state"], "result": json.loads(row["result"])}
            for row in rows}


def initialize(db, release, now, interval, resume=False, backed_up_at=None):
    backup_due = (backed_up_at if backed_up_at is not None else now) + interval
    with db:
        for kind in ("restart", "backup", "repair"):
            due = backup_due if kind == "backup" else now
            db.execute("INSERT OR IGNORE INTO jobs VALUES(?,?,?,'pending','{}')", (release, kind, due))
        if backed_up_at is not None:
            db.execute("""UPDATE jobs SET due=? WHERE release=? AND kind='backup'
                          AND state='pending' AND due!=?""", (backup_due, release, backup_due))
        db.execute("UPDATE jobs SET state='held' WHERE release=? AND state='running'", (release,))
        if resume:
            db.execute("UPDATE jobs SET state='pending',due=? WHERE release=? AND state='held'", (now, release))
            db.execute("INSERT INTO audit(release,kind,at,outcome) VALUES(?,?,?,?)",
                       (release, "reconciliation", now, "confirmed"))


def execute(db, release, kind, now, delay, work):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""UPDATE jobs SET state='running' WHERE release=? AND kind=?
                            AND state='pending' AND due<=?""", (release, kind, now))
        require(row.rowcount == 1, "job unavailable")
        event = db.execute("INSERT INTO audit(release,kind,at,outcome) VALUES(?,?,?,?)",
                           (release, kind, now, "running")).lastrowid
    try:
        result = work()
        state = "pending"
    except (ValueError, OSError, RuntimeError) as error:
        result = {"error": type(error).__name__}
        state = "held"
    with db:
        db.execute("UPDATE audit SET outcome=? WHERE id=?", (encode(result), event))
        db.execute("UPDATE jobs SET state=?,due=?,result=? WHERE release=? AND kind=?",
                   (state, now+delay, encode(result), release, kind))
    return result


def restarts(db, release, now):
    return db.execute("SELECT count(*) FROM audit WHERE release=? AND kind='restart' AND at>?",
                      (release, now-3600)).fetchone()[0]
