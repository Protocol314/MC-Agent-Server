# Extend the protocol

Begin with the smallest change that describes a new capability. Keep the source of truth explicit so two subagents cannot invent different meanings for a field.

## Change checklist

1. Identify the affected stage, its owner and the failure that motivated the change. Add a worked example and a rejection case.
2. For a new [server profile](server-types.md), specify protected land, measurable acceptance criteria and maintenance ownership. Reuse `server_type` where possible.
3. For a new adapter, document version evidence, operations, permission boundary, before-state checks, cancellation, receipt format, side effects and recovery path. A tool without fencing needs a serialized and isolated workflow.
4. For a new agent role, provide a focused example TOML, inputs, prohibited operations and a handoff. Update [role mappings](agent-swarm.md). A new writer role also needs a versioned plan change.
5. For plan semantics, update the [schema](../schemas/plan.schema.json), [checker](../tools/check_plan.py), [sample](../examples/sample-city-config.json), [tests](../tests/test_plan.py) and [field guide](plan-format.md) together. Specify migration for incompatible changes. Never silently interpret an older plan as authorization.
6. Keep operator-only data out of the checkout. Use synthetic inventories, receipts and coordinates. Link upstream documentation for version-sensitive claims.

## Historical brief migration

The original city example contained design preferences only. Plan v1 retains those fields and adds `schema_version`, `mode`, `target`, `limits` and `tasks`. A legacy brief remains useful for design. Supply a surveyed scope and protection map before producing a new plan. Never fill missing ownership or release decisions with permissive defaults.

## Local review

Run the [offline checks](../README.md#check-a-plan) from the repository root. Confirm changes to Markdown links, example data and role files. The test suite uses synthetic input and local files. Add any unverified runtime assumptions to the release record. Publish a compatibility claim only when it names a tested combination and retained evidence.
