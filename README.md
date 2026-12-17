# MC Agent Server

[![GitHub last commit](https://img.shields.io/github/last-commit/Protocol314/MC-Agent-Server?logo=github&color=2563eb)](https://github.com/Protocol314/MC-Agent-Server/commits/main/)
[![GitHub stars](https://img.shields.io/github/stars/Protocol314/MC-Agent-Server?style=flat&logo=github&color=b45309)](https://github.com/Protocol314/MC-Agent-Server/stargazers)
[![MIT license](https://img.shields.io/github/license/Protocol314/MC-Agent-Server?color=0f766e)](LICENSE)
[![Minecraft Java Edition](https://img.shields.io/badge/Minecraft-Java_Edition-15803d)](docs/server-provisioning.md)
[![Six Codex agent roles](https://img.shields.io/badge/Codex-6_roles-0369a1)](docs/agent-swarm.md)
[![Plan schema v1](https://img.shields.io/badge/Plan_schema-v1-6d28d9)](docs/plan-format.md)
[![Python 3.11+ for the plan checker](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)](#check-a-plan)

[**Homepage**](https://protocol314.github.io/MC-Agent-Server/) · [한국어 시작 안내](docs/quickstart-ko.md) · [Protocol](docs/architecture.md) · [Codex prompts](examples/sample-agent-roles.md) · [Example plan](examples/sample-city-config.json)

![MC Agent Server across a mountain valley where agents turn binary terrain into grass, cliffs and rivers.](assets/og.jpg)

**MC Agent Server** lets Codex draft Minecraft Java Edition changes and lets an operator apply reviewed block placements to an existing server. The Python controller includes an offline simulator, a SQLite journal and a guarded RCON adapter.

The managed path targets Vanilla Java 1.21.7 with English responses. `python -B -m mcagent deploy examples/city.json --dry-run` checks the [city design](examples/city.json) without installing anything. The [operator workflow](docs/server-provisioning.md) combines installation, offline generation, backup and supervision. Runtime tests use simulated blocks and RCON packets.

Independent community project. Unofficial Minecraft tooling with no endorsement by or affiliation with Mojang, Microsoft or OpenAI.

## Quick start

Clone and open the repository root in Codex. Review the [local skill](.agents/skills/mc-server/SKILL.md) and [six project agents](.codex/agents/). No role copying or global configuration is needed on clients with [repo skills](https://developers.openai.com/codex/skills/) and [project agents](docs/agent-swarm.md).

```text
Use $mc-server to run the offline demo. Have mc_detail explain the four
placements and mc_verify check the proposal independently. Report what
the operator still needs to observe. Do not contact a server.
```

Or run it yourself from the clone with Python 3.11 or newer.

```sh
python -m pip install -r requirements-check.txt
python -B -m mcagent demo
```

The [two-post job](examples/live/) places two stone brick blocks and two lanterns in memory and checks each result. To design a placement for your own survey, substitute the actual IDs, block coordinates and support below.

```sh
python -B -m mcagent draft ../lamp-job --server harbor --world old-town --revision survey-0042 --at 24 67 -30 --support stone_bricks --block lantern
python -B -m mcagent preview ../lamp-job
```

**To apply a placement job**, follow the [operator setup and guided run](docs/controller.md). In a private terminal, `python -m mcagent run` guides you through a frozen job, server marker, approval, preflight, conditional writes and read-back over a fresh connection. Keep passwords out of Codex. Live placement accepts only typed changes in air above known supports. No game client or additional plugin is required for this path.

## Plan a district

The [sample city](examples/sample-city-config.json) has a protected spawn and a proposed riverfront. A single offline worker designs the quay. Two live tasks can then furnish the market and light the path in disjoint parcels. An independent reviewer checks the entire route.

```text
                 +-- market --+
survey -> quay --+            +--> walk -> release decision
                 +-- lamps ---+
```

1. Select a [server profile](docs/server-types.md) and record what must stay untouched.
2. Give Codex the [parent prompt](examples/sample-agent-roles.md). It splits the work into bounded assignments, collects proposals and distinguishes assumptions from evidence.
3. Check the proposed schedule locally. The sample release stays [on hold](examples/release-record.json) because no runtime observations are supplied.
4. Complete the offline work and independent acceptance separately. Create a fresh live job for the next surveyed revision. The controller rejects mixed-stage city plans.

## Check a plan

Use Python 3.11 or newer with `jsonschema` 4.18 or newer in the 4.x series. In a Python environment of your choice, install the check dependency once. The checks themselves work offline.

```sh
python -m pip install -r requirements-check.txt
python -B tools/check_plan.py examples/sample-city-config.json
python -B -m unittest discover -s tests
```

The bundled plan produces this schedule.

```text
Plan only. No server or world access.
1. offline: quay
2. live: lamps, market
3. review: walk
```

The checker rejects malformed plans, missing dependencies, cycles, unordered overlapping writes, protected-area intersections, budget overruns and incomplete review. It prints one possible order and returns a nonzero exit status on failure. It cannot establish that terrain is safe, a build is compatible or an operation is authorized.

## Operator guide

| Work | Reference |
| --- | --- |
| Apply an isolated placement | [Controller and recovery](docs/controller.md) · [Job](examples/live/plan.json) · [Typed steps](examples/live/steps.json) |
| Define authority and release stages | [Architecture](docs/architecture.md) · [Provisioning](docs/server-provisioning.md) |
| Delegate work to Codex | [Agent roles](docs/agent-swarm.md) · [Six TOML examples](examples/codex/agents/) · [Repository instructions](AGENTS.md) |
| Describe and schedule a change | [Plan v1](docs/plan-format.md) · [JSON Schema](schemas/plan.schema.json) · [Claims, leases and retries](docs/coordination.md) |
| Generate or edit a map | [Offline passes](docs/external-generation.md) · [Structure catalog](docs/schematic-library.md) · [Live editing](docs/live-editing.md) · [Tool selection](docs/tools-and-libraries.md) |
| Admit players | [Verification and release](docs/verification.md) · [Backups and rollback](docs/safety-and-best-practices.md) |
| Keep the service healthy | [Maintenance](docs/maintenance.md) · [Capacity](docs/hardware-considerations.md) · [Incident decisions](docs/troubleshooting.md) |
| Add a profile or adapter | [Extension checklist](docs/extending.md) |

## License

[MIT](LICENSE). The license covers this project's contributions. Minecraft software and third-party maps, plugins and assets retain their own terms. See the [Minecraft EULA](https://www.minecraft.net/en-us/eula) and [usage guidelines](https://www.minecraft.net/en-us/usage-guidelines).
