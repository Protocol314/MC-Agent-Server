# Provision a Java Edition server

Run `python -B -m mcagent deploy examples/city.json --dry-run` for an offline review. The city format uses a signed 64-bit seed, a square side of 128 to 4096 blocks in multiples of 32, [features and protected chunk boxes](../examples/city.json), and a backup interval of 1 to 168 hours. It is separate from plan v1.

After reviewing the digest and accepting the [EULA](https://www.minecraft.net/en-us/eula), the operator can run `python -B -m mcagent deploy examples/city.json --approve CITY_SHA256 --accept-eula` with the actual digest. This provisions a loopback-only Vanilla 1.21.7 instance under `~/.mcagent/managed`, uses a compatible Java or downloads a [pinned Temurin JRE](https://github.com/adoptium/temurin21-binaries/releases), boots and backs up the initial flat world, builds and verifies an isolated candidate, starts it privately and starts the supervisor. Keep RCON firewalled and the directory private.

For separate stages use `install --accept-eula --seed 42`, `generate examples/city.json --approve CITY_SHA256`, `start` and `daemon` with the same CLI prefix. Only a stopped, unused matching baseline is eligible. Repeat the same generation after interruption to resume verified regions. Use `backup` on an empty instance. After `stop`, `restore BACKUP_ID` selects a new verified copy and preserves the previous release.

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
