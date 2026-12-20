---
name: mc-server
description: Plan city, village, survival, quest, RPG and other Minecraft Java servers. Coordinate six Codex roles, preview Vanilla maps and block placements, and review operations.
---

# MC Agent Server

Work from the repository root. Read [AGENTS.md](../../../AGENTS.md). Use Python 3.11+ and `requirements-check.txt`. Respect no-install, disk and offline constraints before any action. Dry runs need no server or secrets.

## Choose a workflow

Match the [server profile](../../../docs/server-types.md) to the requested work. Keep supplied examples unchanged during review.

- For a new managed Vanilla layout, use the city or village map workflow below.
- For survival, quest, RPG, resource or hybrid designs, describe protected land, task limits and observable success criteria in [Plan v1](../../../docs/plan-format.md). See the [survival trail](../../../examples/survival-plan.json) and [quest route](../../../examples/quest-plan.json). Check with `python -B tools/check_plan.py PLAN.json`. Keep plans out of `deploy`. The `server_type` label enables no gameplay features. Identify separate requirements for NPCs, rewards or resets.
- For an existing world, follow the bounded placement workflow. Preserve existing terrain, player property and unknown claims.

## Managed city and village maps

1. For a new design, adapt the [city](../../../examples/city.json) or [village](../../../examples/village.json) map specification. The parent owns this file. Use a square side of 128..4096 blocks in multiples of 32, a signed 64-bit seed, half-open protected chunk boxes, and 1..168 hours between backups. Translate 산맥, 강, 도로와 교량, 주택, 시장, 성 into `mountains`, `river`, `roads`, `houses`, `market`, `castle`. The default landscape is plains. Do not silently drop unsupported requests. Mark assumptions and record missing ownership information.
2. Run `python -B -m mcagent deploy CITY.json --dry-run` with the actual file. Have mc_ops check `capacity`, `java_source` and `blockers`, and mc_plan check size, protection and acceptance. Join both. Never pass task text as CLI arguments.
3. Give mc_world terrain and road districts and mc_detail the structure districts, splitting by parcel. Ask mc_care to check backup cadence, service holds and any requested managed repairs. Collect all proposals. Revise the city only within the user's authority. Recompute the dry run and pass its digest, districts and original goal to mc_verify for independent review. Identify any skipped structures. Join all results. If roles are unavailable, use the [role cards](../../../.codex/agents/) and identify missing independent review.
4. Return the file, digest, version, coverage and blockers. If the user requested a preview only or any blockers remain, stop here. For authorized deployment hand the operator `python -B -m mcagent deploy CITY.json --approve CITY_SHA256 --accept-eula` with the reviewed file, digest and any `--version` override used in the preview. Only the operator can accept the EULA. Target a new, loopback-only Vanilla instance. Use `minecraft_version` set to `"26.4.1"` for new designs unless specified. The [managed versions](../../../docs/server-provisioning.md#managed-versions) include all stable releases from 1.19.4 through 1.21.11 and 26.1 through 26.4.1. Use Java 25 or later for all managed 26.x releases. An omitted field preserves 1.21.7. Never change an existing world's version. Keep the operator account, installation, credentials and active saves outside Codex. Do not execute the privileged command in a planning session.
5. Review sanitized `status` and `daemon status` results. Keep service health separate from terrain acceptance and player admission. Repair monitoring requires a separate operator-approved `watch` job. No automatic edits on player activity or unresolved intent.

## Multiplayer modpacks

- Use `python -B -m mcagent modpack PATH` for offline metadata. Preview a [server pack installation](../../../docs/modpacks.md) with `python -B -m mcagent modpack-install PACK NEW_DIR --with-runtime --dry-run`. Omit `--with-runtime` for pack files alone. Report the archive and plan digests, selected files, skips, Java candidates, loader and blockers. Leave credentials, approval and installation to the operator.
- Check individual mods offline with `python -B -m mcagent modpack-check MODS_DIR --pack PACK --java MAJOR`. Separate metadata conflicts, warnings and missing runtime evidence. Keep modded saves out of managed Vanilla generation.
- Preview an operator's fresh installation with `python -B -m mcagent modpack-verify NEW_DIR --dry-run`. Only the operator can accept the EULA and run the boot test on an isolated host. Use `python -B -m mcagent modpack-log PATH` for offline diagnostics. Never paste raw logs into chat or infer verified startup from a log alone.

## Bounded placement requests

- Rehearse with `python -B -m mcagent demo`. For a single surveyed placement use `python -B -m mcagent draft JOB --server ID --world ID --revision ID --at X Y Z --support stone_bricks --block lantern`. Keep private inputs outside the checkout.
- For larger proposals follow [plan.json](../../../examples/live/plan.json) and [steps.json](../../../examples/live/steps.json). Build supports first and include all face neighbors. Use `python -B -m mcagent preview JOB` and return scope, digest, assumptions and unknowns.
- Follow the [operator guide](../../../docs/controller.md). Never solicit credentials, grant a ticket, certify your own work or close an ambiguous window.
