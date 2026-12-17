# MC Agent Server

[![GitHub last commit](https://img.shields.io/github/last-commit/Protocol314/MC-Agent-Server?logo=github&color=2563eb)](https://github.com/Protocol314/MC-Agent-Server/commits/main/)
[![GitHub stars](https://img.shields.io/github/stars/Protocol314/MC-Agent-Server?style=flat&logo=github&color=b45309)](https://github.com/Protocol314/MC-Agent-Server/stargazers)
[![MIT license](https://img.shields.io/github/license/Protocol314/MC-Agent-Server?color=0f766e)](LICENSE)
[![Minecraft Java Edition](https://img.shields.io/badge/Minecraft-Java_1.21.7-15803d)](docs/server-provisioning.md)
[![Six Codex agent roles](https://img.shields.io/badge/Codex-6_roles-0369a1)](docs/agent-swarm.md)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)](#quick-start)

[**Quick start**](#quick-start) · [Homepage](https://protocol314.github.io/MC-Agent-Server/) · [한국어로 시작하기](https://protocol314.github.io/MC-Agent-Server/?lang=ko#quick-start) · [한국어 운영 안내](docs/quickstart-ko.md) · [Example city](examples/city.json)

**Build a private Minecraft Java server with Codex.** Review a city design with six project agents, then run one approved command to install Vanilla 1.21.7, generate the world and start monitoring and scheduled backups.

![MC Agent Server across a mountain valley where agents turn binary terrain into grass, cliffs and rivers.](assets/og.jpg)

## Quick start

Use **Git**, **Python 3.11+** with pip and a local **Codex** client. Steps 1-3 let you review the example without downloading Minecraft, creating a world or connecting to a server. For an existing world, use [block placements](#existing-servers) instead.

### 1. Clone the repository

Start in a terminal. For the remaining steps, stay in the `MC-Agent-Server` folder using the same Python environment.

```sh
git clone https://github.com/Protocol314/MC-Agent-Server.git
cd MC-Agent-Server
python -m pip install -r requirements-check.txt
```

### 2. Open the folder in Codex

Open `MC-Agent-Server` as a local project. Review [AGENTS.md](AGENTS.md), the [mc-server skill](.agents/skills/mc-server/SKILL.md) and the [six agent definitions](.codex/agents/) before trusting the project. Clients with project skills and agents load them directly from the clone.

Paste this into **Codex chat**.

```text
Review examples/city.json with $mc-server and all six project agents.
Use only --dry-run checks. Report city_sha256, planned and protected chunks,
available resources and any blockers. Do not install or start a server.
```

Codex coordinates the [six roles](docs/agent-swarm.md) and returns the design for your review. Keep passwords, operator approvals and server files out of chat.

### 3. Check the design locally

Run the same preview on the machine that will host the server.

```sh
python -B -m mcagent deploy examples/city.json --dry-run
```

For the [example city](examples/city.json), expect `"dry_run":true`, a **1,024 × 1,024** block square, **4,092** chunks to generate and **4** protected central chunks. Review `districts` and compare the 64-character `city_sha256` with the value Codex returned. [Changing the city](#customize-the-city) requires a fresh preview.

Check `java_source` and resolve every entry in `blockers` before deploying. The preview checks local ports, Java availability and capacity. Installation requires at least **4 GiB free disk** and **2 GiB available RAM**. Allow extra space for world copies and backups. **Stop here for a preview only.**

### 4. Deploy a new server

Use a **private operator terminal** in the repository root. Check that local ports `25565` (game) and `25575` (RCON) are free. Replace `CITY_SHA256` with the `city_sha256` from step 3. Run this command only if you approve the design and accept the [Minecraft EULA](https://www.minecraft.net/en-us/eula).

```sh
python -B -m mcagent deploy examples/city.json --approve CITY_SHA256 --accept-eula
```

The controller installs Vanilla and uses Java 21+ if available. On supported platforms it can download a private Temurin runtime. It backs up the initial flat world, builds and verifies the city on a stopped copy, then starts the server. Once it checks the central crossing, it starts the supervisor. Server files and backups stay in `~/.mcagent/managed` under the operator's home directory.

### 5. Check the server and supervisor

Successful deployment returns `"state":"running"`, `"access":"private"` and `"supervisor":true`. Check both processes from the operator terminal.

```sh
python -B -m mcagent status
python -B -m mcagent daemon status
```

Look for `"running":true` and `"supervisor":true`. `No active window.` refers to block placement jobs. The server listens on `127.0.0.1:25565` with an empty allowlist. Keep RCON private and complete [verification and player admission](docs/verification.md) separately.

## Customize the city

Before deployment, ask Codex to adapt [examples/city.json](examples/city.json). For example, paste this into chat.

```text
Use $mc-server to create my-city.json from examples/city.json.
Make a 512 × 512 town with a river, roads, houses and a market.
Keep the protected chunks and set backups to every 12 hours.
Preview with --dry-run only. Do not install or start a server.
```

Use `my-city.json` in **both** the preview and deploy commands. Check for skipped structures before approving.

| Setting | Allowed values |
| --- | --- |
| `size` | Side length in blocks, 128 to 4,096 in multiples of 32 |
| `seed` | Signed 64-bit integer for repeatable terrain |
| `features` | Any subset of `mountains`, `river`, `roads`, `houses`, `market` and `castle` |
| `protected_chunks` | Boxes `[x0, z0, x1, z1]` in chunks. Include the start and exclude the end. |
| `backup_hours` | 1 to 168 hours, default 24 |

## Operate the server

Use `deploy` for the first build. After an intentional stop, use `start`. The [supervisor](docs/maintenance.md) checks health every minute, limits crash restarts to three per hour and schedules backups when the server is healthy and empty. Block repairs require separate `watch` approval.

| Task | Operator command |
| --- | --- |
| Stop or start the server | `python -B -m mcagent stop` or `python -B -m mcagent start` |
| Stop or start monitoring | `python -B -m mcagent daemon stop` or `python -B -m mcagent daemon` |
| Back up an empty server | `python -B -m mcagent backup` |
| Restore a backup after stopping the server | `python -B -m mcagent restore BACKUP_ID` |

Use the `backup` ID from `status` to restore the latest recovery point. Reconcile any active repair watch and run `python -B -m mcagent unwatch` before restoring. You can close Codex while monitoring continues. After a host reboot, start the server and supervisor again. See [installation and generation](docs/server-provisioning.md) for separate stages and recovery after interrupted generation.

## Existing servers

Use `python -B -m mcagent demo` to rehearse the [two-post example](examples/live/) in memory. For a surveyed placement, substitute the actual identifiers, coordinates and support block.

```sh
python -B -m mcagent draft ../lamp-job --server harbor --world old-town --revision survey-0042 --at 24 67 -30 --support stone_bricks --block lantern
python -B -m mcagent preview ../lamp-job
```

Follow the [operator guide](docs/controller.md) to apply a reviewed job with `python -B -m mcagent run`. The controller checks supports and empty space, journals each placement and reads the blocks back over RCON.

## Check a plan

The [riverfront example](examples/sample-city-config.json) is a plan v1 schedule for coordinating work. Use the plan checker for this file. Only city specifications such as [city.json](examples/city.json) go to `deploy`.

```sh
python -B tools/check_plan.py
python -B -m unittest discover -s tests
```

The checker orders the quay, parallel market and lamp tasks, then a route review. The [release record](examples/release-record.json) stays on hold until there is runtime evidence. The automated tests use simulated blocks and server responses.

## Operator guide

| Work | Reference |
| --- | --- |
| Apply an isolated placement | [Controller and recovery](docs/controller.md) · [Job](examples/live/plan.json) · [Typed steps](examples/live/steps.json) |
| Define authority and release stages | [Architecture](docs/architecture.md) · [Provisioning](docs/server-provisioning.md) |
| Delegate work to Codex | [Agent roles](docs/agent-swarm.md) · [Role prompts](examples/sample-agent-roles.md) · [Repository instructions](AGENTS.md) |
| Describe and schedule a change | [Plan v1](docs/plan-format.md) · [JSON Schema](schemas/plan.schema.json) · [Claims, leases and retries](docs/coordination.md) |
| Generate or edit a map | [Offline passes](docs/external-generation.md) · [Structure catalog](docs/schematic-library.md) · [Live editing](docs/live-editing.md) · [Tool selection](docs/tools-and-libraries.md) |
| Admit players | [Verification and release](docs/verification.md) · [Backups and rollback](docs/safety-and-best-practices.md) |
| Keep the service healthy | [Maintenance](docs/maintenance.md) · [Capacity](docs/hardware-considerations.md) · [Incident decisions](docs/troubleshooting.md) |
| Add a profile or adapter | [Extension checklist](docs/extending.md) |

## License

Independent community project. Unofficial Minecraft tooling with no endorsement by or affiliation with Mojang, Microsoft or OpenAI.

[MIT](LICENSE). The license covers this project's contributions. Minecraft software and third-party maps, plugins and assets retain their own terms. See the [Minecraft EULA](https://www.minecraft.net/en-us/eula) and [usage guidelines](https://www.minecraft.net/en-us/usage-guidelines).
