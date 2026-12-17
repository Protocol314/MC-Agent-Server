"""Write one offline placement proposal and its independent review plan."""
import json
from pathlib import Path

from .job import AIR, Job, compile_job, coordinates, footprint, identifier


def draft(directory: Path, server: str, world: str, revision: str, at: list[int],
          support: str, block: str) -> Job:
    """Create a new job directory only after the entire proposal validates."""
    position = coordinates(at)
    x, y, z = position
    chunks = footprint(position)
    identity = {
        "server_id": server,
        "world_id": world,
        "dimension": "minecraft:overworld",
        "base_revision": revision,
    }
    step = {
        **identity,
        "mode": "plan-only",
        "task_id": "place",
        "step_id": "place-01",
        "operation": "place_block",
        "position": list(position),
        "expected": AIR,
        "required_support": {"position": [x, y - 1, z], "block": "minecraft:" + identifier(support)},
        "desired": {
            "block": "minecraft:" + identifier(block),
            "properties": {"hanging": "false", "waterlogged": "false"} if block == "lantern" else {},
        },
    }
    plan = {
        "schema_version": 1,
        "mode": "plan-only",
        "server_type": "custom",
        "style": "single block",
        "center": {"x": x, "z": z},
        "radius_chunks": 1,
        "features": [block],
        "restrictions": ["Preserve the support and require air above and on all four sides."],
        "target": {**identity, "chunks": chunks, "y": [y - 1, y + 2], "protected_chunks": []},
        "limits": {"max_parallel": 1, "max_attempts": 1, "max_changed_blocks": 1},
        "tasks": [
            {
                "id": step["task_id"], "stage": "live", "role": "mc_detail",
                "chunks": chunks.copy(), "depends_on": [], "block_budget": 1,
                "action": f"Place {block} in air at ({x}, {y}, {z}) above {support}.",
                "acceptance": "The block matches the proposal and all six neighbors are unchanged.",
            },
            {
                "id": "review", "stage": "review", "role": "mc_verify",
                "chunks": chunks.copy(), "depends_on": [step["task_id"]], "block_budget": 0,
                "action": "Independently compare the before and after observations with the proposal.",
                "acceptance": "Only the proposed block changed and its state matches exactly.",
            },
        ],
    }
    job = compile_job({"plan": plan, "steps": [step]})
    directory.mkdir(parents=True, exist_ok=False)
    for name, data in job.source.items():
        with (directory / f"{name}.json").open("x", encoding="utf-8") as output:
            json.dump(data, output, indent=2)
            output.write("\n")
    return job
