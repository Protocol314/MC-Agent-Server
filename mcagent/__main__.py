"""Manage a private Vanilla server and rehearse or apply bounded placements."""
import argparse
import getpass
import os
import sqlite3
import sys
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

from . import controller, ledger
from .adapters import Memory, Vanilla
from .draft import draft
from .job import digest, encode, load_job, require
from .rcon import Rcon


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)

    def command(name, help_text):
        return commands.add_parser(name, help=help_text, description=help_text, allow_abbrev=False)

    command("demo", "Rehearse the two-post example offline")
    install = command("install", "Provision a private Vanilla 1.21.7 instance and its first backup")
    install.add_argument("--accept-eula", action="store_true", help="accept https://www.minecraft.net/en-us/eula")
    install.add_argument("--seed", type=int, default=42)
    install.add_argument("--port", type=int, default=25565)
    install.add_argument("--rcon-port", type=int, default=25575)
    install.add_argument("--dry-run", action="store_true", help="inspect requirements without writing or connecting")
    generate = command("generate", "Stage and verify a city on a stopped, unused managed world")
    deploy = command("deploy", "Install, generate, verify and supervise a private city")
    deploy.add_argument("--accept-eula", action="store_true", help="accept https://www.minecraft.net/en-us/eula")
    deploy.add_argument("--port", type=int, default=25565)
    deploy.add_argument("--rcon-port", type=int, default=25575)
    for city in (generate, deploy):
        city.add_argument("city", type=Path)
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


def run(args):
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
        if args.action == "deploy":
            from .deploy import deploy
            print(encode(deploy(runtime.managed_home(), spec, args)))
            return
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
            checks = runtime.preflight(home, args.seed, args.port, args.rcon_port)
            print(encode({"dry_run": True, **checks.pop("capacity"), **checks}))
            return
        with runtime.locked(home):
            if args.action != "stop":
                runtime.require_idle(home)
            if args.action == "install":
                result = runtime.install(home, seed=args.seed, port=args.port,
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
        run(args)
    except (ValueError, OSError, RuntimeError, sqlite3.Error, getpass.GetPassWarning, EOFError) as exc:
        print("Stopped:", ascii(str(exc)), file=sys.stderr)
        if args.action in ("run", "apply", "verify"):
            print("Inspect status and reconcile pending intents. To stop, revoke at the server console.",
                  file=sys.stderr)
            print("data remove storage mcagent:control ticket", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted. Check status and revoke any active server ticket.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
