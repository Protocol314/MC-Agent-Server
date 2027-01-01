# Provision a Java Edition server

Choose one of [36 managed deployment files](map-presets.md), including [24 playable scenarios](vanilla-scenarios.md). Use one fresh operator home per new Vanilla server. The controller manages one instance under `~/.mcagent/managed`. Changing ports alone cannot switch its world, profile or release. Keep the directory private and RCON firewalled.

For an economy, Fabric boss or multiple Velocity destinations use [external installation](extensions.md). Its separate destination, component choices, ports and approval do not modify the managed home. The managed version table below applies to Vanilla. Run `python -B -m mcagent extensions SCENARIO` to see the exact external subset.

## Preview and deploy

Choose one of these offline previews. The first two use the versions in the files. The last two demonstrate exact [version overrides](#managed-versions).

```sh
python -B -m mcagent deploy examples/city.json --dry-run
python -B -m mcagent deploy examples/village.json --dry-run
python -B -m mcagent deploy examples/survival.json --version 1.20.1 --dry-run
python -B -m mcagent deploy examples/quest.json --version 26.3 --dry-run
```

Check `version`, `java_source`, `capacity`, the planned world and `city_sha256`. Review `server_properties`, `gameplay`, `geometry_sha256` and `quest_pack` where present. Clear all `blockers` and repeat the preview after any changes. The preview downloads nothing, creates no world and provides no runtime evidence.

Only after approving the design and accepting the [Minecraft EULA](https://www.minecraft.net/en-us/eula), run the matching command in a **private operator terminal**. Replace `CITY_SHA256` with that preview's 64-character `city_sha256`. Preserve the exact path, version and port options. For example, choose the line matching one of the last two previews.

```sh
python -B -m mcagent deploy examples/survival.json --version 1.20.1 --approve CITY_SHA256 --accept-eula
python -B -m mcagent deploy examples/quest.json --version 26.3 --approve CITY_SHA256 --accept-eula
```

Deployment verifies the Vanilla download, uses compatible Java or downloads a pinned Temurin JRE, and backs up the initial world. The server listens on loopback. The controller starts the supervisor after private startup checks.

- **Survival** uses normal Vanilla terrain and structures. The controller checks the saved seed and generator and keeps this world. There is no offline region generation. Use `deploy` directly.
- **City, village and quest** use a stopped copy of a fresh flat world. The controller verifies each generated region, preserves protected chunks and backs up the candidate before checking the central crossing at startup. To resume interrupted generation, repeat the reviewed deployment with the same file and options.
- **Quest** needs `deploy` from the start to configure peaceful adventure mode. It stages a [Vanilla advancement pack](server-types.md#play-the-quest) for the selected version, verifies its files and checks that the pack is enabled. Test player progression separately.
- **Scenario maps** stage a release-specific data pack on a stopped candidate, or on the initial natural world for Frontier. Check the pack inventory and the tick signal after launch. Observe the [gameplay checks](vanilla-scenarios.md#review-and-recovery) independently.

For **city or village** only, the operator can split setup into `install --version 26.4.1 --accept-eula --seed 42`, `generate examples/city.json --approve CITY_SHA256`, `start` and `daemon` with the same CLI prefix. Match the approved file, seed and version. Generation requires a stopped, unused matching installation.

Run `backup` with no players present. To [restore a backup](../README.md#restore-a-backup), reconcile and revoke any watch, then use `stop` and `restore BACKUP_ID`. Restore requires the same release version and profile. **For quest, choose a generated backup with the data pack.** The initial empty flat world is ineligible. Restore leaves the new copy stopped and preserves the previous release.

## Managed versions

The [Mojang release manifest](https://piston-meta.mojang.com/mc/game/version_manifest_v2.json) lists these stable releases from [1.19.4](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-19-4) through [26.4.1](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-4-1) as of 2026-12-20. Each managed target has a fixed [server URL, SHA-256, Java minimum, protocol and DataVersion](../mcagent/versions.py). The protocol is a reference for matching clients. Even releases with the same protocol can have different save formats. The controller does not implement a game client.

| Java Edition | Java minimum | DataVersion | Protocol | Managed Vanilla profiles |
| --- | --- | --- | --- | --- |
| 1.19.4 | 17 | 3337 | 762 | Game time health check |
| 1.20 | 17 | 3463 | 763 | Game time health check |
| 1.20.1 | 17 | 3465 | 763 | Game time health check |
| 1.20.2 | 17 | 3578 | 764 | Game time health check |
| 1.20.3 | 17 | 3698 | 765 | Tick health check |
| 1.20.4 | 17 | 3700 | 765 | Tick health check |
| 1.20.5 | 21 | 3837 | 766 | Tick health check |
| 1.20.6 | 21 | 3839 | 766 | Tick health check |
| 1.21 | 21 | 3953 | 767 | Tick health check |
| 1.21.1 | 21 | 3955 | 767 | Tick health check |
| 1.21.2 | 21 | 4080 | 768 | Tick health check |
| 1.21.3 | 21 | 4082 | 768 | Tick health check |
| 1.21.4 | 21 | 4189 | 769 | Tick health check |
| 1.21.5 | 21 | 4325 | 770 | Tick health check |
| 1.21.6 | 21 | 4435 | 771 | Tick health check |
| 1.21.7 | 21 | 4438 | 772 | Default for versionless city and village files |
| 1.21.8 | 21 | 4440 | 772 | Tick health check |
| 1.21.9 | 21 | 4554 | 773 | Tick health check |
| 1.21.10 | 21 | 4556 | 773 | Tick health check |
| 1.21.11 | 21 | 4671 | 774 | Tick health check |
| [26.1](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-1) | 25 | 4786 | 775 | Tick health check |
| 26.1.1 | 25 | 4788 | 775 | Tick health check |
| 26.1.2 | 25 | 4790 | 775 | Tick health check |
| [26.2](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-2) | 25 | 4903 | 776 | Tick health check |
| [26.3](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-3) | 25 | 5023 | 777 | Tick health check |
| [26.4](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-4) | 25 | 5136 | 778 | Explicit profile |
| [26.4.1](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-4-1) | 25 | 5141 | 779 | New example and standalone install default |

All 36 presets support these 27 versions. Set `"minecraft_version": "1.20.1"` or another exact release in the JSON. Survival and quest require this field. The optional `--version` on `deploy` and `generate` overrides the field for that invocation without changing the file. The effective version participates in `city_sha256`. Review again after any change. Use the same version for installation, generation and deployment. Moving tags such as `latest`, snapshots, other releases and third-party distributions are rejected.

```sh
python -B -m mcagent install --version 1.20.1 --dry-run
python -B -m mcagent deploy examples/city.json --version 1.20.1 --dry-run
python -B -m mcagent deploy examples/city.json --version 1.21.1 --dry-run
python -B -m mcagent deploy examples/village.json --version 26.1.2 --dry-run
python -B -m mcagent deploy examples/city.json --version 26.2 --dry-run
python -B -m mcagent deploy examples/city.json --version 26.3 --dry-run
```

- The controller requires `execute if loaded`, introduced in [1.19.4](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-19-4). The guard remains mandatory for placements. Earlier releases are outside the managed and live placement profiles.
- Java 21 became mandatory in [1.20.5](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-20-5) and Java 25 in [26.1](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-1). Private runtime downloads use [Temurin 17](https://github.com/adoptium/temurin17-binaries/releases/tag/jdk-17.0.21.1%2B2), [21](https://github.com/adoptium/temurin21-binaries/releases/tag/jdk-21.0.13.1%2B2) or [25](https://github.com/adoptium/temurin25-binaries/releases/tag/jdk-25.0.5.1%2B2). Alpine Linux ARM64 has no pinned Java 17 archive. Set `JAVA_HOME` to a compatible local runtime there.
- World storage changed in 26.1. Block state keys changed in 26.3, followed by a separate biome palette in 26.4. The [chunk formats](external-generation.md) depend on the exact target.
- Before [1.20.3](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-20-3) the supervisor estimates TPS from game time. [Maintenance](maintenance.md) describes the limits. The installer disables empty-server pausing starting with [1.21.2](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21-2).

Old city and village files without this field still target 1.21.7 and retain their original digests. Keep the original specification to resume generation. For an interrupted legacy standalone installation, pass `--version 1.21.7`. Unversioned release and backup records belong to 1.21.7. Startup checks the saved DataVersion. There is no in-place upgrade or downgrade. Use a separate operator home for a new version.

**Evidence boundary.** Offline tests cover the [installer](../tests/test_installer.py), [metadata](../tests/test_survey.py), [chunk codec](../tests/test_chunks.py), [quest terrain](../tests/test_quest_terrain.py), [advancement files](../tests/test_questpack.py), [command replies](../tests/test_replies.py) and [release guards](../tests/test_versions.py). They use synthetic inputs. An operator still needs to verify startup, English RCON replies, terrain, gameplay, restart and restore on an isolated instance before [release](verification.md).

[Permanent spawn chunks were removed in 1.21.9](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21-9). For the first crossing check on supported versions from 1.21.9 onward, the controller may temporarily force-load Overworld chunk (0, 0) while the server is empty. It removes only a load it confirmed adding. A failed check holds the candidate. After an ambiguous reply, reconcile the load at (0, 0) before recovery.

## Existing multiplayer modpacks

Use [modpack installation and compatibility checks](modpacks.md) to download and verify server mods, apply supported overrides and check individual mod dependencies. Add `--with-runtime` to install a private Temurin runtime and the exact server loader. Operators can test a fresh copy with `modpack-verify` or analyze an existing log with `modpack-log`. For a metadata-only inspection use the offline commands below. Keep the archive outside the checkout.

```sh
python -B -m mcagent modpack ../pack.zip
python -B -m mcagent modpack ../pack.mrpack
```

The command reads one root [CurseForge manifest.json](https://support.curseforge.com/support/solutions/articles/9000198500-exporting-a-modpack-for-curseforge-project-submission) or [Modrinth modrinth.index.json](https://support.modrinth.com/en/articles/8802351-modrinth-modpack-format-mrpack) without extracting files, following download links or running mods. It accepts v1 metadata with one exact Forge, NeoForge, Fabric or Quilt loader. Pass the named JSON directly for archives over 256 MiB. The manifest limit is 4 MiB.

`minecraft_version`, `loader` and `loader_version` describe the pack. `vanilla_profile` and `vanilla_java_minimum` describe only the corresponding Vanilla release. For example, a Forge 1.20.1 pack can report Java 17 as the Vanilla minimum while its own dependencies impose further restrictions. Older packs can still be identified even when the minimum is unknown.

Use the pack's server distribution, matching loader, Java and required server-side mods. Follow the loader's own [server instructions](https://docs.neoforged.net/user/docs/server/). Never point the Vanilla installer or offline writer at a modded save. The [existing-server controller](controller.md) can rehearse Vanilla block proposals offline. Before any live placement, separately verify English command replies, block states, claims, backups and mod side effects on a private copy. A matching version alone cannot establish modded compatibility.

## 1. Resolve the target

| Decision | Record before provisioning |
| --- | --- |
| Ownership and access | Server ID, responsible operator, intended audience, authorized maintenance windows, release and restore policy |
| Distribution | Vanilla or Paper, exact Minecraft version, distribution build, trusted source, digest and Java vendor, major, patch and architecture |
| World | Fresh or imported, level name, seed reference, generator settings, data packs, dimension keys, expected terrain limits and spawn |
| Extensions | Required and optional plugins or mods, dependencies, config hashes, supported APIs, protocol and client builds |
| Capacity | Storage reserve, JVM memory budget, player cap, concurrent writers, backup location and recovery objectives |

Choose Vanilla for a baseline with standard commands. Choose Paper when the required features rely on compatible server plugins. A Fabric or NeoForge deployment needs a separate loader, mod, registry and client compatibility assessment. Do not copy a Paper plugin inventory into a modpack.

Use [the official dedicated server download](https://www.minecraft.net/en-us/download/server) or [Paper's installation guide](https://docs.papermc.io/paper/getting-started/). For example, Paper lists Java 21 for 1.20 through 1.21.11 and Java 25 for 26.1 onward in its compatibility table. Resolve the requirement for the chosen build each time. A compatible JVM says nothing about world editor or bot support.

For automated Paper acquisition, follow the [downloads service requirements](https://docs.papermc.io/misc/downloads-service/). Identify the client and a contact in its User-Agent, resolve a stable build, verify published integrity data and pin the artifact. Missing builds or mismatched hashes stop preparation. Never resolve a moving release tag at every restart.

## 2. Prepare the runtime outside the checkout

- Allocate a dedicated unprivileged service account. Give the controller a fixed working directory per instance, a read-only artifact store, separate candidate and active paths, and restricted backup and secret storage. Resolve paths against the inventory and reject aliases that point at an active save.
- Record the exact Java executable, JVM flags, JAR path, working directory and service identity. Configure orderly shutdown, a bounded startup deadline and restart backoff. A maintenance hold must suppress automatic restarts.
- Have the operator review [Minecraft's EULA](https://www.minecraft.net/en-us/eula) and [usage guidelines](https://www.minecraft.net/en-us/usage-guidelines) and handle acceptance. Never set acceptance on someone's behalf as a default. Check the rights to third-party maps, assets and plugins separately.
- Start with inbound access closed. For a direct private server, keep authenticated logins, restrict admission to the allowlist, and keep optional control services disabled. A proxy topology needs its own trusted forwarding design. Never weaken authentication to accommodate bots.

Example settings for a direct, restricted deployment, subject to the selected build's [properties reference](https://docs.papermc.io/paper/reference/server-properties/). Omit unsupported keys and keep credentials out of version control.

```properties
level-name=harbor
online-mode=true
white-list=true
enforce-whitelist=true
enable-rcon=false
enable-query=false
management-server-enabled=false
```

## 3. Establish a baseline

**New save.** In an authorized deployment, let the selected distribution generate its own configuration and world privately. Set the intended generator, seed and packs before world creation. Confirm the level root, spawn, dimensions, registry and save version. Cleanly stop, verify exit and preserve the first intact baseline.

**Existing save.** Quiesce the source, create a complete recovery set and import into an isolated candidate. Record its actual layout and DataVersion before any conversion. Preserve player identity mappings and plugin databases. Treat a platform switch as a migration even at the same game version. Follow [Paper's migration matrix](https://docs.papermc.io/paper/migration/) for the particular source and target. For example, its 26.1 guidance rules out a direct migration from Spigot or CraftBukkit.

## 4. Hand off to the scheduler

1. Capture a [release record](../examples/release-record.json). The sample has deliberate unknowns. Bind the plan digest to the actual instance, baseline, protection revision and authorized policy before issuing tickets.
2. Complete [offline work](external-generation.md) only on a stopped candidate. Verify it before selecting it for restricted admission.
3. During authorized operation, the controller checks process identity, startup completion, loaded dimension and plugin list, actual protocol, writable storage, known coordinates and access restrictions. A listening port alone is insufficient.
4. Admit only authorized workers until [release checks](verification.md) pass. If readiness times out, hold the candidate and keep ordinary players out. Do not repeat a migration on every restart.
