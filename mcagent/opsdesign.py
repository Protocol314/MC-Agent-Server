"""Read-only operational designs. None is a deployable map or a permission source."""
import json
import re
import stat

from tools.check_plan import ROOT, load_plan, reject_number, unique_keys
from .job import digest, fields, require
from .versions import RELEASES

CATALOG = load_plan(ROOT / "examples" / "operations-catalog.json")
CARDS = CATALOG["cards"]
MAX_INPUT = 65536
FEATURES = {"plots", "rounds", "teams", "travel", "rotation", "mods"}


def number(n, low, high):
    require(type(n) is int and low <= n <= high, f"expected an integer from {low} through {high}")
    return n


def slug(value):
    require(isinstance(value, str) and re.fullmatch("[a-z][a-z0-9_]{0,31}", value), "invalid local ID")
    return value


def fingerprint(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "expected a SHA-256 fingerprint")
    return value


def read_input(path):
    meta = path.lstat()
    require(stat.S_ISREG(meta.st_mode) and meta.st_size < MAX_INPUT, "expected a JSON file under 64 KiB")
    with path.open("rb") as source:
        raw = source.read(MAX_INPUT)
    require(len(raw) < MAX_INPUT, "expected a JSON file under 64 KiB")
    try:
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys,
                          parse_constant=reject_number, parse_float=reject_number)
    except (ValueError, RecursionError):
        raise ValueError("invalid review JSON, check encoding, duplicate keys and integer fields") from None


def card(name):
    require(slug(name) in CARDS, "unknown operations design")
    return CARDS[name]


def design(name, version="26.4.1"):
    item = card(name)
    return {"operations_format": 1, "review_only": True, "scenario": name, "revision": item["revision"],
            "minecraft_version": version, "parameters": {k: v[1] for k, v in item["controls"].items()}}


def review(spec):
    fields(spec, "operations_format", "review_only", "scenario", "revision", "minecraft_version", "parameters")
    item = card(spec["scenario"])
    number(spec["operations_format"], 1, 1)
    number(spec["revision"], item["revision"], item["revision"])
    require(spec["review_only"] is True, "operations designs are review only")
    game = spec["minecraft_version"]
    require(isinstance(game, str) and game in RELEASES, "unknown game version")
    settings = spec["parameters"]
    fields(settings, *item["controls"])
    for key, (low, _, high) in item["controls"].items():
        number(settings[key], low, high)
    return {"stage": "design", "scenario": spec["scenario"], "minecraft_version": game,
            "minimum_java": RELEASES[game].java, "platform": item["platform"], "features": item["features"],
            "design_sha256": digest({"spec": spec, "card": item}), "checks": item["checks"],
            "runtime_observed": False, "deployable": False, "admission": False,
            "vanilla_example": "examples/" + spec["scenario"] + ".json",
            "blockers": ["design only", "requires a separately tested server integration",
                         "no bundled private boot, play or recovery evidence"]}


def listing():
    for name, item in CARDS.items():
        require(set(item["controls"]) <= CATALOG["labels"].keys(), "missing control label")
        require(item["features"] and set(item["features"]) <= FEATURES, "unknown operation")
        require(item["platform"] in ("paper", "modpack", "velocity"), "unknown platform")
        review(design(name))
    return {**CATALOG, "stage": "design", "deployable": False, "runtime_observations": 0}
