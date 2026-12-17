"""Join the reviewed city design, first installation and private service handoff."""
import re

from . import daemon, runtime, server
from .job import digest, require
from .world import generator
from .world.terrain import BLOCKS, columns


def _observe_spawn(release, spec):
    surface = columns(spec, 0, 0)[0]
    require(len(surface) == 129, "unexpected ground at the central crossing")
    block = BLOCKS[surface[-1]]
    with server.client(release) as client:
        response = client.command(
            "execute in minecraft:overworld unless entity @a if loaded 0 64 0 "
            f"if block 0 64 0 minecraft:{block} if block 0 65 0 minecraft:air "
            "if block 0 66 0 minecraft:air run time query gametime")
    require(re.fullmatch("The time is [0-9]+", response), "central crossing read-back failed")


def deploy(home, spec, args):
    design = generator.design(spec)
    if args.dry_run:
        return {"dry_run": True, "version": "1.21.7", "capacity": runtime.capacity(home),
                **design}
    require(args.approve == digest(spec), "review --dry-run then supply --approve CITY_SHA256")
    require(1 <= args.workers <= 8, "choose 1..8 workers")
    with runtime.locked(home):
        runtime.require_idle(home)
        if not (home / "active.json").exists() or runtime.read(home / "active.json")["state"] == "initializing":
            runtime.install(home, seed=spec["seed"], port=args.port,
                            rcon_port=args.rcon_port, accept_eula=args.accept_eula)
        state = runtime.read(home / "active.json")
        if state["state"] == "new":
            state = generator.generate(home, spec, args.approve, args.workers)
        require(state["state"] == "generated" and state["city_sha256"] == args.approve,
                "deploy requires a new installation or its matching generated candidate")
        release = runtime.selected(home)
        require(server.process(home, release) is None, "candidate is already running")
        backup_id = runtime.snapshot(home, release)
        try:
            runtime.launch(home, release)
            _observe_spawn(release, spec)
        except (ValueError, OSError, RuntimeError, KeyboardInterrupt):
            failed = runtime.read(home / "active.json")
            failed.update(state="held", desired="stopped")
            runtime.store(home / "active.json", failed)
            runtime.lifecycle(home, "stop")
            raise
    if not daemon.status(home)["supervisor"]:
        daemon.control(home, "start")
    return {"release": release.name, "city_sha256": args.approve, "backup": backup_id,
            "state": "running", "access": "private", "supervisor": True}
