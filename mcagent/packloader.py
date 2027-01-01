"""Plan official loader coordinates offline. Only run installers in clean staging."""
import hashlib
import json
import os
import re
import subprocess
import tempfile
import zipfile
import zlib
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from urllib.parse import urlsplit

from tools.check_plan import ROOT, unique_keys
from . import modpack, packruntime
from .job import require
from .packboot import java_environment
from .versions import resolve

# Official Maven release installers, independent of the pack's pinned loader version.
INSTALLERS = {
    "fabric": ("https://maven.fabricmc.net/net/fabricmc", "2.0.1",
               "156f5daf48d3a50157c79259cb5221ccb775a19ce7ccfb2ebc4c4284e2715f71"),
    "quilt": ("https://maven.quiltmc.org/repository/release/org/quiltmc", "0.15.1",
              "0a229138caa1b87fd8f5622038410696f98bb85871a279640e7002404c4d0dc2"),
}
FORGE = "https://maven.minecraftforge.net"
NEOFORGE = "https://maven.neoforged.net/releases"
HOSTS = {"maven.fabricmc.net", "maven.quiltmc.org", "maven.minecraftforge.net",
         "maven.neoforged.net", "piston-data.mojang.com"}
MAX_DOWNLOAD = 100 << 20


def _coordinates(target):
    game, loader, version = (target.get(k) for k in ("minecraft_version", "loader", "loader_version"))
    normalized = modpack.target(game, loader, version)
    return game, loader, normalized["loader_version"]


def loader_plan(target: dict) -> dict:
    """Use only exact pack coordinates, never pack-supplied URLs, scripts or JVM options."""
    game, loader, version = _coordinates(target)
    profile = resolve(game)
    if loader in INSTALLERS:
        base, release, checksum = INSTALLERS[loader]
        name = f"{loader}-installer"
        url = f"{base}/{name}/{release}/{name}-{release}.jar"
        args = (["server", "-mcversion", game, "-loader", version] if loader == "fabric"
                else ["install", "server", game, version])
        launch = ["-jar", f"{loader}-server-launch.jar", "nogui"]
    else:
        checksum = None  # Version-specific .sha256 checked against the same official Maven.
        if loader == "forge":
            require(game not in {"1.20.5", "1.21.2"}, "no Forge release for this game")
            base, group, name, release = FORGE, "minecraftforge", "forge", f"{game}-{version}"
        elif game == "1.20.1":
            # Before NeoForge 20.2 the fork still published as net.neoforged:forge.
            base, group, name, release = NEOFORGE, "neoforged", "forge", f"{game}-{version}"
        else:
            require(game not in {"1.19.4", "1.20"}, "no NeoForge release for this game")
            base, group, name, release = NEOFORGE, "neoforged", "neoforge", version
        coordinate = f"net/{group}/{name}/{release}"
        url = f"{base}/{coordinate}/{name}-{release}-installer.jar"
        platform = "win" if os.name == "nt" else "unix"
        args = ["--installServer"]
        launch = [f"@libraries/{coordinate}/{platform}_args.txt", "nogui"]
    plan = {"url": url, "installer_version": release, "installer_sha256": checksum,
            "server_url": profile.server_url, "server_sha256": profile.sha256,
            "installer_args": args, "launch_args": launch}
    if loader == "forge" and game not in {"1.19.4", "1.20", "1.20.1", "1.20.2"}:
        plan["shim"] = f"forge-{release}-shim.jar"
    return plan


def _fetch(url, path, expected=None):
    """A checksum sidecar is small. Stream binaries and reject redirects or partial content."""
    parts = urlsplit(url)
    require(parts.scheme == "https" and parts.netloc in HOSTS and not parts.query and not parts.fragment,
            "unapproved runtime URL")
    connection = HTTPSConnection(parts.netloc, timeout=60)
    try:
        connection.request("GET", parts.path, headers={"User-Agent": "MC-Agent-Server/1"})
        with connection.getresponse() as response:
            require(response.status == 200, f"{parts.netloc} returned HTTP {response.status}")
            if path is None:
                raw = response.read(129)
                require(len(raw) <= 128 and re.fullmatch(rb"[0-9a-fA-F]{64}", raw.strip()),
                        "invalid official installer checksum")
                return raw.strip().decode("ascii").lower()
            sha = hashlib.sha256()
            with path.open("xb") as out:
                while chunk := response.read(1 << 20):
                    require(out.tell() + len(chunk) <= MAX_DOWNLOAD, "oversized runtime download")
                    sha.update(chunk)
                    out.write(chunk)
            require(sha.hexdigest() == expected, f"SHA-256 mismatch for {path.name}")
    except (HTTPException, OSError):
        raise ValueError(f"runtime transfer failed for {parts.netloc}") from None
    finally:
        connection.close()


def _forge_server(installer, game, loader, version, shim):
    """Confirm the installer targets this pack before invoking any Java code."""
    try:
        with zipfile.ZipFile(installer) as jar:
            entry = jar.getinfo("install_profile.json")
            require(entry.file_size <= 4 << 20, "oversized loader profile")
            profile = json.loads(jar.read(entry).decode("utf-8"), object_pairs_hook=unique_keys)
            has_args = any(f"data/{platform}_args.txt" in jar.namelist() for platform in ("win", "unix"))
    except (zipfile.BadZipFile, KeyError, ValueError, RecursionError, EOFError, RuntimeError, zlib.error):
        raise ValueError("invalid Forge-family installer profile") from None
    identities = {f"{game}-forge-{version}" if loader == "forge" or game == "1.20.1"
                  else f"neoforge-{version}"}
    early = shim and game in {"1.20.3", "1.20.4"} and version.startswith("49.0.")
    if early:
        identities.add(f"{game}-forge{version}")  # Earlier Forge 49.0.x builds omitted the dash.
    artifact = f"net.minecraftforge:forge:{game}-{version}:shim" if shim else None
    require(isinstance(profile, dict) and profile.get("minecraft") == game
            and isinstance(profile.get("version"), str) and profile["version"] in identities
            and profile.get("path") == artifact, "installer game or loader version mismatch")
    # Map known templates to local names. Never interpolate a path supplied by the installer.
    for suffix in ("", "-bundled"):
        base = "{LIBRARY_DIR}/net/minecraft/server/{MINECRAFT_VERSION}/server-{MINECRAFT_VERSION}"
        if profile.get("serverJarPath") == base + suffix + ".jar":
            server = f"libraries/net/minecraft/server/{game}/server-{game}{suffix}.jar"
            return server, bool(early and not has_args)
    raise ValueError("unsupported Forge-family server layout")


def _run(java, work, args):
    home = work / "home"
    home.mkdir(mode=0o700)
    command = [str(java), "-Djava.awt.headless=true", f"-Duser.home={home}",
               f"-Djava.io.tmpdir={home}", "-jar", "installer.jar", *args]
    try:
        result = subprocess.run(command, cwd=work, env=java_environment(home, java), shell=False,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=600,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    except subprocess.TimeoutExpired:
        raise ValueError("loader installation timed out") from None
    except OSError:
        raise ValueError("cannot start loader installer") from None
    require(result.returncode == 0, f"loader installer failed with exit code {result.returncode}")


def _check_file(path):
    require(path.is_file() and path.resolve() == path and path.stat().st_size > 0,
            f"missing or invalid loader output {path.name}")


def install_loader(stage: Path, java: Path, target: dict) -> dict:
    plan = loader_plan(target)
    runtime = stage / ".mcagent-runtime"
    require(stage.is_dir() and stage.resolve() == stage and not stage.is_relative_to(ROOT)
            and not stage.is_relative_to((Path.home() / ".mcagent").resolve())
            and list(stage.iterdir()) == [runtime], "expected clean loader staging outside managed roots")
    require(java.is_file() and java.resolve() == java and java.is_relative_to(runtime)
            and java.name == ("java.exe" if os.name == "nt" else "java"), "expected private Java runtime")
    game, loader, version = _coordinates(target)
    with tempfile.TemporaryDirectory(dir=stage, prefix=".loader-") as directory:
        work = Path(directory)
        installer = work / "installer.jar"
        if plan["installer_sha256"] is None:
            plan["installer_sha256"] = _fetch(plan["url"] + ".sha256", None)
        _fetch(plan["url"], installer, plan["installer_sha256"])
        # Quilt creates server/ by default. Leave scripts, installer logs and JVM settings behind.
        output = work / "server" if loader == "quilt" else work
        retain = ["libraries"]
        shim = plan.get("shim")
        generate_args = False
        if loader in INSTALLERS:
            server = "server.jar"
            retain.extend([server, plan["launch_args"][1]])
            group = "net/fabricmc" if loader == "fabric" else "org/quiltmc"
            name = f"{loader}-loader"
            entry = f"libraries/{group}/{name}/{version}/{name}-{version}.jar"
        else:
            server, generate_args = _forge_server(installer, game, loader, version, shim)
            entry = plan["launch_args"][0][1:]
            if shim:
                retain.append(shim)
        (output / server).parent.mkdir(parents=True, exist_ok=True)
        _fetch(plan["server_url"], output / server, plan["server_sha256"])
        _run(java, work, plan["installer_args"])
        for name in retain[1:]:
            _check_file(output / name)
        if generate_args:
            # Early Forge 49.0.x supplied an executable shim but no platform args files.
            args = output / entry
            args.parent.mkdir(parents=True, exist_ok=True)
            require(args.parent.resolve() == args.parent, "linked Forge args directory")
            with args.open("x", encoding="ascii") as stream:
                stream.write(f"-jar {shim}\n")
        _check_file(output / entry)
        for directory, dirs, files in os.walk(output / "libraries"):
            for name in dirs + files:
                item = Path(directory) / name
                require(item.resolve() == item, "unexpected link in loader libraries")
        for name in retain:
            packruntime.move_staged(output / name, stage / name)
    return plan
