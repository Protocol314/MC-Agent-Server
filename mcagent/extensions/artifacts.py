"""Provision approved artifacts in an unpublished directory. Never start a game or proxy."""
import hashlib
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit
import zipfile

from .. import installer, packfetch, packinstall, packruntime
from ..job import require
from . import config, fabricmods, plugins, recipes, storage


def paper_download(item, path):
    """Only PaperMC's content-addressed origin. No redirects, mirrors or remote filenames."""
    name = item["name"]
    pin = recipes.LOCK["velocity"] if name == "velocity" else recipes.LOCK["paper"].get(item["version"])
    require(pin and item == recipes.server_artifact(name, pin), "unapproved PaperMC source")
    connection = HTTPSConnection("fill-data.papermc.io", timeout=60)
    try:
        connection.request("GET", urlsplit(item["url"]).path, headers={"User-Agent": recipes.USER_AGENT})
        with connection.getresponse() as response:
            require(response.status == 200, f"PaperMC returned HTTP {response.status}")
            remaining = item["size"]
            check = hashlib.sha256()
            with path.open("xb") as stream:
                while chunk := response.read(min(1 << 20, remaining + 1)):
                    remaining -= len(chunk)
                    require(remaining >= 0, "PaperMC file exceeds approved size")
                    check.update(chunk)
                    stream.write(chunk)
            require(not remaining and check.hexdigest() == item["sha256"], "PaperMC file checksum mismatch")
    except (HTTPException, OSError):
        raise ValueError("PaperMC transfer failed") from None
    finally:
        connection.close()


def _resource(archive, name):
    info = archive.getinfo(name)
    require(0 < info.file_size <= 512 * 1024, "excessive plugin resource")
    return archive.read(info)


def inspect_plugin(path, item, java, edits):
    """Check the real plugin ID and class header without executing plugin code."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            require(len(names) <= 100000 and len(names) == len(set(names)), "ambiguous plugin archive")
            descriptor = "plugin.yml" if "plugin.yml" in names else "paper-plugin.yml"
            fields = {}
            for line in _resource(archive, descriptor).decode("utf-8-sig").splitlines():
                if match := re.fullmatch(r"(name|main): *(.*)", line):
                    require(match[1] not in fields, "ambiguous plugin descriptor")
                    fields[match[1]] = match[2].strip(" '\"")
            require(fields["name"] == item["plugin"] and re.fullmatch(r"[\w$.]{1,200}", fields["main"]),
                    "unexpected Paper plugin")
            with archive.open(fields["main"].replace(".", "/") + ".class") as stream:
                header = stream.read(8)
            require(len(header) == 8 and header[:4] == b"\xca\xfe\xba\xbe"
                    and int.from_bytes(header[6:], "big") - 44 == item["entry_java"] <= java,
                    "plugin entry point differs from the approved Java build")
            return {name: plugins.configure(_resource(archive, rule["resource"]), rule["values"])
                    for name, rule in edits.items() if rule["project"] == item["project"]}
    except (KeyError, UnicodeError, zipfile.BadZipFile, EOFError, NotImplementedError):
        raise ValueError("invalid Paper plugin or missing configuration resource") from None


def _plugins(stage, review, edits):
    base = stage / "server" / "plugins"
    complete = set()
    for item in review["projects"]:
        path = base / item["filename"]
        packfetch.fetch_file(item["url"], path, item["size"], item["hashes"], provider="modrinth")
        rendered = inspect_plugin(path, item, review["server_java"], edits)
        for name, raw in rendered.items():
            storage.write(stage / "server", name, raw)
            complete.add(name)
    require(complete == edits.keys(), "missing plugin settings")


def paper(stage, review, edits):
    platform = review["platform"]
    nodes = list(review["routes"]["servers"])
    launchers = {}
    for candidate in review["java_candidates"]:
        major = candidate["major"]
        info = packruntime.install_java(stage / f"java-{major}", candidate)
        launchers[major] = Path(info["java"]).relative_to(stage).as_posix()
    for item in review["servers"]:
        name = item["name"]
        proxy = name == "velocity"
        targets = ["proxy"] if proxy else nodes
        java = launchers[25 if proxy else review["server_java"]]
        start, script = config.launcher(java, name, review["launchers"])
        source = stage / targets[0] / (name + ".jar")
        paper_download(item, source)
        for node in targets:
            if node != targets[0]:
                target = stage / node / source.name
                with source.open("rb") as src, target.open("xb") as dst:
                    shutil.copyfileobj(src, dst, length=1 << 20)
                require(installer._sha256(target) == item["sha256"], "incomplete backend copy")
            storage.write(stage / node, start, script, executable=True)
    if platform == "paper":
        _plugins(stage, review, edits)
    distribution = next(s for s in review["servers"] if s["name"] == platform)
    return {"distribution": platform, "build": f"{distribution['version']}+{distribution['build']}",
            "java_version": installer.TEMURIN[25 if platform == "velocity" else review["server_java"]],
            "content_sha256": distribution["sha256"]}


def _copy_fabric(root, server, expected):
    for name in ("mods", "libraries"):
        shutil.copytree(root / name, server / name)
    for name in ("fabric-server-launch.jar", "server.jar"):
        shutil.copyfile(root / name, server / name)
    copied = {k: v for k, v in storage.inventory(server).items()
              if v and k.partition("/")[0] in ("mods", "libraries", "fabric-server-launch.jar", "server.jar")}
    require(copied == expected, "Fabric copy differs from the verified installation")


def verify_fabric_ids(projects, mods):
    """Match declared providers to the approved files. Nested providers cannot stand in for a top-level mod."""
    loaded = {(m["id"], m["file"]) for m in mods}
    sources = {name for _, name in loaded}
    for project in projects:
        require(project["filename"] in sources, "missing approved Fabric mod file")
        if "mod_id" in project:
            require((project["mod_id"], project["filename"]) in loaded, "Fabric mod ID differs from approval")
        for mod_id, version in project.get("required_embedded", {}).items():
            require(any(m["id"] == mod_id and m["version"] == version
                        and m["file"].startswith(project["filename"] + "!") for m in mods),
                    f"missing or mismatched embedded provider: {mod_id}")
        if project["project"] == "techreborn":
            require(any(mod_id == "reborncore" and name.startswith(project["filename"] + "!")
                        for mod_id, name in loaded), "missing embedded RebornCore")


def fabric(stage, review):
    """Keep one immutable pack and private JRE. Verify each game copy independently."""
    root = stage / "pack"
    archive = stage / ("client.mrpack" if review["client_pack"] else "server.mrpack")
    fingerprint = review["client_sha256"] if review["client_pack"] else review["server_pack_sha256"]
    java = review["server_java"]
    options = {"java": java, "with_runtime": True}
    plan = packinstall.install_pack(archive, root, **options)
    require(not plan["blockers"] and not plan["skipped"] and not plan["overrides"]
            and plan["downloads"] == sorted("mods/" + p["filename"] for p in review["projects"])
            and plan["archive_sha256"] == fingerprint
            and plan["runtime_plan"] == review["runtime_plan"], "pack differs from extension approval")
    result = packinstall.install_pack(archive, root, approve=plan["pack_sha256"], **options)
    require(result["installed"] and not result["skipped"] and not result["blockers"]
            and result["java_installed"] and result["loader_installed"], "modpack failed compatibility checks")
    verified = packruntime.verify_pack(root)
    require(verified["installation_sha256"] == result["installation_sha256"], "changed modpack receipt")
    verify_fabric_ids(review["projects"], result["mods"])
    diagnostics = {"mod_warnings": result["warnings"], "inactive_mods": result["inactive_mods"]}
    java_path = "pack/" + verified["java_path"]
    start, script = config.launcher(java_path, "fabric", review["launchers"])
    data, _, _, fingerprint = packruntime._receipt(root)
    require(fingerprint == verified["installation_sha256"], "changed source pack")
    expected = {k: v for k, v in data["files"].items() if not k.startswith(packruntime.RUNTIME + "/")}
    nodes = review["routes"]["servers"]
    require(shutil.disk_usage(stage).free >= verified["copy_bytes"] * len(nodes),
            "insufficient free space for all Fabric backends")
    for node in nodes:
        server = stage / node
        _copy_fabric(root, server, expected)
        fabricmods.apply_settings(root, server, review)
        storage.write(server, start, script, executable=True)
    backend = {"distribution": "fabric", "build": result["loader_version"], "content_sha256": fingerprint}
    java_version = result["runtime"]["java_version"]
    if review["platform"] != "velocity":
        return {**backend, "java_version": java_version}, diagnostics
    require(java == 25 and len(review["servers"]) == 1 and review["servers"][0]["name"] == "velocity",
            "unexpected Fabric network runtime")
    proxy = review["servers"][0]
    paper_download(proxy, stage / "proxy" / "velocity.jar")
    start, script = config.launcher(java_path, "velocity", review["launchers"])
    storage.write(stage / "proxy", start, script, executable=True)
    return {"distribution": "velocity", "build": f"{proxy['version']}+{proxy['build']}",
            "java_version": java_version, "content_sha256": proxy["sha256"], "backend": backend}, diagnostics
