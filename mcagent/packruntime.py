"""Private Temurin selection and operator-approved boot verification for server packs."""
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import time
from pathlib import Path

from tools.check_plan import ROOT, reject_number, unique_keys
from . import installer, modpack, packfiles
from .job import digest, require
from .versions import resolve

RECEIPT = "mcagent-pack.json"
RUNTIME = ".mcagent-runtime"
MAX_RECEIPT = 32 << 20
PACK_ROOTS = packfiles.DATA_DIRS | {"mods", "libraries", RUNTIME}


def _candidate(major):
    platform = installer._portable_target(major)
    if not platform:
        return None
    return {"major": major, "version": installer.TEMURIN[major], "platform": platform,
            "archive_sha256": installer.JRE_SHA256[major][platform]}


def plan(target, java):
    """Bind all selectable Java builds and the exact loader coordinates before network access."""
    from .packloader import loader_plan
    minimum = resolve(target["minecraft_version"]).java
    require(java is None or type(java) is int and java in installer.TEMURIN and java >= minimum,
            f"choose a pinned Java major (17, 21 or 25) at least {minimum}")
    choices = [_candidate(major) for major in sorted(installer.TEMURIN)
               if major >= minimum and (java is None or java == major)]
    require(choices and choices[0], f"no pinned Java {java or minimum} for this platform")
    return {"java_candidates": [choice for choice in choices if choice], "loader": loader_plan(target)}


def install_java(assets, candidate):
    """Install a reviewed private distribution in a new, relocatable directory."""
    major = candidate["major"]
    require(_candidate(major) == candidate, "Java candidate differs from the approved plan")
    assets.mkdir(mode=0o700)
    info = installer.portable_java(assets, major)
    java = Path(info["java"])
    require(info["java_version"] == candidate["version"]
            and info["jre_sha256"] == candidate["archive_sha256"] and java.is_file()
            and java.resolve().is_relative_to(assets) and installer._sha256(java) == info["java_sha256"],
            "unexpected private Java installation")
    # Some Linux Temurin builds link license files inside the verified JRE.
    # Store regular copies so verification never has to follow a link.
    for path in assets.rglob("*"):
        if path.is_symlink():
            original = path.resolve(strict=True)
            require(original.is_relative_to(assets) and original.is_file(), "unsupported JRE link")
            path.unlink()
            shutil.copy2(original, path)
    return info


def provision(stage, target, major, reviewed):
    """Install before merging any pack content. Save only relocatable launch paths."""
    from .packloader import install_loader
    selected = plan(target, major)
    candidate = selected["java_candidates"][0]
    require(candidate in reviewed["java_candidates"] and selected["loader"] == reviewed["loader"],
            "runtime selection differs from the approved plan")
    info = install_java(stage / RUNTIME, candidate)
    java = Path(info["java"])
    loader = install_loader(stage, java, target)
    expected = selected["loader"]["installer_sha256"]
    require(loader["launch_args"] == selected["loader"]["launch_args"]
            and re.fullmatch("[a-f0-9]{64}", loader["installer_sha256"])
            and (not expected or expected == loader["installer_sha256"]), "unexpected loader installation")
    return {"java": java.relative_to(stage).as_posix(), "java_version": info["java_version"],
            "java_sha256": info["java_sha256"], "jre_sha256": info["jre_sha256"],
            "installer_sha256": loader["installer_sha256"], "launch_args": loader["launch_args"]}


def _regular(path, directory=False):
    meta = path.lstat()
    test = stat.S_ISDIR if directory else stat.S_ISREG
    require(test(meta.st_mode) and (directory or meta.st_nlink == 1)
            and not getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "links and special files are not accepted in a pack verification copy")
    return meta.st_size


def staged_files(root, *, omit=(), limit=16 << 30):
    """Hash discovered entries only. A receipt can never supply or redirect a path."""
    files, total = {}, 0
    _regular(root, directory=True)
    pending = [root]
    count = 0
    while pending:
        folder = pending.pop()
        with os.scandir(folder) as entries:
            for entry in entries:
                count += 1
                require(count <= 120000, "installation has too many entries")
                path = Path(entry.path)
                name = path.relative_to(root).as_posix()
                require(len(name) <= 1024 and len(path.relative_to(root).parts) <= 40, "excessive install path")
                if entry.is_dir(follow_symlinks=False):
                    _regular(path, directory=True)
                    pending.append(path)
                    files[name + "/"] = None
                    continue
                total += _regular(path)
                require(total <= limit, "installation exceeds verification limit")
                if name not in omit:
                    files[name] = installer._sha256(path)
    return files


def move_staged(source, destination):
    """Retry a Windows sharing violation only on the same private, unchanged output."""
    folder = source.is_dir()

    def snapshot():
        require(source.resolve(strict=True) == source, "linked runtime output")
        _regular(source, directory=folder)
        return staged_files(source) if folder else installer._sha256(source)

    before = snapshot()
    for delay in (0, 0.05, 0.15, 0.4):
        if delay:
            time.sleep(delay)
            require(snapshot() == before, "runtime output changed before retry")
        require(not os.path.lexists(destination) and destination.parent.resolve(strict=True) == destination.parent,
                "loader output conflicts with pack files")
        try:
            source.rename(destination)
            return
        except PermissionError as exc:
            if getattr(exc, "winerror", None) not in (5, 32, 33) or delay == 0.4:
                raise


def _receipt(root):
    path = root / RECEIPT
    require(_regular(path) <= MAX_RECEIPT, "oversized pack receipt")
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode("ascii"), object_pairs_hook=unique_keys, parse_constant=reject_number)
        require(isinstance(data, dict) and data["operation"] == "install-server-pack-v1"
                and data["installed"] is True and data.get("loader_installed") is True
                and data.get("java_installed") is True and data["mods_checked"] is True
                and data["blockers"] == [] and isinstance(data["files"], dict),
                "expected a successful modpack-install --with-runtime receipt")
        target = modpack.target(data["minecraft_version"], data["loader"], data["loader_version"])
        major = data["java"]
        require(type(major) is int, "missing Java selection")
        selected = plan(target, major)
        java = selected["java_candidates"][0]
        loader = selected["loader"]
        runtime = data["runtime"]
        prefix = f"{RUNTIME}/temurin-{java['version']}-{java['platform']}/jre/"
        require(isinstance(runtime["java"], str) and runtime["java"].startswith(prefix)
                and isinstance(runtime["java_sha256"], str)
                and re.fullmatch("[a-f0-9]{64}", runtime["java_sha256"])
                and runtime["launch_args"] == loader["launch_args"]
                and data["runtime_plan"]["loader"] == loader
                and java in data["runtime_plan"]["java_candidates"]
                and runtime["java_version"] == java["version"]
                and runtime["jre_sha256"] == java["archive_sha256"],
                "installed loader or Java differs from this platform's plan")
        expected = loader.get("installer_sha256")
        require(isinstance(runtime["installer_sha256"], str)
                and re.fullmatch("[a-f0-9]{64}", runtime["installer_sha256"])
                and (not expected or expected == runtime["installer_sha256"]), "invalid installer hash")
    except (AttributeError, KeyError, TypeError, RecursionError, json.JSONDecodeError, UnicodeError):
        raise ValueError("invalid pack installation receipt") from None
    return data, target, loader, hashlib.sha256(raw).hexdigest()


def inventory(root, loader, expected=None):
    """Hash actual paths only. Never use an untrusted receipt path to locate a file."""
    total = 0
    files = {}
    allowed = set(PACK_ROOTS)
    if loader and "shim" in loader:
        allowed.add(loader["shim"])
    if loader and loader["launch_args"][0] == "-jar":
        allowed.update(("server.jar", loader["launch_args"][1]))
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        if name == RECEIPT and expected is not None:
            continue
        require(name.partition("/")[0] in allowed, "unexpected file, verify a fresh installation")
        if path.is_dir():
            _regular(path, directory=True)
            continue
        total += _regular(path)
        require(total <= 16 << 30 and len(files) < 100000, "excessive pack size or file count")
        files[name] = installer._sha256(path)
        if expected is not None:
            require(files[name] == expected.get(name), "pack file changed since installation")
    require(files and (expected is None or files == expected), "missing installed pack file")
    if loader:
        args = loader["launch_args"]
        entry = args[1] if args[0] == "-jar" else args[0].removeprefix("@")
        if "shim" in loader:
            require(loader["shim"] in files, "missing Forge shim")
        require(entry in files and (args[0] != "-jar" or "server.jar" in files), "missing loader entry point")
    return files, total


def _launcher(root, runtime):
    # Discover the launcher again. Never take a command or absolute path from the receipt.
    folder = root / RUNTIME
    matches = list(folder.rglob("bin/java.exe" if os.name == "nt" else "bin/java"))
    require(len(matches) == 1, "expected one installed Java launcher")
    java = matches[0]
    require(java.relative_to(root).as_posix() == runtime["java"]
            and java.resolve() == java and installer._sha256(java) == runtime["java_sha256"],
            "Java launcher differs from the reviewed installation")
    return java


def verify_pack(folder, *, approve=None, accept_eula=False, timeout=300, memory_mb=4096, port=25565):
    """Review or start a disposable copy. Never boot from the installed directory."""
    require(type(timeout) is int and 10 <= timeout <= 1800, "startup timeout must be 10..1800 seconds")
    require(type(memory_mb) is int and 512 <= memory_mb <= 32768, "heap must be 512..32768 MiB")
    require(type(port) is int and 1024 <= port <= 65535, "port must be 1024..65535")
    require((approve is None and not accept_eula) or (approve is not None and accept_eula is True),
            "use --dry-run alone or supply both --approve and --accept-eula for a boot test")
    _regular(folder, directory=True)
    root = folder.resolve(strict=True)
    require(not root.is_relative_to(ROOT) and not root.is_relative_to((Path.home() / ".mcagent").resolve()),
            "verify packs outside the checkout and managed server home")
    data, target, loader, fingerprint = _receipt(root)
    launch_args = loader["launch_args"]
    files, size = inventory(root, loader, data["files"])
    java = _launcher(root, data["runtime"])
    settings = {"timeout": timeout, "memory_mb": memory_mb, "port": port}
    review = {"operation": "verify-server-pack-v1", "installation_sha256": fingerprint,
              "directory": str(root), "file_count": len(files), "copy_bytes": size, **target,
              "java": data["java"], "java_path": java.relative_to(root).as_posix(),
              "launch_args": launch_args, "bind": "127.0.0.1", **settings}
    result = {**review, "verify_sha256": digest(review), "dry_run": approve is None,
              "runtime_verified": False, "blockers": []}
    if shutil.disk_usage(root.parent).free < size:
        result["blockers"].append("insufficient free space for a disposable copy")
    if approve is None or result["blockers"]:
        return result
    require(approve == result["verify_sha256"], "review the current verification digest with --dry-run")
    from .packboot import run_probe
    with tempfile.TemporaryDirectory(prefix=".mcagent-probe-", dir=root.parent) as work:
        stage = Path(work)
        for relative in files:
            source, dest = root / relative, stage / relative
            _regular(source)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)
        inventory(stage, loader, files)
        result.update(run_probe(stage, _launcher(stage, data["runtime"]), launch_args,
                                accept_eula=accept_eula, **settings))
    return result
