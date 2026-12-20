# MC Agent Server

[![GitHub last commit](https://img.shields.io/github/last-commit/Protocol314/MC-Agent-Server?logo=github&color=2563eb)](https://github.com/Protocol314/MC-Agent-Server/commits/main/)
[![GitHub stars](https://img.shields.io/github/stars/Protocol314/MC-Agent-Server?style=flat&logo=github&color=b45309)](https://github.com/Protocol314/MC-Agent-Server/stargazers)
[![MIT license](https://img.shields.io/github/license/Protocol314/MC-Agent-Server?color=0f766e)](LICENSE)
[![Minecraft Java Edition](https://img.shields.io/badge/Minecraft-Java_26.4.1-15803d)](docs/server-provisioning.md#managed-versions)
[![Six Codex agent roles](https://img.shields.io/badge/Codex-6_roles-0369a1)](docs/agent-swarm.md)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)](#quick-start)

[**Server types**](#server-types) · [Quick start](#quick-start) · [Homepage](https://protocol314.github.io/MC-Agent-Server/) · [한국어로 시작하기](https://protocol314.github.io/MC-Agent-Server/?lang=ko#server-types) · [한국어 운영 안내](docs/quickstart-ko.md)

**Plan and manage Minecraft Java servers with Codex.** Six project agents help you design cities and villages, protect player builds on survival servers and plan quest routes for RPG worlds. For a new private Vanilla server, one approved command handles installation, map generation, monitoring and scheduled backups.

## Server types

| Server | Example | What you can check offline |
| --- | --- | --- |
| City | [River city](examples/city.json) | Preview a 1,024 × 1,024 map with roads, housing, a market and a castle. |
| Village | [Market village](examples/village.json) | Preview a 128 × 128 map with roads, houses and a market around a protected center. |
| Survival | [Trail lighting](examples/survival-plan.json) | Review a plan for two lights that leaves player bases, storage and portals untouched. |
| Quests and RPG | [Ruins expedition](examples/quest-plan.json) | Review a plan for three waypoints and a return route for ordinary players. |

The city and village files describe **new Vanilla maps**. The survival and quest files are **plans only**. The checker validates scope, budgets and task order. NPCs, quest progression and rewards require separate setup. See [server profiles](docs/server-types.md) for mining, resource worlds and hybrid servers.

The map examples target **Java Edition 26.4.1** with Java 25. Choose from [27 managed Vanilla releases](docs/server-provisioning.md#managed-versions) covering **1.19.4 through 1.21.11** and **26.1 through 26.4.1**. Tests cover simulated replies and in-memory chunk generation. Verify a private deployment before admitting players. Existing worlds stay on their original version. For an existing modpack, start with [offline pack inspection](docs/server-provisioning.md#existing-multiplayer-modpacks).

![MC Agent Server across a mountain valley where agents turn binary terrain into grass, cliffs and rivers.](assets/og.jpg)

## Quick start

Use **Git**, **Python 3.11+** with pip and a local **Codex** client. This walkthrough uses the city as one example. For the village, use `examples/village.json` throughout and review its own `city_sha256`. Steps 1-3 run without downloading Minecraft, creating a world or connecting to a server. For an existing world, see [block placements](#existing-servers).

### 1. Clone the repository

Start in a terminal. For the remaining steps, stay in the `MC-Agent-Server` folder using the same Python environment.

```sh
git clone https://github.com/Protocol314/MC-Agent-Server.git
cd MC-Agent-Server
python -m pip install -r requirements-check.txt
```

For survival or quests, skip to [Check a plan](#check-a-plan) after this step.

### 2. Open the folder in Codex

Open `MC-Agent-Server` as a local project. Review [AGENTS.md](AGENTS.md), the [mc-server skill](.agents/skills/mc-server/SKILL.md) and the [six roles in .codex/agents](.codex/agents/) before trusting the project. Codex loads them directly from the clone.

Paste this into **Codex chat**.

```text
Review examples/city.json with $mc-server and all six project agents.
Use only --dry-run checks. Report city_sha256, planned and protected chunks,
available resources and any blockers. Do not install or start a server.
```

The skill reviews the supplied file without changing it and stops after reporting the design and any blockers. Keep passwords, operator approvals and server files out of chat.

### 3. Preview on the server host

Run the preview on the machine that will host the server, using the operator account.

```sh
python -B -m mcagent deploy examples/city.json --dry-run
```

Expect `"dry_run":true` and **4** protected central chunks. The city has **4,092** chunks to generate across **4** regions. The village has **60** chunks to generate.

| Preview field | What to check |
| --- | --- |
| `blockers` | Resolve any issues and repeat the preview until the list is empty (`[]`). |
| `version`, `java` and `java_source` | Confirm the release and its Java minimum. Use 17 for 1.19.4 through 1.20.4, 21 for 1.20.5 through 1.21.11 and 25 for 26.1 through 26.4.1. `system` uses local Java. `temurin` means the installer can fetch a pinned runtime. If the value is `null`, set `JAVA_HOME` to a compatible Java installation. |
| `capacity` | At least 4 GiB free disk and 2 GiB available RAM. Leave extra space for world copies and backups. |
| `districts` and `city_sha256` | Check for omitted features. Compare the 64-character hash with the one Codex returned. [Editing the map](#customize-the-map) requires a fresh preview. |

To preview an older Vanilla target without editing the example, run `python -B -m mcagent deploy examples/city.json --version 26.3 --dry-run`. You can substitute an exact release such as `26.1.2`, `26.2` or `1.20.1`. The override changes the reviewed hash. Repeat the same `--version` in step 4 and when resuming.

The default ports are `25565` for the game and `25575` for RCON. If either is busy, choose two distinct free ports and pass the same `--port` and `--rcon-port` values to both preview and deployment. **Stop here for a preview only.**

### 4. Deploy a new server

In a **private operator terminal** at the repository root, replace `CITY_SHA256` with the reviewed `city_sha256` from step 3. Run this command only after clearing the blockers, approving the design and accepting the [Minecraft EULA](https://www.minecraft.net/en-us/eula).

```sh
python -B -m mcagent deploy examples/city.json --approve CITY_SHA256 --accept-eula
```

The controller verifies the Vanilla download, backs up a new flat world and builds the city on a stopped copy. It checks each region, preserves protected chunks and backs up the verified city before its first start. The supervisor starts after the server confirms the central crossing. Files stay under `~/.mcagent/managed`.

### 5. Check the server and supervisor

Successful deployment returns `"state":"running"`, `"access":"private"` and `"supervisor":true`. Check both processes from the operator terminal.

```sh
python -B -m mcagent status
python -B -m mcagent daemon status
```

- `status` shows `"running":true` and the latest `backup` ID. `No active window.` means no block placement job is open.
- `daemon status` shows `"supervisor":true`. After the first observation, check that `health.healthy` is `true` and no jobs in `queue` are `held`.

By default the server listens on `127.0.0.1:25565` with an empty allowlist. Keep RCON private and complete [verification and player admission](docs/verification.md) separately.

## Customize the map

Before deployment, ask Codex to adapt the [city](examples/city.json) or [village](examples/village.json). For example, paste this into chat.

```text
Use $mc-server to create my-city.json from examples/city.json.
Make a 512 × 512 town with a river, roads, houses and a market.
Keep the protected chunks and set backups to every 12 hours.
Preview with --dry-run only. Do not install or start a server.
```

Use `my-city.json` in **both** the preview and deploy commands. Check for skipped structures before approving.

| Setting | Allowed values |
| --- | --- |
| `minecraft_version` | Exact [supported release](docs/server-provisioning.md#managed-versions) string such as `"1.20.1"`, `"1.21.1"` or `"26.4.1"`. Omitting it preserves the 1.21.7 target and digest of legacy files. |
| `size` | Side length in blocks, 128 to 4,096 in multiples of 32 |
| `seed` | Signed 64-bit integer for repeatable terrain |
| `features` | Any subset of `mountains`, `river`, `roads`, `houses`, `market` and `castle` |
| `protected_chunks` | Boxes `[x0, z0, x1, z1]` in chunks. Include the start and exclude the end. |
| `backup_hours` | 1 to 168 hours, default 24 |

## Operate the server

Use `start` after an intentional stop. The [supervisor](docs/maintenance.md) runs independently of Codex, checks health every minute and limits crash restarts to three per hour. It counts `backup_hours` from the last backup and waits for a healthy, empty server before taking the next one. Block repairs need separate `watch` approval.

| Task | Operator command |
| --- | --- |
| Stop or start the server | `python -B -m mcagent stop` or `python -B -m mcagent start` |
| Stop or start monitoring | `python -B -m mcagent daemon stop` or `python -B -m mcagent daemon` |
| Back up an empty server | `python -B -m mcagent backup` |

After a host reboot, start the server and then the supervisor. If the server is already running but `daemon status` shows `"supervisor":false`, run only `python -B -m mcagent daemon`.

## Recovery

- **Generation interrupted.** Repeat step 4 with the same city file and reviewed hash. The generator rechecks completed regions before continuing. When resuming a 1.21.7 job from the previous example, use the original file without `minecraft_version`.
- **Central crossing check failed.** The controller marks the release `held` and requests shutdown. Confirm it stopped with `status` and investigate the mismatch before restoring the backup taken before startup.
- **Supervisor job held.** Inspect `daemon status` and reconcile the job's effects before running `python -B -m mcagent daemon resume`. This releases the queue hold. Start a stopped supervisor separately.

### Restore a backup

1. Choose the `backup` ID from `status` or another verified recovery point. If a repair watch is active, reconcile it and run `python -B -m mcagent unwatch`.
2. Run `python -B -m mcagent stop`, then `python -B -m mcagent restore BACKUP_ID` with the chosen ID.
3. Restore selects a verified copy and leaves it stopped. New backups preserve the city's protected chunks and backup interval. Check the restored release, then use `start` and confirm both processes as in step 5.

## Existing servers

### Modpack installation and compatibility

Install server mods and configuration from **Modrinth .mrpack** or **CurseForge ZIP** exports into a new folder. Add `--with-runtime` to install a private Java 17, 21 or 25 runtime and the pack's exact **Fabric, Forge, NeoForge or Quilt** server loader. Check existing mods for missing dependencies, incompatible versions, duplicate IDs and declared conflicts.

```sh
python -B -m mcagent modpack-install ../pack.mrpack ../modded-server --with-runtime --dry-run
python -B -m mcagent modpack-check ../server/mods --pack ../pack.mrpack --java 21
python -B -m mcagent modpack-log ../server/logs/latest.log
```

All three examples work offline. See the [installation guide](docs/modpacks.md) for supported files, CurseForge API access and approvals. After installation, operators can [test startup](docs/modpacks.md#test-startup-on-a-copy) with `modpack-verify`. It checks for Mixin failures, a local game listener and clean shutdown on a disposable copy. Running third-party code requires a trusted pack, an isolated host and separate approval. Only the operator can accept the EULA.

### Block placements

Use `python -B -m mcagent demo` to rehearse the [two-post example](examples/live/) in memory. For a surveyed placement, substitute the actual identifiers, coordinates and support block.

```sh
python -B -m mcagent draft ../lamp-job --server harbor --world old-town --revision survey-0042 --at 24 67 -30 --support stone_bricks --block lantern
python -B -m mcagent preview ../lamp-job
```

Follow the [operator guide](docs/controller.md) to apply a reviewed job with `python -B -m mcagent run`. The controller checks supports and empty space, journals each placement and reads the blocks back over RCON.

## Check a plan

Run the checker on a [Plan v1](docs/plan-format.md) file to review the proposed work without server access. The default is the [riverfront example](examples/sample-city-config.json). Pass only map specifications such as [city.json](examples/city.json) and [village.json](examples/village.json) to `deploy`.

```sh
python -B tools/check_plan.py
python -B tools/check_plan.py examples/survival-plan.json
python -B tools/check_plan.py examples/quest-plan.json
python -B -m unittest discover -s tests
```

The riverfront plan schedules the quay, parallel market and lamp tasks, then a route review. The survival and quest plans each schedule a placement followed by independent review. The [release record](examples/release-record.json) stays on hold until there is runtime evidence. The automated tests use simulated blocks and server responses.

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
