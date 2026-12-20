# Plan v1

Plan v1 describes proposed work across [server types](server-types.md). Try the [city waterfront](../examples/sample-city-config.json), [survival trail](../examples/survival-plan.json) or [quest route](../examples/quest-plan.json). [JSON Schema](../schemas/plan.schema.json) defines shape and roles. [The checker](../tools/check_plan.py) enforces cross-field rules and prints a possible schedule. The only accepted mode is `plan-only`. The [operator controller](controller.md) requires separate typed steps, policy, a matching server marker and approval to apply its supported live subset.

## Units and identity

- `server_type`, `style`, `features`, `restrictions` and the optional template and agent preferences describe the design. A feature list is a backlog. It does not authorize modification of every listed feature.
- `center` uses integer **block** X and Z. Divide each by 16 and round down to obtain a center chunk. `radius_chunks` is the maximum distance on each axis, inclusive. At center chunk zero, radius 48 covers -48 through 48 on each axis.
- `target` identifies a server, world, namespaced dimension and baseline revision. IDs are opaque lookup keys. Never treat them as file paths. Use a separate plan for each dimension and coordinate cross-dimension effects at the release level.
- Every `chunks` box uses **chunk** coordinates `[x0, z0, x1, z1]`. Lower edges belong to the box and upper edges are excluded. All task boxes and protected boxes must fit inside the target. Include known indirect effects in the reserved area. `y` is a half-open **block** interval, shared by writers. Locks cover entire chunk columns.
- Clip the current protected overlay to the target when exporting a plan. Include spawn, claims and reserved infrastructure. Recheck the authoritative overlay immediately before applying any change. An empty list in a plan cannot disable protections.

For example, `market` occupies chunks X -5 through -2 and Z -3 through -2. Its block bounds are X -80 through -17 and Z -48 through -17. A block at X -1 is in chunk -1. To cover an inclusive block box, use `floor(min / 16)` through `floor(max / 16) + 1` exclusive on each axis.

## Scheduling rules

| Field | Contract |
| --- | --- |
| `id`, `depends_on` | Unique task IDs and an acyclic graph. References must resolve and cannot point to later stages. |
| `stage`, `role` | Offline proposals by `mc_world`, live proposals by `mc_detail`, one final read-only review by `mc_verify`. |
| `action`, `acceptance` | Human-readable intent and observable criteria. Never evaluate either as code. |
| `block_budget` | Positive for each writer and zero for review. The sum must fit `max_changed_blocks`. Count actual effects across attempts. Stop before exceeding either cap. |
| `max_parallel` | Upper bound on concurrent live tasks. A host may lower it. Offline file writes always serialize. |
| `max_attempts` | Includes the first execution. A retry consumes another attempt and cannot reset the change budget. |

Overlapping writers must be explicitly ordered by a dependency path, even across stages. The final review must cover all writer boxes and depend on every writer directly or transitively. Read access still requires authorization. A live-only plan may omit offline work. An offline-only plan may be reviewed against a closed candidate.

## Worked schedule

```text
Plan only. No server or world access.
1. offline: quay
2. live: lamps, market
3. review: walk
```

The three writers reserve 10,320 block changes in total. The quay ends just before chunk Z -1, where spawn protection begins. The two detail tasks reuse the quay only after its acceptance. If the market's upper X bound becomes 2, its strip overlaps the lamps. Split the parcels again or add a dependency and refresh the later precondition.

The checker accepts integer literals for numeric inputs, rejects duplicate JSON keys and limits a plan to 512 tasks. Split larger programs at independently reviewed recovery points. It does not interpret natural language, read a save, establish ownership, validate real build heights, estimate physics, check credentials or implement [runtime locking](coordination.md).
