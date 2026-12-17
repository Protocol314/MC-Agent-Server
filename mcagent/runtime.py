"""Operator-owned server state and exclusive lifecycle operations."""
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import psutil

from tools.check_plan import ROOT
from .job import digest, encode, require


def managed_home():
    home = (Path.home() / ".mcagent" / "managed").resolve()
    require(not home.is_relative_to(ROOT), "keep instances outside the project")
    return home


def capacity(home):
    volume = next(path for path in (home, *home.parents) if path.exists())
    ram = psutil.virtual_memory()
    return dict(os=platform.system(), arch=platform.machine(), cpus=os.cpu_count() or 1,
                ram_mb=ram.total >> 20, available_mb=ram.available >> 20,
                disk_free_mb=shutil.disk_usage(volume).free >> 20)


def preflight(home, seed, port, rcon_port, city=None):
    from . import installer, server

    info = capacity(home)
    blockers = []
    if not -(2**63) <= seed < 2**63:
        blockers.append("invalid world seed")
    if info["disk_free_mb"] < 4096:
        blockers.append("installation requires 4 GiB free")
    if info["available_mb"] < 2048:
        blockers.append("installation requires 2 GiB available memory")
    try:
        server.check_ports(port, rcon_port)
    except (ValueError, RuntimeError) as exc:
        blockers.append(str(exc))
    if (home / "active.json").is_file():
        state = read(home / "active.json")
        stage = state["state"]
        if city and stage == "new" and state["seed"] == seed:
            from .world.generator import revision_for
            progress = home / "generation.json"
            if progress.exists() and read(progress)["revision"] != revision_for(state, city):
                blockers.append("different generation in progress, resume with the original city")
        elif not ((stage == "initializing" and state["seed"] == seed)
                  or (city and stage == "generated" and state["city_sha256"] == digest(city))):
            blockers.append("managed installation exists, inspect mcagent status")
    java = installer.java_source()
    if java is None:
        blockers.append("no portable JRE for this platform, set JAVA_HOME to Java 21")
    return {"version": installer.VERSION, "java": 21, "java_source": java,
            "min_free_mb": 4096, "min_available_mb": 2048, "capacity": info,
            "blockers": blockers}


def store(path, value):
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with stream:
            stream.write(encode(value).encode("ascii"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(stream.name, path)
    except BaseException:
        Path(stream.name).unlink(missing_ok=True)
        raise


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@contextmanager
def locked(home, name="operator"):
    home.mkdir(parents=True, mode=0o700, exist_ok=True)
    with (home / (name + ".lock")).open("a+b") as file:
        try:
            if os.name == "nt":
                import msvcrt
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise RuntimeError(f"{name} already active") from None
        yield


def selected(home):
    path = home / "active.json"
    require(path.is_file(), "no managed installation")
    name = read(path)["release"]
    require(re.fullmatch("[a-f0-9]{32}", name), "invalid release ID")
    release = home / "releases" / name
    require(release.resolve() == release and release.is_dir(), "invalid release directory")
    return release


def world_files(release):
    root = release / "world"
    require(root.is_dir() and root.resolve() == root and (root / "level.dat").is_file(),
            "world is missing or linked")
    files = {}
    for path in root.rglob("*"):
        require(path.resolve() == path, "linked world content")
        if path.is_file() and path.name != "session.lock":
            with path.open("rb") as stream:
                files[path.relative_to(root).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return files


def world_digest(release):
    return digest(world_files(release))


def configure(release, seed, port, rcon_port):
    layers = [dict(block="minecraft:" + block, height=height)
              for block, height in (("bedrock", 1), ("stone", 124), ("dirt", 3), ("grass_block", 1))]
    settings = {"biome": "minecraft:plains", "layers": layers, "structure_overrides": [],
                "features": False, "lakes": False}
    props = {
        "level-name": "world", "level-seed": seed, "level-type": "minecraft:flat",
        "generator-settings": encode(settings), "generate-structures": "false",
        "server-ip": "127.0.0.1", "server-port": port, "online-mode": "true",
        "white-list": "true", "enforce-whitelist": "true", "enable-query": "false",
        "enable-rcon": "true", "rcon.port": rcon_port, "rcon.password": secrets.token_hex(32),
        "broadcast-rcon-to-ops": "false", "pause-when-empty-seconds": -1,
    }
    (release / "server.properties").write_text("".join(f"{k}={v}\n" for k, v in props.items()),
                                               encoding="ascii")
    (release / "eula.txt").write_text("eula=true\n", encoding="ascii")


def install(home, *, seed, port, rcon_port, accept_eula):
    from . import backup, installer, server

    require(accept_eula, "review https://www.minecraft.net/en-us/eula and explicitly pass --accept-eula")
    existing = (home / "active.json").exists()
    if existing:
        state = read(home / "active.json")
        require(state["state"] == "initializing" and state["seed"] == seed, "already installed")
        release = selected(home)
        require(server.process(home, release) is None, "stop interrupted initialization first")
        require(server._settings(release)[:2] == (port, rcon_port), "initialization ports changed")
    checks = preflight(home, seed, port, rcon_port)
    require(not checks["blockers"], ", ".join(checks["blockers"]))
    info = checks["capacity"]
    assets = installer.install_assets(home)
    assets["memory_mb"] = min(4096, info["available_mb"] // 2)
    store(home / "assets.json", assets)
    if not existing:
        release = home / "releases" / secrets.token_hex(16)
        release.mkdir(mode=0o700, parents=True)
        configure(release, seed, port, rcon_port)
        store(home / "active.json", {"release": release.name, "state": "initializing", "seed": seed})
    server.start(home, release)
    server.stop(home, release)
    pristine = world_digest(release)
    baseline = backup.backup(home, release)
    store(home / "active.json", {"release": release.name, "state": "new", "seed": seed,
                                 "baseline": baseline, "pristine": pristine})
    return {"release": release.name, "backup": baseline, "state": "stopped", **info}


def require_idle(home):
    from . import ledger
    from contextlib import closing

    if (home.parent / "ledger.sqlite3").exists():
        with closing(ledger.open_ledger(home.parent)) as db:
            require(not db.execute("SELECT 1 FROM windows WHERE closed IS NULL").fetchone(),
                    "close the open placement window first")


def _observe_spawn(release, block):
    from . import server

    require(block in ("grass_block", "smooth_stone"), "invalid central crossing")
    with server.client(release) as client:
        response = client.command(
            "execute in minecraft:overworld unless entity @a if loaded 0 64 0 "
            f"if block 0 64 0 minecraft:{block} if block 0 65 0 minecraft:air "
            "if block 0 66 0 minecraft:air run time query gametime")
    require(re.fullmatch("The time is [0-9]+", response), "central crossing read-back failed")


def launch(home, release):
    from . import backup, server

    state = read(home / "active.json")
    require(state["state"] in {"new", "generated", "serving", "restored"},
            "release is not ready")
    require(server.process(home, release) is None, "server already running")
    if state["state"] == "new":
        require(world_digest(release) == state["pristine"], "initial world changed")
    if state["state"] == "generated":
        require(world_digest(release) == state["world_sha256"], "candidate changed")
        require("spawn_block" in state, "run deploy with the matching reviewed city to check the crossing")
        if "last_backup" in state:
            backup.verify_backup(home, state["last_backup"])
        else:
            snapshot(home, release)
            state = read(home / "active.json")
    first_start = state["state"] in {"generated", "restored"} and "spawn_block" in state
    try:
        server.start(home, release)
        if first_start:
            _observe_spawn(release, state["spawn_block"])
    except (ValueError, OSError, RuntimeError, KeyboardInterrupt):
        if first_start:
            state.update(state="held", desired="stopped")
            store(home / "active.json", state)
            server.stop(home, release)
        raise
    state.update(state="serving", desired="running")
    store(home / "active.json", state)
    return state


def snapshot(home, release):
    from . import backup, server

    state = read(home / "active.json")
    require(state["state"] in {"new", "generated", "serving", "restored"}, "release is not ready for backup")
    require(state["state"] != "generated" or "spawn_block" in state, "deploy the reviewed city first")
    restart = server.process(home, release) is not None
    if restart:
        with server.client(release) as rcon:
            reply = rcon.command("execute unless entity @a run time query gametime")
            require(re.fullmatch("The time is [0-9]+", reply), "backup deferred until server is empty")
        server.stop(home, release)
    try:
        backup_id = backup.backup(home, release, state=state)
        state.update(last_backup=backup_id, backed_up_at=int(time.time()))
        store(home / "active.json", state)
        return backup_id
    finally:
        if restart:
            launch(home, release)


def lifecycle(home, action, backup_id=None):
    from . import backup, server

    release = selected(home)
    if action == "stop":
        state = read(home / "active.json")
        state["desired"] = "stopped"
        store(home / "active.json", state)
        server.stop(home, release)
    elif action == "start":
        launch(home, release)
    elif action == "restart":
        server.stop(home, release)
        launch(home, release)
    elif action == "backup":
        return {"backup": snapshot(home, release)}
    elif action == "restore":
        require(server.process(home, release) is None, "stop before restoring")
        require(not (home / "watch.json").exists(), "reconcile and unwatch before restoring")
        restored = backup.restore(home, backup_id)
        world_digest(restored)
        settings = backup.manifest(home, backup_id).get("settings", {"protected_chunks": None})
        store(home / "active.json", {**settings, "release": restored.name, "previous": release.name,
                                     "baseline": backup_id, "state": "restored", "desired": "stopped"})
        return {"restored": restored.name, "previous": release.name, "state": "stopped"}
    else:
        raise ValueError("unknown lifecycle action")
    return {"release": release.name, "state": "stopped" if action == "stop" else "running"}


def status(home):
    from . import server

    release = selected(home)
    proc = server.process(home, release)
    state = read(home / "active.json")
    return {"release": release.name, "stage": state["state"],
            "backup": state.get("last_backup", state.get("baseline")),
            "pid": proc.pid if proc else None, "running": proc is not None, **capacity(home)}
