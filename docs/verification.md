# Verification and release

Record **pass**, **fail** or **unknown** for each required check. A missing observation is unknown. Both fail and unknown block the affected release. Mark an optional check inapplicable only when the deployment profile explains why. The verifier is independent of the writer and never repairs evidence while reviewing it.

## Evidence by stage

| Checkpoint | Evidence to collect | Reject or hold when |
| --- | --- | --- |
| Static plan | Schema result, checked graph, reservations, budgets and review coverage | An input conflicts, a dependency is missing, or the plan leaves the target |
| Runtime preparation | Exact build tuple, access policy, candidate identity, ownership revision and recovery manifest | A required pin, owner decision or tested recovery procedure is missing |
| Closed candidate | Reopened data, changed coordinates by chunk, protected-area comparison, entity and registry checks | Unexpected changes, missing dimension, invalid block state or unreadable data |
| Restricted operation | Loaded versions, logs, independent block reads, spawn safety, route and interaction checks | Errors, inaccessible required content, unauthorized admission or unbounded side effects |
| Handoff | Final revision, policy decision, health window, outstanding findings and rollback target | A writer is still active, evidence is stale or an essential criterion is unproven |

Passing the first row proves only the static properties covered by [the checker](../tools/check_plan.py). Subsequent rows describe evidence for a separate operator deployment.

## Survey method

- Compare every touched chunk with its baseline and check adjacent seams. Check protected volumes for unintended changes. Separate game-generated noise such as timestamps from content changes using a documented comparison rule.
- For a route, inspect support, clearance, elevation changes, liquids and collision shapes. If safe passage matters, verify with the expected game mode and permissions. A screenshot alone cannot establish reachability.
- Check all critical locations such as spawn, exits, transfer points and unique rewards. For repeated decorative features record the sample rule, seed and observed population. Escalate to a full check if the sample fails.
- Recheck deferred effects after the adapter reports an empty queue. Capture both the intended result and neighboring state. Any intervening write invalidates evidence for that scope.

## Example evidence record

This is the correct pre-execution result for a route that has never been observed.

```json
{
  "task_id": "walk",
  "criterion": "continuous pedestrian route",
  "scope": {"dimension": "minecraft:overworld", "chunks": [-5, -3, 5, -1]},
  "expected": "Walk from (-64,65,-32) to (63,65,-32) without flight.",
  "observed": null,
  "observed_revision": null,
  "observed_at_utc": null,
  "evidence_ref": null,
  "reviewer": "mc_verify",
  "verdict": "unknown",
  "reason": "Only a proposed layout is available."
}
```

Attach an actual observer identity and trace when data is available. Keep reports private if they contain player identifiers, locations or infrastructure details.

## Release decision

Bind all required evidence to one candidate revision and protection policy. Check that the previous recovery set is still available. Record the decision, authorized actor, release digest and epoch before opening ordinary admission. During the observation window compare errors, tick time, disk and player reports against the recorded baseline. If conditions regress, stop new automated changes and apply the [incident runbook](troubleshooting.md).
