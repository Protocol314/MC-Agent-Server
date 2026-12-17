import secrets
import time
from contextlib import contextmanager
from pathlib import Path

from tools.check_plan import overlaps

from . import runtime, server
from .adapters import AdapterError, Vanilla
from .job import AIR, Job, compile_job, coordinates, digest, identifier, require

MODIFIED = "Modified storage mcagent:control"


def _players(release):
    for name in ("ops.json", "whitelist.json"):
        path = release / name
        require(path.resolve() == path and path.is_file() and runtime.read(path) == [],
                "maintenance requires empty operator and allow lists")
    world = release / "world"
    require(world.resolve() == world and world.is_dir(), "invalid monitored world")
    entries = {}
    for name in ("playerdata", "stats", "advancements"):
        folder = world / name
        require(folder.resolve() == folder, "linked player directory")
        if folder.exists():
            entries[name] = folder.stat().st_mtime_ns
            for path in folder.iterdir():
                require(path.resolve() == path and path.is_file(), "unexpected player record")
                info = path.stat()
                entries[path.relative_to(world).as_posix()] = [info.st_size, info.st_mtime_ns]
    return digest(entries)


def _validate(policy):
    require(policy["approval"] == digest(policy["job"]), "watch approval mismatch")
    job = compile_job(policy["job"])
    limit = policy["limit"]
    require(type(limit) is int and len(job.placements) <= limit <= 128, "invalid watch budget")
    identifier(policy["protection"])
    require(isinstance(policy["protected"], list), "missing protection map")
    for box in policy["protected"]:
        x, z, end_x, end_z = coordinates(box, 4)
        require(x < end_x and z < end_z, "invalid protection box")
        require(not any(overlaps(task["chunks"], box) for task in job.source["plan"]["tasks"]),
                "protected watch area")
    return job


def _current(home, release, policy):
    require(runtime.selected(home) == release and policy["release"] == release.name,
            "watch release changed")
    require(_players(release) == policy["players"], "player activity since enrollment")
    require(policy["issued"] <= time.time() < policy["expires"], "watch outside approval period")


@contextmanager
def _session(release, ticket):
    marker = f'{{ticket:"{ticket}"}}'
    claim = ("execute unless entity @a unless data storage mcagent:control ticket "
             f"run data merge storage mcagent:control {marker}")
    revoke = (f"execute if data storage mcagent:control {marker} "
              "run data remove storage mcagent:control ticket")
    with server.client(release) as client:
        claimed = None
        try:
            claimed = client.command(claim)
            require(claimed == MODIFIED, "maintenance ticket not acquired")
            yield Vanilla(client, ticket)
        finally:
            if claimed not in ("", "Test failed"):
                with server.client(release) as cleanup:
                    require(cleanup.command(revoke) == MODIFIED, "maintenance revocation unconfirmed")


def _survey(adapter, job, blocks):
    for item in job.placements:
        adapter.check(item.expected(blocks))


def enroll(home: Path, release: Path, job: Job, approval: str, protected: list[list[int]],
           protection: str, limit: int, hours: int) -> dict:
    path = home / "watch.json"
    require(not path.exists() and not path.is_symlink(), "reconcile and remove the prior watch first")
    require(type(hours) is int and hours > 0, "expected a positive watch duration")
    now = int(time.time())
    policy = dict(release=release.name, issued=now, expires=now + 3600 * hours,
                  job=job.source, approval=approval, protection=protection,
                  protected=protected, limit=limit)
    job = _validate(policy)
    policy["players"] = _players(release)
    _current(home, release, policy)
    ticket = secrets.token_hex(32)
    state = {"policy": policy, "repairs": [], "state": "held", "ticket_sha256": digest(ticket)}
    runtime.store(path, state)
    with _session(release, ticket) as adapter:
        _survey(adapter, job, job.final)
    _current(home, release, policy)
    require(runtime.read(path) == state, "watch changed during enrollment")
    state.update(state="armed", sha256=digest([policy, []]))
    runtime.store(path, state)
    return {"watch": approval, "release": release.name, "expires": policy["expires"], "limit": limit}


def _missing(adapter, job):
    missing = None
    observed = job.final
    try:
        _survey(adapter, job, observed)
        return None, observed
    except AdapterError:
        pass
    for item in job.placements:
        try:
            adapter.check({item.position: item.desired})
        except AdapterError:
            require(missing is None, "multiple damaged blocks")
            adapter.check({item.position: AIR})
            missing = item
            observed[item.position] = AIR
    require(missing is not None, "unexpected change in monitored area")
    _survey(adapter, job, observed)
    return missing, observed


def check(home: Path, release: Path, backup_id: str) -> dict:
    path = home / "watch.json"
    require(not path.is_symlink(), "linked watch policy")
    if not path.exists():
        return {}
    state = runtime.read(path)
    require(isinstance(state, dict) and state.get("state") == "armed",
            "watch held, reconcile before re-enrollment")
    policy, repairs = state.get("policy"), state.get("repairs")
    require(isinstance(policy, dict) and isinstance(repairs, list)
            and state.get("sha256") == digest([policy, repairs]),
            "watch held or changed, reconcile before re-enrollment")
    job = _validate(policy)
    identifier(backup_id)
    ticket = secrets.token_hex(32)
    state.update(state="held", started=int(time.time()), ticket_sha256=digest(ticket))
    runtime.store(path, state)
    _current(home, release, policy)
    with _session(release, ticket) as adapter:
        item, observed = _missing(adapter, job)
        if item:
            key = f"{item.task}/{item.step}"
            require(len(repairs) < policy["limit"] and not any(r["step"] == key for r in repairs),
                    "repeated damage or watch budget exhausted")
            require(runtime.read(path) == state, "watch changed during inspection")
            repairs.append({"step": key, "backup": backup_id, "intent": int(time.time()),
                            "ticket_sha256": digest(ticket), "observed": None})
            runtime.store(path, state)
            _current(home, release, policy)
            adapter.place(item.expected(observed), item.position, item.desired)
            adapter.check(item.expected(job.final))
            with server.client(release) as fresh:
                _survey(Vanilla(fresh, ticket), job, job.final)
    _current(home, release, policy)
    require(runtime.read(path) == state, "watch changed during inspection")
    if item:
        repairs[-1]["observed"] = int(time.time())
    state.update(state="armed", checked=int(time.time()), sha256=digest([policy, repairs]))
    runtime.store(path, state)
    return {"watch": policy["approval"], "repaired": int(bool(item)), "total": len(repairs)}
