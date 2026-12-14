# Incident decisions

First stop dispatch to the affected scope. Preserve the current revision, last verified checkpoint, active leases, operation receipts and a redacted error summary. Widen the hold to the whole instance if the boundary is unknown.

| Observation | Investigate | Safe next step |
| --- | --- | --- |
| Missing or empty dimension | Distribution, game version, level name, mount and actual dimension key | Refuse generation into a guessed path. Reconcile the [layout](external-generation.md). |
| Service starts during a file pass | Watchdog, orchestrator and active writers | Stop the pass, isolate the candidate and rebuild from a verified copy. |
| New chunk errors or missing inventories | Editor support, DataVersion, registry, related entity and POI data | Quarantine the candidate. Compare with the pre-edit manifest. |
| Lease expires mid-job | Last acknowledged operation, current token and pending adapter queue | Fence the writer and keep the claim held until read-back. |
| Lost response to a reward grant | Stable operation key, inventory and transaction receipt | Do not grant twice. Hold if attribution is unclear. |
| Bot cannot join | Account authorization, allowlist, protocol, client pins and server readiness | Pause reconnect attempts. Keep authentication intact. |
| Tick time or queue delay grows | Baseline, concurrent clients, chunk loading, saves and plugins | Reduce dispatch and inspect [capacity signals](hardware-considerations.md). |
| Disk below reserve or backup stale | Free space, recovery age and checkpoint size | Suspend bulk work. Protect the last verified backup. |
| Player report conflicts with the plan | Ownership changes and edit timestamps | Preserve the build, compare before-images and narrow the repair. |
| Upgrade fails after converting data | Previous version set, schemas and restore evidence | Follow [full-set recovery](safety-and-best-practices.md) in a separate location. |
| Repeated startup failures | Version mismatch, recent extension changes, port ownership and storage | Stop automatic retries. Preserve logs and compare the last good manifest. |

## Incident handoff

Report the first observed time, affected player experience, scope, last trusted revision, writes that may have landed, containment action, evidence gaps, recovery options and expected data loss. Name the decision owner. Resume only after the affected acceptance checks pass, old tickets are invalid and the supervisor observes stable health.
