"""Settings shared by preview, provisioning, startup and recovery of managed profiles."""
import hashlib
import re

from . import catalog, questpack
from .job import digest, require

DIFFICULTIES = ("peaceful", "easy", "normal", "hard")
PACK = "mcagent_quest"


def identity(spec):
    """Leave older flat-world records and approval digests unchanged."""
    if spec and "deployment_format" in spec:
        kind = catalog.kind(spec)
        return {"deployment_format": 2, "preset": spec["preset"], "preset_revision": spec["preset_revision"],
                **({"play_border": spec["play_border"]} if "play_border" in spec else {}),
                "generator_revision": catalog.GENERATOR_REVISION, "server_type": kind,
                "difficulty": spec.get("difficulty", "peaceful" if kind == "quest" else "normal"),
                "generate_structures": spec.get("generate_structures", False),
                "city_sha256": catalog.approval(spec), "backup_hours": spec["backup_hours"]}
    if not spec or "server_type" not in spec:
        return {}
    kind = spec["server_type"]
    require(kind in ("survival", "quest"), "unknown deployment profile")
    difficulty = spec["difficulty"] if kind == "survival" else "peaceful"
    require(difficulty in DIFFICULTIES, "invalid difficulty")
    return {"server_type": kind, "difficulty": difficulty, "city_sha256": digest(spec),
            "backup_hours": spec["backup_hours"]}


def matches(state, spec):
    fields = identity(spec)
    return state.get("play_border") == fields.get("play_border") and (
        state.get("deployment_format") == fields.get("deployment_format")) and (
        state.get("server_type") == fields.get("server_type")) and all(
        state.get(key) == value for key, value in fields.items())


def properties(state):
    kind = state.get("server_type")
    if kind is None:
        return {}
    require(kind in ("survival", "quest", "settlement"), "unknown managed profile")
    natural = kind == "survival"
    difficulty = state.get("difficulty")
    require(difficulty in DIFFICULTIES and (kind != "quest" or difficulty == "peaceful"),
            "invalid managed difficulty")
    structures = state.get("generate_structures", natural)
    require(type(structures) is bool and (natural or not structures), "invalid structure setting")
    return {"level-type": "minecraft:normal" if natural else "minecraft:flat",
            "generate-structures": "true" if structures else "false",
            "gamemode": "adventure" if kind == "quest" else "survival", "difficulty": difficulty,
            "hardcore": "false", "force-gamemode": "true"}


def preview_pack(spec, profile):
    if "deployment_format" in spec:
        from .world.layout import compile_layout
        try:
            compile_layout(spec)
        except ValueError:
            return {}  # Preserve layout diagnostics for a blocked dry run.
    return questpack.files(profile, spec)


def description(spec, profile):
    fields = identity(spec)
    if not fields:
        return {}
    result = {"server_type": fields["server_type"], "server_properties": properties(fields)}
    if fields["server_type"] == "quest":
        files = preview_pack(spec, profile)
        if files:
            result["quest_pack"] = {"name": PACK, "files": sorted(files), "sha256": digest(hashes(files))}
    return result


def hashes(files):
    return {key: hashlib.sha256(value).hexdigest() for key, value in files.items()}


def stage_quest(world, profile, expected, spec=None):
    """Only add the bundled data files to a stopped, private candidate. Resume exact writes."""
    files = questpack.files(profile, spec)
    checksums = hashes(files)
    root = world / "datapacks" / PACK
    require(root.resolve() == root, "linked quest pack")
    for key, content in files.items():
        path = root / key
        require(path.resolve() == path and path.is_relative_to(root), "invalid quest path")
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            require(path.is_file() and path.read_bytes() == content, "quest pack checkpoint changed")
        else:
            with path.open("xb") as stream:
                stream.write(content)
        expected[path.relative_to(world).as_posix()] = checksums[key]
    return digest(checksums)


def verify_quest(world, expected):
    from .installer import _sha256
    root = world / "datapacks" / PACK
    require(root.is_dir() and root.resolve() == root, "missing or linked quest pack")
    inventory = {}
    for path in root.rglob("*"):
        require(path.resolve() == path, "linked quest pack file")
        if not path.is_dir():
            require(path.is_file(), "invalid quest pack file")
            inventory[path.relative_to(root).as_posix()] = _sha256(path)
    require(digest(inventory) == expected, "quest pack contents changed")


def observe_quest(release):
    from . import server
    with server.client(release) as client:
        reply = client.command("datapack list enabled")
    require(re.search(r"(?<![\w./-])file/" + PACK + r"(?![\w./-])", reply),
            "quest data pack is not enabled")
