"""Inspect declared game and loader versions without installing or extracting a pack."""
import json
import re
import zipfile
import zlib
from pathlib import Path

from tools.check_plan import reject_number, unique_keys
from .job import require
from .versions import RELEASES

MANIFESTS = {"manifest.json": "curseforge", "modrinth.index.json": "modrinth"}
MODRINTH_LOADERS = {"forge": "forge", "neoforge": "neoforge",
                    "fabric-loader": "fabric", "quilt-loader": "quilt"}
MAX_MANIFEST = 4 << 20
MAX_ARCHIVE = 256 << 20


def archive_manifest(bundle):
    matches = [entry for entry in bundle.infolist() if entry.filename.lower() in MANIFESTS]
    require(len(matches) == 1, "expected exactly one root modpack manifest")
    entry = matches[0]
    require(entry.orig_filename in MANIFESTS and entry.file_size <= MAX_MANIFEST
            and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
            and not entry.flag_bits & 1, "unsupported or oversized modpack manifest")
    with bundle.open(entry) as stream:
        return MANIFESTS[entry.filename], stream.read(MAX_MANIFEST + 1)


def _read(path):
    require(path.is_file(), "expected a local modpack or its manifest")
    if path.name in MANIFESTS:
        with path.open("rb") as stream:
            return MANIFESTS[path.name], stream.read(MAX_MANIFEST + 1)
    require(path.suffix.lower() in (".zip", ".mrpack"),
            "expected a .zip, .mrpack, manifest.json or modrinth.index.json")
    require(path.stat().st_size <= MAX_ARCHIVE, "archive exceeds 256 MiB, pass its manifest instead")
    try:
        with zipfile.ZipFile(path) as bundle:
            return archive_manifest(bundle)
    except (zipfile.BadZipFile, EOFError, RuntimeError, UnicodeError, zlib.error):
        raise ValueError("invalid modpack archive") from None


def _curseforge(data):
    require(data.get("manifestType") == "minecraftModpack"
            and type(data.get("manifestVersion")) is int and data["manifestVersion"] == 1,
            "expected a CurseForge Minecraft v1 manifest")
    game = data.get("minecraft")
    require(isinstance(game, dict), "missing CurseForge Minecraft metadata")
    loaders = game.get("modLoaders")
    require(isinstance(loaders, list) and len(loaders) == 1 and isinstance(loaders[0], dict)
            and loaders[0].get("primary") is True, "expected one primary CurseForge loader")
    identifier = loaders[0].get("id")
    require(isinstance(identifier, str), "missing CurseForge loader ID")
    loader, _, version = identifier.partition("-")
    require(loader in MODRINTH_LOADERS.values(), "unknown CurseForge loader")
    return game.get("version"), loader, version


def _modrinth(data):
    require(data.get("game") == "minecraft" and type(data.get("formatVersion")) is int
            and data["formatVersion"] == 1, "expected a Modrinth Minecraft v1 index")
    deps = data.get("dependencies")
    require(isinstance(deps, dict), "missing Modrinth dependencies")
    loaders = deps.keys() - {"minecraft"}
    require(len(loaders) == 1 and loaders <= MODRINTH_LOADERS.keys(), "expected one known Modrinth loader")
    loader = loaders.pop()
    return deps.get("minecraft"), MODRINTH_LOADERS[loader], deps[loader]


def parse_manifest(kind, raw):
    require(len(raw) <= MAX_MANIFEST, "modpack manifest exceeds 4 MiB")
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys,
                          parse_constant=reject_number)
    except (ValueError, RecursionError):
        raise ValueError("expected UTF-8 modpack JSON with unique keys") from None
    require(isinstance(data, dict), "expected a modpack JSON object")
    game, loader, version = _curseforge(data) if kind == "curseforge" else _modrinth(data)
    return data, target(game, loader, version)


def target(game, loader, version):
    require(loader in MODRINTH_LOADERS.values(), "expected a supported mod loader")
    require(isinstance(game, str) and re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,3}){1,2}", game),
            "expected an exact Minecraft release number")
    # CurseForge's early NeoForge IDs can include the game prefix in the loader field.
    if game == "1.20.1" and loader == "neoforge" and isinstance(version, str):
        version = version.removeprefix("1.20.1-")
        require(not version.startswith("1.20.1-"), "repeated NeoForge game prefix")
    require(isinstance(version, str) and len(version) <= 64
            and re.fullmatch(r"[0-9]+(?:\.[0-9]+)+(?:[-+][A-Za-z0-9._+-]+)?", version),
            "expected an exact loader version")
    return {"minecraft_version": game, "loader": loader, "loader_version": version}


def inspect_pack(path: Path) -> dict:
    kind, raw = _read(path)
    _, details = parse_manifest(kind, raw)
    profile = RELEASES.get(details["minecraft_version"])
    return {"format": kind, **details,
            "vanilla_profile": profile is not None, "vanilla_java_minimum": profile.java if profile else None,
            "managed_modpack_install": False, "runtime_verified": False,
            "caveats": ["Java minimum applies to Vanilla only. Check the pack's server files and JVM requirements.",
                        "Use modpack-install with a complete archive. Add --with-runtime for Java and the loader.",
                        "Use modpack-check for static checks and modpack-verify for a separate startup test."]}
