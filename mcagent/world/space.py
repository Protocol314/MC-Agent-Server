"""Half-open block masks and lazy region batches for format 2. X varies fastest."""
from dataclasses import dataclass
from functools import lru_cache

from ..job import require

MAX_SIDE = 4096
MAX_CHUNKS = 65536
Box = tuple[int, int, int, int]


def box(area):
    x, z = area["origin"]
    return x, z, x + area["width"], z + area["depth"]


def project(rect, scale):
    """Smallest covering grid at the given cell size, including negative coordinates."""
    x, z, u, v = rect
    return x // scale, z // scale, (u - 1) // scale + 1, (v - 1) // scale + 1


def intersects(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def union_minus(areas, exclusions=()):
    """Sweep Z edges, then count active X intervals. No point or chunk enumeration."""
    events = {}
    for group, boxes in enumerate((areas, exclusions)):
        for x, z, u, v in boxes:
            events.setdefault(z, []).append((group, x, u, 1))
            events.setdefault(v, []).append((group, x, u, -1))
    edges = {}
    result = []
    stops = sorted(events)
    for z, v in zip(stops, stops[1:]):
        for group, left, right, delta in events[z]:
            for pos, value in ((left, delta), (right, -delta)):
                weights = edges.setdefault(pos, [0, 0])
                weights[group] += value
                if not any(weights):
                    del edges[pos]
        included = excluded = 0
        start = None
        for x in sorted(edges):
            add, remove = edges[x]
            included += add
            excluded += remove
            if included and not excluded:
                if start is None:
                    start = x
            elif start is not None:
                result.append((start, z, x, v))
                start = None
    return tuple(result)


def area(boxes):
    return sum((u - x) * (v - z) for x, z, u, v in boxes)


def partition(rects):
    """Convert overlapping block requests to non-overlapping chunk rectangles."""
    return union_minus(project(rect, 16) for rect in rects)


@dataclass(frozen=True)
class Scope:
    requested: tuple[Box, ...]
    protected: tuple[Box, ...]
    writable: tuple[Box, ...]
    chunks: tuple[Box, ...]
    regions: tuple[Box, ...]

    def summary(self):
        cells = area(self.chunks)
        regions = area(self.regions)
        columns = area(self.writable)
        requested = area(self.requested)
        return {
            "columns_requested": requested, "columns": columns, "columns_excluded": requested - columns,
            "columns_preserved": cells * 256 - columns, "chunks": cells, "regions": regions,
            "protected": area(partition(self.requested)) - cells,
            "minimum_bytes": cells * 4096 + regions * 8192,
        }

    def mask(self, cx, cz):
        """One byte per X/Z column. A zero never grants permission to write."""
        left, top = cx * 16, cz * 16
        mask = bytearray(256)
        for x, z, u, v in self.requested:
            start, end = max(x, left) - left, min(u, left + 16) - left
            if start < end:
                for row in range(max(z, top) - top, min(v, top + 16) - top):
                    mask[16*row+start:16*row+end] = bytes([1]) * (end - start)
        if any(x <= cx < u and z <= cz < v for x, z, u, v in self.protected):
            return bytes(256)
        return bytes(mask)

    def apply(self, cx, cz, initial, proposed):
        require(len(initial) == len(proposed) == 256, "expected 256 columns per chunk")
        return [proposed[i] if allowed else initial[i] for i, allowed in enumerate(self.mask(cx, cz))]

    def __iter__(self):
        for left, top, right, bottom in self.regions:
            for rz in range(top, bottom):
                for rx in range(left, right):
                    yield rx, rz

    def items(self):
        # The only materialized coordinate list is one Anvil region (at most 1,024).
        for rx, rz in self:
            coords = [(cx, cz) for x, z, u, v in self.chunks
                      for cz in range(max(z, rz*32), min(v, rz*32+32))
                      for cx in range(max(x, rx*32), min(u, rx*32+32))]
            yield (rx, rz), coords


@lru_cache(maxsize=8)
def _scope(rects, protected):
    cuts = tuple(tuple(n * 16 for n in p) for p in protected)
    requested = union_minus(rects)
    writable = union_minus(rects, cuts)
    chunks = union_minus((project(r, 16) for r in rects), protected)
    regions = union_minus(project(r, 32) for r in chunks)
    return Scope(requested, protected, writable, chunks, regions)


def scope(spec):
    return _scope(tuple(box(a) for a in spec["build_areas"]),
                  tuple(tuple(p) for p in spec["protected_chunks"]))


def issues(spec):
    result = []
    limits = spec.get("play_border")
    if limits:
        x, z = limits["center"]
        n = limits["side_blocks"]
        # Compare doubled coordinates to retain half-block edges on odd borders.
        if 2 * max(abs(x), abs(z)) + 2 > n:
            result.append("border would exclude central spawn")
        for a in spec["build_areas"]:
            l, t, r, b = box(a)
            if 2 * max(x-l, z-t, r-x, b-z) > n:
                result.append(f"{a['id']} extends beyond the requested border")
    area_scope = scope(spec)
    if spec["build_areas"] and not area_scope.chunks:
        result.append("all requested chunks are protected")
    if area(area_scope.chunks) > MAX_CHUNKS or any(max(a["width"], a["depth"]) > MAX_SIDE
                                                  for a in spec["build_areas"]):
        result.append("large footprint needs a separate capacity review")
    return result
