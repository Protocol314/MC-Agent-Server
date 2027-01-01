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
GENERATOR_REVISION = 3
# These existing resumable releases were signed with this literal in the digest.
# Eligibility is decided by blockers(), never by a historical digest field.
ORIGINAL_V2 = frozenset(("farmstead", "harbor", "three_centers", "hillside", "wild_no_structures",
                         "forked_trail", "courtyard_maze", "roof_walk"))
SCENARIOS = frozenset(k for k, meta in PRESETS.items() if meta.get("scenario"))


def template(name):
    require(name in PRESETS and re.fullmatch("[a-z][a-z0-9_]{0,31}", name), "unknown catalog entry")
    return load_plan(ROOT / "examples" / f"{name}.json")


def listing():
    from .opsdesign import CARDS
    checks = load_plan(ROOT / "examples" / "catalog-checks.json")
    require(checks.keys() == PRESETS.keys(), "missing preset checks")
    bounded = {digest(template(k)) for k, v in checks.items() if v["probe_xz"] is not None}
    stages = {stage: sum(m["stage"] == stage for m in PRESETS.values()) * len(RELEASES)
              for stage in ("managed", "trial")}
    counts = {"surface_templates": len(bounded), "goals": len({c["goal"] for c in checks.values()}),
              "survival_difficulties": len(SCHEMA["properties"]["difficulty"]["enum"]),
              "static_combinations": stages, "bundled_runtime_observations": 0,
              "operations_designs": len(CARDS), "candidates": len(PRESETS.keys() | CARDS.keys())}
    return {"presets": PRESETS, "versions": {v: p.java for v, p in RELEASES.items()},
            "dimension_borders": [v for v, p in RELEASES.items() if p.has_dimension_borders],
            "checks": checks, "counts": counts}


def validate(spec):
    error = next(VALIDATOR.iter_errors(spec), None)
    if error:
        raise ValueError(f"deployment format 2: {error.json_path} violates {error.validator}")
    entry = PRESETS[spec["preset"]]
    require(entry.get("revision") == spec["preset_revision"], "unknown preset revision")
    if spec["preset"] in SCENARIOS:
        from .scenarios import validate as validate_options
        validate_options(spec["preset"], spec["options"])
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
    pin = {"config": spec, "generator_revision": GENERATOR_REVISION,
           "content": content_hash(spec["preset"]), "server": city_release(spec).sha256,
           "stage": "trial" if spec["preset"] in ORIGINAL_V2 else PRESETS[spec["preset"]]["stage"]}
    if spec["preset"] in SCENARIOS:
        from .profiles import scenario_settings
        pin["game"] = scenario_settings(spec)
        if spec["terrain"] == "managed_flat":
            from .world.layout import compile_layout
            try:
                pin["geometry"] = compile_layout(spec).geometry.hexdigest()
            except ValueError:
                pin["geometry"] = None  # A blocked review never reaches installation.
    if kind(spec) == "quest" or spec["preset"] in SCENARIOS:
        from .profiles import hashes, preview_pack
        pin["pack"] = hashes(preview_pack(spec, city_release(spec)))
    return digest(pin)


def kind(spec):
    if not spec or "deployment_format" not in spec:
        return (spec or {}).get("server_type")
    if PRESETS[spec["preset"]]["family"] == "quest":
        return "quest"
    return "survival" if spec["terrain"] == "natural" else "settlement"


def blockers(spec):
    if "deployment_format" not in spec:
        return []
    from .world import space
    from .world.layout import compile_layout
    validate(spec)
    issues = space.issues(spec)
    if not issues and spec["terrain"] == "managed_flat":
        try:
            compile_layout(spec)
        except ValueError as exc:
            issues.append(str(exc))
    if "play_border" in spec:
        from .border import supported
        if not supported(spec):
            issues.append("planning only: a centered 10000 border needs Java Edition 1.21.9 or newer")
    if PRESETS[spec["preset"]]["stage"] != "managed":
        issues.append("design only: this preset cannot install or start a server")
    return issues


def review(spec):
    from . import capacity
    from .profiles import description
    from .world import space
    from .world.layout import compile_layout
    issues = blockers(spec)
    layout = None
    if spec["terrain"] == "managed_flat" and not space.issues(spec):
        try:
            layout = compile_layout(spec)
        except ValueError:
            pass  # The error is already in blockers. Still report geometry and cost.
    return {"version": spec["minecraft_version"], "backup_hours": spec["backup_hours"],
            **({"geometry_sha256": layout.geometry.hexdigest()} if layout and layout.game else {}),
            **space.scope(spec).summary(), "districts": layout.landmarks if layout else [],
            "walk_samples": layout.walk_steps if layout else 0, "play_border": spec.get("play_border"),
            "border_geometry": capacity.geometry(spec), "disk_budget": capacity.estimate(spec),
            **description(spec, city_release(spec)),
            "deployment_format": 2, "preset": spec["preset"], "preset_revision": spec["preset_revision"],
            "stage": PRESETS[spec["preset"]]["stage"], "generator_revision": GENERATOR_REVISION,
            "city_sha256": approval(spec), "blockers": issues, "runtime_observed": False,
            "requires_private_trial": False}
