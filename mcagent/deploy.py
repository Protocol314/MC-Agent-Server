"""Join the reviewed city design, first installation and private service handoff."""
from . import daemon, runtime
from .job import digest, require
from .world import generator


def deploy(home, spec, args):
    require(1 <= args.workers <= 8, "choose 1..8 workers")
    if args.dry_run:
        design = generator.design(spec)
        checks = runtime.preflight(home, spec["seed"], args.port, args.rcon_port, spec)
        return {"dry_run": True, **checks, **design}

    require(args.approve == digest(spec), "review --dry-run then supply --approve CITY_SHA256")
    generator.regions(spec)
    with runtime.locked(home):
        runtime.require_idle(home)
        path = home / "active.json"
        if not path.exists() or runtime.read(path)["state"] == "initializing":
            runtime.install(home, seed=spec["seed"], port=args.port,
                            rcon_port=args.rcon_port, accept_eula=args.accept_eula)
        state = runtime.read(path)
        if state["state"] == "new":
            state = generator.generate(home, spec, args.approve, args.workers)
        require(state["state"] == "generated" and state["city_sha256"] == args.approve,
                "deploy requires a new installation or its matching generated candidate")
        release = runtime.selected(home)
        if "spawn_block" not in state:
            state["spawn_block"] = generator.crossing_block(spec)
            state.pop("last_backup", None)
            runtime.store(path, state)
        state = runtime.launch(home, release)

    try:
        if not daemon.status(home)["supervisor"]:
            daemon.control(home, "start")
        require(daemon.status(home)["supervisor"], "supervisor start unconfirmed")
    except (OSError, ValueError, RuntimeError) as exc:
        raise RuntimeError("Server started privately. Check daemon status and run "
                           f"python -B -m mcagent daemon if stopped. {exc}") from exc
    return {"release": release.name, "city_sha256": args.approve, "backup": state["last_backup"],
            "state": "running", "access": "private", "supervisor": True}
