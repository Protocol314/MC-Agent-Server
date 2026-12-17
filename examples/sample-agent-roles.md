# Copyable Codex assignments

Use with [the sample](sample-city-config.json). The [role definitions](../.codex/agents/) are optional. With no custom roles installed, describe each specialty in the prompt. Use fewer threads in successive rounds when resources are limited.

## Parent session

```text
Plan only. Read AGENTS.md, docs/plan-format.md and examples/sample-city-config.json.
Use Codex subagents for the following independent reviews. Do not edit files,
launch Minecraft, contact a server, download binaries or generate a save.

1. Ask mc_ops to list missing deployment evidence for the harbor server.
2. Ask mc_plan to check the task graph and protection map. Ask mc_world to
   convert the quay footprint to block coordinates and identify terrain risks.
3. Join the reports. If the plan is coherent, assign two mc_detail workers,
   one for market and one for lamps. Ask each for coordinates, preconditions,
   estimated changed blocks, a stop rule and evidence to request after execution.
4. Give mc_verify the merged proposal and original constraints. Ask for an
   independent assessment of coverage, conflicts and missing evidence.
5. Ask mc_care which player edits must be preserved during later maintenance.

Wait for each round. Return one schedule, the unresolved blockers and a
separate list of checks that require observations. Label the result plan-only.
```

## Parcel assignment

```text
You are mc_detail for market. Use the survey-0042 plan lineage, after quay.
The half-open chunk box is [-5,-3,-1,-1]. Write height would be [60,100).
Budget is 240 changed blocks. Reserve the walking surface at z=-32.
Propose four stalls with entrances, addresses and a way to detect duplicates.
Return assumptions, blocked conditions and a verification route. No game access.
```

## Reviewer assignment

```text
You are mc_verify. Independently derive the boundaries from the sample.
Check market and lamps against the quay, spawn protection and budget.
Distinguish a missing observation from a failed observation. A passing static
check cannot establish that a visitor can walk the route. Return findings only.
```

## Maintenance assignment

```text
You are mc_care. A lamp from the approved build is missing. A player has
placed a sign on its support since the last observation. Explain what evidence
is needed to distinguish player intent from damage. Preserve the sign, suspend
automatic repair there and return a bounded follow-up for the operator.
```
