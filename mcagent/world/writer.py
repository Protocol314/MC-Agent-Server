"""Preserve untouched Anvil records and replace one private region at a time."""
import hashlib
import os
import struct
import tempfile
import zlib
from pathlib import Path

from ..job import require

SECTOR = 4096
HEADER = SECTOR * 2


def slot(cx, cz):
    return (cx % 32) + 32 * (cz % 32)


def parse(data):
    if not data:
        return {}
    require(len(data) >= HEADER and len(data) % SECTOR == 0, "invalid region length")
    used = {0, 1}
    result = {}
    for index in range(1024):
        loc = struct.unpack_from(">I", data, index * 4)[0]
        if not loc:
            continue
        first, count = loc >> 8, loc & 255
        offset = first * SECTOR
        sectors = range(first, first + count)
        require(count and (first + count) * SECTOR <= len(data) and used.isdisjoint(sectors),
                "invalid region allocation")
        used.update(sectors)
        length = struct.unpack_from(">I", data, offset)[0]
        require(1 < length <= count * SECTOR - 4 and data[offset+4] in {1, 2, 3, 4},
                "unsupported or external region record")
        timestamp = struct.unpack_from(">I", data, SECTOR + index * 4)[0]
        result[index] = (timestamp, data[offset+4:offset+4+length])
    return result


def serialize(records):
    data = bytearray(HEADER)
    for index, (timestamp, payload) in sorted(records.items()):
        sectors = (len(payload) + 4 + SECTOR - 1) // SECTOR
        require(0 <= index < 1024 and sectors <= 255, "unsupported chunk size or index")
        struct.pack_into(">I", data, index * 4, ((len(data) // SECTOR) << 8) | sectors)
        struct.pack_into(">I", data, SECTOR + index * 4, timestamp)
        data.extend(struct.pack(">I", len(payload)))
        data.extend(payload)
        data.extend(bytes((-len(data)) % SECTOR))
    return data


def region_paths(world, rx, rz):
    for name in ("region", "entities", "poi"):
        path = world / name / f"r.{rx}.{rz}.mca"
        require(path.resolve() == path, "linked region file")
        yield path


def hashes(world, rx, rz):
    result = {}
    for path in region_paths(world, rx, rz):
        if path.is_file():
            with path.open("rb") as stream:
                result[path.parent.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


def replace_region(source, target, rx, rz, updates, *, scope=None, profile=None,
                   prepare=None, temp_dir=None):
    prepared = []
    for original, output in zip(region_paths(source, rx, rz), region_paths(target, rx, rz)):
        blocks = output.parent.name == "region"
        if not blocks and not original.exists():
            require(not output.exists(), "unexpected candidate side store")
            continue
        records = parse(original.read_bytes()) if original.exists() else {}
        for index, payload in updates.items():
            if scope is not None:
                from .partial import guard
                cx, cz = rx*32 + index % 32, rz*32 + index // 32
                mask = scope.mask(cx, cz)
                previous = records.get(index)
                guard(output.parent.name, previous[1] if previous else None, payload, profile, cx, cz, mask)
                if not blocks and not all(mask):
                    # Keep the exact side-store record and timestamp of a partial chunk.
                    continue
            if blocks:
                records[index] = (0, b"\x02" + payload)
            else:
                records.pop(index, None)
        encoded = serialize(records)
        require(parse(encoded) == records, "region serialization mismatch")
        prepared.append((output, encoded, records))
    planned = {p.parent.name: hashlib.sha256(data).hexdigest() for p, data, _ in prepared}
    if prepare:
        prepare(planned, sum(len(data) for _, data, _ in prepared))
    for output, encoded, records in prepared:
        blocks = output.parent.name == "region"
        output.parent.mkdir(exist_ok=True)
        stream = tempfile.NamedTemporaryFile(dir=temp_dir or target.parent, prefix="mcagent-region-", delete=False)
        try:
            with stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            require(Path(stream.name).read_bytes() == encoded, "temporary region read-back mismatch")
            os.replace(stream.name, output)
        finally:
            Path(stream.name).unlink(missing_ok=True)
        observed = parse(output.read_bytes())
        require(observed == records, "region read-back mismatch")
        if blocks:
            for index in updates:
                require(zlib.decompress(observed[index][1][1:]), "empty chunk")
    actual = hashes(target, rx, rz)
    require(planned == actual, "published region hashes differ")
    return actual
