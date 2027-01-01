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
from . import catalog, profiles
from .job import digest, encode, require
from .rcon import RconError, gametime_ok
from .versions import DEFAULT, LEGACY, city_release, resolve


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


def installed_profile(home, state):
    profile = resolve(state.get("version", LEGACY))
    assets = read(home / "assets.json")
    require(assets.get("version") == profile.version and assets.get("sha256") == profile.sha256,
            "managed assets do not match the selected release")
    return profile


def preflight(home, seed, port, rcon_port, city=None, *, version=DEFAULT):
    from . import installer, server

    profile = city_release(city) if city is not None else resolve(version)
    info = capacity(home)
    blockers = []
    if not -(2**63) <= seed < 2**63:
        blockers.append("invalid world seed")
    minimum = 4096
    if city and "deployment_format" in city:
        from .capacity import estimate
        minimum = estimate(city)["free_required_mb"]
        if (home / "generation.held.json").exists():
            blockers.append("generation quarantined, reconcile the private candidate")
    if info["disk_free_mb"] < minimum:
        blockers.append("installation requires 4 GiB free" if minimum == 4096 else
                        f"installation and recovery require at least {minimum} MiB free")
    if info["available_mb"] < 2048:
        blockers.append("installation requires 2 GiB available memory")
    try:
        server.check_ports(port, rcon_port)
    except (ValueError, RuntimeError) as exc:
        blockers.append(str(exc))
    if (home / "active.json").is_file():
        state = read(home / "active.json")
        stage = state["state"]
        try:
            installed = installed_profile(home, state)
            if installed != profile:
                blockers.append(f"installed Vanilla {installed.version} differs from {profile.version}, "
                                "no automatic migration")
        except (OSError, ValueError):
            blockers.append("verify managed assets and version")
        if not profiles.matches(state, city):
            blockers.append("managed deployment profile differs, use the original configuration or a fresh home")
        elif city and stage == "new" and state["seed"] == seed:
            from .world.generator import revision_for
            progress = home / "generation.json"
            if progress.exists():
                try:
                    checkpoint = read(progress)
                    require(isinstance(checkpoint,dict) and "revision" in checkpoint, "invalid checkpoint")
                    if "deployment_format" in city:
                        require(checkpoint.pop("seal",None) == digest(checkpoint), "bad generation seal")
                    if (catalog.kind(city) == "survival" or
                            checkpoint["revision"] != revision_for(state,city)):
                        blockers.append("different generation in progress, resume with the original city")
                except (OSError,ValueError,RecursionError):
                    blockers.append("generation checkpoint damaged, reconcile the private candidate")
        elif not ((stage == "initializing" and state["seed"] == seed)
                  or (city and stage == "generated" and state["city_sha256"] == catalog.approval(city))):
            blockers.append("managed installation exists, inspect mcagent status")
        if not blockers and city:
            try:
                release = selected(home)
                server.check_resume(release, state, port, rcon_port)
                if stage == "initializing" and city.get("preset") in catalog.SCENARIOS:
                    profiles.check_initial_packs(release / "world", profile, city)
                elif stage == "generated" or (stage == "new" and catalog.kind(city) == "survival"):
                    profiles.verify_managed_pack(release / "world", state)
            except (OSError, ValueError) as exc:
                blockers.append(f"verify managed server settings: {exc}")
    java = installer.java_source(profile)
    if java is None:
        blockers.append(f"no portable JRE for this platform, set JAVA_HOME to Java {profile.java}")
    return {"version": profile.version, "data_version": profile.data_version, "protocol": profile.protocol,
            "java": profile.java, "java_source": java, "server_sha256": profile.sha256,
            "health_probe": "tick_query" if profile.has_tick_query else "gametime",
            "min_free_mb": minimum, "min_available_mb": 2048, "capacity": info,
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


def _properties(seed, port, rcon_port, profile, identity=None):
    overrides = profiles.properties(identity or {})
    layers = [dict(block="minecraft:" + block, height=height)
              for block, height in (("bedrock", 1), ("stone", 124), ("dirt", 3), ("grass_block", 1))]
    settings = {"biome": "minecraft:plains", "layers": layers, "structure_overrides": [],
                "features": False, "lakes": False}
    props = {
        "level-name": "world", "level-seed": seed, "level-type": "minecraft:flat",
        "generator-settings": encode(settings), "generate-structures": "false",
        "server-ip": "127.0.0.1", "server-port": port, "online-mode": "true",
        "white-list": "true", "enforce-whitelist": "true", "enable-query": "false",
        "enable-rcon": "true", "rcon.port": rcon_port,
        "broadcast-rcon-to-ops": "false",
    }
    if profile.can_pause_when_empty:
        props["pause-when-empty-seconds"] = -1
    props.update(overrides)
    if props["level-type"] == "minecraft:normal":
        del props["generator-settings"]
    return props


def configure(release, seed, port, rcon_port, profile, identity=None):
    props = _properties(seed, port, rcon_port, profile, identity)
    props["rcon.password"] = secrets.token_hex(32)
    (release / "server.properties").write_text("".join(f"{k}={v}\n" for k, v in props.items()),
                                               encoding="ascii")
    (release / "eula.txt").write_text("eula=true\n", encoding="ascii")


def install(home, *, seed, port, rcon_port, accept_eula, version=DEFAULT, spec=None):
    from . import backup, installer, server

    require(accept_eula, "review https://www.minecraft.net/en-us/eula and explicitly pass --accept-eula")
    profile = resolve(version)
    if spec is not None:
        require(not catalog.blockers(spec), "unsupported map for installation")
        require(city_release(spec) == profile and spec["seed"] == seed, "installation spec mismatch")
    settings = profiles.identity(spec)
    existing = (home / "active.json").exists()
    if existing:
        state = read(home / "active.json")
        require(state["state"] == "initializing" and state["seed"] == seed, "already installed")
        require(profiles.matches(state, spec), "initialization profile changed")
        require(installed_profile(home, state) == profile, "initialization version changed")
        release = selected(home)
        require(server.process(home, release) is None, "stop interrupted initialization first")
        server.check_resume(release, state, port, rcon_port)
    checks = preflight(home, seed, port, rcon_port, spec, version=version)
    require(not checks["blockers"], ", ".join(checks["blockers"]))
    info = checks["capacity"]
    assets = installer.install_assets(home, profile)
    assets["memory_mb"] = min(4096, info["available_mb"] // 2)
    store(home / "assets.json", assets)
    if not existing:
        release = home / "releases" / secrets.token_hex(16)
        release.mkdir(mode=0o700, parents=True)
        configure(release, seed, port, rcon_port, profile, settings)
        store(home / "active.json", {"release": release.name, "version": version,
                                     "state": "initializing", "seed": seed, **settings})
    elif settings.get("preset") in catalog.SCENARIOS:
        if profiles.check_initial_packs(release / "world", profile, spec):
            installed = profiles.stage_quest(release / "world", profile, {}, spec)
            require(installed == settings["quest_pack_sha256"], "pack differs from approval")
    server.start(home, release)
    try:
        if "play_border" in settings:
            from .border import observe
            observe(release, profile, settings["play_border"], initialize=True, preset=settings.get("preset"))
    except (ValueError, OSError, RuntimeError, KeyboardInterrupt):
        store(home / "active.json", {**read(home / "active.json"), "state":"held","desired":"stopped"})
        raise
    finally:
        server.stop(home, release)
    if settings.get("server_type") == "survival":
        from .world.survey import survey
        options = {k: settings[k] for k in ("generate_structures",) if k in settings}
        result = survey(release / "world", seed, profile, natural=True, **options)
        if "play_border" in settings:
            x,_,z = result["spawn"]
            require(2 * max(abs(x), abs(z)) + 4 < settings["play_border"]["side_blocks"],
                    "spawn too close to the private border")
        if profiles.requires_pack(settings):
            installed = profiles.stage_quest(release / "world", profile, {}, spec)
            require(installed == settings["quest_pack_sha256"], "pack differs from approval")
    pristine = world_digest(release)
    state = {"release": release.name, "version": version, "state": "new", "seed": seed, **settings}
    baseline = backup.backup(home, release, state=state)
    if settings.get("server_type") == "survival":
        state.update(last_backup=baseline, backed_up_at=int(time.time()))
    store(home / "active.json", {**state, "baseline": baseline, "pristine": pristine})
    return {"release": release.name, "version": version, "backup": baseline, "state": "stopped", **info}


def require_idle(home):
    from . import ledger
    from contextlib import closing

    if (home.parent / "ledger.sqlite3").exists():
        with closing(ledger.open_ledger(home.parent)) as db:
            require(not db.execute("SELECT 1 FROM windows WHERE closed IS NULL").fetchone(),
                    "close the open placement window first")


def _observe_spawn(release, block, profile):
    from . import server

    require(block in ("grass_block", "smooth_stone"), "invalid central crossing")
    prefix = "execute in minecraft:overworld unless entity @a "
    loaded = prefix + "if loaded 0 64 0 "
    check = (loaded + f"if block 0 64 0 minecraft:{block} if block 0 65 0 minecraft:air "
             "if block 0 66 0 minecraft:air run time query gametime")

    def is_loaded(client):
        reply = client.command(loaded + "run time query gametime")
        if reply in ("", "Test failed"):
            return False
        require(gametime_ok(reply), "central chunk load check failed")
        return True

    with server.client(release) as client:
        if profile.has_spawn_chunks or is_loaded(client):
            require(gametime_ok(client.command(check)), "central crossing read-back failed")
            return
        # Since 1.21.9 there are no permanent spawn chunks. Undo only a confirmed load.
        try:
            reply = client.command(prefix + "run forceload add 0 0")
        except RconError:
            raise RuntimeError("central chunk load unconfirmed, reconcile forceload at 0 0") from None
        added = reply == "Marked chunk [0, 0] in minecraft:overworld to be force loaded"
        require(added or reply == "No chunks were marked for force loading",
                "central chunk load unconfirmed, reconcile forceload at 0 0")
        try:
            deadline = time.monotonic() + 30
            while not is_loaded(client):
                require(time.monotonic() < deadline, "central chunk load timed out")
                time.sleep(0.25)
            require(gametime_ok(client.command(check)), "central crossing read-back failed")
        finally:
            if added:
                try:
                    with server.client(release) as cleanup:
                        reply = cleanup.command("execute in minecraft:overworld run forceload remove 0 0")
                except (OSError, RuntimeError, ValueError):
                    raise RuntimeError("central chunk unload unconfirmed, reconcile forceload at 0 0") from None
                require(reply == "Unmarked chunk [0, 0] in minecraft:overworld for force loading",
                        "central chunk unload unconfirmed, reconcile forceload at 0 0")


def launch(home, release):
    from . import backup, server

    state = read(home / "active.json")
    require(state["state"] in {"new", "generated", "serving", "restored"},
            "release is not ready")
    profile = installed_profile(home, state)
    require(server.process(home, release) is None, "server already running")
    if state["state"] == "new":
        require(state.get("server_type") != "settlement", "use deploy to finish the settlement first")
        require(state.get("server_type") != "quest", "use deploy to finish the quest map before starting")
        require(world_digest(release) == state["pristine"], "initial world changed")
        if state.get("server_type") == "survival":
            backup.verify_backup(home, state["baseline"])
    if state["state"] == "generated":
        require(world_digest(release) == state["world_sha256"], "candidate changed")
        require("spawn_block" in state, "run deploy with the matching reviewed city to check the crossing")
        if "last_backup" in state:
            backup.verify_backup(home, state["last_backup"])
        else:
            snapshot(home, release)
            state = read(home / "active.json")
    first_start = state["state"] in {"generated", "restored"} and "spawn_block" in state
    quest = profiles.requires_pack(state)
    profiles.verify_managed_pack(release / "world", state)
    try:
        server.start(home, release)
        if "play_border" in state:
            from .border import observe
            state["border_observation"] = observe(release, profile, state["play_border"], preset=state.get("preset"))
        if first_start:
            _observe_spawn(release, state["spawn_block"], profile)
        if quest:
            profiles.observe_quest(release)
            if state.get("preset") in catalog.SCENARIOS:
                profiles.observe_game(release)
    except (ValueError, OSError, RuntimeError, KeyboardInterrupt):
        if first_start or quest or "play_border" in state or (state["state"] == "new" and state.get("server_type") == "survival"):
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
    installed_profile(home, state)
    require(state["state"] != "generated" or "spawn_block" in state, "deploy the reviewed city first")
    profiles.verify_managed_pack(release / "world", state)
    restart = server.process(home, release) is not None
    if restart:
        with server.client(release) as rcon:
            reply = rcon.command("execute unless entity @a run time query gametime")
            require(gametime_ok(reply), "backup deferred until server is empty")
        server.stop(home, release)
    try:
        backup_id = backup.backup(home, release, state=state)
        backup.verify_backup(home, backup_id)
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
        from .world.survey import level_data
        started = time.monotonic()

        require(server.process(home, release) is None, "stop before restoring")
        require(not (home / "watch.json").exists(), "reconcile and unwatch before restoring")
        current = read(home / "active.json")
        profile = installed_profile(home, current)
        settings = backup.manifest(home, backup_id).get("settings", {"protected_chunks": None})
        require(settings.get("version", LEGACY) == profile.version, "backup version differs from installation")
        require(settings.get("server_type") == current.get("server_type"),
                "backup deployment profile differs from installation")
        if "deployment_format" in current or "deployment_format" in settings:
            require(settings.get("play_border")==current.get("play_border"), "backup border differs")
            keys = ("deployment_format", "preset", "preset_revision", "generator_revision",
                    "city_sha256", "generate_structures", "difficulty")
            require(all(k in current and settings.get(k) == current[k] for k in keys),
                    "backup preset differs from reviewed installation")
            require(settings["server_type"] == "survival" or "spawn_block" in settings,
                    "restore a generated map instead of the unbuilt baseline")
        if settings.get("preset") in catalog.SCENARIOS:
            require(all(k in current and settings.get(k) == current[k] for k in
                        ("quest_pack_sha256", "max_players", "game_revision")),
                    "backup gameplay differs from installation")
        if profiles.requires_pack(settings):
            require("quest_pack_sha256" in settings, "restore the generated quest backup, not the empty baseline")
        restored = backup.restore(home, backup_id)
        level_data(restored / "world", profile)
        world_digest(restored)
        profiles.verify_managed_pack(restored / "world", settings)
        store(home / "active.json", {**settings, "release": restored.name, "previous": release.name,
                                     "restore_seconds": round(time.monotonic()-started,3),
                                     "baseline": backup_id, "state": "restored", "desired": "stopped"})
        return {"restored": restored.name, "previous": release.name, "state": "stopped"}
    else:
        raise ValueError("unknown lifecycle action")
    return {"release": release.name, "state": "stopped" if action == "stop" else "running"}


def backup_status(state, now, queue_due=None):
    last = state.get("backed_up_at")
    interval = 3600 * state.get("backup_hours",24)
    due = last + interval if last is not None else queue_due
    delay = max(0,now-due) if due is not None else None
    return {"last_success":last,"due":due,"interval_seconds":interval,"delay_seconds":delay,
            "needs_attention":due is None or now >= due,
            "action":"schedule an empty maintenance window" if due is None or now >= due else "scheduled"}


def status(home):
    from . import server

    release = selected(home)
    proc = server.process(home, release)
    state = read(home / "active.json")
    return {"release": release.name, "version": state.get("version", LEGACY), "stage": state["state"],
            **{key: state[key] for key in ("server_type", "difficulty", "preset", "preset_revision",
                                           "generate_structures","play_border","border_observation",
                                           "game_revision", "max_players", "quest_pack_sha256",
                                           "restore_seconds") if key in state},
            "backup": state.get("last_backup", state.get("baseline")),
            "backup_schedule":backup_status(state,int(time.time())),
            "generation_held": (home / "generation.held.json").exists(),
            "pid": proc.pid if proc else None, "running": proc is not None, **capacity(home)}
