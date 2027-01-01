"""Deterministic, in-memory practice for design reviews. All participants and hashes are fixtures."""
import sqlite3
from contextlib import closing

from . import operations, opsdesign, opsworlds
from .job import digest, require


def opening(spec):
    report = opsdesign.review(spec)
    features = report["features"]
    params = spec["parameters"]
    slots = params.get("teams", 1) * params.get("team_size", params.get("party", 1))
    runtime = {"distribution": "fabric" if "mods" in features else report["platform"],
               "java_version": f'{report["minimum_java"]}.0.1+1', "build": "1.0.0",
               "content_sha256": digest("synthetic content"), "integration_sha256": digest("synthetic bridge")}
    land = {"bounds": [-1024, -1024, 1024, 1024], "roads": [[-8, -1024, 8, 1024]],
            "protected": [[-96, -96, -64, -64]]}
    return {"design": spec, "runtime": runtime, "home": "base",
            "resource": "field" if "travel" in features else None,
            "roster": [f"p{i+1}" for i in range(max(slots, 2))], "land": land if "plots" in features else None}


def play(db, policy, send):
    params = policy["design"]["parameters"]
    teams = params.get("teams", 1)
    size = params.get("team_size", params.get("party", 1))
    players = {p: {"team": i // size + 1, "eligible_sha256": digest(["eligible", p]),
                   "return_sha256": digest(["base", p])} for i, p in enumerate(policy["roster"][:teams * size])}
    courses = {str(i): {"start": f"gate{i}", "walk_steps": 20, "kit_sha256": digest("same gear")}
               for i in range(1, teams+1)} if teams > 1 else {}
    send("race", "start_round", players=players, courses=courses, template_sha256=digest("template"))
    send("lost", "pause_round", round="race", roster_sha256=digest(players))
    send("back", "resume_round", round="race", roster_sha256=digest(players))
    goals = operations.process(db, "practice")["state"]["rounds"]["race"]["goals"]
    for i in range(1, goals+1):
        progress = send(f"goal{i}", "complete", round="race", player="p1", objective=i,
                        observation_sha256=digest(["goal", i]))
        for j, token in enumerate(progress["pending_awards"]):
            send(f"settle{i}_{j}", "reconcile", round="race", intent=token, outcome="void",
                 receipt_sha256=digest(["void", token]))
    send("finish", "end_round", round="race", outcome="finished",
         returns={p: info["return_sha256"] for p, info in players.items()})


def exercise(spec):
    policy = opening(spec)
    features = opsdesign.card(spec["scenario"])["features"]
    sequence = []
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(operations.SCHEMA)

        def send(event, action, **data):
            request = {"event": event, "action": action, "data": data}
            preview = operations.process(db, "practice", request)
            result = operations.process(db, "practice", request, approve=preview["ops_sha256"])
            retry = operations.process(db, "practice", request, approve=preview["ops_sha256"])
            require(retry["replayed"] and retry["revision"] == result["revision"], "replay failed")
            sequence.append(action)
            return result

        send("setup", "open", **policy)
        if "plots" in features:
            size = spec["parameters"].get("width", 51)
            send("plot", "claim", owner="p1", bounds=[16, 16, 16+size, 16+size])
            for role in ("editor", "remove"):
                send(role, "membership", plot="plot", owner="p1", player="p2", role=role)
                access = operations.process(db, "practice", access=("plot", "p2"))
                require(access["can_edit"] == (role == "editor"), "access mismatch")
        if "rounds" in features:
            play(db, policy, send)
        if "travel" in features:
            held = {"player": "p1", "inventory_sha256": digest("items"), "return_sha256": digest("spawn")}
            send("out", "depart", source="base", destination="field", **held)
            send("failed", "return_transfer", ticket="out", world="base", receipt_sha256=digest("return"), **held)
        if "rotation" in features:
            backup = {key: digest(["backup", key]) for key in opsworlds.SNAPSHOT}
            send("swap", "notice", current="field", next="other", notice_sha256=digest("notice"))
            send("stage", "stage_swap", swap="swap", home="base", current="field", players=0, in_flight=0,
                 evacuation_sha256=digest("evacuation"), backup=backup, candidate_sha256=digest("other"))
            send("restore", "rollback", swap="swap", backup=backup)
            send("check", "confirm_swap", swap="swap", home="base", resource="field",
                 observed=backup, check_sha256=digest("check"))
        end = operations.process(db, "practice")
        require(not end["pending_awards"] and not end["transfer_holds"] and not end["swap_lock"],
                "practice did not finish cleanly")
    return {"synthetic": True, "scenario": spec["scenario"], "events": len(sequence), "actions": sorted(set(sequence)),
            "idempotent_replays": len(sequence), "sample_open": {"event": "setup", "action": "open", "data": policy},
            "runtime_observed": False, "deployable": False, "admission": False}
