"""Read-only health observations for the managed Vanilla 1.21.7 server."""
import re
from pathlib import Path

import psutil

from . import runtime, server

MIN_DISK_MB = 1024
MIN_AVAILABLE_MB = 512
_TIME = re.compile(r"The time is [0-9]+")
_NUMBER = r"([0-9]{1,9}(?:\.[0-9]{1,6})?)"
# RCON can concatenate separate feedback messages without line breaks.
_TICK = re.compile(
    r"The game is (running normally|running, but can't keep up with the target tick rate|frozen)\n?"
    rf"Target tick rate: {_NUMBER} per second\.\n"
    rf"Average time per tick: {_NUMBER}ms \(Target: {_NUMBER}ms\)\n?"
    rf"Percentiles: P50: {_NUMBER}ms P95: {_NUMBER}ms P99: {_NUMBER}ms, sample: ([1-9][0-9]{{0,5}})"
)


def observe(home: Path, release: Path) -> dict:
    # Only a confirmed absence can signal a stopped JVM. Identity errors must
    # reach the supervisor so it cannot confuse a foreign process with a crash.
    proc = server.process(home, release)
    result = dict(runtime.capacity(home), running=proc is not None, healthy=False, ready=False,
                  empty=False, rss_mb=0, mspt=None, p95_mspt=None)
    if proc is None:
        return result
    try:
        result["rss_mb"] = proc.memory_info().rss >> 20
        with server.client(release) as rcon:
            result["ready"] = bool(_TIME.fullmatch(rcon.command("time query gametime")))
            if not result["ready"]:
                return result
            tick = _TICK.fullmatch(rcon.command("tick query"))
            reply = rcon.command("execute unless entity @a run time query gametime")
            result["empty"] = bool(_TIME.fullmatch(reply))
    except (psutil.Error, OSError, RuntimeError, ValueError):
        return result

    if tick:
        rate, average, target, p50, p95, p99 = map(float, tick.groups()[1:7])
        result.update(mspt=average, p95_mspt=p95, target_tps=rate)
        result["healthy"] = (
            tick[1] == "running normally" and rate == 20 and target == 50
            and average < target and p50 <= p95 <= p99 and p95 < target
            and result["available_mb"] >= MIN_AVAILABLE_MB and result["disk_free_mb"] >= MIN_DISK_MB
        )
    return result
