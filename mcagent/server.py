"""One detached Vanilla JVM per managed home. Mutations hold runtime.locked()."""
import os
import re
import socket
import subprocess
import time
from pathlib import Path

import psutil

from . import profiles
from .installer import _sha256
from .job import require
from .rcon import Rcon, RconError, gametime_ok
from .runtime import read, store
from .versions import LEGACY, resolve
from .world.survey import level_data

START_TIMEOUT = 180
STOP_TIMEOUT = 120


def _settings(release, state=None):
    path = release / "server.properties"
    require(path.resolve() == path, "linked server configuration")
    props = {}
    # Managed properties use a simple key=value subset, including after Java
    # rewrites them. Reject duplicate or escaped keys and continued lines.
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith(("#", "!")):
            continue
        key, separator, value = line.partition("=")
        require(separator and re.fullmatch("[a-z0-9.-]+", key)
                and key not in props and not value.endswith("\\"),
                "invalid managed server properties")
        props[key] = value
    required = {"server-ip": "127.0.0.1", "enable-rcon": "true", "level-name": "world",
                "online-mode": "true", "white-list": "true", "enforce-whitelist": "true",
                "enable-query": "false"}
    require(all(props.get(k) == v for k, v in required.items())
            and props.get("management-server-enabled", "false") == "false", "unsafe managed server settings")
    for key, value in profiles.properties(state or {}).items():
        # Java Properties escapes colons when it rewrites resource locations.
        require(props.get(key, "").replace("\\:", ":") == value, "managed profile settings changed")
    ports = []
    for key in ("server-port", "rcon.port"):
        value = props.get(key, "")
        require(re.fullmatch("[0-9]{1,5}", value) and 1024 <= int(value) <= 65535,
                "invalid managed port")
        ports.append(int(value))
    require(ports[0] != ports[1], "game and RCON ports must differ")
    password = props.get("rcon.password", "")
    require(re.fullmatch("[0-9a-f]{64}", password), "invalid managed RCON configuration")
    return (*ports, password)


def check_resume(release, state, port, rcon_port):
    require(_settings(release, state)[:2] == (port, rcon_port),
            "resume with the installed game and RCON ports")


def _command(home, *, verify=False):
    assets = read(home / "assets.json")
    profile = resolve(assets.get("version"))
    java, jar = Path(assets["java"]), Path(assets["jar"])
    heap = assets["memory_mb"]
    require(java.is_absolute() and jar.is_absolute() and type(heap) is int and heap > 0,
            "invalid managed installation")
    if verify:
        require(read(home / "active.json").get("version", LEGACY) == profile.version,
                "server version differs from selected release")
        major = re.fullmatch(r"([0-9]+)(?:\.[0-9]+)*(?:\+[0-9]+)?", assets.get("java_version", ""))
        require(major and int(major[1]) >= profile.java, f"server requires Java {profile.java}+")
        require(_sha256(jar) == assets["sha256"] == profile.sha256, "server JAR digest mismatch")
        require(_sha256(java) == assets["java_sha256"], "Java launcher digest mismatch")
    return [str(java.resolve(strict=True)), f"-Xmx{heap}M", "-Djava.net.preferIPv4Stack=true",
            "-jar", str(jar), "nogui"]


def check_ports(game, admin):
    require(all(type(p) is int and 1024 <= p <= 65535 for p in (game, admin)) and game != admin,
            "choose two different ports in 1024..65535")
    for port in (game, admin):
        try:
            with socket.socket() as sock:
                if os.name != "nt":
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(("127.0.0.1", port))
        except OSError:
            raise RuntimeError(f"Managed port {port} unavailable or occupied by another process") from None


def process(home: Path, release: Path) -> psutil.Process | None:
    require(release.parent == home / "releases" and re.fullmatch("[a-f0-9]{32}", release.name)
            and release.resolve() == release, "invalid managed release")
    record = home / "process.json"
    if record.exists():
        state = read(record)
        require(isinstance(state, dict), "invalid managed process record")
        pid = state.get("pid")
        require(type(pid) is int and pid > 0, "interrupted launch, reconcile process.json")
        try:
            proc = psutil.Process(pid)
            if proc.status() != psutil.STATUS_ZOMBIE:
                argv = _command(home)
                require(state.get("release") == release.name and proc.create_time() == state.get("created")
                        and Path(proc.cwd()) == release and Path(proc.exe()) == Path(argv[0])
                        and proc.cmdline()[1:] == argv[1:], "managed process identity mismatch")
                return proc
        except psutil.NoSuchProcess:
            pass
        except psutil.Error:
            raise RuntimeError("Cannot verify managed process identity") from None
    # A lost or stale PID file alone cannot establish that the ports are free.
    check_ports(*_settings(release)[:2])
    return None


def _listening(proc, port):
    try:
        connections = getattr(proc, "net_connections", None) or proc.connections
        return any(c.status == psutil.CONN_LISTEN and c.laddr == ("127.0.0.1", port)
                   for c in connections(kind="tcp4"))
    except psutil.NoSuchProcess:
        return False
    except psutil.Error:
        raise RuntimeError("Cannot identify managed listener") from None


def client(release: Path) -> Rcon:
    proc = process(release.parent.parent, release)
    _, port, password = _settings(release)
    require(proc and _listening(proc, port), "managed RCON listener unavailable")
    return Rcon(port, password)


def ready(home: Path, release: Path, ports: tuple[int, int] | None = None) -> bool:
    proc = process(home, release)
    if ports is None:
        ports = _settings(release)[:2]
    if not proc or not all(_listening(proc, port) for port in ports):
        return False
    # Vanilla rewrites server.properties during startup.
    game, admin, password = _settings(release, read(home / "active.json"))
    require((game, admin) == ports, "managed ports changed during startup")
    try:
        with Rcon(admin, password) as rcon:
            return gametime_ok(rcon.command("time query gametime"))
    except RconError:
        return False


def start(home: Path, release: Path) -> None:
    require(process(home, release) is None, "server already running")
    require("eula=true" in (release / "eula.txt").read_text(encoding="utf-8").splitlines(),
            "missing operator EULA acceptance")
    world = release / "world"
    require(world.resolve() == world, "linked world directory")
    state = read(home / "active.json")
    require(state["release"] == release.name, "release selection changed")
    if state["state"] != "initializing" or world.exists():
        level_data(world, resolve(state.get("version", LEGACY)))
    ports = _settings(release, state)[:2]
    argv = _command(home, verify=True)
    detached = (dict(creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
                if os.name == "nt" else dict(start_new_session=True))
    # Keep unrelated operator secrets and Java option overrides out of the JVM.
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "TMPDIR", "SYSTEMROOT", "TEMP",
                                      "TMP", "USERPROFILE", "APPDATA", "LOCALAPPDATA") if k in os.environ}
    record = home / "process.json"
    with (home / "console.log").open("ab") as output:
        # Reserve the launch before spawning. A crash before recording the PID
        # must block blind restart, even while the new JVM has no listeners.
        store(record, {"release": release.name, "pid": None})
        try:
            child = subprocess.Popen(argv, cwd=release, env=env, stdin=subprocess.DEVNULL,
                                     stdout=output, stderr=subprocess.STDOUT, **detached)
        except OSError:
            record.unlink()
            raise
    try:
        created = psutil.Process(child.pid).create_time()
    except psutil.Error:
        if child.poll() is not None:
            record.unlink()
            raise RuntimeError("server exited during startup, inspect private console.log") from None
        raise RuntimeError("Unable to record JVM identity, reconcile process.json") from None
    store(record, {"release": release.name, "pid": child.pid, "created": created})
    deadline = time.monotonic() + START_TIMEOUT
    while time.monotonic() < deadline:
        require(child.poll() is None, "server exited during startup, inspect private console.log")
        if ready(home, release, ports):
            return
        time.sleep(0.5)
    raise RuntimeError("Startup timed out. Check the managed process and private console.log")


def stop(home: Path, release: Path) -> None:
    proc = process(home, release)
    if proc is None:
        return
    with client(release) as rcon:
        try:
            rcon.command("stop")
        except RconError:
            # Shutdown can close RCON before the reply. Do not retry or kill.
            pass
    try:
        code = proc.wait(timeout=STOP_TIMEOUT)
    except psutil.Error:
        raise RuntimeError("JVM exit unconfirmed, keep the release on hold") from None
    require(code in (0, None), "abnormal JVM exit, inspect private console.log")
    (home / "process.json").unlink()
