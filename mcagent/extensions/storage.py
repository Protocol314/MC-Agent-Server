"""Write exclusively in a private sibling stage. Keep all installed data outside the clone."""
import os
import tempfile
import time
from pathlib import Path

from .. import installer, opsdesign, packfiles, packinstall, packruntime
from ..job import digest, encode, require
from ..versions import city_release
from ..world import generator, writer

RECEIPT = "mcagent-extension.json"


def destination(path):
    require(len(str(path)) <= 4096 and len(path.name) <= 128, "excessive destination path")
    return packinstall._destination(path)


def write(root, name, raw, *, executable=False):
    path = root / packfiles.safe_path(name)
    require(path.resolve() == path and path.is_relative_to(root), "linked or unsafe output path")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0),
                 0o700 if executable else 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
    return path


def record(root, name, data):
    return write(root, name, (encode(data) + "\n").encode("ascii"))


def regions(spec):
    """Only fresh controlled chunks. Never read, merge or replace an existing world."""
    if spec["terrain"] == "natural":
        return
    relative = Path("world") / city_release(spec).overworld / "region"
    for (rx, rz), coords in generator.regions(spec).items():
        records = {}
        for cx, cz in coords:
            index, body = generator.build((spec, cx, cz))
            require((cx // 32, cz // 32) == (rx, rz) and index == writer.slot(cx, cz)
                    and index not in records, "invalid generated chunk location")
            records[index] = (0, b"\x02" + body)
        raw = writer.serialize(records)
        require(writer.parse(raw) == records, "invalid generated region")
        yield (relative / f"r.{rx}.{rz}.mca").as_posix(), raw


def inventory(root):
    return packruntime.staged_files(root, omit={RECEIPT}, limit=64 << 30)


def seal(root, review, runtime):
    files = inventory(root)
    data = {"operation": "extension-receipt-v1", "extension_sha256": review["extension_sha256"],
            "scenario": review["scenario"], "minecraft_version": review["minecraft_version"],
            "runtime": runtime, "inventory_sha256": digest(files),
            "file_count": sum(value is not None for value in files.values())}
    path = record(root, RECEIPT, data)
    return installer._sha256(path)


def verify(folder, expected):
    """For an untouched installation before first start, including all secrets and launchers."""
    opsdesign.fingerprint(expected)
    packruntime._regular(folder, directory=True)
    root = folder.resolve(strict=True)
    path = root / RECEIPT
    require(packruntime._regular(path) < opsdesign.MAX_INPUT and installer._sha256(path) == expected,
            "installation receipt differs from the saved fingerprint")
    data = opsdesign.read_input(path)
    require(isinstance(data, dict) and data.get("operation") == "extension-receipt-v1"
            and data.get("inventory_sha256") == digest(inventory(root)), "changed or incomplete installation")
    return {"installation_sha256": expected, "extension_sha256": data["extension_sha256"],
            "file_count": data["file_count"], "files_verified": True,
            "runtime_verified": False, "admission": False}


def publish(dest, build):
    """One same-volume publish after validation. Clean up the unpublished stage on every failure."""
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".mcax-") as work:
        stage = Path(work) / "new"
        stage.mkdir(mode=0o700)
        result = build(stage)
        for delay in (0, 0.1, 0.3):
            if delay:
                time.sleep(delay)
            check = verify(stage, result["installation_sha256"])
            require(destination(dest) == dest, "install path changed while staging")
            try:
                stage.rename(dest)
                return {**result, **check, "installed": True}
            except PermissionError as exc:
                if delay == 0.3 or getattr(exc, "winerror", None) not in (5, 32, 33) or os.path.lexists(dest):
                    raise
