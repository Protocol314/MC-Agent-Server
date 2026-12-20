"""Check an inert plan and print one possible schedule. No server adapter."""
import argparse
import json
import sys
from graphlib import CycleError, TopologicalSorter
from itertools import combinations
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "sample-city-config.json"
SCHEMA = json.loads((ROOT / "schemas" / "plan.schema.json").read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)
STAGES = ("offline", "live", "review")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def reject_number(value):
    raise ValueError(f"expected a finite integer, got {value!r}")


def load_plan(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys,
                      parse_float=reject_number, parse_constant=reject_number)


def contains(outer, inner):
    x, z, end_x, end_z = inner
    return outer[0] <= x < end_x <= outer[2] and outer[1] <= z < end_z <= outer[3]


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def check(plan):
    error = next(VALIDATOR.iter_errors(plan), None)
    if error:
        raise ValueError(f"{error.json_path}: violates {error.validator} rule")
    target = plan["target"]
    bounds = target["chunks"]
    if target["y"][0] >= target["y"][1]:
        raise ValueError("empty or inverted height range")
    cx, cz = (plan["center"][axis] // 16 for axis in ("x", "z"))
    r = plan["radius_chunks"]
    if not contains([cx - r, cz - r, cx + r + 1, cz + r + 1], bounds):
        raise ValueError("empty target or outside project radius")
    for box in target["protected_chunks"]:
        if not contains(bounds, box):
            raise ValueError("empty protected box or outside target")

    tasks = {task["id"]: task for task in plan["tasks"]}
    if len(tasks) != len(plan["tasks"]):
        raise ValueError("duplicate task ID")
    graph = {key: set(task["depends_on"]) for key, task in tasks.items()}
    for key, task in tasks.items():
        box = task["chunks"]
        if not contains(bounds, box):
            raise ValueError(f"{key}: empty box or outside target")
        if task["stage"] != "review" and any(overlaps(box, p) for p in target["protected_chunks"]):
            raise ValueError(f"{key}: protected chunk intersection")
        for dep in graph[key]:
            if dep not in tasks:
                raise ValueError(f"{key}: missing dependency {dep}")
            if STAGES.index(tasks[dep]["stage"]) > STAGES.index(task["stage"]):
                raise ValueError(f"{key}: dependency on later stage")

    try:
        order = tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise ValueError(f"dependency cycle: {exc.args[1]}") from exc
    ancestors = {}
    for key in order:
        ancestors[key] = graph[key].union(*(ancestors[dep] for dep in graph[key]))

    reviews = [key for key in order if tasks[key]["stage"] == "review"]
    if len(reviews) != 1:
        raise ValueError("exactly one final review required")
    review = reviews[0]
    writers = set(tasks) - {review}
    if writers != ancestors[review]:
        raise ValueError("review must depend on every writer, directly or transitively")
    if any(not contains(tasks[review]["chunks"], tasks[key]["chunks"]) for key in writers):
        raise ValueError("review does not cover every writer")
    if sum(t["block_budget"] for t in tasks.values()) > plan["limits"]["max_changed_blocks"]:
        raise ValueError("total block budget exceeded")

    for a, b in combinations(sorted(writers), 2):
        if a not in ancestors[b] and b not in ancestors[a] and overlaps(tasks[a]["chunks"], tasks[b]["chunks"]):
            raise ValueError(f"unordered overlapping writers: {a} and {b}")

    # Each batch completes before the next. File mutation always has one writer.
    batches, done = [], set()
    for stage in STAGES:
        width = plan["limits"]["max_parallel"] if stage == "live" else 1
        pending = {key for key, task in tasks.items() if task["stage"] == stage}
        while pending:
            batch = sorted(key for key in pending if graph[key] <= done)[:width]
            if not batch:
                raise ValueError(f"no ready tasks in {stage}")
            batches.append((stage, batch))
            done.update(batch)
            pending.difference_update(batch)
    return batches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, nargs="?", default=SAMPLE)
    args = parser.parse_args()
    try:
        batches = check(load_plan(args.plan))
    except (ValueError, OSError, RecursionError) as exc:
        print(f"Invalid plan: {exc}", file=sys.stderr)
        return 1
    print("Plan only. No server or world access.")
    for index, (stage, keys) in enumerate(batches, 1):
        print(f"{index}. {stage}: {', '.join(keys)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
