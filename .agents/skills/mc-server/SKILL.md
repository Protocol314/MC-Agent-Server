---
name: mc-server
description: Turn Minecraft Java server briefs into city specifications, rehearse deployment and block changes, coordinate six Codex roles and review operations.
---

# MC Agent Server

Work from the repository root. Read [AGENTS.md](../../../AGENTS.md). Use Python 3.11+ and `requirements-check.txt`. Respect no-install, disk and offline constraints before any action. Dry runs need no server or secrets.

## Server and city requests

1. For a review, keep the supplied file unchanged. For a new design, convert the brief to one city JSON using [the example](../../../examples/city.json). The parent owns this file. Use a square side of 128..4096 blocks in multiples of 32, a signed 64-bit seed, half-open protected chunk boxes, and 1..168 hours between backups. Translate 산맥, 강, 도로와 교량, 주택, 시장, 성 into `mountains`, `river`, `roads`, `houses`, `market`, `castle`. The default landscape is plains. Do not silently drop unsupported requests. Mark assumptions and record missing ownership information.
2. Run `python -B -m mcagent deploy CITY.json --dry-run` with the actual file. Have mc_ops check `capacity`, `java_source` and `blockers`, and mc_plan check size, protection and acceptance. Join both. Never pass task text as CLI arguments.
3. Give mc_world terrain and road districts and mc_detail the structure districts, splitting by parcel. Ask mc_care to check backup cadence, service holds and any requested managed repairs. Collect all proposals. Revise the city only within the user's authority. Recompute the dry run and pass its digest, districts and original goal to mc_verify for independent review. Identify any skipped structures. Join all results. If roles are unavailable, use the [role cards](../../../.codex/agents/) and identify missing independent review.
4. Return the file, digest, coverage and blockers. If the user requested a preview only or any blockers remain, stop here. For authorized deployment hand the operator `python -B -m mcagent deploy CITY.json --approve CITY_SHA256 --accept-eula` with the reviewed file and digest. Only the operator can accept the EULA. The target is a new, loopback-only managed Vanilla 1.21.7 instance. Keep the operator account, installation, credentials and active saves outside Codex. Do not execute the privileged command in a planning session.
5. Review sanitized `status` and `daemon status` results. Keep service health separate from terrain acceptance and player admission. Repair monitoring requires a separate operator-approved `watch` job. No automatic edits on player activity or unresolved intent.

## Bounded placement requests

- Rehearse with `python -B -m mcagent demo`. For a single surveyed placement use `python -B -m mcagent draft JOB --server ID --world ID --revision ID --at X Y Z --support stone_bricks --block lantern`. Keep private inputs outside the checkout.
- For larger proposals follow [plan.json](../../../examples/live/plan.json) and [steps.json](../../../examples/live/steps.json). Build supports first and include all face neighbors. Use `python -B -m mcagent preview JOB` and return scope, digest, assumptions and unknowns.
- Follow the [operator guide](../../../docs/controller.md). Never solicit credentials, grant a ticket, certify your own work or close an ambiguous window.
