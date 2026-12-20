# Ongoing maintenance

The operator can start the detached supervisor with `python -B -m mcagent daemon`. It checks health each minute, limits restarts to three per hour and backs up empty instances. Use `daemon status`, `daemon stop` and, after reconciling held effects, `daemon resume`. The supervisor does not register for OS startup.

To authorize a separate repair scope, verify the intact placement job and run `python -B -m mcagent watch JOB --approve JOB_SHA256 --protection REVISION --protect X0 Z0 X1 Z1 --limit N --hours 24`. Use the digest from `preview`, a budget covering the job and the actual protection map. Use `--clear` only for surveyed clear land. Keep the watch chunks loaded. The service requires empty operator and player allowlists, no players and unchanged player records. Only one missing block can be restored per check. Repeated damage, unknown changes or expiry hold work. Withdraw authorization with `unwatch`.

## Observation policy

`health_probe` reports how the supervisor measures performance. On 1.19.4 through 1.20.2, `gametime` samples two game times about one second apart. It accepts an interval of 1 to 2 seconds and 18 to 22 estimated ticks per second. The estimate cannot reveal individual slow ticks, so `mspt` and `p95_mspt` stay null. From [1.20.3](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-20-3), `tick_query` checks tick timing and percentiles directly. An unexpected reply defers work. Both paths check resources and player absence separately.

The intervals below are examples for a small private server. Choose recovery, latency and cost thresholds before enabling automatic repairs.

| Trigger | Observe | Decision |
| --- | --- | --- |
| Every minute | Service readiness, recent errors, tick time, free disk and queue age | Throttle or pause dispatch when a limit is crossed |
| On worker timeout | Last token, receipts, adapter queues and actual parcel state | Hold the affected scope and reconcile before retrying |
| After a build or player report | Ownership changes, route continuity and target state | Open a finding with coordinates and revision |
| At each backup deadline | Age of last verified backup and available space | Block risky writes if the recovery objective would be missed |
| Weekly or before a release | Build compatibility, resource use, stale privileges and unresolved issues | Propose changes for a maintenance window |
| After a migration or at a scheduled drill | Recovery time and consistency of a restored copy | Record evidence and update the recovery plan |

## Repair loop

1. Deduplicate observations by server, world, dimension, feature ID and failure type. Store first and last seen times and a count. Do not send repeated jobs for the same failing feature.
2. Compare the approved state and observed state. Query current ownership and check protected volumes. If unavailable, preserve the parcel. Failures affecting many parcels may indicate an adapter regression.
3. Draft a new plan against the current revision. Bound attempts, changes, concurrent jobs, elapsed time and operator cost. Carry a stable operation key through retries.
4. Allow automatic work only when the policy covers the exact change, the before-state matches and recovery is available. Hold uncertain outcomes. Use [the lease protocol](coordination.md) even for a one-block repair.
5. Verify independently, update the managed baseline only on acceptance, and retain the old evidence. Escalate repeated regressions instead of repairing indefinitely.

**Example.** A lantern is missing from a managed route. If the support and ownership still match, the change record identifies an authorized removal to reverse, and policy permits it, propose one replacement. If a player added a sign or changed the support, protect the new state and request review. Do not restore the whole district.

## Updates and migration

Inventory the server, Java, plugins, packs, data stores, editor and client together. Review release notes, required conversion steps and incompatible dependencies. Pin the proposed set in a new release record and preserve the old set with a verified backup. [Paper's update guide](https://docs.papermc.io/paper/updating/) cautions against unattended production updates.

Apply conversions to an isolated copy in the documented order. Capture each irreversible boundary. Compare dimensions, profiles, permissions, inventories, spawn, portal destinations and plugin schemas. Require independent review before selecting the candidate. If conversion fails, return to the previous release set. Replacing the JAR alone cannot reverse a data migration.

## Audit trail

Record UTC time, run and task IDs, actor, adapter version, target, epoch, token identifier, operation key, scope, before and after digests, changed count, outcome, duration and evidence reference. Keep secret values out. Restrict access and retention of logs with player data. Track outstanding holds, backup age, restore duration, conflicts, rejected writes, retries and model usage separately from player-facing performance.
