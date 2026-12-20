"""Operator-only first boot of a reviewed server copy. Never use a managed home."""
import os
import socket
import subprocess
import time
from pathlib import Path

import psutil

from tools.check_plan import ROOT
from . import packlogs
from .job import require

STOP_TIMEOUT = 60
STABLE_SECONDS = 2
LOOPBACK = "127.0.0.1"


def _prepare(stage, java, port):
    require(stage.is_dir() and stage.resolve() == stage and not stage.is_relative_to(ROOT)
            and not stage.is_relative_to((Path.home() / ".mcagent").resolve()),
            "expected a fresh probe directory outside the checkout and managed home")
    require(java.is_absolute() and java.is_file(), "missing reviewed Java launcher")
    for name in ("server.properties", "ops.json", "whitelist.json", "eula.txt", "world",
                 "logs", "crash-reports", "console.log", ".probe-home"):
        require(not os.path.lexists(stage / name), "expected a pristine server probe copy")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind((LOOPBACK, port))
    except OSError:
        raise ValueError("probe port unavailable") from None
    settings = {
        "server-ip": LOOPBACK, "server-port": port, "white-list": "true",
        "enforce-whitelist": "true", "online-mode": "true", "level-name": "world",
        "enable-rcon": "false", "enable-query": "false", "management-server-enabled": "false",
        "enable-jmx-monitoring": "false", "pause-when-empty-seconds": -1,
    }
    properties = "".join(f"{key}={value}\n" for key, value in settings.items())
    for name, data in (("server.properties", properties), ("whitelist.json", "[]\n"),
                       ("ops.json", "[]\n"), ("eula.txt", "eula=true\n")):
        with (stage / name).open("x", encoding="ascii") as file:
            file.write(data)
    home = stage / ".probe-home"
    home.mkdir(mode=0o700)
    return home


def java_environment(home: Path, java: Path) -> dict:
    # Do not inherit API keys, RCON credentials, CLASSPATH or implicit JVM options.
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "LANG") if k in os.environ}
    env.update({key: str(home) for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
                                          "TMPDIR", "TEMP", "TMP")})
    env["JAVA_HOME"] = str(java.parent.parent)
    system = os.defpath
    if os.name == "nt":
        system = str(Path(env["SYSTEMROOT"]) / "System32") if env.get("SYSTEMROOT") else ""
    env["PATH"] = str(java.parent) + (os.pathsep + system if system else "")
    return env


def _listener(process, port):
    connections = getattr(process, "net_connections", None) or process.connections
    ready = False
    for conn in connections(kind="tcp"):
        if conn.status != psutil.CONN_LISTEN:
            continue
        if conn.laddr[0] not in (LOOPBACK, "::1"):
            raise ValueError("probe opened a non-loopback listener")
        ready |= conn.laddr == (LOOPBACK, port)
    return ready


def _tail(tail):
    """Recheck a partial last line next poll. Never trust a previous run's logs."""
    if os.fstat(tail.fileno()).st_size > packlogs.MAX_LOG:
        raise ValueError("probe console exceeded the log limit")
    ready = False
    while tail.tell() <= packlogs.MAX_LOG:
        offset = tail.tell()
        line = tail.readline(65537)
        if len(line) > 65536:
            raise ValueError("probe console line too long")
        if not line.endswith(b"\n"):
            tail.seek(offset)
            return ready
        ready |= packlogs.is_ready_line(line.decode("utf-8", errors="replace").strip())
    raise ValueError("probe console exceeded the log limit")


def _observe(child, tail, port, timeout, descendants, result):
    deadline = time.monotonic() + timeout
    process = psutil.Process(child.pid)
    stable = None
    while child.poll() is None:
        now = time.monotonic()
        if now >= deadline:
            phase = "shutdown" if result["stop_requested"] else "startup"
            raise ValueError(f"probe {phase} timed out")
        try:
            descendants.update(process.children(recursive=True))
            listening = _listener(process, port)
        except psutil.NoSuchProcess:
            # The JVM can finish a requested stop between poll() and psutil.
            if result["stop_requested"] and child.poll() is not None:
                break
            raise
        result["done"] |= _tail(tail)
        if not result["stop_requested"]:
            if not listening or not result["done"]:
                stable = None
            elif stable is None:
                stable = now
            elif now - stable >= STABLE_SECONDS:
                result["listener_verified"] = True
                child.stdin.write(b"stop\n")
                child.stdin.flush()
                result["stop_requested"] = True
                deadline = now + STOP_TIMEOUT
        time.sleep(0.5)
    if not result["stop_requested"]:
        raise ValueError("server exited before verified startup and stop")


def _cleanup(child, descendants, blockers):
    """Only reap the Popen child and descendants recorded while it was running."""
    try:
        child.stdin.close()
    except OSError:
        blockers.append("could not close probe input")
    try:
        if child.poll() is None:
            child.kill()
        child.wait(timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        blockers.append("confirm the probe JVM stopped before retrying")
    lingering = []
    for proc in descendants:
        try:
            if proc.is_running():
                proc.kill()
                lingering.append(proc)
        except psutil.NoSuchProcess:
            pass
        except psutil.Error:
            blockers.append("could not stop a probe descendant")
    if lingering:
        blockers.append("server left running child processes")
        _, alive = psutil.wait_procs(lingering, timeout=5)
        if alive:
            blockers.append("confirm probe descendants stopped before retrying")


def _logs(stage, result):
    crashes = stage / "crash-reports"
    paths = ["console.log", "logs/latest.log", "logs/debug.log"]
    if ((os.path.lexists(crashes) and (crashes.resolve() != crashes or not crashes.is_dir() or any(crashes.iterdir())))
            or any(stage.glob("hs_err_pid*.log"))):
        result["blockers"].append("server generated crash evidence")
    if crashes.is_dir() and crashes.resolve() == crashes:
        # A startup failure may put its only useful detail in the crash report.
        report = next(crashes.glob("crash-*.txt"), None)
        if report is not None:
            paths.append(report.relative_to(stage).as_posix())
    for relative in paths:
        path = stage / relative
        if relative != "console.log" and not os.path.lexists(path):
            continue
        try:
            require(path.resolve(strict=True) == path and path.is_file(), "invalid probe log")
            evidence = packlogs.analyze_log(path)
        except (ValueError, OSError, RuntimeError):
            result["blockers"].append("missing, unsafe or excessive probe log")
            continue
        if relative == "console.log" and result["done"] and not evidence["done"]:
            result["blockers"].append("probe console changed after startup")
        for key in ("blockers", "warnings", "mod_ids", "mixin_configs"):
            result[key].extend(evidence.get(key, []))
    for key in ("blockers", "warnings", "mod_ids", "mixin_configs"):
        result[key] = list(dict.fromkeys(result[key]))
    for key in ("mod_ids", "mixin_configs"):
        result[key] = result[key][:packlogs.MAX_IDENTIFIERS]


def run_probe(stage: Path, java: Path, launch_args: list[str], *, accept_eula: bool,
              timeout: int, memory_mb: int, port: int) -> dict:
    """The caller owns the approved, hash-checked temporary copy and its cleanup."""
    require(accept_eula is True, "the operator must accept the Minecraft EULA for the probe")
    require(type(timeout) is int and 10 <= timeout <= 1800, "expected a 10..1800 second startup timeout")
    require(type(memory_mb) is int and 512 <= memory_mb <= 32768, "expected 512..32768 MiB heap")
    require(type(port) is int and 1024 <= port <= 65535, "expected a probe port in 1024..65535")
    home = _prepare(stage, java, port)
    argv = [str(java), f"-Xmx{memory_mb}M", "-Djava.net.preferIPv4Stack=true",
            "-Duser.language=en", "-Duser.country=US", "-Dfile.encoding=UTF-8",
            f"-Duser.home={home}", f"-Djava.io.tmpdir={home}", *launch_args]
    flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
    result = {"runtime_verified": False, "done": False, "listener_verified": False,
              "stop_requested": False, "exit_code": None, "blockers": [], "warnings": [],
              "mod_ids": [], "mixin_configs": []}
    blockers = result["blockers"]
    console = stage / "console.log"
    descendants = set()
    with console.open("xb") as output, console.open("rb") as tail:
        try:
            child = subprocess.Popen(argv, cwd=stage, env=java_environment(home, java), stdin=subprocess.PIPE,
                                     stdout=output, stderr=subprocess.STDOUT, shell=False, **flags)
        except OSError:
            blockers.append("could not start the probe JVM")
            return result
        try:
            _observe(child, tail, port, timeout, descendants, result)
        except ValueError as exc:
            blockers.append(str(exc))
        except (psutil.Error, OSError):
            blockers.append("could not verify or control the probe process")
        finally:
            _cleanup(child, descendants, blockers)
        result["exit_code"] = child.returncode
        if child.returncode != 0:
            blockers.append("probe JVM did not exit cleanly")
    _logs(stage, result)
    result["runtime_verified"] = bool(result["done"] and result["listener_verified"]
                                      and result["stop_requested"] and not result["blockers"])
    return result
