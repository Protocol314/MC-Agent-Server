"""Compile local server, forwarding and map configuration without touching an installation."""
import io
import os
import re
import zipfile

from .. import profiles, runtime
from ..job import encode, require
from ..versions import city_release
from . import fabricmods, gameplay, plugins, recipes

LOCAL = "127.0.0.1"
HEAPS = {"paper": (512, 4096), "fabric": (512, 4096), "velocity": (256, 1024)}


def process_budget(platform, routes):
    count = len(routes["servers"])
    heaps = [HEAPS["fabric" if platform == "modpack" else "paper"]] * count
    if routes["proxy"]:
        heaps.append(HEAPS["velocity"])
    return {"game_servers": count, "processes": len(heaps),
            "initial_heap_mib": sum(pair[0] for pair in heaps), "maximum_heap_mib": sum(pair[1] for pair in heaps),
            "native_memory_included": False, "memory_checked": False, "ports_checked": False}


def topology(spec, port):
    names = gameplay.node_names(spec)
    network = len(names) > 1
    require(type(port) is int and 1024 <= port and port + (len(names) if network else 0) <= 65535,
            "choose a base port from 1024 with room for every backend through 65535")
    return {"bind": LOCAL, "proxy": port if network else None,
            "servers": {key: port+i for i, key in enumerate(names, int(network))}}


def _velocity(routes, limit):
    hosts = "".join(f'{node} = "{LOCAL}:{port}"\n' for node, port in routes["servers"].items())
    return f"""config-version = "2.9"
bind = "{LOCAL}:{routes['proxy']}"
motd = "MC Agent Server"
show-max-players = {limit}
online-mode = true
force-key-authentication = true
player-info-forwarding-mode = "modern"
forwarding-secret-file = "forwarding.secret"
enable-player-address-logging = false
sample-players-in-ping = false
announce-forge = false

[ping-passthrough]
version = false
players = false
description = false
favicon = false
modinfo = false

[packet-limiter]
interval = 7
decompressed-bytes-per-second = 5242880

[servers]
{hosts}try = {encode(list(routes['servers']))}

[forced-hosts]
"home.localhost" = ["home"]

[advanced]
haproxy-protocol = false
bungee-plugin-message-channel = false
login-ratelimit = 3000
failover-on-unexpected-server-disconnect = true
log-command-executions = false
log-player-connections = false
accepts-transfers = false

[query]
enabled = false
show-plugins = false

[metrics]
enabled = false
""".encode("ascii")


def _forwarding(files, names, key, backend="paper"):
    # None is an unusable marker in the offline template. Only the private installer
    # supplies a random value. No value from a design, report or CLI is accepted.
    require(key is None or re.fullmatch("[a-f0-9]{64}", key), "invalid forwarding material")
    value = key or "<generated-on-install>"
    files["proxy/forwarding.secret"] = value.encode("ascii")
    require(backend in ("paper", "fabric"), "unknown forwarding backend")
    for name in names:
        if backend == "fabric":
            files[name + "/config/FabricProxy-Lite.toml"] = (
                'hackOnlineMode = true\nhackEarlySend = false\nhackMessageChain = true\n'
                f'secret = "{value}"\n').encode("ascii")
            continue
        files[name + "/spigot.yml"] = b"settings:\n  bungeecord: false\n  restart-on-crash: false\n"
        files[name + "/config/paper-global.yml"] = (
            "proxies:\n  velocity:\n    enabled: true\n    online-mode: true\n"
            f'    secret: "{value}"\n').encode("ascii")


def modrinth(spec, projects, client=True):
    """Reproducible pack for the installer and matching clients. No binaries or private values."""
    index = {"formatVersion": 1, "game": "minecraft", "name": "MC Agent Server - " + spec["preset"],
             "versionId": f"{spec['preset']}-{spec['minecraft_version']}-{spec['preset_revision']}",
             "dependencies": {"minecraft": spec["minecraft_version"], "fabric-loader": recipes.LOCK["fabric_loader"]},
             "files": [{"path": "mods/" + p["filename"], "hashes": p["hashes"], "downloads": [p["url"]],
                        "fileSize": p["size"], "env": {"client": "required" if client else "unsupported",
                                                       "server": "required"}}
                       for p in projects]}
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as archive:
        archive.writestr(zipfile.ZipInfo("modrinth.index.json", (1980, 1, 1, 0, 0, 0)), encode(index).encode("ascii"))
    return raw.getvalue()


def render(spec, releases, routes, key=None):
    """Relative files and reviewed JAR template overrides for a new installation."""
    files, edits = {}, {}
    platform = releases["platform"]
    profile, identity = city_release(spec), profiles.identity(spec)
    network = platform == "velocity"
    require(network == bool(routes["proxy"]) and list(routes["servers"]) == gameplay.node_names(spec),
            "unexpected backend layout")
    fabric = releases["backend"] == "fabric"
    projects = {p["project"]: p for p in releases["projects"]}
    if network:
        files["proxy/velocity.toml"] = _velocity(routes, identity["max_players"] * len(routes["servers"]))
        _forwarding(files, routes["servers"], key, releases["backend"])
    if fabric:
        client = releases["client_pack"]
        require(not network or ("fabricproxy-lite" in projects and not client), "missing server-only forwarding mod")
        files["client.mrpack" if client else "server.mrpack"] = modrinth(spec, releases["projects"], client)
        settings, edits = fabricmods.settings(spec, projects)
    else:
        require(platform in ("paper", "velocity"), "unknown server distribution")
        settings = plugins.files(spec, projects)
        edits = plugins.overrides(spec, projects)
    for name, port in routes["servers"].items():
        files.update({name + "/" + k: v for k, v in settings.items()})
        props = runtime._properties(spec["seed"], port, 0, profile, identity)
        props.pop("rcon.port")
        props.update({"enable-rcon": "false", "management-server-enabled": "false",
                      "log-ips": "false", "hide-online-players": "true", "spawn-protection": 0})
        if network and not fabric:
            props.update({"online-mode": "false", "enforce-secure-profile": "false"})
        files[name + "/server.properties"] = "".join(f"{k}={v}\n" for k, v in props.items()).encode("ascii")
        folder = f"{name}/world/datapacks/{profiles.PACK}/"
        pack = gameplay.files(spec, name, releases["profile"])
        files.update({folder + k: v for k, v in pack.items()})
    return files, edits


def launch_template(distribution):
    """A single placeholder for the relocatable path inside a verified JRE."""
    require(distribution in ("paper", "fabric", "velocity"), "unexpected distribution")
    jar = "fabric-server-launch.jar" if distribution == "fabric" else distribution + ".jar"
    low, high = HEAPS[distribution]
    flags = f"-Xms{low}M -Xmx{high}M"
    args = f"{flags} -jar {jar}" + ("" if distribution == "velocity" else " nogui")
    clear = ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "CLASSPATH",
             "VELOCITY_FORWARDING_SECRET", "PAPER_VELOCITY_SECRET")
    if distribution == "fabric":
        clear += tuple("FABRIC_PROXY_" + suffix for suffix in (
            "SECRET", "SECRET_FILE", "HACK_ONLINE_MODE", "HACK_EARLY_SEND", "HACK_MESSAGE_CHAIN", "DISCONNECT_MESSAGE"))
    if os.name == "nt":
        return "start.cmd", (
            "@echo off\r\nsetlocal DisableDelayedExpansion\r\ncd /d \"%~dp0\" || exit /b 1\r\n"
            + "".join(f'set "{name}="\r\n' for name in clear)
            + f'"..\\@JAVA@" {args}\r\n').encode("ascii")
    return "start.sh", (
        '#!/bin/sh\nset -eu\nunset CDPATH ' + ' '.join(clear) + '\ncd "$(dirname "$0")"\n'
        + f'exec "../@JAVA@" {args}\n').encode("ascii")


def launchers(platform, backend="paper"):
    distributions = {"paper": ("paper",), "velocity": (backend, "velocity"), "modpack": ("fabric",)}
    result = {}
    for key in distributions[platform]:
        name, template = launch_template(key)
        result[key] = profiles.hashes({name: template})
    return result


def launcher(java, distribution, approved):
    """No arguments from the shell, map or network."""
    require(re.fullmatch(r"[A-Za-z0-9_.+/-]{1,224}", java)
            and all(part not in ("", ".", "..") for part in java.split("/"))
            and java.endswith("/bin/java.exe" if os.name == "nt" else "/bin/java"),
            "unexpected private Java launcher")
    name, template = launch_template(distribution)
    require(profiles.hashes({name: template}) == approved[distribution], "launcher changed after approval")
    value = java.replace("/", "\\") if os.name == "nt" else java
    return name, template.replace(b"@JAVA@", value.encode("ascii"))
