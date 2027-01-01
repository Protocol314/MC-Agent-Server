"""Generate independent chunk proposals and checkpoint verified region commits."""
import re
import shutil
import zlib
from functools import lru_cache
from struct import pack
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext

from tools.check_plan import load_plan
from .. import backup, catalog, profiles, runtime, server
from ..job import coordinates, digest, require
from ..versions import city_release
from . import writer

FEATURES = {"mountains", "river", "roads", "houses", "market", "castle"}


def specification(path):
    require(path.is_file() and path.stat().st_size < 65536, "expected a small deployment JSON file")
    try:
        spec = load_plan(path)
    except RecursionError:
        raise ValueError("deployment JSON nesting is too deep") from None
    require(isinstance(spec, dict) and "mode" not in spec and "schema_version" not in spec,
            "expected a deployment configuration, keep work plans out of deploy")
    if "deployment_format" in spec:
        return catalog.validate(spec)
    kind = spec.get("server_type", "flat")
    require("server_type" not in spec or kind in ("survival", "quest"), "invalid server_type")
    required = {"seed"}
    if kind != "flat":
        required.update(("server_type", "minecraft_version"))
    if kind == "survival":
        spec.setdefault("difficulty", "normal")
        required.add("difficulty")
        require(spec["difficulty"] in profiles.DIFFICULTIES, "invalid survival difficulty")
    else:
        required.update(("size", "features", "protected_chunks"))
    require(required <= spec.keys() <= required | {"backup_hours", "minecraft_version"},
            "missing or unsupported deployment fields")
    city_release(spec)
    require(type(spec["seed"]) is int and -(2**63) <= spec["seed"] < 2**63, "invalid seed")
    hours = spec.setdefault("backup_hours", 24)
    require(type(hours) is int and 1 <= hours <= 168, "invalid backup interval")
    if kind == "survival":
        return spec
    size = spec["size"]
    require(type(size) is int and 128 <= size <= 4096 and size % 32 == 0, "invalid size")
    features = spec["features"]
    allowed = FEATURES | {"quest_route"} if kind == "quest" else FEATURES
    require(isinstance(features, list) and all(isinstance(f, str) and f in allowed for f in features)
            and len(set(features)) == len(features), "invalid map features")
    boxes = spec["protected_chunks"]
    require(isinstance(boxes, list) and len(boxes) <= 64, "invalid protection map")
    for box in boxes:
        a, b, c, d = coordinates(box, 4)
        require(-size//32 <= a < c <= size//32 and -size//32 <= b < d <= size//32,
                "invalid protected chunk box")
    if kind == "quest":
        from .quest import validate_route
        validate_route(spec)
    return spec


def regions(spec):
    require(catalog.kind(spec) != "survival", "natural terrain is managed by Vanilla, use deploy")
    if "deployment_format" in spec:
        from .space import scope
        return scope(spec)
    result = defaultdict(list)
    half = spec["size"] // 32
    for cz in range(-half, half):
        for cx in range(-half, half):
            if not any(x0 <= cx < x1 and z0 <= cz < z1 for x0, z0, x1, z1 in spec["protected_chunks"]):
                result[cx//32, cz//32].append((cx, cz))
    require(result, "entire project is protected")
    return result


def design(spec):
    from .terrain import districts
    if "deployment_format" in spec:
        return catalog.review(spec)
    profile = city_release(spec)
    result = {"version": profile.version, "city_sha256": digest(spec), "backup_hours": spec["backup_hours"],
              **profiles.description(spec, profile)}
    if spec.get("server_type") == "survival":
        return {**result, "chunks": 0, "regions": 0, "protected": 0, "districts": [],
                "terrain": "Vanilla generates natural terrain and structures. No offline region writes."}
    areas = regions(spec)
    count = sum(map(len, areas.values()))
    return {**result, "size": spec["size"], "chunks": count,
            "regions": len(areas), "protected": (spec["size"] // 16)**2 - count,
            "districts": districts(spec)}


@lru_cache(maxsize=8)
def _flat_parts(profile):
    """Share the validated body only when every column is the pristine flat constant."""
    from .anvil import INT, _tag, chunk
    from .terrain import BLOCKS, FLAT
    from .validator import validate_chunk
    data = [FLAT] * 256
    raw = chunk(0, 0, data, BLOCKS, profile)
    validate_chunk(raw, 0, 0, data, BLOCKS, profile)
    # Positions are the only varying fields. Reject any future ambiguous encoding.
    tags = [_tag(INT, name, b"") for name in ("xPos", "zPos")]
    require(all(raw.count(tag) == 1 for tag in tags), "non-unique coordinate tag")
    x, z = (raw.index(tag)+len(tag) for tag in tags)
    require(x+4 < z and raw[x:x+4] == raw[z:z+4] == bytes(4), "invalid coordinate offsets")
    return raw[:x], raw[x+4:z], raw[z+4:]


def build(task):
    from .anvil import chunk
    from .terrain import BLOCKS, FLAT, columns
    from .validator import validate_chunk

    spec, cx, cz = task
    profile = city_release(spec)
    data = columns(spec, cx, cz)
    if "deployment_format" in spec and len(data) == 256 and all(c is FLAT for c in data):
        require(all(type(n) is int and -1_875_000 <= n < 1_875_000 for n in (cx, cz)),
                "chunk outside Overworld")
        start, middle, tail = _flat_parts(profile)
        raw = start + pack(">i", cx) + middle + pack(">i", cz) + tail
        return writer.slot(cx, cz), zlib.compress(raw, 4)
    raw = chunk(cx, cz, data, BLOCKS, profile)
    validate_chunk(raw, cx, cz, data, BLOCKS, profile)
    water = BLOCKS.index("water")
    for dx, dz, edge in ((-1, 0, range(0, 256, 16)), (1, 0, range(15, 256, 16)),
                         (0, -1, range(16)), (0, 1, range(240, 256))):
        adjacent = None
        for i in edge:
            low = data[i].find(water)
            if low < 0:
                continue
            high = data[i].rfind(water) + 1
            if adjacent is None:
                if "deployment_format" not in spec:
                    half = spec["size"] // 32
                    require(-half <= cx+dx < half and -half <= cz+dz < half,
                            "water at project boundary")
                adjacent = columns(spec, cx+dx, cz+dz)
            other = adjacent[i - dx*15 - dz*240]
            require(len(other) >= high and 0 not in other[low:high], "open water face at seam")
    return writer.slot(cx, cz), zlib.compress(raw, 4)


def _check_spawn(spec, spawn):
    from .terrain import BLOCKS, columns

    x, y, z = spawn
    if "deployment_format" not in spec:
        half = spec["size"]//2
        require(-half <= x < half and -half <= z < half, "spawn outside project")
    column = columns(spec, x//16, z//16)[x % 16 + (z % 16) * 16]
    require(column and len(column) == y+64 and BLOCKS[column[-1]] not in {"air", "water"},
            "generated terrain would obstruct the initial spawn")


def crossing_block(spec):
    from .terrain import BLOCKS, columns

    crossing = columns(spec, 0, 0)[0]
    require(len(crossing) == 129, "unexpected ground at the central crossing")
    return BLOCKS[crossing[-1]]


def revision_for(state, spec):
    if "deployment_format" in spec:
        return digest([state["release"], state["pristine"], catalog.approval(spec)])
    return digest([state["release"], state["pristine"], spec, 1])


def _candidate(home, source, revision):
    path = home / "generation.json"
    if path.exists():
        progress = runtime.read(path)
        require(progress["revision"] == revision, "different generation in progress")
        name = progress["candidate"]
        require(re.fullmatch("[0-9a-f]{32}", name) and name != source.name, "invalid candidate")
        target = home / "releases" / name
        require(target.resolve() == target and target.is_dir(), "candidate unavailable")
    else:
        target = backup.copy_release(home, source)
        progress = {"revision": revision, "candidate": target.name, "completed": {}}
        runtime.store(path, progress)
    return target, progress


def generate(home, spec, approval, workers):
    from .survey import survey

    require(not catalog.blockers(spec), "unsupported map for generation")
    require(approval == catalog.approval(spec), "approve the reviewed city digest")
    require(catalog.kind(spec) != "survival", "natural terrain is managed by Vanilla, use deploy")
    require(1 <= workers <= 8, "choose 1..8 workers")
    source = runtime.selected(home)
    state = runtime.read(home / "active.json")
    profile = city_release(spec)
    require(runtime.installed_profile(home, state) == profile, "city and installation versions differ")
    require(profiles.matches(state, spec), "deployment profile changed, use a fresh matching installation")
    require(state["state"] == "new" and state["seed"] == spec["seed"],
            "generation requires an unused matching flat installation")
    require(server.process(home, source) is None, "stop the server before generation")
    expected = runtime.world_files(source)
    require(digest(expected) == state["pristine"], "initial world changed")
    backup.verify_backup(home, state["baseline"])
    initial = source / "world"
    observed = survey(initial, spec["seed"], profile)
    _check_spawn(spec, observed["spawn"])
    spawn_block = crossing_block(spec)
    areas = regions(spec)
    revision = revision_for(state, spec)
    journal = None
    if "deployment_format" in spec:
        from .. import capacity
        from .journal import Journal
        baseline_bytes = sum((initial / path).stat().st_size for path in expected)

        def check_room(temporary):
            capacity.require_available(spec, (shutil.disk_usage(home).free-temporary)//capacity.MIB,
                                       baseline_bytes=baseline_bytes)

        check_room(0)
        journal = Journal(home, source, revision, areas)
        candidate, progress = journal.candidate, journal.data
    else:
        candidate, progress = _candidate(home, source, revision)
    target = candidate / "world"
    require(target.resolve() == target, "invalid candidate world")
    original = initial / profile.overworld
    destination = target / profile.overworld
    require(destination.resolve() == destination and destination.is_dir(), "invalid candidate Overworld")
    require(server.process(home, candidate) is None, "candidate in use")
    done = {} if journal else progress["completed"]
    with (ProcessPoolExecutor(workers) if workers > 1 else nullcontext()) as pool:
        for (rx, rz), coords in areas.items():
            key = f"{rx},{rz}"
            if journal:
                before = {p.parent.name: expected[p.relative_to(initial).as_posix()]
                          for p in writer.region_paths(original,rx,rz)
                          if p.relative_to(initial).as_posix() in expected}
                if writer.hashes(original,rx,rz) != before:
                    journal.quarantine()
                if journal.check(key, before, writer.hashes(destination,rx,rz)):
                    done[key] = progress["completed"][key]["after"]
                    continue
                check_room(0)
            elif key in done:
                require(writer.hashes(destination, rx, rz) == done[key], "checkpoint changed")
                continue
            require(shutil.disk_usage(home).free > 256 << 20, "low disk, generation paused")
            tasks = ((spec, x, z) for x, z in coords)
            pairs = pool.map(build, tasks, chunksize=8) if pool else map(build, tasks)
            updates = dict(pairs)
            require(len(updates) == len(coords), "incomplete proposal batch")
            if journal:
                done[key] = journal.write(original, destination, rx, rz, updates, scope=areas,
                                          profile=profile, before=before, check_room=check_room)
            else:
                done[key] = writer.replace_region(original, destination, rx, rz, updates)
                runtime.store(home / "generation.json", progress)
    for rx, rz in areas:
        for store, checksum in done[f"{rx},{rz}"].items():
            path = destination / store / f"r.{rx}.{rz}.mca"
            expected[path.relative_to(target).as_posix()] = checksum
    source_unchanged = runtime.world_digest(source) == state["pristine"]
    if journal and not source_unchanged:
        journal.quarantine()
    require(source_unchanged, "source changed during generation")
    settings = profiles.identity(spec)
    if profiles.requires_pack(settings):
        try:
            installed = profiles.stage_quest(target, profile, expected, spec)
            require(installed == settings.get("quest_pack_sha256", installed), "pack differs from approval")
            settings["quest_pack_sha256"] = installed
        except ValueError:
            if journal:
                journal.quarantine()
            raise
    world_sha256 = digest(expected)
    candidate_unchanged = runtime.world_digest(candidate) == world_sha256
    if journal and not candidate_unchanged:
        journal.quarantine()
    require(candidate_unchanged, "candidate changed outside verified regions")
    try:
        require(survey(target, spec["seed"], profile) == observed, "candidate metadata changed")
    except ValueError:
        if journal:
            journal.quarantine()
        raise
    result = {"release": candidate.name, "previous": source.name, "state": "generated", "version": profile.version,
              "city_sha256": approval, "backup_hours": spec["backup_hours"],
              "protected_chunks": spec["protected_chunks"],
              "spawn_block": spawn_block, "baseline": state["baseline"], "world_sha256": world_sha256,
              **settings}
    runtime.store(home / "active.json", result)
    (home / "generation.json").unlink()
    return result
