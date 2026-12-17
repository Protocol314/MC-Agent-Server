"""Compile an inert v1 plan and typed proposals into bounded placement checks."""
import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from tools.check_plan import check, contains, load_plan

AIR = "minecraft:air"
SOLIDS = frozenset("minecraft:" + name for name in (
    "stone", "stone_bricks", "cobblestone", "bricks", "oak_planks", "spruce_planks",
    "smooth_stone", "polished_andesite", "deepslate_bricks", "sandstone", "glass",
    "sea_lantern", "glowstone", "dirt",
))
LANTERN = "minecraft:lantern[hanging=false,waterlogged=false]"
BLOCKS = SOLIDS | {LANTERN}
IDENTITY = ("server_id", "world_id", "dimension", "base_revision")
ID = re.compile(r"[a-z0-9][a-z0-9_.-]{0,95}")
MAX_PLACEMENTS = 128
Position = tuple[int, int, int]


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(encode(obj).encode("ascii")).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identifier(value):
    require(isinstance(value, str) and ID.fullmatch(value), "expected a lowercase ID")
    return value


def fields(obj, *names):
    require(isinstance(obj, dict) and obj.keys() == set(names),
            "expected exactly these fields: " + ", ".join(names))


def coordinates(value, size=3):
    require(isinstance(value, list) and len(value) == size and all(type(n) is int for n in value),
            f"expected {size} integer coordinates")
    return tuple(value)


def neighbors(position):
    x, y, z = position
    return ((x, y-1, z), (x, y+1, z), (x-1, y, z), (x+1, y, z), (x, y, z-1), (x, y, z+1))


def footprint(position):
    x, _, z = position
    return [(x-1)//16, (z-1)//16, (x+1)//16 + 1, (z+1)//16 + 1]


@dataclass(frozen=True)
class Placement:
    task: str
    step: str
    position: Position
    support: str
    desired: str

    def expected(self, blocks):
        return {p: blocks.get(p, AIR) for p in (self.position, *neighbors(self.position))}


@dataclass(frozen=True)
class Job:
    source: dict
    placements: tuple[Placement, ...]
    initial: dict[Position, str]

    @property
    def target(self):
        return self.source["plan"]["target"]

    @property
    def final(self):
        return {**self.initial, **{p.position: p.desired for p in self.placements}}


def placement(raw, target, writers):
    fields(raw, *IDENTITY, "mode", "task_id", "step_id", "operation", "position", "expected",
           "required_support", "desired")
    require(raw["mode"] == "plan-only" and raw["operation"] == "place_block"
            and raw["expected"] == AIR, "only place_block into minecraft:air is supported")
    require(all(raw[k] == target[k] for k in IDENTITY), "proposal target or revision mismatch")
    task = identifier(raw["task_id"])
    step = identifier(raw["step_id"])
    require(task in writers, "proposal must belong to a live writer")
    pos = coordinates(raw["position"])
    x, y, z = pos
    require(-29999999 <= x <= 29999998 and -29999999 <= z <= 29999998
            and contains(writers[task]["chunks"], footprint(pos)),
            f"{step}: placement or neighbor outside parcel or world")
    low, high = target["y"]
    require(-64 <= low <= y-1 and y+1 < high <= 320, f"{step}: invalid Overworld height or clearance")
    support = raw["required_support"]
    fields(support, "position", "block")
    require(coordinates(support["position"]) == (x, y-1, z)
            and isinstance(support["block"], str) and support["block"] in SOLIDS,
            f"{step}: expected a supported solid block directly below")
    desired = raw["desired"]
    fields(desired, "block", "properties")
    block = desired["block"]
    if block == "minecraft:lantern":
        require(desired["properties"] == {"hanging": "false", "waterlogged": "false"},
                f"{step}: only dry standing lanterns are allowed")
        block = LANTERN
    else:
        require(isinstance(block, str) and block in SOLIDS and desired["properties"] == {},
                f"{step}: unsupported block or properties")
    return Placement(task, step, pos, support["block"], block)


def compile_job(source):
    fields(source, "plan", "steps")
    plan, steps = source["plan"], source["steps"]
    batches = check(plan)
    target = plan["target"]
    for key in ("server_id", "world_id", "base_revision"):
        identifier(target[key])
    require(target["dimension"] == "minecraft:overworld", "only minecraft:overworld is supported")
    require(isinstance(steps, list) and 1 <= len(steps) <= MAX_PLACEMENTS,
            f"expected 1 to {MAX_PLACEMENTS} placement proposals")
    writers = {identifier(t["id"]): t for t in plan["tasks"] if t["stage"] != "review"}
    require(all(t["stage"] == "live" and not t["depends_on"] for t in writers.values()),
            "use independent live writers only, split at offline or acceptance boundaries")
    proposals = [placement(raw, target, writers) for raw in steps]
    counts = Counter(p.task for p in proposals)
    for key, task in writers.items():
        require(0 < counts[key] <= task["block_budget"], f"{key}: missing placements or over budget")
    ordered = tuple(p for stage, keys in batches if stage == "live"
                    for key in keys for p in proposals if p.task == key)
    positions = {p.position for p in ordered}
    require(len(positions) == len(ordered), "duplicate placement position")
    require(len({(p.task, p.step) for p in ordered}) == len(ordered), "duplicate step ID")
    # A planned support must be constructed earlier. Never assume it already exists.
    initial, built = {}, {}
    for p in ordered:
        below = neighbors(p.position)[0]
        if below in positions:
            require(built.get(below) == p.support, f"{p.step}: build the matching support first")
        else:
            initial[below] = p.support
        built[p.position] = p.desired
    return Job(source, ordered, initial)


def load_job(directory: Path):
    source = {}
    for name in ("plan", "steps"):
        path = directory / (name + ".json")
        require(path.stat().st_size <= 2_000_000, f"{name}.json too large")
        source[name] = load_plan(path)
    return compile_job(source)
