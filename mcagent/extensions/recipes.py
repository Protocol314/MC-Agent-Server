"""Offline resolution. Only repository pins can provide artifacts or launch coordinates."""
import re
from pathlib import Path
from urllib.parse import unquote

from tools.check_plan import load_plan
from .. import catalog, opsdesign, packfetch, packfiles, scenarios
from ..job import digest, require
from ..versions import RELEASES

ROOT = Path(__file__).resolve().parent
RECIPES = load_plan(ROOT / "recipes.json")
LOCK = load_plan(ROOT / "versions.json")
PROJECTS = LOCK["projects"]
PROJECT_NAMES = {
    "essentialsx": "EssentialsX",
    "vaultunlocked": "VaultUnlocked",
    "quickshop-hikari": "QuickShop-Hikari",
    "griefprevention": "GriefPrevention",
    "worldedit": "WorldEdit",
    "worldguard": "WorldGuard",
    "grimac": "GrimAC",
    "veinminer": "Veinminer",
    "fabric-api": "Fabric API",
    "cloth-config": "Cloth Config",
    "architectury-api": "Architectury API",
    "adventurez": "AdventureZ",
    "animal_feeding_trough": "Animal Feeding Trough",
    "fabric-seasons": "Fabric Seasons",
    "techreborn": "Tech Reborn",
    "fabricproxy-lite": "FabricProxy-Lite",
    "griefprevention-3d": "GriefPrevention3D",
    "ecobal": "EcoBal",
    "shopshelves": "ShopShelves",
    "claimmod": "ClaimMod",
    "grimac-fabric": "GrimAC (Fabric)",
    "luckperms": "LuckPerms",
    "veinminer-fabric": "Veinminer (Fabric)",
    "fabric-language-kotlin": "Fabric Language Kotlin",
    "icy-foes": "Icy Foes",
    "feeding-trough": "Feeding Trough",
}
# A single Modrinth project can publish distinct Paper and Fabric JARs.
BY_ID = {(meta["platform"], meta["id"]): key for key, meta in PROJECTS.items()}
FABRIC_GAMES = ("26.4", "26.4.1")
USER_AGENT = "MC-Agent-Server/1.0.0 (https://github.com/Protocol314/MC-Agent-Server)"
FILL = "https://fill-data.papermc.io/v1/objects/"


def source(path, version=None):
    """Read a closed review or map. Retain user-edited sites, game settings and seeds."""
    raw = opsdesign.read_input(path)
    require(isinstance(raw, dict), "expected a scenario map or operations design")
    if "operations_format" in raw:
        opsdesign.review(raw)
        spec = scenarios.from_design(raw)
    else:
        require(raw.get("deployment_format") == 2, "expected a format 2 scenario map or operations design")
        spec = catalog.validate(raw)
    require(spec["preset"] in RECIPES, "external installs require one of the 24 scenario maps")
    if version is not None:
        require(version in RELEASES, "unsupported Minecraft version")
        spec = catalog.validate(dict(spec, minecraft_version=version))
    name = spec["preset"]
    design = opsdesign.design(name, spec["minecraft_version"])
    design["parameters"] = dict(spec["options"])
    if name in scenarios.BORDERS:
        design["parameters"]["border"] = spec["play_border"]["side_blocks"]
    opsdesign.review(design)
    return spec, design, {"format": "design" if "operations_format" in raw else "map",
                          "source_version": raw["minecraft_version"], "source_sha256": digest(raw)}


def server_artifact(name, release):
    """PaperMC content-addressed URL. No network-supplied mirror or path."""
    v, build, sha = (release[key] for key in ("version", "build", "sha256"))
    require(name in ("paper", "velocity") and re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", v)
            and type(build) is int and build > 0 and re.fullmatch("[a-f0-9]{64}", sha)
            and release["channel"] in ("STABLE", "BETA", "ALPHA")
            and 0 < release["size"] <= packfetch.MAX_FILE, "invalid PaperMC pin")
    filename = f"{name}-{v}-{build}.jar"
    return {**release, "name": name, "filename": filename, "url": FILL + sha + "/" + filename}


def _jar(key, version, platform):
    project = PROJECTS[key]
    require(project["platform"] == platform, "wrong project platform")
    rows = [row for row in project["artifacts"] if version in row["games"]]
    if not rows:
        return None
    require(len(rows) == 1, "ambiguous project pin")
    row = rows[0]
    filename = packfiles.safe_path(row["filename"])
    packfetch.validate_url(row["url"], "modrinth")
    packfetch.validate_hashes(row["hashes"], "modrinth")
    require(re.fullmatch(r"[A-Za-z0-9][\w.+-]*\.jar", filename) and 0 < row["size"] <= packfetch.MAX_FILE
            and unquote(row["url"]) == f"https://cdn.modrinth.com/data/{project['id']}/versions/{row['id']}/{filename}",
            "invalid project release URL")
    return {**row, "project": key, "project_id": project["id"], "name": PROJECT_NAMES[key],
            **({"plugin": project["plugin"]} if platform == "paper" else {}),
            **({"mod_id": project["mod_id"]} if "mod_id" in project else {})}


def _paper_java(version):
    minimum = RELEASES[version].java
    return minimum if version == "1.19.4" else max(21, minimum)


def recipe(name, version, profile):
    """Never switch the submitted game, provider family or price schedule implicitly."""
    require(name in RECIPES and version in RELEASES, "unknown scenario or Minecraft version")
    original = RECIPES[name]
    if profile == "original":
        return original
    require(profile == "fabric" and version in FABRIC_GAMES,
            "the Fabric profile requires Minecraft 26.4 or 26.4.1")
    # Prefer the already-supported native Fabric mods on these exact targets.
    if name in ("tiered_isle", "growth_quarry") or (name == "seasonal_ranch" and version == "26.4.1"):
        return original
    return original["fabric"]


def components(name, version, profile="original"):
    """Resolve the complete recipe or explain the exact omission. Never change versions."""
    choice = recipe(name, version, profile)
    platform = opsdesign.card(name)["platform"]
    if profile == "fabric" and platform == "paper":
        platform = "modpack"
    fabric = platform == "modpack" or profile == "fabric"
    java = RELEASES[version].java
    servers, projects, issues = [], {}, []
    if not fabric:
        java = _paper_java(version)
        if version not in LOCK["paper"]:
            issues.append(f"no pinned Paper build for {version}")
        else:
            require(LOCK["paper"][version]["version"] == version, "mismatched Paper pin")
            servers.append(server_artifact("paper", LOCK["paper"][version]))
    if platform == "velocity":
        servers.append(server_artifact("velocity", LOCK["velocity"]))
    queue = list(choice["projects"])
    if name == "seasonal_ranch" and _jar("fabric-seasons", version, "fabric"):
        queue.append("fabric-seasons")
    for key in queue:
        item = _jar(key, version, "fabric" if fabric else "paper")
        if not item:
            issues.append(f"no pinned {PROJECT_NAMES[key]} release for {version}")
            continue
        projects[key] = item
        if item.get("entry_java", 0) > java:
            issues.append(f"{item['name']} needs Java {item['entry_java']} on this build")
        for dependency in item["requires"]:
            if key == "techreborn" and dependency == "3NCrJdj3":
                continue  # RebornCore is embedded. Check its mod ID after download.
            ref = ("fabric" if fabric else "paper", dependency)
            require(ref in BY_ID, "unresolved third-party dependency")
            if BY_ID[ref] not in queue:
                queue.append(BY_ID[ref])
    client = fabric and (profile == "original" or bool(
        projects.keys() & {"icy-foes", "techreborn", "animal_feeding_trough"}))
    notes = []
    if "grimac-fabric" in projects:
        notes.append("GrimAC bundles Cloud beta and PacketEvents snapshot libraries. The static check verifies "
                     "the matching adapters. Test movement and permissions with a non-operator before admission.")
        notes.append("LuckPerms uses local H2 storage and console-only permission commands. No grants are added.")
    return {"platform": platform, "profile": profile, "backend": "fabric" if fabric else "paper",
            "review_notes": notes,
            "client_pack": client, "included": choice["included"],
            "server_java": java, "servers": servers, "projects": list(projects.values()),
            "preview": any(s["channel"] != "STABLE" for s in servers), "blockers": issues}


def listing():
    require(RECIPES.keys() == catalog.SCENARIOS == opsdesign.CARDS.keys(), "missing scenario integrations")
    result = {}
    for name, recipe in RECIPES.items():
        entries, stable, preview = {}, [], []
        for version in RELEASES:
            row = components(name, version)
            if not row["blockers"]:
                (preview if row["preview"] else stable).append(version)
                entries[version] = [p["project"] for p in row["projects"]]
        fabric = {}
        for version in FABRIC_GAMES:
            row = components(name, version, "fabric")
            if not row["blockers"] and not row["preview"]:
                fabric[version] = {"components": [p["project"] for p in row["projects"]],
                                   "included": row["included"], "client_pack": row["client_pack"]}
        result[name] = {"included": recipe["included"], "platform": opsdesign.card(name)["platform"],
                        "original_projects": recipe["projects"], "fabric": fabric,
                        "stable": stable, "preview": preview, "components": entries}
    paper = {v: {"build": row["build"], "channel": row["channel"],
                 "java": _paper_java(v)} for v, row in LOCK["paper"].items()}
    return {"scenarios": result, "names": PROJECT_NAMES, "fabric_loader": LOCK["fabric_loader"],
            "paper": paper, "velocity": LOCK["velocity"]["version"], "velocity_build": LOCK["velocity"]["build"]}
