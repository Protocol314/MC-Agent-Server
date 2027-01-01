"""Settings shared by preview, provisioning, startup and recovery of managed profiles."""
import hashlib
import re
import time

from . import catalog, questpack
from .job import digest, require

DIFFICULTIES = ("peaceful", "easy", "normal", "hard")
PACK = "mcagent_quest"


def requires_pack(state):
    return state.get("server_type") == "quest" or state.get("preset") in catalog.SCENARIOS


def scenario_settings(spec):
    from .scenarios import player_limit
    return {"game_revision": 1, "server_type": catalog.kind(spec),
            "max_players": player_limit(spec["preset"], spec["options"]) or 20}


def identity(spec):
    """Leave older flat-world records and approval digests unchanged."""
    if spec and "deployment_format" in spec:
        kind = catalog.kind(spec)
        game = {}
        if spec["preset"] in catalog.SCENARIOS:
            files = preview_pack(spec, catalog.city_release(spec))
            game = {**scenario_settings(spec), "quest_pack_sha256": digest(hashes(files))}
        return {"deployment_format": 2, "preset": spec["preset"], "preset_revision": spec["preset_revision"],
                **game,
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
    from .scenarios import WAVES
    fighting = state.get("preset") in WAVES
    require(difficulty in DIFFICULTIES and (kind != "quest" or (difficulty != "peaceful") == fighting),
            "invalid managed difficulty")
    structures = state.get("generate_structures", natural)
    require(type(structures) is bool and (natural or not structures), "invalid structure setting")
    extra = {}
    if state.get("preset") in catalog.SCENARIOS:
        limit = state.get("max_players")
        require(type(state.get("game_revision")) is int and state["game_revision"] == 1
                and type(limit) is int and 1 <= limit <= 256
                and isinstance(state.get("quest_pack_sha256"), str)
                and re.fullmatch("[a-f0-9]{64}", state["quest_pack_sha256"]),
                "invalid gameplay settings")
        extra["max-players"] = str(limit)
    return {**extra, "level-type": "minecraft:normal" if natural else "minecraft:flat",
            "generate-structures": "true" if structures else "false",
            "gamemode": "adventure" if kind == "quest" else "survival", "difficulty": difficulty,
            "hardcore": "false", "force-gamemode": "true"}


def preview_pack(spec, profile):
    if "deployment_format" in spec and spec["terrain"] == "managed_flat":
        from .world.layout import compile_layout
        try:
            compile_layout(spec)
        except ValueError:
            return {}  # Preserve layout diagnostics for a blocked dry run.
    if spec.get("preset") in catalog.SCENARIOS:
        from .gamepack import files
        return files(profile, spec)
    return questpack.files(profile, spec)


def description(spec, profile):
    fields = identity(spec)
    if not fields:
        return {}
    result = {"server_type": fields["server_type"], "server_properties": properties(fields)}
    if requires_pack(fields):
        files = preview_pack(spec, profile)
        if files:
            result["quest_pack"] = {"name": PACK, "files": sorted(files), "sha256": digest(hashes(files))}
    if spec.get("preset") in catalog.SCENARIOS:
        from .opsdesign import card
        entry = catalog.PRESETS[spec["preset"]]
        triggers = sorted("/trigger " + path.rsplit("/", 1)[1].split(".")[0]
                          for path in files if "/input/" in path)
        result["gameplay"] = {"edition": "Vanilla", "worlds": 1, "included": entry["play"],
                              "not_included": entry["external"], "external_platform": card(spec["preset"])["platform"],
                              "triggers": triggers, "temporary_load_ticks": 60 if any(
                                  path.endswith("/reserve.mcfunction") for path in files) else 0,
                              "revision": fields["game_revision"], "max_players": fields["max_players"]}
    return result


def hashes(files):
    return {key: hashlib.sha256(value).hexdigest() for key, value in files.items()}


def pack_root(world, *, exclusive):
    directory = world / "datapacks"
    root = directory / PACK
    require(root.resolve() == root, "linked quest pack")
    if exclusive and directory.exists():
        require(directory.is_dir() and all(p.name == PACK for p in directory.iterdir()),
                "unexpected data pack in managed gameplay world")
    return root


def check_initial_packs(world, profile, spec):
    """An interrupted initial boot must not load an unreviewed or partial pack."""
    root = pack_root(world, exclusive=True)
    if not root.exists():
        return False
    require(spec["terrain"] == "natural", "unexpected pack before flat generation")
    expected = hashes(preview_pack(spec, profile))
    require(all(expected.get(path) == checksum for path, checksum in inventory(root).items()),
            "initial gameplay pack changed")
    return True  # Complete any interrupted exact writes while the server is stopped.


def stage_quest(world, profile, expected, spec=None):
    """Only add the bundled data files to a stopped, private candidate. Resume exact writes."""
    files = preview_pack(spec, profile) if spec else questpack.files(profile)
    require(files, "cannot stage an unverified layout")
    checksums = hashes(files)
    exclusive = (spec or {}).get("preset") in catalog.SCENARIOS
    root = pack_root(world, exclusive=exclusive)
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
    fingerprint = digest(checksums)
    verify_quest(world, fingerprint, exclusive=exclusive)
    return fingerprint


def inventory(root):
    from .installer import _sha256
    require(root.is_dir() and root.resolve() == root, "missing or linked quest pack")
    contents = {}
    for path in root.rglob("*"):
        require(path.resolve() == path, "linked quest pack file")
        if not path.is_dir():
            require(path.is_file(), "invalid quest pack file")
            contents[path.relative_to(root).as_posix()] = _sha256(path)
    return contents


def verify_quest(world, expected, *, exclusive=False):
    root = pack_root(world, exclusive=exclusive)
    require(digest(inventory(root)) == expected, "quest pack contents changed")


def verify_managed_pack(world, state):
    if requires_pack(state):
        verify_quest(world, state.get("quest_pack_sha256"), exclusive=state.get("preset") in catalog.SCENARIOS)


def observe_quest(release):
    from . import server
    with server.client(release) as client:
        reply = client.command("datapack list enabled")
    require(re.search(r"(?<![\w./-])file/" + PACK + r"(?![\w./-])", reply),
            "quest data pack is not enabled")


def observe_game(release):
    """Prove the bundled tick function is executing now, even after a restore."""
    from . import server
    with server.client(release) as client:
        previous = None
        for _ in range(30):
            answer = client.command("data get storage mcagent:game pulse")
            reading = re.search(r"contents:\s*(-?[0-9]+)\s*$", answer)
            if reading:
                current = int(reading[1])
                if previous is not None and previous != current:
                    return
                previous = current
            time.sleep(0.2)
    raise ValueError("gameplay data pack tick is not advancing")
