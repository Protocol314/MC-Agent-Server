# Coordination and recovery of work

The [local controller](controller.md) reserves the whole maintenance window for one job. It uses an exclusive SQLite claim, a server-side ticket and one attempt per surveyed baseline. It requires manual reconciliation after ambiguity. The remainder describes coordination for more general schedulers.

The [plan](plan-format.md) is immutable input. Keep changing status, leases, counters and evidence in a separate durable ledger. Only the scheduler changes task status. Workers submit proposals or receipts. Signs, chat, filenames and Markdown checkboxes are never a lock service.

## Claim scope

Use `(server_id, world_id, dimension, chunk_x, chunk_z)` as the spatial key. Do not partition locks by plan, worker, version or epoch. Two plans may target the same physical save. Resolve aliases to a single world identity. Include boundary effects and cross-dimension links. If their reach is unknown, refuse concurrent work.

Half-open boxes overlap when both X intervals and both Z intervals intersect with positive length. Edge contact alone is safe only if the declared footprints include neighbors, fluids, physics and deferred operations. Reviewers read a consistent snapshot or wait for writers to drain.

**Offline rule.** Serialize all writes to a candidate save. Disjoint chunks may share a region file, entity store, point-of-interest index or metadata. Workers can calculate separate deltas in parallel and send them to one exclusive writer.

## Transactional claim

For one controller, a local SQLite ledger can hold tasks, dependencies, leases, a monotonic generation counter, operation receipts and evidence. Use [a write transaction](https://www.sqlite.org/lang_transaction.html) such as `BEGIN IMMEDIATE` for the short claim decision. Never hold a database transaction open across a game call. For distributed controllers, use one authoritative transactional coordinator.

```text
begin transaction
  require dispatch enabled and matching release epoch
  require pending task, accepted predecessors, allowed stage and attempt budget
  resolve world identity and full footprint against current protection revision
  require capacity and no intersecting active or unresolved reservation
  allocate next durable fencing token and a unique attempt ID
  record owner, scope, expected input revision, lease deadline and token
  increment attempt count and transition pending -> leased
commit together, or roll back everything
```

A single file queue needs one enforced writer, a lock around the entire read/modify/write sequence and durable replacement. Atomic rename alone cannot resolve simultaneous claims. Keep state outside the save and preserve a recovery journal even when the game world is rolled back.

## Task transitions

| From | To | Required evidence |
| --- | --- | --- |
| pending | leased | Successful atomic claim |
| leased | running | Controller rechecks token, actor, epoch, scope, budget and current input |
| running | verifying | All issued effects accounted for, no pending queues, output revision recorded |
| verifying | accepted | Independent evidence passes the task criteria and reservation is released atomically |
| Any nonterminal state | held | Expiry, uncertain outcome, conflict, policy change, pause or failed check |
| held | verifying | Reconciliation proves intended result already present |
| held | pending | Earlier writer fenced and drained, no unaccounted effects, fresh preconditions and attempts left |
| held | failed or cancelled | Unsafe retry, terminal error, exhausted budget or withdrawn work |

Only accepted predecessors unblock dependents. An accepted task stays in history. A later regression creates a new task against the current revision. Final review is read-only and requires independent approval of its evidence. Acceptance of one task never opens player admission.

## Lease loss and stale workers

1. Use coordinator time for expiry. Renew only for the current owner and token before the deadline, for example every 10 seconds on a 30-second lease. Choose values from measured latency. Ambiguous time or failed renewal stops dispatch.
2. Check epoch and token against the active reservation **at each effect**, including queued operations. A newer token invalidates the earlier one. Preserve the old reservation on expiry until the earlier writer is known to be unable to act.
3. Cancel queued work, drain in-flight operations and read back the scope. Where the adapter cannot fence writes, keep the parcel closed until the controller can prove quiescence. Never reclaim solely because a timer fired.
4. After a restart or restore, invalidate old tickets with a fresh epoch. Reconcile the journal with actual state before issuing leases. Do not roll fencing counters backward with a save restore.

## Replay and budget accounting

Use a stable logical operation key such as `(plan_digest, task_id, step_id)` across retries. Store the payload digest, expected before-state, target after-state and attempt ID separately. Reject a different payload under the same key. Reserve budget and journal intent before dispatch. Capture observed changes, result digest and evidence after read-back.

If a reply goes missing, compare the current state with both expected states. An exact after-state with matching provenance can go to verification. An unchanged before-state can be retried only after the previous operation is fenced and proven idle. A partial or unexpected state needs review. Do not replay non-idempotent rewards or entity creation without a reliable receipt and stable identity.

For example, a timeout after placing six lanterns leaves `lamps` held. If five are present and a player now occupies the sixth site, preserve that edit, report the five observed changes and replan the remainder. The old budget and operation history remain charged.
