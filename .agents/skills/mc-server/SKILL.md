---
name: mc-server
description: Draft, simulate or review bounded Minecraft Java server placements with this repository's mcagent controller. Use for a first run, a surveyed change or an operator handoff.
---

# MC Agent Server

Work from the repository root. Read [AGENTS.md](../../../AGENTS.md) and the [operator guide](../../../docs/controller.md). Use Python 3.11+ with `requirements-check.txt`. If jsonschema is missing, install the requirements in a project virtual environment and use that interpreter.

- For a first run, execute `python -B -m mcagent demo`. State what the simulator assumed about the world.
- For one block, use `python -B -m mcagent draft JOB --server ID --world ID --revision ID --at X Y Z --support stone_bricks --block lantern` with surveyed values and a new job directory. Keep private survey data outside the checkout.
- For multiple blocks use [plan.json](../../../examples/live/plan.json) and [steps.json](../../../examples/live/steps.json) as shape references. Order supports first. Allow for the six adjacent cells. Keep human-readable requirements in the plan. Never convert task text to server commands.
- For delegated review, use [the role cards](../../../docs/agent-swarm.md). The parent owns the job files. Join all reports before presenting a result.
- Run `python -B -m mcagent preview JOB`. Return the job digest, ordered placements, budgets, stop conditions and unknowns. Keep offline work and tasks needing predecessor acceptance in a separate plan.
- For an application request, give the operator the exact handoff from the guide, including missing evidence. Leave the private ledger, server marker, RCON credential, approval, execution and closure to the operator. Never solicit a password or mint an approval. Review only sanitized observations. Keep an ambiguous write on hold.
