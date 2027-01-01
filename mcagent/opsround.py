"""Separate competition instances and one local award intent per objective and recipient."""
from .job import digest, fields, require
from .opsdesign import fingerprint, number, slug
from .opsrules import busy, parameters, slot, unused_receipt


def start(state, event, data):
    fields(data, "template_sha256", "players", "courses")
    params = parameters(state)
    players = data["players"]
    team_count = params.get("teams", 1)
    competitive = team_count > 1
    size = params.get("team_size", params.get("party", 1))
    require(state["lock"] is None, "world change in progress")
    require(isinstance(players, dict) and 1 <= len(players) <= size * team_count, "invalid party size")
    active = sum(r["phase"] in ("active", "paused") for r in state["rounds"].values())
    require(active < params.get("instances", 1), "no free round instance")
    require(len(state["rounds"]) < 128, "start another board after 128 rounds")
    teams = {str(i): [] for i in range(1, team_count + 1)}
    for player, info in players.items():
        slot(state, player)
        require(state["locations"][player] == state["policy"]["home"] and not busy(state, player),
                "participant unavailable")
        fields(info, "team", "eligible_sha256", "return_sha256")
        team = number(info["team"], 1, team_count)
        fingerprint(info["eligible_sha256"])
        fingerprint(info["return_sha256"])
        teams[str(team)].append(player)
    courses = data["courses"]
    if competitive:
        require(all(len(group) == size for group in teams.values()), "teams must be full and balanced")
        fields(courses, *teams)
        costs = set()
        starts = set()
        for route in courses.values():
            fields(route, "start", "walk_steps", "kit_sha256")
            starts.add(slug(route["start"]))
            costs.add((number(route["walk_steps"], 1, 400000), fingerprint(route["kit_sha256"])))
        require(len(starts) == team_count and len(costs) == 1, "check starts, route lengths and equipment")
        scope = "team"
    else:
        require(courses == {}, "unexpected team courses")
        scope = "party" if "party" in params else "individual"
        if state["policy"]["design"]["scenario"] in ("guardian_raid", "coop_defense", "coop_isles"):
            require(len(players) >= 2, "cooperative round needs at least two participants")
    goals = next((params[k] for k in ("goals", "waves", "floors", "stages") if k in params), 1)
    reserved = sum(r["goals"] * len(r["players"]) for r in state["rounds"].values())
    require(reserved + goals * len(players) <= 2048, "insufficient space for a complete round")
    state["rounds"][event] = {
        "template_sha256": fingerprint(data["template_sha256"]), "players": players,
        "courses": courses, "scope": scope, "goals": goals, "phase": "active",
        "progress": dict.fromkeys(players, 0), "awards": {}, "winner": None,
    }


def complete(state, round_id, instance, data):
    fields(data, "round", "player", "objective", "observation_sha256")
    require(instance["phase"] == "active" and instance["winner"] is None, "round is not active")
    player = slot(state, data["player"])
    players = instance["players"]
    require(player in players, "outside this round")
    objective = number(data["objective"], 1, instance["goals"])
    proof = fingerprint(data["observation_sha256"])
    require(not any(a["observation_sha256"] == proof for r in state["rounds"].values()
                    for a in r["awards"].values()), "completion observation already used")
    team = players[player]["team"]
    recipients = [player] if instance["scope"] == "individual" else [
        p for p, info in players.items() if info["team"] == team]
    for recipient in recipients:
        require(instance["progress"][recipient] + 1 == objective, "already completed or out of order")
        token = digest([state["matrix_sha256"], round_id, objective, recipient])
        require(token not in instance["awards"], "duplicate award intent")
        instance["progress"][recipient] = objective
        # An intent has no in-game effect. Unknown delivery must be reconciled, never re-dispatched.
        instance["awards"][token] = {"player": recipient, "objective": objective,
                                     "observation_sha256": proof, "status": "pending"}
    if instance["scope"] == "team" and objective == instance["goals"]:
        instance["winner"] = team


def step(state, event, action, data):
    if action == "start_round":
        return start(state, event, data)
    name = slug(data.get("round"))
    require(name in state["rounds"], "unknown round")
    current = state["rounds"][name]
    if action in ("pause_round", "resume_round"):
        fields(data, "round", "roster_sha256")
        require(data["roster_sha256"] == digest(current["players"]), "roster or return point changed")
        pause = action == "pause_round"
        require(current["phase"] == ("active" if pause else "paused"), "cannot change this round")
        current["phase"] = "paused" if pause else "active"
    elif action == "complete":
        complete(state, name, current, data)
    elif action == "reconcile":
        fields(data, "round", "intent", "outcome", "receipt_sha256")
        receipt = unused_receipt(state, data["receipt_sha256"])
        award = current["awards"].get(fingerprint(data["intent"]))
        require(award and award["status"] == "pending", "unknown or settled award")
        require(data["outcome"] in ("delivered", "void"), "manually verify delivery or cancellation")
        award.update(status=data["outcome"], receipt_sha256=receipt)
    else:
        fields(data, "round", "returns", "outcome")
        require(current["phase"] in ("active", "paused"), "round already closed")
        require(data["outcome"] in ("finished", "cancelled"), "unknown outcome")
        if data["outcome"] == "finished":
            require(current["phase"] == "active" and (current["winner"] is not None
                    or all(n == current["goals"] for n in current["progress"].values())),
                    "required objectives remain")
        expected = {p: info["return_sha256"] for p, info in current["players"].items()}
        require(data["returns"] == expected, "not all return points are accounted for")
        current["phase"] = data["outcome"]


def unsettled(state):
    return [token for instance in state["rounds"].values() for token, award in instance["awards"].items()
            if award["status"] == "pending"]
