# MC Agent Server

[![MC Agent Server v1.0.0](https://img.shields.io/badge/Release-v1.0.0-15803d)](https://github.com/Protocol314/MC-Agent-Server/releases/tag/v1.0.0)
[![GitHub last commit](https://img.shields.io/github/last-commit/Protocol314/MC-Agent-Server?logo=github&color=2563eb)](https://github.com/Protocol314/MC-Agent-Server/commits/main/)
[![GitHub stars](https://img.shields.io/github/stars/Protocol314/MC-Agent-Server?style=flat&logo=github&color=b45309)](https://github.com/Protocol314/MC-Agent-Server/stargazers)
[![MIT license](https://img.shields.io/github/license/Protocol314/MC-Agent-Server?color=0f766e)](LICENSE)
[![Minecraft Java Edition](https://img.shields.io/badge/Minecraft-Java_26.4.1-15803d)](docs/server-provisioning.md#managed-versions)
[![Six Codex agent roles](https://img.shields.io/badge/Codex-6_roles-0369a1)](docs/agent-swarm.md)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)](#quick-start)

[**Server types**](#server-types) · [Quick start](#quick-start) · [Homepage](https://protocol314.github.io/MC-Agent-Server/) · [한국어로 시작하기](https://protocol314.github.io/MC-Agent-Server/?lang=ko#server-types) · [한국어 운영 안내](docs/quickstart-ko.md)

**Design and deploy a Minecraft Java server with Codex.** Choose from 36 maps, including cities, villages, wilderness, quests, islands and multiplayer arenas. Six project agents help you review the design. One approved command sets up a private Vanilla server, prepares the world and starts monitoring and scheduled backups.

## Server types

Run `python -B -m mcagent catalog` to list the local presets and `python -B -m mcagent catalog farmstead` to print one template. The [format 2 guide](docs/map-presets.md) explains the site and capacity checks. Earlier maps keep their original approval digests.

The [map editor](https://protocol314.github.io/MC-Agent-Server/?lang=en#example) offers **36 managed Vanilla maps**. All follow the same review and deployment steps. The [24 gameplay presets](docs/vanilla-scenarios.md) include sky islands, farms, mines, team games and travel within one world. Choose **Open as Vanilla map** in the [operations planner](https://protocol314.github.io/MC-Agent-Server/?lang=en#scenarios) to copy a scenario's settings into a fresh deployment file. For optional economy plugins, modded bosses and proxy routing, [preview an external installation](#external-server-setup).

| Server | Example | What you can check offline |
| --- | --- | --- |
| City | [River city](examples/city.json) | Preview a 1,024 × 1,024 map with roads, housing, a market and a castle. |
| Village | [Market village](examples/village.json) | Preview a 128 × 128 map with roads, houses and a market around a protected center. |
| Survival | [Wilderness survival](examples/survival.json) | Review the seed, natural terrain, Vanilla structures and survival difficulty. |
| Quest | [Ruins expedition](examples/quest.json) | Preview a 256 × 256 adventure map with three lit markers, ruins and Vanilla advancements. |

All 36 examples deploy **new private Vanilla servers**. Use a fresh operator home for each server. For existing worlds, [check a work plan](#check-a-plan) or [review a placement](#block-placements). See [server profiles](docs/server-types.md) for the quest route, resource worlds and hybrid servers.

The map examples target **Java Edition 26.4.1** with Java 25. Choose from [27 managed Vanilla releases](docs/server-provisioning.md#managed-versions) covering **1.19.4 through 1.21.11** and **26.1 through 26.4.1**. Tests cover simulated replies and in-memory chunk generation. Verify a private deployment before admitting players. Existing worlds stay on their original version. For an existing modpack, start with [offline pack inspection](docs/server-provisioning.md#existing-multiplayer-modpacks).

![MC Agent Server across a mountain valley where agents turn binary terrain into grass, cliffs and rivers.](assets/og.jpg)

## Quick start

Use **Git**, **Python 3.11+** with pip and a local **Codex** client. Choose an example above or [customize a map](#customize-the-map). Replace `examples/city.json` with your chosen path in the prompt and commands below. Steps 1-3 run without downloading Minecraft, creating a world or connecting to a server.

### 1. Clone the repository

Start in a terminal. For the remaining steps, stay in the `MC-Agent-Server` folder using the same Python environment.

```sh
git clone https://github.com/Protocol314/MC-Agent-Server.git
cd MC-Agent-Server
python -m pip install -r requirements-check.txt
```

Run `python -B -m mcagent --version` to check the MC Agent Server version. The `--version` option after `deploy`, `install` or `generate` selects the Minecraft release.

### 2. Open the folder in Codex

Open `MC-Agent-Server` as a local project. Review [AGENTS.md](AGENTS.md), the [mc-server skill](.agents/skills/mc-server/SKILL.md) and the [six roles in .codex/agents](.codex/agents/) before trusting the project. Codex loads them directly from the clone.

Paste this into **Codex chat** with your chosen path. If overriding the version, include the same `--version` option you will use in step 3.

```text
Review examples/city.json with $mc-server and all six project agents.
Use only --dry-run checks. Report city_sha256, planned and protected chunks,
available resources and any blockers. Do not install or start a server.
```

The skill reviews the supplied file without changing it and stops after reporting the design and any blockers. Keep passwords, operator approvals and server files out of chat.

### 3. Preview on the server host

On the server host, use the operator account to run the editor's preview command or the line for your chosen example.

```sh
python -B -m mcagent deploy examples/city.json --dry-run
python -B -m mcagent deploy examples/village.json --dry-run
python -B -m mcagent deploy examples/survival.json --dry-run
python -B -m mcagent deploy examples/quest.json --dry-run
```

Expect `"dry_run":true`. The default city, village and quest examples protect four central chunks and generate 4,092, 60 and 252 chunks respectively. Resizing the map changes these generation counts. Survival reports **zero offline chunks** because Vanilla generates its terrain and structures.

| Preview field | What to check |
| --- | --- |
| `blockers` | Resolve any issues and repeat the preview until the list is empty (`[]`). |
| `version`, `java` and `java_source` | Confirm the release and its Java minimum. Use 17 for 1.19.4 through 1.20.4, 21 for 1.20.5 through 1.21.11 and 25 for 26.1 through 26.4.1. `system` uses local Java. `temurin` means the installer can fetch a pinned runtime. If the value is `null`, set `JAVA_HOME` to a compatible Java installation. |
| `capacity` | At least 4 GiB free disk and 2 GiB available RAM. Leave extra space for world copies and backups. |
| `districts`, `server_properties`, `quest_pack` | Check generated features where applicable. For survival and quest, review game mode and difficulty. For quest, check the bundled data pack and its hash. |
| `city_sha256` | All 36 presets use this field. Compare its 64 characters with the hash Codex returned. [Editing the map](#customize-the-map) requires a fresh preview. |

To preview an older Vanilla target without editing the example, run `python -B -m mcagent deploy examples/quest.json --version 26.3 --dry-run` or [choose another file and release](docs/server-provisioning.md#preview-and-deploy). Changing the version changes the reviewed hash. Repeat the same `--version` in step 4 and when resuming.

The default ports are `25565` for the game and `25575` for RCON. If either is busy, choose two distinct free ports and pass the same `--port` and `--rcon-port` values to both preview and deployment. **Stop here for a preview only.**

### 4. Deploy a new server

In a **private operator terminal** at the repository root, use the same file and options as step 3. Replace `--dry-run` with `--approve CITY_SHA256 --accept-eula`, substituting the reviewed `city_sha256` for `CITY_SHA256`. Run only after clearing blockers, approving the design and accepting the [Minecraft EULA](https://www.minecraft.net/en-us/eula).

```sh
python -B -m mcagent deploy examples/city.json --approve CITY_SHA256 --accept-eula
```

The controller verifies the Vanilla download and backs up the new world under `~/.mcagent/managed`. Survival keeps the natural world. For city, village and quest, it builds and verifies a stopped copy of a flat world, backs up the result and checks the central crossing on startup. Quest also checks that the [advancement pack](docs/server-types.md#play-the-quest) is enabled. The 24 scenario maps also check the gameplay pack files and a live tick signal. Frontier uses natural terrain. The other 23 start from a flat candidate.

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

For format 2, the [capacity and recovery guide](docs/generation-trials.md) covers fixed borders, per-region checkpoints, delayed backups and a separate 8,192-square memory experiment. The production side limit stays at 4,096.

Open [Design your map](https://protocol314.github.io/MC-Agent-Server/?lang=en#example). Browse 36 presets by goal. Each keeps a separate in-memory draft, including its Minecraft version, until the page closes. Reset restores only the selected preset. Choose **Import JSON** to reopen a local file under 64 KiB. No upload is needed.

The original four profiles keep their deployment format. Set the seed and backup interval, change survival difficulty, or customize the size and features of flat maps. The original flat templates protect four chunks at the center by default. Review protection before editing. For the [additional maps](docs/map-presets.md#managed-maps), choose rectangular sites, districts, routes and scenario-specific controls. A preset can have a fixed difficulty or require non-peaceful combat.

**Live map preview.** The browser calculates the surface of managed builds from generator rules. Click to zoom. Drag or use arrow keys to pan. Use +, - and Home for zoom and fit. The 16-block grid appears at smaller scales. The inspector shows coordinates, zoom and sample resolution. Choose **Center** to inspect the build inside a larger border.

Overview and detail use at most 512 samples per axis. A large view re-samples on zoom. Shading illustrates the top surface. Interiors, movement and server startup need separate checks. Natural terrain and oversized builds show a plan view. Changes to the version and backup interval do not change the geometry.

Compare changes, then save the JSON under the displayed name in the repository root. Check the exact `--dry-run` command again after every edit. Review the new `city_sha256` before deployment. A file ending in `.review.json` is a design for further editing. The editor withholds deployment commands for these plans and disables export after invalid input. Only the operator may run the approved deployment command.

You can also ask Codex to adapt a file. For example, paste this into chat.

```text
Use $mc-server to create my-city.json from examples/city.json.
Make a 512 × 512 town with a river, roads, houses and a market.
Keep the protected chunks and set backups to every 12 hours.
Preview with --dry-run only. Do not install or start a server.
```

Use `my-city.json` in **both** the preview and deploy commands. Check for skipped structures before approving.

| Setting | Allowed values |
| --- | --- |
| `minecraft_version` | Exact [supported release](docs/server-provisioning.md#managed-versions) string such as `"1.20.1"` or `"26.4.1"`. Required for survival and quest. Legacy city and village files without it keep their 1.21.7 target and digest. |
| `server_type` | Use `"survival"` or `"quest"` for those profiles. Omit for city and village. |
| `seed` | Signed 64-bit integer for repeatable terrain |
| `backup_hours` | 1 to 168 whole hours. Defaults to 24 if omitted. |
| `difficulty` | Survival only. Choose `peaceful`, `easy`, `normal` (default) or `hard`. Quest uses peaceful adventure mode. |
| `size` | City and village start at 128 blocks per side, quest at 256. Maximum 4,096 in multiples of 32. |
| `features` | City and village allow any subset of `mountains`, `river`, `roads`, `houses`, `market` and `castle`, including `[]` for a plain flat map. Quest requires exactly `mountains`, `roads` and `quest_route`. |
| `protected_chunks` | Boxes `[x0, z0, x1, z1]` in chunks. Include the start and exclude the end. Keep the [quest route](docs/server-types.md#play-the-quest) clear. |

Omit `size`, `features` and `protected_chunks` for survival. Use `deploy` directly for both survival and quest so the installer sets up the correct world and game mode.

## External server setup

All 24 operations designs have an optional [external installation](docs/extensions.md). For example, prepare a Paper chest market, a Fabric boss fight or a Velocity hub. **1.20.1 and 26.3** have a pinned set for every design. On **26.4 and 26.4.1** all 24 designs also have a release option. Choose **Installation profile → Fabric · Release** where offered or use `--profile fabric`. This keeps the game version and changes the [components and controls](docs/extensions.md#fabric-release-profiles). Original Paper builds retain their trial status. Release coverage is based on publisher metadata. Test the installed server privately before admission.

New Fabric release installs for `drop_course`, `parkour_chain` and `closing_ring` pair GrimAC with server-side LuckPerms. The [movement profile checks](docs/extensions.md#movement-and-permissions) list inactive adapters separately from warnings. Test normal movement and permissions with a non-operator before opening the server.

```sh
python -B -m mcagent extensions market_district
python -B -m mcagent extension-install examples/market_district.json ../market-server --version 26.3 --dry-run
python -B -m mcagent extension-install examples/guardian_raid.json ../raid-server --version 26.4.1 --profile fabric --dry-run
python -B -m mcagent extension-install examples/designs/build_hub.review.json ../hub-network --version 26.4 --profile fabric --dry-run
```

Review the files, addresses, memory and disk budget. Only the operator can substitute `--approve EXTENSION_SHA256` for `--dry-run` in a private terminal. This fetches the pinned runtime and components, prepares the map and writes local settings and start scripts in a new directory. Verify the pristine files with `extension-check` before editing them. EULA acceptance, first start, allowlisting, testing and backups are separate operator steps.

## Rehearse server operations

Save a design from the [operations planner](https://protocol314.github.io/MC-Agent-Server/?lang=en#scenarios) or start with a sample.

```sh
python -B -m mcagent designs
python -B -m mcagent design-check examples/designs/build_hub.review.json
python -B -m mcagent ops-rehearse examples/designs/build_hub.review.json
python -B -m mcagent ops-rehearse examples/designs/capture.review.json
```

The rehearsal uses synthetic events and in-memory storage. Check plot access, team balance, award replay, failed transfers and resource recovery without launching a game. The [private journal guide](docs/operations.md) covers operator-reviewed records and matching a modpack probe to the exact installed files. Local records cannot modify server permissions, issue rewards, switch worlds or admit players. Only deployment JSON goes into `deploy`. Convert a saved review with `python -B -m mcagent catalog --from-design examples/designs/capture.review.json --output my-match.json` and run `python -B -m mcagent deploy my-match.json --dry-run` to obtain its own approval digest.

## Operate the server

Use `start` after an intentional stop. The [supervisor](docs/maintenance.md) runs independently of Codex, checks health every minute and limits crash restarts to three per hour. It counts `backup_hours` from the last backup and waits for a healthy, empty server before taking the next one. Block repairs need separate `watch` approval.

| Task | Operator command |
| --- | --- |
| Stop or start the server | `python -B -m mcagent stop` or `python -B -m mcagent start` |
| Stop or start monitoring | `python -B -m mcagent daemon stop` or `python -B -m mcagent daemon` |
| Back up an empty server | `python -B -m mcagent backup` |

After a host reboot, start the server and then the supervisor. If the server is already running but `daemon status` shows `"supervisor":false`, run only `python -B -m mcagent daemon`.

## Recovery

- **Generation interrupted.** Repeat step 4 with the same file, version, options and reviewed hash. The generator rechecks completed regions before continuing. When resuming a 1.21.7 job from the previous example, use the original file without `minecraft_version`.
- **Central crossing check failed.** The controller marks the release `held` and requests shutdown. Confirm it stopped with `status` and investigate the mismatch before restoring the backup taken before startup.
- **Supervisor job held.** Inspect `daemon status` and reconcile the job's effects before running `python -B -m mcagent daemon resume`. This releases the queue hold. Start a stopped supervisor separately.

### Restore a backup

1. Choose the `backup` ID from `status` or a verified backup matching the installed version and profile. **Quest requires a backup of the generated map with its data pack.** The empty flat baseline is ineligible. If a repair watch is active, reconcile it and run `python -B -m mcagent unwatch`.
2. Run `python -B -m mcagent stop`, then `python -B -m mcagent restore BACKUP_ID` with the chosen ID.
3. Restore selects a verified copy and leaves it stopped. New backups preserve the profile settings, backup interval and any protected chunks. Check the restored release, then use `start` and confirm both processes as in step 5.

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

Run the checker on a [Plan v1](docs/plan-format.md) file to review scope, budgets and task order without server access. The default is the [riverfront example](examples/sample-city-config.json). The [trail lighting](examples/survival-plan.json) and [route marking](examples/quest-plan.json) plans are for review only. For a new server, pass a [deployment example](#server-types) to `deploy`.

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
