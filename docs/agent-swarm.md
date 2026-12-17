# Codex orchestration

Open the cloned repository in a local Codex client that supports [project agents](https://learn.chatgpt.com/docs/agent-configuration/subagents). Review the six files in [.codex/agents](../.codex/agents/) before trusting the project. Use this prompt in the project root for a short review.

```text
Read AGENTS.md and examples/sample-city-config.json. Use mc_plan to check the
schedule and mc_detail to check examples/lantern-proposal.json against the
lamps parcel. Wait for both. Give their findings to mc_verify and report what
still needs a live observation. Plan only. Do not edit files or contact a server.
```

For the full workflow use the [coordinator prompt](../examples/sample-agent-roles.md). Name each assignment, its inputs, its output owner and its stop condition. If your client lacks custom roles, give the parent the relevant instructions from the [example copies](../examples/codex/agents/).

## Project roles

| Role | Input | Deliverable |
| --- | --- | --- |
| [mc_plan](../.codex/agents/mc_plan.toml) | Brief, ownership map, constraints | Bounded tasks, dependencies, budget and acceptance tests |
| [mc_ops](../.codex/agents/mc_ops.toml) | Runtime inventory, operator policy | Provisioning or upgrade checklist, incompatible pins, recovery gaps |
| [mc_world](../.codex/agents/mc_world.toml) | Survey, design, approved asset catalog | Terrain, road, shell or terraforming proposal with affected chunks |
| [mc_detail](../.codex/agents/mc_detail.toml) | Parcel, style, current state | Interior, signage, furnishing or content delta with before/after checks |
| [mc_verify](../.codex/agents/mc_verify.toml) | Criteria and independent observations | Pass, fail or unknown for each criterion with evidence |
| [mc_care](../.codex/agents/mc_care.toml) | Sanitized telemetry and ownership history | Ranked incidents and a bounded repair proposal |

The parent owns the combined plan. Assign multiple instances of a role by task ID. A city might have two detail workers and one verifier, with no bots connected during planning. Use separate limits for Codex threads, client sessions and concurrent mutations.

## Permissions

These files set only name, description and instructions. [Subagents inherit permissions](https://learn.chatgpt.com/docs/agent-configuration/subagents) from the parent. Give the planning session only a sanitized snapshot and the tools it needs. Keep service credentials and mutation endpoints out of that session. The operator runs the controller separately.

## Dispatch and join

1. Freeze a revision of the brief. Send provisioning and layout analysis in parallel when requested. Neither owns the shared plan file.
2. The parent compares assumptions and resolves incompatible choices. A missing dimension, template license or version mapping is a finding. Keep the operation blocked until resolved.
3. Give each specialist a parcel and a named artifact or response slot. Keep worker drafts separate. Workers may suggest dependencies, never widen their own scope.
4. Join the reports. Recompute footprints including side effects, run [static checks](plan-format.md), and send the result to an independent reviewer. Report conflicts with coordinates and owners.
5. Hand proposed changes to the operator for review and authorization. After each change, send the verifier sanitized read-back data with its revision and timestamps. Do not upgrade a prediction to a pass.
6. On cancellation, stop dispatch, withdraw outstanding authorization and account for in-flight effects. A stopped Codex thread says nothing about queued plugin jobs or processes.

## Example handoff

```json
{
  "task_id": "market",
  "role": "mc_detail",
  "base_revision": "survey-0042",
  "stage": "live",
  "chunks": [-5, -3, -1, -1],
  "status": "proposal",
  "assumptions": ["The quay will pass its height and clearance check."],
  "proposal": "Reserve four stall entrances along the north edge of the path.",
  "missing_evidence": ["Post-quay parcel digest", "Current ownership overlay"]
}
```

The original survey identifies the plan lineage. An authorized execution ticket must also carry the fresh parcel precondition after `quay`. A worker cannot infer it from the predecessor's success message.
