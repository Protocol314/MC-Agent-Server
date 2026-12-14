# Server profiles

Choose a profile in `server_type` and encode its goals and limits in a [plan](plan-format.md). A profile turns an aesthetic request into features, protected areas and success criteria. The same coordination and recovery rules apply to every profile.

| Profile | Offline passes | Live refinement | Required observations |
| --- | --- | --- | --- |
| City | Riverbank, road hierarchy, drainage, plots and building shells | Interiors, lighting, market stalls and addresses | Spawn reaches all public districts. Entrances face traversable paths. No protected structures change. |
| RPG or adventure | Villages, dungeons, quest routes and exit paths | Dialogue, NPC placement, progression and reward references | Every required step is reachable with the intended permissions. Rewards cannot be duplicated by retry. |
| Mining or resources | Resource boundary, tunnels, ore distribution and transport | Access points, storage rules and wayfinding | Sampled yields match the target distribution. Exit routes remain clear. Reset excludes permanent storage. |
| Survival | Curated landmarks with a small edit footprint | Minimal repairs to operator-managed paths and events | Claims, player containers, terrain character and portal links remain intact. |
| Hybrid | Separate hub, resource and adventure footprints | Explicit transitions, ownership and inventory rules | No privilege or inventory leak across zones. Cross-world routes work in both directions. |

## City example

The [medieval city brief](../examples/sample-city-config.json) describes a larger area with a castle, river, walls and residential district. Its first package covers only the quay, market and lighting. Preserve spawn, establish a continuous pedestrian route and check both sides of the river before extending the road grid. Later parcels receive new revision IDs and acceptance criteria.

## Profiles with resets or progression

For a resource reset, identify the exact dimension, exclude persistent bases, freeze cross-world transfers and capture player locations before cutover. Reconcile inventories and return points before reopening. If data ownership is unclear, leave the reset blocked.

For an adventure event, give each reward a stable event and recipient key. Include a safe return route and an expiry policy for temporary entities. Confirm that disabling the event leaves required paths and inventories usable.

For survival, draw the managed area explicitly. Absence of a claim plugin does not establish that terrain is empty. Preserve unknown ownership until a survey or operator decision resolves it.
