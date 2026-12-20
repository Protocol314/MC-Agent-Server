# Server profiles

Start with the kind of world players want and the places they already own. A server can combine several profiles, such as a village hub, a survival wilderness and a quest route. Use a separate [plan](plan-format.md) for each dimension. The same coordination and recovery rules apply to every profile.

| Profile | Example project | What to verify in the world |
| --- | --- | --- |
| City | [Connect districts across a river](../examples/city.json) | Spawn reaches the market and castle. Entrances face usable paths and river crossings stay clear. |
| Village | [Build a small market village](../examples/village.json) | Houses open onto roads, stalls are accessible and the protected center stays open. |
| Survival | [Light a public trail](../examples/survival-plan.json) | Both lights have supports. Claims, containers, terrain and portals remain intact. |
| Quests, RPG or adventure | [Mark a route to the ruins](../examples/quest-plan.json) | Ordinary players can find the entrance and return without teleporting or breaking blocks. |
| Mining or resources | Plan tunnels, access points and a reset boundary | Sampled yields match the target distribution. Exits stay clear and resets exclude permanent storage. |
| Hybrid | Connect a hub, resource world and adventure area | Routes work in both directions. Permissions and inventory rules hold across zones. |

## Try the examples

For a **new Vanilla map**, preview either layout from the repository root. Both use the same generator on a fresh flat world. The village keeps roads, houses and a market, with four protected central chunks. It covers 60 generated chunks and adds no villager entities or trades.

```sh
python -B -m mcagent deploy examples/city.json --dry-run
python -B -m mcagent deploy examples/village.json --dry-run
```

Use the chosen file and its own `city_sha256` throughout the [deployment walkthrough](../README.md#quick-start). Keep existing worlds, including natural survival terrain and modded saves, out of managed generation.

For a **work plan**, check the proposed scope, protection boundaries, block budget and review order. The sample identifiers and boundaries are fictional. Actual ownership, visibility and walkability require a survey.

```sh
python -B tools/check_plan.py examples/survival-plan.json
python -B tools/check_plan.py examples/quest-plan.json
```

In Plan v1, `server_type` labels the design. It has no effect on game mode or generation. NPCs, quest progression, rewards and resource resets require separate tooling. For supported block placements in an existing world, prepare a separate [controller job](controller.md#job-contract) after surveying the site.

## City example

The [medieval city brief](../examples/sample-city-config.json) describes a larger area with a castle, river, walls and residential district. Its first package covers only the quay, market and lighting. Preserve spawn, establish a continuous pedestrian route and check both sides of the river before extending the road grid. Later parcels receive new revision IDs and acceptance criteria.

## Profiles with resets or progression

For a resource reset, identify the exact dimension, exclude persistent bases, freeze cross-world transfers and capture player locations before cutover. Reconcile inventories and return points before reopening. If data ownership is unclear, leave the reset blocked.

For an adventure event, give each reward a stable event and recipient key. Include a safe return route and an expiry policy for temporary entities. Confirm that disabling the event leaves required paths and inventories usable.

For survival, draw the managed area explicitly. Absence of a claim plugin does not establish that terrain is empty. Preserve unknown ownership until a survey or operator decision resolves it.
