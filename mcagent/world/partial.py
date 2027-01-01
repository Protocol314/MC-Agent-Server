"""Fail closed on uncertain side effects at a partial-chunk seam."""
import zlib

from ..job import require
from .structures import BLOCKS
from .survey import MAX_BYTES, decode
from .terrain import FLAT
from .validator import _section


def unpack(payload):
    require(payload and payload[0] in (1, 2, 3), "unsupported partial-chunk compression")
    if payload[0] == 3:
        return decode(payload[1:])
    stream = zlib.decompressobj(31 if payload[0] == 1 else 15)
    try:
        raw = stream.decompress(payload[1:], MAX_BYTES + 1)
    except zlib.error:
        raise ValueError("corrupt partial chunk") from None
    require(stream.eof and not stream.unused_data and len(raw) <= MAX_BYTES, "incomplete or oversized chunk")
    return decode(raw)


def verify_columns(record, profile, cx, cz, mask):
    """Only fresh flat candidates are eligible. Reject changed columns instead of guessing."""
    data = unpack(record)
    require(data.get("DataVersion") == profile.data_version
            and (data.get("xPos"), data.get("zPos"), data.get("yPos")) == (cx, cz, -4)
            and data.get(profile.chunk_status_key) == "minecraft:full", "unknown partial chunk baseline")
    require(all(data.get(k) == [] for k in ("block_entities", "block_ticks", "fluid_ticks"))
            and not any(data.get("PostProcessing", ()))
            and not data.get("blending_data") and not data.get("below_zero_retrogen")
            and data.get("structures") == {"starts": {}, "References": {}},
            "partial chunk has side effects")
    ids = {"minecraft:" + name: i for i, name in enumerate(BLOCKS)}
    found = set()
    try:
        for section in data["sections"]:
            y = section["Y"]
            require(y not in found and -5 <= y <= 20, "invalid partial section index")
            found.add(y)
            cells = {k: v for k, v in section.items() if k not in ("SkyLight", "BlockLight")}
            if y in (-5, 20):
                require(set(cells) == {"Y"}, "unexpected blocks in lighting section")
                continue
            if cells.keys() == {"Y"} and y > 4:
                continue
            decoded = _section(cells, y, ids, profile)
            flat = FLAT.ljust(384, b"\0")[(y+4)*16:(y+5)*16]
            require(all(ok or decoded[i::256] == flat for i, ok in enumerate(mask)),
                    "partial edit would change a column outside its mask")
        require(set(range(-4, 5)) <= found, "partial chunk has missing ground")
    except (AttributeError, IndexError, KeyError, TypeError):
        raise ValueError("malformed partial chunk") from None


def guard(store, original, new_payload, profile, cx, cz, mask):
    require(len(mask) == 256 and any(mask), "no writable columns in chunk")
    if all(mask):
        return
    if store == "region":
        if original is not None:
            verify_columns(original, profile, cx, cz, mask)
        verify_columns(b"\x02" + new_payload, profile, cx, cz, mask)
    elif original is not None:
        data = unpack(original)
        require(data.get("DataVersion") == profile.data_version, "partial side store version mismatch")
        if store == "entities":
            require(data.get("Entities") == [] and tuple(data.get("Position", ())) == (cx, cz),
                    "entities in a partial chunk")
        else:
            sections = data.get("Sections")
            require(isinstance(sections, dict) and all(isinstance(s, dict) and s.get("Records") == []
                                                       for s in sections.values()), "POI in a partial chunk")
