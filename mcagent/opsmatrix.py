"""Pin private operator observations to one design, runtime, integration and feature set."""
import re

from . import modpack, opsdesign
from .job import digest, fields, require
from .opsdesign import fingerprint, number, read_input


def version(value):
    require(isinstance(value, str) and re.fullmatch(r"[0-9][0-9A-Za-z_.+-]{0,63}", value),
            "expected an exact build version")
    return value


def matrix(design, runtime):
    report = opsdesign.review(design)
    fabric = isinstance(runtime, dict) and runtime.get("profile") == "fabric"
    network = fabric and report["platform"] == "velocity"
    extra = (["profile", "backend"] if network else ["profile"]) if fabric else []
    fields(runtime, "java_version", "distribution", "build", "content_sha256", "integration_sha256", *extra)
    java = version(runtime["java_version"])
    require(re.fullmatch(r"[1-9][0-9]{1,2}\.[0-9]+\.[0-9]+(?:[.+-][0-9A-Za-z.+-]+)?", java)
            and int(java.split(".")[0]) >= report["minimum_java"], "expected a compatible exact Java build")
    platform = report["platform"]
    distribution = runtime["distribution"]
    version(runtime["build"])
    features = list(report["features"])
    if fabric:
        from .extensions import recipes
        row = recipes.components(report["scenario"], report["minecraft_version"], "fabric")
        require(not row["preview"] and not row["blockers"], "unavailable Fabric profile")
        backend = runtime
        if network:
            backend = runtime["backend"]
            fields(backend, "distribution", "build", "content_sha256")
            proxy = row["servers"][0]
            require(distribution == "velocity" and runtime["build"] == f"{proxy['version']}+{proxy['build']}"
                    and runtime["content_sha256"] == proxy["sha256"], "unexpected proxy build")
            fingerprint(backend["content_sha256"])
        elif "mods" not in features:
            features.append("mods")
        require(backend["distribution"] == "fabric" and backend["build"] == recipes.LOCK["fabric_loader"],
                "unexpected Fabric backend")
    elif platform == "modpack":
        target = modpack.target(report["minecraft_version"], distribution, runtime["build"])
        require(target["loader_version"] == runtime["build"], "use the canonical loader version")
    else:
        require(distribution == platform, "this design requires another distribution")
    fingerprint(runtime["content_sha256"])
    fingerprint(runtime["integration_sha256"])
    return {"design_sha256": report["design_sha256"], "minecraft_version": report["minecraft_version"],
            "features": features, **runtime}


def pack_witness(folder, path):
    """Compare an operator-supplied probe report to today's unmodified installation. Never launch it."""
    from . import packruntime
    report = read_input(path)
    require(isinstance(report, dict) and report.get("dry_run") is False and report.get("blockers") == []
            and all(report.get(k) is True for k in ("runtime_verified", "done", "listener_verified",
                                                   "stop_requested")), "incomplete or blocked private pack probe")
    number(report.get("exit_code"), 0, 0)
    settings = {k: report.get(k) for k in ("timeout", "memory_mb", "port")}
    current = packruntime.verify_pack(folder, **settings)
    require(not current["blockers"] and all(report.get(k) == v for k, v in current.items()
                                          if k not in ("dry_run", "runtime_verified")),
            "probe report differs from this installation")
    data, target, _, identity = packruntime._receipt(folder.resolve(strict=True))
    require(identity == current["installation_sha256"], "pack changed while checking evidence")
    return {"minecraft_version": target["minecraft_version"], "distribution": target["loader"],
            "build": target["loader_version"], "java_version": data["runtime"]["java_version"],
            "content_sha256": identity, "boot_sha256": digest(report)}


def next_checks(state):
    features = state["matrix"]["features"]
    # A standalone pack probe cannot verify a proxy or its configured backend routing.
    network = "backend" in state["matrix"]
    stages = (("boot", ["boot", "backend_boot"] if network else ["boot"]),
              ("play", ["reconnect", *features] + (["direct_login_rejected", "fallback"] if network else [])),
              ("restore", ["world", "access", "inventory", "storage"]))
    for phase, checks in stages:
        if phase not in state["evidence"]:
            return {"phase": phase, "required": checks}
    return None


def observe(state, data, witness):
    fields(data, "matrix_sha256", "phase", "proofs")
    require(data["matrix_sha256"] == state["matrix_sha256"], "evidence belongs to another combination")
    need = next_checks(state)
    require(need and data["phase"] == need["phase"], "observation is out of order")
    proofs = data["proofs"]
    fields(proofs, *need["required"])
    used = {p for stage in state["evidence"].values() for p in stage.values()}
    for proof in proofs.values():
        require(fingerprint(proof) not in used, "duplicate observation")
        used.add(proof)
    if need["phase"] == "boot" and "mods" in state["matrix"]["features"]:
        fields(witness, "minecraft_version", "java_version", "distribution", "build", "content_sha256",
               "boot_sha256")
        require(witness["boot_sha256"] == proofs["boot"]
                and all(v == state["matrix"].get(k) for k, v in witness.items() if k != "boot_sha256"),
                "provide the matching checked modpack and boot report")
    else:
        require(witness is None, "pack evidence applies only to the modpack boot phase")
    state["evidence"][need["phase"]] = proofs
