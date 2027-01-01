"""Approve a complete, local-only installation. No automatic EULA, launch or admission."""
import secrets
import shutil

from .. import capacity, catalog, opsdesign, opsmatrix, packruntime, profiles
from ..job import digest, require
from ..world import space
from . import artifacts, config, recipes, storage


def _review(spec, design, origin, dest, port, allow_preview):
    name, version = spec["preset"], spec["minecraft_version"]
    selected = recipes.components(name, version)
    issues = catalog.blockers(spec)
    missing = selected.pop("blockers")
    blockers = issues + missing
    if selected["preview"] and not allow_preview:
        blockers.append("non-stable PaperMC build: use --allow-preview only for a private trial")
    routes = config.topology(spec, port)
    majors = {selected["server_java"]}
    if routes["proxy"]:
        majors.add(25)
    choices = [packruntime._candidate(major) for major in sorted(majors)]
    runtime = None
    if not all(choices):
        blockers.append("no pinned private Java for this platform")
    elif selected["platform"] == "modpack":
        target = {"minecraft_version": version, "loader": "fabric", "loader_version": recipes.LOCK["fabric_loader"]}
        runtime = packruntime.plan(target, selected["server_java"])
    budget = capacity.estimate(spec)
    count = len(routes["servers"])
    # Per-backend map, private JREs, distribution, pack copies and loader working room.
    required = (budget["free_required_mb"] + 512 * len(majors) + 128 * count
                + (count-1) * ((3 * budget["candidate_budget_bytes"] + capacity.MIB-1) // capacity.MIB)
                + (2048 if runtime else 0))
    if shutil.disk_usage(dest.parent).free < required * capacity.MIB:
        blockers.append(f"need at least {required} MiB free for the private installation")
    files, edits = {}, {}
    if not issues and not missing:
        files, edits = config.render(spec, selected, routes)
    hashes = profiles.hashes(files)
    plan = {"operation": "extension-install-v1", "destination": str(dest), **origin,
            "scenario": name, "minecraft_version": version, "parameters": design["parameters"],
            "design_sha256": opsdesign.review(design)["design_sha256"],
            "city_sha256": None if issues else catalog.approval(spec),
            "scope_per_server": space.scope(spec).summary(), "backup_hours_requested": spec["backup_hours"],
            "routes": routes, "allow_preview": allow_preview, "java_candidates": choices, "runtime_plan": runtime,
            "launchers": config.launchers(selected["platform"]),
            "process_budget": config.process_budget(selected["platform"], routes),
            "free_required_mb": required, "template_sha256": digest(hashes),
            "client_sha256": hashes.get("client.mrpack"), "plugin_settings": edits,
            "included": recipes.RECIPES[name]["included"], **selected}
    result = {**plan, "extension_sha256": digest(plan) if not blockers else None,
              "blockers": blockers, "dry_run": True, "installed": False, "server_started": False,
              "eula_accepted": False, "runtime_verified": False, "admission": False, "backup_scheduled": False}
    if blockers:
        versions = recipes.listing()["scenarios"][name]
        result["available_versions"] = {k: versions[k] for k in ("stable", "preview")}
    return result


def _build(stage, review, spec, design):
    routes = review["routes"]
    templates, edits = config.render(spec, review, routes)
    require(digest(profiles.hashes(templates)) == review["template_sha256"]
            and edits == review["plugin_settings"], "configuration changed after approval")
    if routes["proxy"]:
        config._forwarding(templates, routes["servers"], secrets.token_hex(32))
    for relative, raw in templates.items():
        storage.write(stage, relative, raw)
    storage.record(stage, "design.review.json", design)
    storage.record(stage, "map.json", spec)
    if review["platform"] == "modpack":
        runtime = artifacts.fabric(stage, review)
    else:
        runtime = artifacts.paper(stage, review, edits)
    for relative, raw in storage.regions(spec):
        for node in routes["servers"]:
            storage.write(stage / node, relative, raw)
    runtime["integration_sha256"] = digest(storage.inventory(stage))
    opsmatrix.matrix(design, runtime)
    storage.record(stage, "runtime.json", runtime)
    fingerprint = storage.seal(stage, review, runtime)
    return {"runtime": runtime, "installation_sha256": fingerprint}


def install(path, destination, *, version=None, port=25565, allow_preview=False, approve=None):
    """Review without network, credentials, operator state or writes. Recompute before approval."""
    require(type(allow_preview) is bool, "expected an explicit preview setting")
    spec, design, origin = recipes.source(path, version)
    dest = storage.destination(destination)
    report = _review(spec, design, origin, dest, port, allow_preview)
    if approve is None:
        return report
    opsdesign.fingerprint(approve)
    require(not report["blockers"] and approve == report["extension_sha256"],
            "resolve blockers and review the exact extension-install --dry-run before approval")
    installed = storage.publish(dest, lambda stage: _build(stage, report, spec, design))
    return {**report, **installed, "dry_run": False}
