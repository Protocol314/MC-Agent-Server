# Codex orchestration

Start with the [coordinator prompt](../examples/sample-agent-roles.md). Name each assignment, its inputs, its output owner and its stop condition. A Codex subagent can design a district or review a change without a game account. A game client is a separate process controlled by an adapter.

## Project roles

| Role | Input | Deliverable |
| --- | --- | --- |
| [mc_plan](../examples/codex/agents/mc_plan.toml) | Brief, ownership map, constraints | Bounded tasks, dependencies, budget and acceptance tests |
| [mc_ops](../examples/codex/agents/mc_ops.toml) | Runtime inventory, operator policy | Provisioning or upgrade checklist, incompatible pins, recovery gaps |
| [mc_world](../examples/codex/agents/mc_world.toml) | Survey, design, approved asset catalog | Terrain, road, shell or terraforming proposal with affected chunks |
| [mc_detail](../examples/codex/agents/mc_detail.toml) | Parcel, style, current state | Interior, signage, furnishing or content delta with before/after checks |
| [mc_verify](../examples/codex/agents/mc_verify.toml) | Criteria and independent observations | Pass, fail or unknown for each criterion with evidence |
| [mc_care](../examples/codex/agents/mc_care.toml) | Sanitized telemetry and ownership history | Ranked incidents and a bounded repair proposal |

The parent owns the combined plan. Assign multiple instances of a role by task ID. A city might have two detail workers and one verifier, with no bots connected during planning. Use separate limits for Codex threads, client sessions and concurrent mutations.

## Optional custom agents

On a Codex surface with project custom agents, review the six TOML files in [examples/codex/agents](../examples/codex/agents/) and copy the desired files into the trusted project's `.codex/agents/` directory. Check for name collisions first. The supplied files set only name, description and instructions. Alternatively, paste the relevant assignment into the parent prompt.

Set permissions in the parent session. Role instructions do not isolate a child from inherited permissions. Give the planning session only a sanitized snapshot and the tools it needs. Keep service credentials and mutation endpoints out of that session. The [Codex subagent guide](https://learn.chatgpt.com/docs/agent-configuration/subagents) covers custom definitions, delegation and permission inheritance.

## Dispatch and join

1. Freeze a revision of the brief. Send provisioning and layout analysis in parallel when requested. Neither owns the shared plan file.
2. The parent compares assumptions and resolves incompatible choices. A missing dimension, template license or version mapping is a finding. Keep the operation blocked until resolved.
3. Give each specialist a parcel and a named artifact or response slot. Keep worker drafts separate. Workers may suggest dependencies, never widen their own scope.
4. Join the reports. Recompute footprints including side effects, run [static checks](plan-format.md), and send the result to an independent reviewer. Report conflicts with coordinates and owners.
5. Only an external scheduler can turn an accepted plan into work. After each change, send the verifier actual read-back data with its revision and timestamps. Do not upgrade a prediction to a pass.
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
