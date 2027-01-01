"""Stage and publish a server pack. Running a boot test is a separate operation."""
import hashlib
import io
import os
import shutil
import tempfile
import time
import zipfile
import zlib
from pathlib import Path

from tools.check_plan import ROOT
from . import modcheck, modpack, packfetch, packfiles, packruntime
from .job import digest, encode, require
from .versions import RELEASES


def _destination(path):
    # Only use an existing, operator-chosen parent. Never merge into a live server.
    packfiles.safe_path(path.name)
    parent = path.parent.resolve(strict=True)
    require(parent.is_dir(), "expected an existing parent directory")
    dest = parent / path.name
    require(not dest.is_relative_to(ROOT) and not dest.is_relative_to((Path.home() / ".mcagent").resolve()),
            "install packs outside the checkout and managed server home")
    require(not os.path.lexists(dest), "choose a new destination, existing directories cannot be modified")
    return dest


def _java_blockers(target, java):
    require(java is None or type(java) is int and 1 <= java <= 999, "expected a Java major version")
    profile = RELEASES.get(target["minecraft_version"])
    if java is not None and profile and java < profile.java:
        return [f"Java {java} is below the game's minimum of {profile.java}"]
    return []


def check(folder, target, java=None):
    result = modcheck.check_mods(folder, **target, java=java)
    result["blockers"].extend(_java_blockers(target, java))
    return {**target, "java": java, "mods_checked": True, **result}


def _resolve(projects, downloads):
    for project, file in projects:
        try:
            item = packfetch.curse_file(project, file)
        except ValueError as exc:
            raise ValueError(f"CurseForge {project}/{file}: {exc}") from None
        name = packfiles.safe_path("mods/" + item["name"])
        require(name not in downloads, "duplicate CurseForge filename")
        downloads[name] = item


def _populate(stage, bundle, provider, downloads, overrides):
    (stage / "mods").mkdir()
    for name, item in downloads.items():
        path = stage / name
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            packfetch.fetch_file(item["url"], path, item["size"], item["hashes"], provider=provider)
        except ValueError as exc:
            raise ValueError(f"{name}: {exc}") from None
    for name, entry in overrides.items():
        path = stage / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with bundle.open(entry) as source, path.open("xb") as output:
            shutil.copyfileobj(source, output, length=1 << 20)
            require(output.tell() == entry.file_size, "incomplete pack override")


def _publish_stage(stage, destination, receipt, loader, files):
    """Retry only a Windows sharing failure on the final same-volume rename."""
    for delay in (0, 0.05, 0.15, 0.4):
        if delay:
            time.sleep(delay)
            packruntime._regular(stage, directory=True)
            marker = stage / packruntime.RECEIPT
            require(packruntime._regular(marker) == len(receipt) and marker.read_bytes() == receipt,
                    "staged receipt changed during publication")
            packruntime.inventory(stage, loader, files)
        require(_destination(destination) == destination, "destination changed during publication")
        try:
            stage.rename(destination)
            return
        except PermissionError as exc:
            if (getattr(exc, "winerror", None) not in (5, 32, 33) or delay == 0.4
                    or os.path.lexists(destination) or not stage.is_dir()):
                raise


def _publish(bundle, destination, report, target, downloads, projects, overrides):
    _resolve(projects, downloads)
    # CurseForge paths are known only after the official file lookup.
    for name in overrides:
        downloads.pop(name, None)
    total = packfiles.check_files(downloads, overrides)
    require(shutil.disk_usage(destination.parent).free >= total, "insufficient disk for server pack")
    with tempfile.TemporaryDirectory(prefix=".mcagent-pack-", dir=destination.parent) as work:
        stage = Path(work) / "server"
        stage.mkdir(mode=0o700)
        _populate(stage, bundle, report["format"], downloads, overrides)
        for jar in sorted((stage / "mods").iterdir()):
            if modcheck.is_client_only(jar, target["loader"]):
                report["skipped"].append({"file": "mods/" + jar.name, "reason": "client-only metadata"})
                jar.unlink()
        if "runtime_plan" in report:
            # Try the game's minimum first, then only the alternatives covered by approval.
            majors = [choice["major"] for choice in report["runtime_plan"]["java_candidates"]]
            checks = modcheck.check_candidates(stage / "mods", **target, candidates=majors)
            result = None
            for major, issues in zip(majors, checks):
                if result is None or len(issues["blockers"]) < len(result["blockers"]):
                    result = {**issues, "java": major, "mods_checked": True}
                if not issues["blockers"]:
                    break
        else:
            result = check(stage / "mods", target, report["java"])
        report.update(result)
        if not report["mods"] and not report["blockers"]:
            report["blockers"].append("no recognized server mods remain")
        if report["blockers"]:
            return report
        if "runtime_plan" in report:
            # Never expose the installer JVM to an untrusted pack as its working directory.
            clean = Path(work) / "runtime"
            clean.mkdir(mode=0o700)
            runtime = packruntime.provision(clean, target, report["java"], report["runtime_plan"])
            for child in clean.iterdir():
                require(not os.path.lexists(stage / child.name), "loader output conflicts with pack files")
                child.rename(stage / child.name)
            report.update(runtime=runtime, loader_installed=True, java_installed=True)
        # A receipt binds the actual contents, including overrides and API-resolved files.
        loader = report.get("runtime_plan", {}).get("loader")
        files, _ = packruntime.inventory(stage, loader)
        report.update(installed=True, file_count=len(files))
        receipt = (encode({**report, "files": files}) + "\n").encode("ascii")
        require(len(receipt) <= packruntime.MAX_RECEIPT, "oversized pack installation receipt")
        (stage / "mcagent-pack.json").write_bytes(receipt)
        report["installation_sha256"] = hashlib.sha256(receipt).hexdigest()
        _publish_stage(stage, destination, receipt, loader, files)
    return report


def install_pack(path: Path, destination: Path, *, approve=None, java=None, include_optional=False,
                 with_runtime=False):
    """Without an approval this reads only the local archive. Never accept a loose manifest."""
    destination = _destination(destination)
    require(path.is_file() and path.suffix.lower() in (".zip", ".mrpack"),
            "installation requires a complete ZIP or .mrpack archive")
    with path.open("rb") as stream:
        raw = stream.read(modpack.MAX_ARCHIVE + 1)
    require(len(raw) <= modpack.MAX_ARCHIVE, "pack archive exceeds 256 MiB")
    try:
        # Parse and install from precisely the bytes covered by the preview digest.
        with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
            provider, metadata = modpack.archive_manifest(bundle)
            manifest, target = modpack.parse_manifest(provider, metadata)
            downloads, projects, overrides, skipped = packfiles.select_files(
                bundle, provider, manifest, include_optional)
            plan = {"operation": "install-server-pack-v1", "format": provider, **target,
                    "archive_sha256": hashlib.sha256(raw).hexdigest(), "destination": str(destination),
                    "java": java, "include_optional": include_optional,
                    "downloads": sorted(downloads), "curseforge_files": projects,
                    "overrides": sorted(overrides), "skipped": skipped}
            if with_runtime:
                plan["runtime_plan"] = packruntime.plan(target, java)
            report = {**plan, "pack_sha256": digest(plan), "dry_run": approve is None,
                      "requires_curseforge_api_key": bool(projects),
                      "installed": False, "loader_installed": False, "java_installed": False,
                      "mods_checked": False, "runtime_verified": False,
                      "blockers": _java_blockers(target, java)}
            if approve is None or report["blockers"]:
                return report
            require(approve == report["pack_sha256"], "review --dry-run and supply the matching --approve PACK_SHA256")
            return _publish(bundle, destination, report, target, downloads, projects, overrides)
    except (zipfile.BadZipFile, EOFError, NotImplementedError, zlib.error):
        raise ValueError("invalid or unsupported modpack archive") from None
