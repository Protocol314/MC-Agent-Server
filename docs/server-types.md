# Server profiles

Choose a new managed Vanilla server from 36 presets. Alongside the four starter files below, the [format 2 catalog](map-presets.md#managed-maps) includes eight settlement, wilderness and course maps and [24 gameplay variants](vanilla-scenarios.md). On an existing server, identify player ownership and use a separate [plan](plan-format.md) for each dimension.

| Profile | Example project | What to verify in the world |
| --- | --- | --- |
| City | [Connect districts across a river](../examples/city.json) | Spawn reaches the market and castle. Entrances face usable paths and river crossings stay clear. |
| Village | [Build a small market village](../examples/village.json) | Houses open onto roads, stalls are accessible and the protected center stays open. |
| Survival | [Start a wilderness world](../examples/survival.json) | Confirm survival mode, difficulty, natural terrain and structures. Check that players can leave spawn safely. |
| Quest | [Explore the ruins](../examples/quest.json) | Check adventure mode and the advancement sequence. Players should reach the ruins and return without teleporting or breaking blocks. |
| Mining or resources | Plan tunnels, access points and a reset boundary | Sampled yields match the target distribution. Exits stay clear and resets exclude permanent storage. |
| Hybrid | Connect a hub, resource world and adventure area | Routes work in both directions. Permissions and inventory rules hold across zones. |

## Try the examples

From the repository root, choose a line for an offline preview. The examples target 26.4.1. To choose another [managed version](server-provisioning.md#managed-versions), add an exact override such as `--version 1.20.1` or edit `minecraft_version` in the file.

```sh
python -B -m mcagent deploy examples/city.json --dry-run
python -B -m mcagent deploy examples/village.json --dry-run
python -B -m mcagent deploy examples/survival.json --dry-run
python -B -m mcagent deploy examples/quest.json --dry-run
```

Use a fresh operator home for each deployment. Keep the same file, version and reviewed `city_sha256` throughout the [deployment walkthrough](../README.md#quick-start). Only the operator can approve deployment and accept the EULA in a private terminal. Keep existing worlds and modded saves out of managed generation.

- **City and village** build on a fresh flat world, leaving four central chunks protected in both examples. The village adds roads, houses and a market across 60 generated chunks. Villagers and trades need separate setup.
- **Survival** uses Vanilla's normal terrain and structures. The example starts with seed 42, normal difficulty and backups every 12 hours. Change `difficulty` to `peaceful`, `easy`, `normal` or `hard`. Vanilla generates the terrain, so the preview reports zero offline chunks.
- **Quest** builds mountains, roads, three lit markers and the Sun Gate ruins on a flat world. It sets peaceful difficulty and adventure mode. The 256 × 256 example protects the four central chunks, generates 252 chunks and schedules backups every 12 hours.

## Play the quest

The bundled Vanilla data pack tracks three advancements per player. The route uses the Overworld at walking height Y=65. Check these steps privately with a regular player before opening the server.

1. **East trail** starts automatically. Follow the lights east (+X) along Z=0.
2. **Sun Gate** requires the three markers at X=24, 56 and 88 and the ruins at X=104. Pause for 1 to 2 seconds at each site. All four visits count in any order. Stay within three blocks of each target on both horizontal axes, at Y=65 to 67.
3. **Home** requires Sun Gate first. Return to the origin and pause with both X and Z between -8 and 8, at Y=65 to 67.

The pack adds no NPCs or rewards. If you resize the map, use 256 to 4,096 blocks per side in multiples of 32. Keep the three features `mountains`, `roads` and `quest_route`. Protected chunks must leave the route clear, including chunk columns X=1 through 7 at Z=-1 and 0.

## Review work on an existing world

The [trail lighting](../examples/survival-plan.json) and [route marking](../examples/quest-plan.json) files are review-only Plan v1 examples. Use the checker for scope, protection boundaries, block budget and review order. The sample identifiers and boundaries are fictional. Actual ownership, visibility and walkability require a survey.

```sh
python -B tools/check_plan.py examples/survival-plan.json
python -B tools/check_plan.py examples/quest-plan.json
```

In Plan v1, `server_type` only labels the design. The checker never creates a server, changes game mode or activates advancements. For supported block placements, prepare a separate [controller job](controller.md#job-contract) after surveying the site.

## City example

The [medieval city brief](../examples/sample-city-config.json) describes a larger area with a castle, river, walls and residential district. Its first package covers only the quay, market and lighting. Preserve spawn, establish a continuous pedestrian route and check both sides of the river before extending the road grid. Later parcels receive new revision IDs and acceptance criteria.

## Profiles with resets or progression

The [operations planner](operations.md) also offers a separate rehearsal file for each of the 24 gameplay variants. Try `python -B -m mcagent ops-rehearse examples/designs/build_hub.review.json` for a transfer failure and recovery, or use [symmetric capture](../examples/designs/capture.review.json) for a multiplayer round. These simulations require no game, credentials or private state.

For a resource reset, identify the exact dimension, exclude persistent bases, freeze cross-world transfers and capture player locations before cutover. Reconcile inventories and return points before reopening. If data ownership is unclear, leave the reset blocked.

For an adventure event, give each reward a stable event and recipient key. Include a safe return route and an expiry policy for temporary entities. Confirm that disabling the event leaves required paths and inventories usable.

For survival, draw the managed area explicitly. Absence of a claim plugin does not establish that terrain is empty. Preserve unknown ownership until a survey or operator decision resolves it.
