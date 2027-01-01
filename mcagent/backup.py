"""Verified copies of stopped releases under an exclusive operator lock."""
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
from datetime import datetime, timezone
from pathlib import Path


def _entry(path):
    info = path.lstat()
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("linked paths are not allowed")
    if stat.S_ISDIR(info.st_mode):
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("expected an unlinked regular file")
    return info.st_size


def _directory(path):
    if (".." in path.parts or _entry(path) is not None
            or path.resolve(strict=True) != path.absolute()):
        raise ValueError("expected a private directory without aliases")
    return path


def _member(home, group, name):
    if not isinstance(name, str) or not re.fullmatch("[0-9a-f]{32}", name):
        raise ValueError("invalid backup or release ID")
    parent = _directory(home) / group
    return _directory(_directory(parent) / name)


def _inventory(root, *, omit_cache=False):
    entries = {}
    pending = [_directory(root)]
    while pending:
        parent = pending.pop()
        for path in parent.iterdir():
            size = _entry(path)
            key = path.relative_to(root).as_posix()
            if size is None:
                if omit_cache and key in {"logs", "cache", "libraries", "versions"}:
                    continue
                entries[key] = None
                pending.append(path)
            else:
                with path.open("rb") as source:
                    sha = hashlib.file_digest(source, "sha256").hexdigest()
                entries[key] = {"size": size, "sha256": sha}
    if not entries.get("world/level.dat") or not entries["world/level.dat"]["size"]:
        raise ValueError("missing world metadata")
    return entries


def _release(home, release):
    if release.parent != home / "releases":
        raise ValueError("release outside managed directory")
    return _inventory(_member(home, "releases", release.name), omit_cache=True)


def _allocate(parent, entries, name=None):
    parent.mkdir(mode=0o700, exist_ok=True)
    size = sum(item["size"] for item in entries.values() if item)
    reserve = (64 << 20) + 4096 * len(entries)
    if shutil.disk_usage(_directory(parent)).free < size + reserve:
        raise ValueError("insufficient disk space for a private copy")
    destination = parent / (name or secrets.token_hex(16))
    destination.mkdir(mode=0o700)
    return destination


def _copy(source, destination, entries):
    for key, item in entries.items():
        src, dst = source / key, destination / key
        if item is None:
            dst.mkdir(mode=0o700)
        else:
            if _entry(src) != item["size"]:
                raise ValueError("source changed during copy")
            with src.open("rb") as reader, dst.open("xb") as writer:
                shutil.copyfileobj(reader, writer)
                writer.flush()
                os.fsync(writer.fileno())
            shutil.copystat(src, dst, follow_symlinks=False)
    if _inventory(destination) != entries:
        raise ValueError("copy failed SHA-256 verification")
    return destination


def backup(home: Path, release: Path, *, state=None) -> str:
    entries = _release(home, release)
    settings = {}
    if state is not None:
        if state["release"] != release.name:
            raise ValueError("backup release changed")
        settings = {k: state[k] for k in ("version", "city_sha256", "backup_hours", "protected_chunks",
                                          "server_type", "difficulty", "quest_pack_sha256",
                                          "deployment_format", "preset", "preset_revision",
                                          "generator_revision", "generate_structures", "play_border",
                                          "game_revision", "max_players")
                    if k in state}
        if ("deployment_format" in state or state["state"] in {"generated", "restored"}) and "spawn_block" in state:
            settings["spawn_block"] = state["spawn_block"]
    manifest = json.dumps({
        "source_release": release.name,
        "settings": settings,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "entries": entries,
    }, sort_keys=True, separators=(",", ":")).encode("ascii")
    backup_id = hashlib.sha256(manifest).hexdigest()[:32]
    folder = _allocate(home / "backups", entries, backup_id)
    (folder / "release").mkdir(mode=0o700)
    _copy(release, folder / "release", entries)
    with (folder / "manifest.json").open("xb") as output:
        output.write(manifest)
        output.flush()
        os.fsync(output.fileno())
    if (folder / "manifest.json").read_bytes() != manifest:
        raise ValueError("backup manifest verification failed")
    return backup_id


def manifest(home, backup_id):
    folder = _member(home, "backups", backup_id)
    if {item.name for item in folder.iterdir()} != {"manifest.json", "release"}:
        raise ValueError("invalid backup directory")
    path = folder / "manifest.json"
    if _entry(path) is None:
        raise ValueError("invalid backup manifest")
    manifest = path.read_bytes()
    if hashlib.sha256(manifest).hexdigest()[:32] != backup_id:
        raise ValueError("backup manifest digest mismatch")
    record = json.loads(manifest)
    if not isinstance(record, dict):
        raise ValueError("invalid backup manifest")
    return record


def _verified(home, backup_id):
    record = manifest(home, backup_id)
    source = home / "backups" / backup_id / "release"
    entries = _inventory(source)
    if record.get("entries") != entries:
        raise ValueError("backup contents differ from manifest")
    return source, entries


def verify_backup(home: Path, backup_id: str) -> None:
    _verified(home, backup_id)


def restore(home: Path, backup_id: str) -> Path:
    source, entries = _verified(home, backup_id)
    return _copy(source, _allocate(home / "releases", entries), entries)


def copy_release(home: Path, release: Path) -> Path:
    entries = _release(home, release)
    return _copy(release, _allocate(home / "releases", entries), entries)
