"""Read-only health observations for a managed Vanilla server."""
import re
import time
from pathlib import Path

import psutil

from . import runtime, server
from .rcon import gametime_ok
from .versions import VanillaRelease

MIN_DISK_MB = 1024
MIN_AVAILABLE_MB = 512
_GAMETIME = re.compile(r"The time is ([0-9]{1,10})")
_NUMBER = r"([0-9]{1,9}(?:\.[0-9]{1,6})?)"
# RCON can concatenate separate feedback messages without line breaks.
_TICK = re.compile(
    r"The game (runs normally|is running normally|is running, but can't keep up with the target tick rate|is frozen)\n?"
    rf"Target tick rate: {_NUMBER} per second\.\n"
    rf"Average time per tick: {_NUMBER}ms \(Target: {_NUMBER}ms\)\n?"
    rf"Percentiles: P50: {_NUMBER}ms P95: {_NUMBER}ms P99: {_NUMBER}ms"
    r"(?:, sample|\. Sample): ([1-9][0-9]{0,5})"
)


def _game_ticks(reply):
    match = _GAMETIME.fullmatch(reply) if type(reply) is str else None
    if match and int(match[1]) < 2**31 - 1:
        return int(match[1])
    return None


def observe(home: Path, release: Path, profile: VanillaRelease) -> dict:
    # Only a confirmed absence can signal a stopped JVM. Identity errors must
    # reach the supervisor so it cannot confuse a foreign process with a crash.
    proc = server.process(home, release)
    result = dict(runtime.capacity(home), running=proc is not None, healthy=False, ready=False,
                  empty=False, rss_mb=0, mspt=None, p95_mspt=None,
                  health_probe="tick_query" if profile.has_tick_query else "gametime")
    if proc is None:
        return result
    try:
        result["rss_mb"] = proc.memory_info().rss >> 20
        with server.client(release) as rcon:
            first = rcon.command("time query gametime")
            if profile.has_tick_query:
                result["ready"] = gametime_ok(first)
                if not result["ready"]:
                    return result
                tick = _TICK.fullmatch(rcon.command("tick query"))
                if not tick:
                    return result
                rate, average, target, p50, p95, p99 = map(float, tick.groups()[1:7])
                result.update(mspt=average, p95_mspt=p95, target_tps=rate)
                normal = (tick[1] in {"runs normally", "is running normally"} and rate == 20
                          and target == 50 and average < target and p50 <= p95 <= p99 and p95 < target)
            else:
                # Before 1.20.3 only gametime progression is observable, not per-tick timings.
                start_ticks = _game_ticks(first)
                if start_ticks is None:
                    return result
                result["ready"] = True
                start = time.monotonic()
                time.sleep(1)
                end_ticks = _game_ticks(rcon.command("time query gametime"))
                elapsed = time.monotonic() - start
                if end_ticks is None or not 1 <= elapsed <= 2 or end_ticks < start_ticks:
                    return result
                tps = (end_ticks - start_ticks) / elapsed
                result["estimated_tps"] = round(tps, 2)
                normal = 18 <= tps <= 22
            reply = rcon.command("execute unless entity @a run time query gametime")
            result["empty"] = gametime_ok(reply) if profile.has_tick_query else _game_ticks(reply) is not None
    except (psutil.Error, OSError, RuntimeError, ValueError):
        return result

    result["healthy"] = (normal and result["available_mb"] >= MIN_AVAILABLE_MB
                         and result["disk_free_mb"] >= MIN_DISK_MB)
    return result
