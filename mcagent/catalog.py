"""Read-only, versioned presets. Never treat a design as an operator authorization."""
import re
from functools import lru_cache

from jsonschema import Draft202012Validator

from tools.check_plan import ROOT, load_plan
from .job import digest, require
from .versions import RELEASES, city_release

PRESETS = load_plan(ROOT / "examples" / "catalog.json")
SCHEMA = load_plan(ROOT / "schemas" / "deployment-v2.schema.json")
VALIDATOR = Draft202012Validator(SCHEMA)
GENERATOR_REVISION = 2


def template(name):
    require(name in PRESETS and re.fullmatch("[a-z][a-z0-9_]{0,31}", name), "unknown catalog entry")
    return load_plan(ROOT / "examples" / f"{name}.json")


def listing():
    return {"presets": PRESETS, "versions": {v: profile.java for v, profile in RELEASES.items()}}


def validate(spec):
    error = next(VALIDATOR.iter_errors(spec), None)
    if error:
        raise ValueError(f"deployment format 2: {error.json_path} violates {error.validator}")
    entry = PRESETS[spec["preset"]]
    require(entry.get("revision") == spec["preset_revision"], "unknown preset revision")
    city_release(spec)
    areas = spec["build_areas"]
    require(len({a["id"] for a in areas}) == len(areas), "duplicate area ID")
    for area in areas:
        require(re.fullmatch("[a-z][a-z0-9_]{0,31}", area["id"]), "invalid area ID")
        x, z = area["origin"]
        require(x + area["width"] <= 400000 and z + area["depth"] <= 400000,
                "build area outside supported coordinates")
    for x, z, end_x, end_z in spec["protected_chunks"]:
        require(x < end_x and z < end_z, "empty protected chunk box")
    return spec


@lru_cache(maxsize=64)
def content_hash(name):
    # Only the pinned preset participates. Adding another entry must not invalidate this review.
    return digest(template(name))


def approval(spec):
    if "deployment_format" not in spec:
        return digest(spec)
    return digest({"config": spec, "generator_revision": GENERATOR_REVISION,
                   "content": content_hash(spec["preset"]), "server": city_release(spec).sha256})


def blockers(spec):
    if "deployment_format" not in spec:
        return []
    from .world import space
    from .world.layout import compile_layout
    validate(spec)
    issues = space.issues(spec)
    if not issues:
        try:
            compile_layout(spec)
        except ValueError as exc:
            issues.append(str(exc))
    if "play_border" in spec:
        issues.append("requested border is a planning estimate only")
    issues.append("design only: this preset cannot install or start a server")
    return issues


def review(spec):
    from .world import space
    from .world.layout import compile_layout
    issues = blockers(spec)
    try:
        landmarks = compile_layout(spec).landmarks
    except ValueError:
        landmarks = []
    return {"version": spec["minecraft_version"], "backup_hours": spec["backup_hours"],
            **space.scope(spec).summary(), "districts": landmarks, "play_border": spec.get("play_border"),
            "deployment_format": 2, "preset": spec["preset"], "preset_revision": spec["preset_revision"],
            "stage": PRESETS[spec["preset"]]["stage"], "generator_revision": GENERATOR_REVISION,
            "city_sha256": approval(spec), "blockers": issues, "runtime_observed": False}
