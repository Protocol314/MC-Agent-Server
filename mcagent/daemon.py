"""Persistent supervision for the selected private release."""
import os
import subprocess
import sys
import time
from contextlib import closing

import psutil

from tools.check_plan import ROOT
from . import backup, runtime, scheduler
from .job import require


def cycle(home, db, now):
    from . import catalog, maintenance, monitor, profiles

    release = runtime.selected(home)
    key = release.name
    state = runtime.read(home / "active.json")
    interval = 3600 * state.get("backup_hours", 24)
    scheduler.initialize(db, key, now, interval, backed_up_at=state.get("backed_up_at"))
    queue = scheduler.jobs(db, key)
    if any(job["state"] == "held" for job in queue.values()):
        return {"state": "held"}
    if state.get("desired") != "running":
        return {"state": "paused"}
    observation = monitor.observe(home, release, runtime.installed_profile(home, state))
    if state.get("preset") in catalog.SCENARIOS and observation["running"]:
        observation["gameplay_active"] = False
        if observation["healthy"]:
            try:
                profiles.observe_game(release)
                observation["gameplay_active"] = True
            except (OSError, ValueError, RuntimeError):
                # Show loss of gameplay health. Do not restart an occupied JVM or
                # schedule backup/maintenance against a stalled or held pack.
                observation["healthy"] = False
    observation.update(time=now, release=key)
    observation["backup_schedule"] = runtime.backup_status(state, now, queue["backup"]["due"])
    runtime.store(home / "health.json", observation)
    try:
        runtime.require_idle(home)
    except ValueError:
        return {"state": "operator window"}
    if (observation["disk_free_mb"] < monitor.MIN_DISK_MB
            or observation["available_mb"] < monitor.MIN_AVAILABLE_MB):
        return {"state": "resource limit"}
    if not observation["running"]:
        def restart():
            runtime.launch(home, release)
            return {"started": True}

        if queue["restart"]["due"] <= now and scheduler.restarts(db, key, now) < 3:
            return scheduler.execute(db, key, "restart", now, 60, restart)
        return {"state": "backoff"}
    if not observation["healthy"] or not observation["empty"]:
        return {"state": "deferred"}
    age = now - state.get("backed_up_at", 0)
    watch = (home / "watch.json").is_file()
    if queue["backup"]["due"] <= now or (watch and ("last_backup" not in state or not 0 <= age < interval)):
        def maintain_backup():
            ref = runtime.snapshot(home, release)
            return {"verified": ref}

        with db:
            db.execute("UPDATE jobs SET due=? WHERE release=? AND kind='backup'", (now, key))
        return scheduler.execute(db, key, "backup", now, interval, maintain_backup)
    if watch and queue["repair"]["due"] <= now:
        def repair():
            ref = state["last_backup"]
            backup.verify_backup(home, ref)
            return maintenance.check(home, release, ref)

        return scheduler.execute(db, key, "repair", now, 300, repair)
    return {"state": "monitoring"}


def _supervisor_pid(home):
    try:
        meta = runtime.read(home / "daemon.json")
        proc = psutil.Process(meta["pid"])
        if proc.create_time() == meta["created"] and proc.status() != psutil.STATUS_ZOMBIE:
            return proc.pid
    except (FileNotFoundError, psutil.NoSuchProcess):
        return None


def status(home):
    state = runtime.read(home / "active.json")
    result = {"supervisor": _supervisor_pid(home) is not None, "release": state["release"],
              "desired": state.get("desired", "stopped")}
    if result["desired"] == "running" and (home / "health.json").exists():
        health = runtime.read(home / "health.json")
        if health.get("release") == result["release"]:
            result["health"] = health
    if (home / "operations.sqlite3").exists():
        with closing(scheduler.connect(home)) as db:
            result["queue"] = scheduler.jobs(db, result["release"])
    due = result.get("queue",{}).get("backup",{}).get("due")
    result["backup_schedule"] = runtime.backup_status(state, int(time.time()), due)
    return result


def serve(home):
    with runtime.locked(home, "supervisor"), closing(scheduler.connect(home)) as db:
        marker = home / "daemon.json"
        halt = home / "daemon.stop"
        runtime.store(marker, {"pid": os.getpid(), "created": psutil.Process().create_time()})
        failures, failed_release = 0, None
        try:
            while not halt.exists():
                key = None
                try:
                    with runtime.locked(home):
                        key = runtime.selected(home).name
                        cycle(home, db, int(time.time()))
                    failures = 0
                except (OSError, RuntimeError, ValueError, psutil.Error) as exc:
                    if str(exc) != "operator already active":
                        failures = failures + 1 if key == failed_release else 1
                        failed_release = key
                        runtime.store(home / "health.json", {"time": int(time.time()), "release": key,
                                                            "error": type(exc).__name__, "failures": failures})
                        if key and failures == 3:
                            with db:
                                db.execute("UPDATE jobs SET state='held' WHERE release=?",
                                           (key,))
                for _ in range(60):
                    if halt.exists():
                        break
                    time.sleep(1)
        finally:
            marker.unlink(missing_ok=True)


def control(home, mode):
    if mode == "stop":
        (home / "daemon.stop").touch()
        return {"supervisor": "stop requested"}
    runtime.selected(home)
    if mode == "status":
        return status(home)
    if mode == "serve":
        serve(home)
        return {"supervisor": "stopped"}
    if mode in ("once", "resume"):
        with runtime.locked(home), closing(scheduler.connect(home)) as db:
            if mode == "resume":
                runtime.require_idle(home)
                state = runtime.read(home / "active.json")
                scheduler.initialize(db, state["release"], int(time.time()), state.get("backup_hours", 24)*3600,
                                     resume=True, backed_up_at=state.get("backed_up_at"))
                return {"queue": "resumed"}
            return cycle(home, db, int(time.time()))
    require(mode == "start", "unknown supervisor action")
    with runtime.locked(home, "daemon-start"):
        require(_supervisor_pid(home) is None, "supervisor already running")
        (home / "daemon.stop").unlink(missing_ok=True)
        detached = (dict(creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
                    if os.name == "nt" else dict(start_new_session=True))
        env = {k: v for k, v in os.environ.items() if k not in {"MCAGENT_RCON_PASSWORD", "PYTHONPATH"}}
        with (home / "supervisor.log").open("ab") as output:
            child = subprocess.Popen([sys.executable, "-B", "-m", "mcagent", "daemon", "serve"],
                                     cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=output,
                                     stderr=subprocess.STDOUT, **detached)
        for _ in range(100):
            require(child.poll() is None, "supervisor exited, inspect supervisor.log")
            # A Windows virtual environment may launch Python through a redirector.
            pid = _supervisor_pid(home)
            if pid is not None:
                return {"supervisor": pid}
            time.sleep(0.1)
        raise RuntimeError("supervisor start unconfirmed")
