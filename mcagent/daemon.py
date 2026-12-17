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
    from . import maintenance, monitor

    release = runtime.selected(home)
    key = release.name
    state = runtime.read(home / "active.json")
    interval = 3600 * state.get("backup_hours", 24)
    scheduler.initialize(db, key, now, interval)
    queue = scheduler.jobs(db, key)
    if any(job["state"] == "held" for job in queue.values()):
        return {"state": "held"}
    if state.get("desired") != "running":
        return {"state": "paused"}
    observation = monitor.observe(home, release)
    observation["time"] = now
    runtime.store(home / "health.json", observation)
    try:
        runtime.require_idle(home)
    except ValueError:
        return {"state": "operator window"}
    if observation["disk_free_mb"] < 1024 or observation["available_mb"] < 512:
        return {"state": "resource limit"}
    if not observation["running"]:
        def restart():
            require(scheduler.restarts(db, key, now) <= 3, "restart limit")
            runtime.launch(home, release)
            return {"started": True}

        if queue["restart"]["due"] <= now:
            return scheduler.execute(db, key, "restart", now, 60, restart)
        return {"state": "backoff"}
    if not observation["healthy"] or not observation["empty"]:
        return {"state": "deferred"}
    age = now - state.get("backed_up_at", 0)
    watch = (home / "watch.json").is_file()
    if queue["backup"]["due"] <= now or (watch and not 0 <= age < interval):
        def maintain_backup():
            ref = runtime.snapshot(home, release)
            backup.verify_backup(home, ref)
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


def status(home):
    pidfile = home / "daemon.json"
    running = False
    if pidfile.is_file():
        meta = runtime.read(pidfile)
        try:
            proc = psutil.Process(meta["pid"])
            running = proc.create_time() == meta["created"] and proc.is_running()
        except psutil.NoSuchProcess:
            pass
    result = {"supervisor": running}
    if (home / "health.json").exists():
        result["health"] = runtime.read(home / "health.json")
    if (home / "operations.sqlite3").exists():
        with closing(scheduler.connect(home)) as db:
            result["queue"] = scheduler.jobs(db, runtime.selected(home).name)
    return result


def serve(home):
    with runtime.locked(home, "supervisor"), closing(scheduler.connect(home)) as db:
        marker = home / "daemon.json"
        halt = home / "daemon.stop"
        runtime.store(marker, {"pid": os.getpid(), "created": psutil.Process().create_time()})
        failures = 0
        try:
            while not halt.exists():
                try:
                    with runtime.locked(home):
                        cycle(home, db, int(time.time()))
                    failures = 0
                except (OSError, RuntimeError, ValueError, psutil.Error) as exc:
                    if str(exc) != "operator already active":
                        failures += 1
                        runtime.store(home / "health.json", {"time": int(time.time()),
                                                            "error": type(exc).__name__, "failures": failures})
                        if failures >= 3:
                            with db:
                                db.execute("UPDATE jobs SET state='held' WHERE release=?",
                                           (runtime.selected(home).name,))
                            break
                for _ in range(60):
                    if halt.exists():
                        break
                    time.sleep(1)
        finally:
            marker.unlink(missing_ok=True)


def control(home, mode):
    release = runtime.selected(home)
    if mode == "status":
        return status(home)
    if mode == "stop":
        (home / "daemon.stop").touch()
        return {"supervisor": "stop requested"}
    if mode == "serve":
        serve(home)
        return {"supervisor": "stopped"}
    if mode in ("once", "resume"):
        with runtime.locked(home), closing(scheduler.connect(home)) as db:
            if mode == "resume":
                runtime.require_idle(home)
                state = runtime.read(home / "active.json")
                scheduler.initialize(db, release.name, int(time.time()), state.get("backup_hours", 24)*3600, True)
                return {"queue": "resumed"}
            return cycle(home, db, int(time.time()))
    require(mode == "start", "unknown supervisor action")
    with runtime.locked(home, "daemon-start"):
        require(not status(home)["supervisor"], "supervisor already running")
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
            if (home / "daemon.json").exists() and runtime.read(home / "daemon.json")["pid"] == child.pid:
                return {"supervisor": child.pid}
            time.sleep(0.1)
        raise RuntimeError("supervisor start unconfirmed")
