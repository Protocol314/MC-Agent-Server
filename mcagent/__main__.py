"""Manage a private Vanilla server and rehearse or apply bounded placements."""
import argparse
import getpass
import os
import sqlite3
import sys
import tarfile
import time
import warnings
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

try:
    from tools.check_plan import ROOT
    from . import runtime
except ModuleNotFoundError as exc:
    if exc.name in {"jsonschema", "psutil"}:
        sys.exit("Install the dependency first: python -m pip install -r requirements-check.txt")
    raise

from . import __version__, controller, ledger
from .adapters import Memory, Vanilla
from .draft import draft
from .job import digest, encode, load_job, require
from .rcon import Rcon
from .versions import DEFAULT, RELEASES


def arguments(argv):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="For survival and quest plans, use tools/check_plan.py. See docs/server-types.md for examples.")
    parser.add_argument("--version", action="version", version=f"MC Agent Server v{__version__}",
                        help="show the MC Agent Server version and exit")
    commands = parser.add_subparsers(dest="action", required=True)

    def command(name, help_text):
        return commands.add_parser(name, help=help_text, description=help_text, allow_abbrev=False)

    command("demo", "Rehearse the two-post example offline")
    catalog = command("catalog", "List local map presets or print the exact JSON for a preset")
    source = catalog.add_mutually_exclusive_group()
    source.add_argument("preset", nargs="?", help="preset ID from the catalog")
    source.add_argument("--from-design", type=Path, metavar="REVIEW.json",
                        help="export a fresh Vanilla map using the design's parameters, never its authority")
    catalog.add_argument("--output", type=Path, metavar="MAP.json",
                         help="write one new UTF-8 map file without overwriting an existing file")
    designs = command("designs", "List review-only scenarios or export a design")
    designs.add_argument("scenario", nargs="?")
    extensions = command("extensions", "List pinned external builds by scenario and Minecraft version")
    extensions.add_argument("scenario", nargs="?")
    external = command("extension-install", "Preview or provision a separate private Paper, Fabric or Velocity setup")
    external.add_argument("path", type=Path, help="scenario map or reviewed design to convert")
    external.add_argument("destination", type=Path, help="new directory outside the checkout and managed home")
    external.add_argument("--version", choices=RELEASES, help="explicit Minecraft version override")
    external.add_argument("--port", type=int, default=25565, help="first local port, backends use consecutive ports")
    external.add_argument("--profile", choices=("original", "fabric"), default="original",
                          help="choose the original stack or a 26.4/26.4.1 Fabric release profile")
    external.add_argument("--allow-preview", action="store_true", help="permit pinned alpha/beta builds for testing")
    external_mode = external.add_mutually_exclusive_group(required=True)
    external_mode.add_argument("--dry-run", action="store_true")
    external_mode.add_argument("--approve", metavar="EXTENSION_SHA256")
    check = command("extension-check", "Verify the untouched installation offline before first launch")
    check.add_argument("folder", type=Path)
    check.add_argument("--expect", required=True, metavar="INSTALLATION_SHA256")
    design = command("design-check", "Check a non-deployable operations design offline")
    design.add_argument("path", type=Path)
    rehearse_ops = command("ops-rehearse", "Exercise a design with synthetic events in memory")
    rehearse_ops.add_argument("path", type=Path)
    record = command("ops", "Review or record one event in a private local board, without game access")
    record.add_argument("board")
    record.add_argument("path", type=Path)
    mode = record.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--approve", metavar="OPS_SHA256")
    record.add_argument("--pack", type=Path, help="matching private installation for modpack boot evidence")
    record.add_argument("--probe", type=Path, help="matching private verification report")
    board = command("ops-status", "Read a private operations board or check plot access")
    board.add_argument("board")
    view = board.add_mutually_exclusive_group()
    view.add_argument("--access", nargs=2, metavar=("PLOT", "SLOT"))
    view.add_argument("--previous", action="store_true", help="read the preceding snapshot for reconciliation")
    proof = command("ops-pack", "Check a saved pack probe against a local installation, without launching it")
    proof.add_argument("folder", type=Path)
    proof.add_argument("report", type=Path)
    pack = command("modpack", "Read Minecraft and loader versions from a local modpack manifest offline")
    pack.add_argument("path", type=Path, help="CurseForge ZIP, Modrinth .mrpack or extracted manifest JSON")
    setup = command("modpack-install", "Preview or install server mods and overrides into a new directory")
    setup.add_argument("path", type=Path, help="complete CurseForge ZIP or Modrinth .mrpack")
    setup.add_argument("destination", type=Path, help="new directory outside the repository and managed servers")
    setup.add_argument("--include-optional", action="store_true", help="include optional server files")
    setup.add_argument("--with-runtime", action="store_true",
                       help="also install a private Temurin JRE and the pack's exact server loader")
    mode = setup.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="review local archive without downloads or writes")
    mode.add_argument("--approve", metavar="PACK_SHA256", help="download, verify, check and install reviewed files")
    check = command("modpack-check", "Check local server mod JAR metadata and dependencies without executing code")
    check.add_argument("folder", type=Path, help="mods directory containing JARs")
    source = check.add_mutually_exclusive_group(required=True)
    source.add_argument("--pack", type=Path, help="read Minecraft and loader versions from this pack")
    source.add_argument("--minecraft", help="exact game version, requires --loader and --loader-version")
    check.add_argument("--loader", choices=("fabric", "quilt", "forge", "neoforge"))
    check.add_argument("--loader-version", help="exact loader version")
    for action in (setup, check):
        action.add_argument("--java", type=int, help="target Java major version to check, e.g. 21")
    probe = command("modpack-verify", "Review or boot a disposable copy of a fresh --with-runtime installation")
    probe.add_argument("folder", type=Path, help="server directory containing mcagent-pack.json")
    mode = probe.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="check receipt and installed files without starting Java")
    mode.add_argument("--approve", metavar="VERIFY_SHA256", help="run one local startup test on a verified copy")
    probe.add_argument("--accept-eula", action="store_true", help="accept https://www.minecraft.net/en-us/eula")
    probe.add_argument("--timeout", type=int, default=300, help="startup timeout in seconds (default 300)")
    probe.add_argument("--memory-mb", type=int, default=4096, help="maximum Java heap in MiB (default 4096)")
    probe.add_argument("--port", type=int, default=25565, help="loopback game port (default 25565)")
    logs = command("modpack-log", "Analyze a local server log or crash report offline for mod and Mixin errors")
    logs.add_argument("path", type=Path, help="plain-text console log, latest.log or crash report")
    install = command("install", "Provision a pinned private Vanilla instance and its first backup")
    install.add_argument("--version", choices=RELEASES, default=DEFAULT,
                         help="exact Minecraft release for a new installation (default %(default)s)")
    install.add_argument("--accept-eula", action="store_true", help="accept https://www.minecraft.net/en-us/eula")
    install.add_argument("--seed", type=int, default=42)
    install.add_argument("--port", type=int, default=25565)
    install.add_argument("--rcon-port", type=int, default=25575)
    install.add_argument("--dry-run", action="store_true", help="inspect requirements without writing or connecting")
    generate = command("generate", "Stage a flat-world map on a stopped, unused matching installation")
    deploy = command("deploy", "Review a map or deploy an eligible private Vanilla server")
    deploy.add_argument("--accept-eula", action="store_true", help="accept https://www.minecraft.net/en-us/eula")
    deploy.add_argument("--private-trial", action="store_true",
                        help="accepted for older scripts, managed maps need no trial flag")
    deploy.add_argument("--port", type=int, default=25565)
    deploy.add_argument("--rcon-port", type=int, default=25575)
    for city in (generate, deploy):
        city.add_argument("city", type=Path, metavar="MAP.json",
                          help="deployment config from the local map catalog or editor")
        city.add_argument("--version", choices=RELEASES,
                          help="override the map version for this command and its approval digest")
        city.add_argument("--workers", type=int, default=2)
        city.add_argument("--approve", metavar="CITY_SHA256")
        city.add_argument("--dry-run", action="store_true")
    for action in ("start", "stop", "restart", "backup", "restore"):
        control = command(action, f"{action.capitalize()} the managed instance")
        if action == "restore":
            control.add_argument("backup_id")
    supervisor = command("daemon", "Manage the persistent supervisor")
    supervisor.add_argument("mode", nargs="?", default="start",
                            choices=("start", "status", "stop", "once", "serve", "resume"))
    watch = command("watch", "Authorize supervised restoration of a known intact placement job")
    watch.add_argument("job", type=Path)
    watch.add_argument("--approve", required=True, metavar="JOB_SHA256")
    watch.add_argument("--protection", required=True)
    boundary = watch.add_mutually_exclusive_group(required=True)
    boundary.add_argument("--protect", nargs=4, action="append", type=int)
    boundary.add_argument("--clear", action="store_true")
    watch.add_argument("--limit", type=int, default=1)
    watch.add_argument("--hours", type=int, default=24)
    command("unwatch", "Withdraw the active repair authorization")
    create = command("draft", "Generate a single placement in a new directory offline")
    create.add_argument("job", type=Path)
    for key in ("server", "world", "revision", "support"):
        create.add_argument("--" + key, required=True)
    create.add_argument("--at", metavar=("X", "Y", "Z"), nargs=3, required=True, type=int)
    create.add_argument("--block", default="lantern", help="unprefixed material (default lantern)")
    command("preview", "Validate and simulate a job offline").add_argument("job", type=Path)

    prep = argparse.ArgumentParser(add_help=False)
    prep.add_argument("job", type=Path)
    prep.add_argument("--build", required=True, help="exact server build ID")
    prep.add_argument("--backup", required=True, help="verified recovery point ID")
    prep.add_argument("--protection", required=True, help="surveyed ownership revision")
    overlay = prep.add_mutually_exclusive_group(required=True)
    overlay.add_argument("--protect", nargs=4, type=int, action="append", metavar=("X0", "Z0", "X1", "Z1"),
                         help="protected half-open chunk box, repeat as needed")
    overlay.add_argument("--clear", action="store_true", help="attest no protected land in scope")
    prep.add_argument("--port", type=int, default=25575, help="local RCON port")
    prep.add_argument("--limit", type=int, default=16, help="operator block cap (default 16, maximum 128)")
    commands.add_parser("prepare", parents=[prep], allow_abbrev=False,
                        help="Freeze a job and a 30-minute maintenance policy offline")
    commands.add_parser("run", parents=[prep], allow_abbrev=False,
                        help="Guide the operator through preparation, live approval, placement and verification")
    command("status", "Inspect the managed server and placement receipts").add_argument("--ticket")
    command("probe", "Check all preconditions via local RCON without writing blocks")
    command("apply", "Apply the frozen job via local RCON once").add_argument("--approve", required=True)
    command("verify", "Read all final states on a fresh RCON connection")
    close = command("close", "Record operator closure locally after revoking and draining on the server")
    close.add_argument("--revoked", required=True, metavar="TICKET")
    close.add_argument("--outcome", choices=("cancelled", "reconciled", "reviewed"), required=True)
    return parser.parse_args(argv)


def summary(job):
    print("Target", encode(job.target))
    print("Job SHA-256", digest(job.source))
    print(f"{len(job.placements)} placement(s) into air, with six face neighbors checked")
    for p in job.placements:
        print(f"  {p.task}/{p.step}  {p.position}  above {p.support} -> {p.desired}")


def report(db, ticket):
    if ticket:
        row = db.execute("SELECT * FROM windows WHERE ticket=?", (ticket,)).fetchone()
        require(row, "unknown ticket")
    else:
        row = db.execute("SELECT * FROM windows WHERE closed IS NULL").fetchone()
        if not row:
            print("No active window.")
            return
    window = ledger.read_window(row)
    summary(window.job)
    print("Policy", encode(window.policy))
    print("Deadline", datetime.fromtimestamp(window.policy["expires"], timezone.utc).isoformat())
    print("Ticket", window.ticket)
    print("State", window.state, row["outcome"] or "(open)")
    for receipt in db.execute("SELECT * FROM receipts WHERE ticket=? ORDER BY step", (window.ticket,)):
        item = window.job.placements[receipt["step"]]
        print(f"  {item.task}/{item.step}  intent={receipt['intent']}  "
              f"readback={receipt['observed'] or 'UNKNOWN'}")
    if not row["closed"] and not window.valid_now():
        print("Window outside its time limit. Revoke and reconcile before closing.")
    elif not row["closed"] and window.state == "prepared":
        print("After operator review, set this marker at the intended server console only")
        print(f'data merge storage mcagent:control {{ticket:"{window.ticket}"}}')
    if not row["closed"]:
        print("Revoke at the server console before closing or on emergency stop")
        print("data remove storage mcagent:control ticket")


def rehearse(job):
    print("SIMULATION - assumed terrain, no server access")
    summary(job)
    adapter = Memory(job.initial)
    with closing(ledger.open_ledger(None)) as db:
        window = ledger.prepare(db, job, build="simulation", backup="simulation",
                                protection="simulation", protected_chunks=[], limit=128)
        controller.apply(db, window, adapter, window.ticket)
        controller.verify(db, ledger.active(db), adapter)
    print("Simulated placements and read-back passed. Live state unknown.")


def password():
    if "MCAGENT_RCON_PASSWORD" in os.environ:
        return os.environ["MCAGENT_RCON_PASSWORD"]
    require(sys.stdin.isatty(), "use a private terminal or set MCAGENT_RCON_PASSWORD in the operator process")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        return getpass.getpass("RCON password (hidden): ")


def live(db, action, approval=None, secret=None):
    window = ledger.active(db)
    window.current()
    if action == "apply" or approval is not None:
        require(window.ticket == approval, "approval does not match the active ticket")
    required = "review" if action == "verify" else "prepared"
    require(window.state == required, "window is not ready, inspect status")
    if secret is None:
        secret = password()
    window.current()
    with Rcon(window.policy["port"], secret) as client:
        adapter = Vanilla(client, window.ticket)
        if action == "probe":
            controller.survey(window, adapter, window.job.initial)
            print("Preconditions matched. No blocks written.")
        elif action == "apply":
            controller.apply(db, window, adapter, approval)
            print("Placements read back. Final verification pending.")
        elif action == "verify":
            controller.verify(db, window, adapter)
            print("Final block checks matched. Independent review and operator closure still required.")


def _pack_command(args):
    from . import modpack, packinstall
    if args.action == "modpack":
        print(encode(modpack.inspect_pack(args.path)))
        return
    if args.action == "modpack-log":
        from .packlogs import analyze_log
        result = analyze_log(args.path)
    elif args.action == "modpack-verify":
        from .packruntime import verify_pack
        result = verify_pack(args.folder, approve=args.approve, accept_eula=args.accept_eula,
                             timeout=args.timeout, memory_mb=args.memory_mb, port=args.port)
    elif args.action == "modpack-install":
        result = packinstall.install_pack(args.path, args.destination, approve=args.approve,
                                          java=args.java, include_optional=args.include_optional,
                                          with_runtime=args.with_runtime)
    else:
        if args.pack:
            require(args.loader is None and args.loader_version is None, "do not override --pack loader details")
            details = modpack.inspect_pack(args.pack)
            target = {key: details[key] for key in ("minecraft_version", "loader", "loader_version")}
        else:
            require(args.loader and args.loader_version, "supply --loader and --loader-version with --minecraft")
            target = modpack.target(args.minecraft, args.loader, args.loader_version)
        result = packinstall.check(args.folder, target, args.java)
    print(encode(result))
    return 2 if result["blockers"] else 0


def _operations_command(args):
    from . import operations, opsdesign, opsmatrix
    if args.action == "designs":
        result = opsdesign.listing() if args.scenario is None else opsdesign.design(args.scenario)
    elif args.action == "design-check":
        result = opsdesign.review(opsdesign.read_input(args.path))
    elif args.action == "ops-rehearse":
        from .opsdemo import exercise
        result = exercise(opsdesign.read_input(args.path))
    elif args.action == "ops-pack":
        result = opsmatrix.pack_witness(args.folder, args.report)
    elif args.action == "ops-status":
        result = operations.local(args.board, access=args.access, previous=args.previous)
    else:
        require(bool(args.probe) == bool(args.pack), "provide both --pack and --probe")
        witness = opsmatrix.pack_witness(args.pack, args.probe) if args.pack else None
        result = operations.local(args.board, opsdesign.read_input(args.path),
                                  approve=args.approve, witness=witness)
    print(encode(result))


def _extension_command(args):
    from .extensions import install, recipes, storage
    if args.action == "extensions":
        result = recipes.listing()
        if args.scenario is not None:
            require(args.scenario in recipes.RECIPES, "unknown extension scenario")
            result["scenarios"] = {args.scenario: result["scenarios"][args.scenario]}
    elif args.action == "extension-check":
        result = storage.verify(args.folder, args.expect)
    else:
        result = install.install(args.path, args.destination, version=args.version, port=args.port,
                                 profile=args.profile, allow_preview=args.allow_preview, approve=args.approve)
    print(encode(result))
    return 2 if result.get("blockers") else 0


def run(args):
    if args.action in ("extensions", "extension-install", "extension-check"):
        return _extension_command(args)
    if args.action in ("designs", "design-check", "ops-rehearse", "ops", "ops-status", "ops-pack"):
        return _operations_command(args)
    if args.action == "catalog":
        from .catalog import listing, template
        if args.from_design is not None:
            from . import opsdesign, scenarios
            result = scenarios.from_design(opsdesign.read_input(args.from_design))
        else:
            result = listing() if args.preset is None else template(args.preset)
        if args.output is None:
            print(encode(result))
        else:
            require(args.from_design is not None or args.preset is not None, "choose one map to export")
            require(args.output.suffix == ".json" and not args.output.name.endswith(".review.json"),
                    "choose a new deployment .json file")
            with args.output.open("x", encoding="utf-8", newline="\n") as target:
                target.write(encode(result) + "\n")
        return
    if args.action in ("modpack", "modpack-install", "modpack-check", "modpack-verify", "modpack-log"):
        return _pack_command(args)
    if args.action == "daemon":
        from .daemon import control
        print(encode(control(runtime.managed_home(), args.mode)))
        return
    if args.action in ("watch", "unwatch"):
        from . import maintenance
        home = runtime.managed_home()
        with runtime.locked(home):
            if args.action == "unwatch":
                path = home / "watch.json"
                if path.exists():
                    path.replace(home / f"revoked-{time.time_ns()}.json")
                print("Repair authorization withdrawn.")
                return
            runtime.require_idle(home)
            release = runtime.selected(home)
            state = runtime.read(home / "active.json")
            protected = state.get("protected_chunks", [])
            require(protected is not None, "backup has no protection map, watch unavailable")
            info = maintenance.enroll(home, release, load_job(args.job), args.approve,
                                      protected + (args.protect or []), args.protection, args.limit, args.hours)
            print(encode(info))
        return
    if args.action in ("generate", "deploy"):
        from .world.generator import design, generate, specification
        spec = specification(args.city)
        if args.version is not None:
            spec["minecraft_version"] = args.version
        if "deployment_format" in spec:
            require(args.action == "deploy", "use deploy for a format 2 map")
        if args.action == "deploy":
            from .deploy import deploy
            print(encode(deploy(runtime.managed_home(), spec, args)))
            return
        require(spec.get("server_type") != "survival", "Vanilla generates survival terrain, use deploy")
        if args.dry_run:
            print(encode({"dry_run": True, **design(spec)}))
            return
        home = runtime.managed_home()
        with runtime.locked(home):
            runtime.require_idle(home)
            print(encode(generate(home, spec, args.approve, args.workers)))
        return
    if args.action in ("install", "start", "stop", "restart", "backup", "restore"):
        home = runtime.managed_home()
        if args.action == "install" and args.dry_run:
            checks = runtime.preflight(home, args.seed, args.port, args.rcon_port, version=args.version)
            print(encode({"dry_run": True, **checks.pop("capacity"), **checks}))
            return
        with runtime.locked(home):
            if args.action != "stop":
                runtime.require_idle(home)
            if args.action == "install":
                result = runtime.install(home, seed=args.seed, port=args.port, version=args.version,
                                         rcon_port=args.rcon_port, accept_eula=args.accept_eula)
            else:
                result = runtime.lifecycle(home, args.action, getattr(args, "backup_id", None))
            print(encode(result))
        return
    if args.action == "draft":
        summary(draft(args.job, args.server, args.world, args.revision, args.at, args.support, args.block))
        print("Draft only. No server access.")
        return
    if args.action in ("demo", "preview"):
        rehearse(load_job(ROOT / "examples/live" if args.action == "demo" else args.job))
        return
    with closing(ledger.open_ledger(Path.home() / ".mcagent")) as db:
        if args.action in ("prepare", "run"):
            if args.action == "run":
                require(sys.stdin.isatty(), "run requires an interactive operator terminal")
            with runtime.locked(runtime.managed_home()):
                window = ledger.prepare(db, load_job(args.job), build=args.build, backup=args.backup,
                                        protection=args.protection, protected_chunks=args.protect or [],
                                        port=args.port, limit=args.limit)
            report(db, window.ticket)
            if args.action == "run":
                print("Confirm the target, backup, ownership and isolation. Install the marker above.")
                approval = input("Paste the full Ticket value to approve these writes, or Enter to stop: ")
                require(approval == window.ticket, "no matching approval, window remains prepared")
                secret = password()
                live(db, "apply", approval, secret)
                time.sleep(2)
                live(db, "verify", approval, secret)
                print("Revoke on the server now: data remove storage mcagent:control ticket")
                print("After independent review and drain, record closure locally:")
                print(f"python -m mcagent close --revoked {window.ticket} --outcome reviewed")
        elif args.action == "status":
            home = runtime.managed_home()
            if (home / "active.json").is_file():
                print(encode(runtime.status(home)))
            report(db, args.ticket)
        elif args.action == "close":
            ledger.close_window(db, args.revoked, args.outcome)
            print("Local window closed. No server action or release.")
        else:
            live(db, args.action, getattr(args, "approve", None))


def main(argv=None):
    args = arguments(argv)
    try:
        return run(args) or 0
    except (ValueError, OSError, RuntimeError, sqlite3.Error, tarfile.TarError, getpass.GetPassWarning, EOFError) as exc:
        print("Stopped:", ascii(str(exc)), file=sys.stderr)
        if args.action in ("run", "apply", "verify"):
            print("Inspect status and reconcile pending intents. To stop, revoke at the server console.",
                  file=sys.stderr)
            print("data remove storage mcagent:control ticket", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        if args.action.startswith("ops"):
            print("Interrupted. Inspect ops-status before submitting another event.", file=sys.stderr)
        elif args.action.startswith(("modpack", "extension")):
            print("Interrupted. Inspect the destination before retrying.", file=sys.stderr)
        else:
            print("Interrupted. Check status and revoke any active server ticket.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
