# Live editing through a controlled adapter

For a runnable isolated placement, start with the [controller guide](controller.md). The [four-step example](../examples/live/steps.json) includes the lantern below in a smaller live-only plan. The city workflow on this page describes the broader protocol.

Use a live edit when the result depends on the current scene, such as furnishing a shop or replacing a missing light. Keep bulk terrain changes in the [offline workflow](external-generation.md). A request passes through a policy gateway that can decline it without affecting the world.

## From a task to one proposed effect

The [lamp proposal](../examples/lantern-proposal.json) describes the top of one post in the [city plan](../examples/sample-city-config.json). It contains only intent. The post, ownership and expected air block are assumptions until observed. The position (24, 67, -30) is in chunk (1, -2) and inside the lamps parcel. The walking surface at Z -32 is outside this operation.

| Input | Owner | Check |
| --- | --- | --- |
| Plan digest, task, step and payload digest | Scheduler | Task exists, matches authorized intent and is ready |
| Instance, dimension, candidate revision and protection revision | Controller | Resolve exact current target and dependencies, including the accepted quay |
| Epoch, actor, token, deadline and reservation | Scheduler | Lease is current, belongs to this worker and covers all effects |
| Before-state and supporting block | Adapter | Read actual state, orientation, support and adjacent hazards at the point of mutation |
| Remaining blocks, entities, time and attempts | Ledger | Reserve worst-case cost before dispatch and account for observed costs afterward |

The scheduler supplies authorization separately. A worker cannot set its own budget, issue a lease or approve its payload. Use a stable step ID, such as `lamp-02-cap`, for all attempts at this placement. See [replay rules](coordination.md).

## Execution sequence for an authorized deployment

1. Resolve the proposed operation from an allowlist. For a block placement, validate absolute coordinates, registry ID, allowed properties and support. Reject opaque command text, unknown fields and arbitrary NBT.
2. Expand the footprint to include support, neighbors and scheduled effects. Check loaded state and actor access. Keep players out of the affected area or defer the change. Never bypass a claim to make the plan fit.
3. Read the target and support. The example expects air above a stone brick support. A player sign at the target causes a conflict. An existing lantern requires a provenance check before the scheduler can credit the step.
4. Journal the intent. Recheck the lease and before-state where the change is applied. A plugin may implement an atomic conditional update on the appropriate server thread. A bot without that guarantee needs an isolated parcel with enforced protection. If safe isolation is impossible, hold the work.
5. Submit the smallest bounded operation. Wait for authoritative read-back and deferred updates. Compare the final block state and support, check the route and record actual changes. A command acknowledgement or client animation alone is insufficient.
6. Save the receipt, release unused reserved capacity after reconciliation and pass the scope to the independent verifier. Repeat only while health and budget permit. All six posts must pass before the task can advance.

## Outcome handling

| Observation | Record | Next action |
| --- | --- | --- |
| Intended state already present before dispatch | No-op, ownership and evidence | Preserve it, with no duplicate placement |
| Expected result after confirmed placement | Applied, before and after digests, changed count | Verify the parcel |
| Unexpected block, owner or dimension | Conflict, expected and observed values | Hold and replan |
| Lost response or unaccounted queued work | Unknown, last known operation key | Fence, drain and reconcile before any retry |

Apply separate typed contracts to signs, inventories and entities. Store plain text in sign fields, review interactive components, and limit allowed item types and quantities. Give each inventory grant and entity a unique identity. A block rollback cannot undo an item that another player already took.
