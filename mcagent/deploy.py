"""Join the reviewed Vanilla profile, first installation and private service handoff."""
from . import catalog, daemon, profiles, runtime, server
from .job import require
from .versions import city_release
from .world import generator


def deploy(home, spec, args):
    require(1 <= args.workers <= 8, "choose 1..8 workers")
    if args.dry_run:
        design = generator.design(spec)
        checks = runtime.preflight(home, spec["seed"], args.port, args.rcon_port, spec)
        return {"dry_run": True, **checks, **design,
                "blockers": checks["blockers"] + design.get("blockers", [])}

    issues = catalog.blockers(spec)
    require(not issues, ", ".join(issues))
    require(args.approve == catalog.approval(spec), "review --dry-run then supply --approve CITY_SHA256")
    if "deployment_format" in spec:
        require(args.private_trial, "format 2 requires an isolated --private-trial and operator observation")
    require(args.accept_eula, "review https://www.minecraft.net/en-us/eula and explicitly pass --accept-eula")
    profile = city_release(spec)
    natural = catalog.kind(spec) == "survival"
    design = generator.design(spec)
    with runtime.locked(home):
        runtime.require_idle(home)
        path = home / "active.json"
        resume = path.exists() and runtime.read(path)["state"] != "initializing"
        if not resume:
            runtime.install(home, seed=spec["seed"], port=args.port, version=profile.version,
                            rcon_port=args.rcon_port, accept_eula=args.accept_eula, spec=spec)
        state = runtime.read(path)
        require(runtime.installed_profile(home, state) == profile, "configuration and installation versions differ")
        require(profiles.matches(state, spec), "deployment settings differ from installation")
        if resume and state["state"] in {"new", "generated"}:
            server.check_resume(runtime.selected(home), state, args.port, args.rcon_port)
        if natural:
            require(state["state"] == "new" and state["seed"] == spec["seed"]
                    and not (home / "generation.json").exists(),
                    "survival deployment requires a fresh natural world")
        elif state["state"] == "new":
            state = generator.generate(home, spec, args.approve, args.workers)
        require((natural or state["state"] == "generated") and state["city_sha256"] == args.approve,
                "deploy requires a new installation or its matching generated candidate")
        release = runtime.selected(home)
        if not natural and "spawn_block" not in state:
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
    return {"release": release.name, "version": profile.version,
            **{k: design[k] for k in ("server_type", "server_properties", "quest_pack", "preset", "stage")
               if k in design},
            "city_sha256": args.approve, "backup": state["last_backup"],
            "state": "running", "access": "private", "supervisor": True}
