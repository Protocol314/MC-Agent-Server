# Architecture and authority

A request such as "build a medieval market and keep it lit" spans two timescales. Codex decomposes the request and reviews evidence during a session. A service run by the operator owns persistent state, deadlines and authorized actions between sessions.

The [bundled controller](controller.md) implements serial live placements with SQLite, RCON guards and read-back. The [managed workflow](server-provisioning.md) stages new flat worlds, generates cities offline and supervises the selected release. The operator owns player admission and release authority.

```text
Operator goal, protection map and change policy
                    |
          Codex coordinator
        /        |         \
  provisioning  design   independent review
        \        |         /
       revisioned plan + proposed changes
                    |
     scheduler, task ledger and leases
                    |
       policy and execution gateway
         /                     \
 stopped candidate writer    live adapter
         \                     /
         read-back and audit events
                    |
       verifier -> release or hold
                    |
           maintenance findings
```

## Ownership

| Component | May change | Must refuse |
| --- | --- | --- |
| Coordinator and Codex specialists | Draft plans, proposed deltas, findings | Service control, credentials, signing their own release |
| Scheduler | Task status, dependencies, budgets, leases and execution epoch | Direct block edits, overriding protected areas |
| Host controller | Isolated runtime, service lifecycle, backups, candidate selection | Editing any save with a live writer |
| Offline writer | One stopped candidate under exclusive control | Mutating the baseline, parallel writers on the same save |
| Live gateway | Typed, bounded operations through an authorized adapter | Free-form commands from agents, stale leases, unsupported operations |
| Independent verifier | Evidence and verdicts tied to one output revision | Repairing the object under review |
| Operator | Policy, release authority, emergency stop, recovery choice | Treating an example as proof of compatibility |

Use the same policy at dispatch and at the point of effect. A bot with unrestricted permissions or a direct shell can bypass a queue. Keep such capabilities outside agent sessions and place enforcement inside the trusted controller or server plugin.

## Release lifecycle

| State | Entry evidence | Exit condition |
| --- | --- | --- |
| Draft | Goal, identity, map bounds, protection map | Valid plan and unresolved assumptions listed |
| Prepared | [Runtime inventory](server-provisioning.md), policy, capacity, permissions | Exact build and target acknowledged |
| Quiesced | New writes fenced, writers drained, service stopped | Consistent [recovery point](safety-and-best-practices.md) verified |
| Candidate | Private copy or fresh world with identified baseline | Offline passes closed, reopened and compared |
| Restricted | Candidate selected, only controlled clients admitted | Readiness checks and any authorized live tasks pass |
| Reviewed | Independent evidence for the candidate and all edits | Policy accepts the exact reviewed revision |
| Serving | Selected revision and active epoch recorded | [Maintenance](maintenance.md) finds a bounded repair or a new release |

Any phase can enter **held**. Block new writes and preserve evidence. Resume only after reconciling real state with the ledger. See [incident decisions](troubleshooting.md). A new world has no earlier save to restore. Keep its first clean baseline and retain the previous service if replacing one.

For a live-only repair, bind the plan to a fresh observation, verify recovery coverage, and restrict access to the affected parcel. Skip the offline pass. If an adapter cannot isolate players or contain effects, schedule the work in a maintenance window instead. A review-only audit can end with a report without entering the write lifecycle.

## Durable boundaries

Persist the approved plan digest, deployment manifest, immutable baseline ID, ordered operation receipts, current epoch, lease history, evidence and release decision outside the session. The world is authoritative for observed blocks. The ledger is authoritative for authorization and intent. A discrepancy puts the affected scope on hold.

Every side effect has a precondition and expected result. A host operation uses the same principle as a block edit. Before switching a service root, for example, compare the current root and candidate digest with the approved pair. Record the selected root, then read it back. If the controller crashes, inspect selection before retrying.
