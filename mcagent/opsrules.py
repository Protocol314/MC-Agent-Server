"""Operator-reviewed local policy. A slot is a pseudonym, never a game identity or login."""
import re

from tools.check_plan import contains, overlaps
from .job import coordinates, digest, fields, require
from .opsdesign import fingerprint, slug
from . import opsmatrix


def box(bounds):
    x, z, right, bottom = coordinates(bounds, 4)
    require(-400000 <= x < right <= 400000 and -400000 <= z < bottom <= 400000,
            "invalid half-open block bounds")
    return bounds


def slot(state, player):
    require(isinstance(player, str) and player in state["locations"], "unknown participant slot")
    return player


def parameters(state):
    return state["policy"]["design"]["parameters"]


def unused_receipt(state, value):
    receipt = fingerprint(value)
    require(receipt not in state["transfer_receipts"]
            and not any(award.get("receipt_sha256") == receipt for r in state["rounds"].values()
                        for award in r["awards"].values()), "receipt already used")
    return receipt


def busy(state, player):
    return player in state["transfers"] or any(
        player in r["players"] and r["phase"] in ("active", "paused") for r in state["rounds"].values())


def open_board(board, data):
    fields(data, "design", "runtime", "home", "resource", "roster", "land")
    matrix = opsmatrix.matrix(data["design"], data["runtime"])
    features = matrix["features"]
    home = slug(data["home"])
    if "travel" in features:
        require(slug(data["resource"]) != home, "separate the permanent and temporary worlds")
    else:
        require(data["resource"] is None, "unexpected resource world")
    roster = data["roster"]
    require(isinstance(roster, list) and 1 <= len(roster) <= 64
            and all(isinstance(p, str) and re.fullmatch(r"p[1-9][0-9]{0,2}", p) for p in roster)
            and len(set(roster)) == len(roster), "list 1 to 64 distinct anonymous slots p1 to p999")
    land = data["land"]
    if "plots" in features:
        fields(land, "bounds", "protected", "roads")
        bounds = box(land["bounds"])
        for key in ("protected", "roads"):
            zones = land[key]
            require(isinstance(zones, list) and len(zones) <= 64
                    and all(contains(bounds, box(zone)) for zone in zones), "invalid protected or road zone")
    else:
        require(land is None, "unexpected plot policy")
    return {"board": board, "policy": data, "matrix": matrix, "evidence": {},
            "matrix_sha256": digest({"board": board, "matrix": matrix, "policy": data}),
            "locations": {p: home for p in roster}, "resource": data["resource"],
            "plots": {}, "rounds": {}, "transfers": {}, "transfer_receipts": {}, "swaps": {}, "lock": None}


def adjacent(a, b):
    # A corner has zero common edge length.
    return ((a[0] == b[2] or a[2] == b[0]) and a[1] < b[3] and b[1] < a[3]
            or (a[1] == b[3] or a[3] == b[1]) and a[0] < b[2] and b[0] < a[2])


def claim(state, event, data):
    fields(data, "owner", "bounds")
    owner = slot(state, data["owner"])
    bounds = box(data["bounds"])
    land = state["policy"]["land"]
    params = parameters(state)
    plots = state["plots"]
    require(len(plots) < params.get("plots", 128), "plot limit reached")
    require(contains(land["bounds"], bounds), "outside reviewed land")
    require(not any(overlaps(bounds, other) for other in land["protected"] + land["roads"]),
            "protected land or public road")
    require(not any(overlaps(bounds, p["bounds"]) for p in plots.values()), "occupied plot")
    if "width" in params:
        require(bounds[2] - bounds[0] == bounds[3] - bounds[1] == params["width"], "wrong plot size")
    owned = [p["bounds"] for p in plots.values() if p["owner"] == owner]
    require(not owned or any(adjacent(bounds, old) for old in owned), "expansion needs a common edge")
    plots[event] = {"owner": owner, "bounds": bounds, "members": {}}


def plot_for(state, plot):
    require(slug(plot) in state["plots"], "unknown plot")
    return state["plots"][plot]


def membership(state, data):
    fields(data, "plot", "owner", "player", "role")
    plot = plot_for(state, data["plot"])
    player = slot(state, data["player"])
    require(data["owner"] == plot["owner"] and player != plot["owner"], "plot owner mismatch")
    role = data["role"]
    members = plot["members"]
    require(role in ("visitor", "editor", "remove"), "invalid membership")
    if role == "remove":
        require(player in members, "slot is not a member")
        del members[player]
    else:
        require(player in members or len(members) < parameters(state).get("members", 16), "plot is full")
        members[player] = role


def access(state, plot_id, player):
    plot = plot_for(state, plot_id)
    slot(state, player)
    role = "owner" if player == plot["owner"] else plot["members"].get(player)
    return {"plot": plot_id, "player": player, "can_visit": role is not None,
            "can_edit": role in ("owner", "editor"), "server_permission_changed": False}
