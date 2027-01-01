"""Two-world transfer and replacement protocol for a private operator record."""
from .job import fields, require
from .opsdesign import fingerprint, number, slug
from .opsround import unsettled
from .opsrules import busy, slot, unused_receipt

SNAPSHOT = ("home", "resource", "players", "inventory", "returns", "storage")


def transfer(state, event, action, data):
    player = slot(state, data.get("player"))
    pending = state["transfers"]
    if action == "depart":
        fields(data, "player", "source", "destination", "inventory_sha256", "return_sha256")
        require(not busy(state, player), "participant already reserved")
        home = state["policy"]["home"]
        source = state["locations"][player]
        target = state["resource"] if source == home else home
        require(data["source"] == source and data["destination"] == target, "stale transfer route")
        if target != home:
            require(len(state["transfer_receipts"]) + len(pending) < 4096, "transfer limit, return home first")
        if state["lock"]:
            change = state["swaps"][state["lock"]]
            require(change["phase"] == "notice" and target == home, "outbound transfers are locked")
        fingerprint(data["inventory_sha256"])
        fingerprint(data["return_sha256"])
        pending[player] = {"ticket": event, **data}
    else:
        fields(data, "player", "ticket", "world", "inventory_sha256", "return_sha256", "receipt_sha256")
        ticket = pending.get(player)
        require(ticket and data["ticket"] == ticket["ticket"], "no matching transfer")
        require(data["world"] == ticket["destination" if action == "arrive" else "source"],
                "wrong transfer endpoint")
        require(all(data[k] == ticket[k] for k in ("inventory_sha256", "return_sha256")),
                "inventory or return mismatch, hold for manual reconciliation")
        receipt = unused_receipt(state, data["receipt_sha256"])
        state["transfer_receipts"][receipt] = ticket["ticket"]
        state["locations"][player] = data["world"]
        del pending[player]


def evacuated(state):
    require(not state["transfers"] and all(p == state["policy"]["home"] for p in state["locations"].values()),
            "outstanding transfer or remaining participant")
    require(not unsettled(state) and all(r["phase"] in ("finished", "cancelled")
                                         for r in state["rounds"].values()), "unsettled round or award")


def rotation(state, event, action, data):
    changes = state["swaps"]
    if action == "notice":
        fields(data, "current", "next", "notice_sha256")
        require(state["lock"] is None, "rotation already locked")
        require(len(changes) < 128, "rotation limit reached")
        require(data["current"] == state["resource"], "wrong active resource world")
        used = {state["policy"]["home"], state["policy"]["resource"]}
        used.update(c["next"] for c in changes.values())
        require(slug(data["next"]) not in used, "preserve home and all prior world IDs")
        fingerprint(data["notice_sha256"])
        changes[event] = {**data, "phase": "notice"}
        state["lock"] = event
        return
    lock = state["lock"]
    require(lock and data.get("swap") == lock, "no matching resource rotation")
    change = changes[lock]
    phase = change["phase"]
    if action == "cancel_notice":
        fields(data, "swap")
        require(phase == "notice", "already staged, roll back with the linked data instead")
        change["phase"] = "cancelled"
        state["lock"] = None
        return
    evacuated(state)
    if action == "stage_swap":
        fields(data, "swap", "home", "current", "players", "in_flight", "evacuation_sha256",
               "backup", "candidate_sha256")
        require(phase == "notice" and data["home"] == state["policy"]["home"]
                and data["current"] == change["current"] == state["resource"], "source identity changed")
        number(data["players"], 0, 0)
        number(data["in_flight"], 0, 0)
        fingerprint(data["evacuation_sha256"])
        fields(data["backup"], *SNAPSHOT)
        for value in data["backup"].values():
            fingerprint(value)
        candidate = fingerprint(data["candidate_sha256"])
        require(candidate not in data["backup"].values(), "candidate reuses prior data")
        change.update(phase="staged", backup=data["backup"], candidate_sha256=candidate)
    elif action == "rollback":
        fields(data, "swap", "backup")
        require(phase == "staged" and data["backup"] == change["backup"], "wrong rollback set")
        change["phase"] = "restoring"
    else:
        fields(data, "swap", "home", "resource", "observed", "check_sha256")
        require(phase in ("staged", "restoring"), "stage or restore first")
        observed = change["backup"].copy()
        target = change["current"]
        if phase == "staged":
            target = change["next"]
            observed["resource"] = change["candidate_sha256"]
        require(data["home"] == state["policy"]["home"] and data["resource"] == target
                and data["observed"] == observed, "world or linked data mismatch, keep locked")
        change.update(phase="restored" if phase == "restoring" else "verified",
                      check_sha256=fingerprint(data["check_sha256"]))
        state["resource"] = target
        state["lock"] = None
