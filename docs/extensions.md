# Automatic setup for external servers

Choose a [design](https://protocol314.github.io/MC-Agent-Server/?lang=en#scenarios) or [map](https://protocol314.github.io/MC-Agent-Server/?lang=en#example) and look for **Automatic setup**. The 24 scenario maps each have a separate install option. The other 12 use the [managed Vanilla workflow](server-provisioning.md). Everything on the web page runs locally. It shows the chosen distribution, required components, supported game versions and a command to review the saved JSON.

## Preview and install

Run from the clone with the [check dependencies](../requirements-check.txt) installed. Use a private OS account with a short, private path outside the checkout and `~/.mcagent`. The parent must already exist. The destination must be new. Keep inputs, reports and the installation private.

```sh
python -B -m mcagent extensions
python -B -m mcagent extensions guardian_raid
python -B -m mcagent extension-install examples/guardian_raid.json ../raid-server --version 26.3 --dry-run
python -B -m mcagent extension-install examples/market_district.json ../market-server --version 1.20.1 --dry-run
python -B -m mcagent extension-install examples/designs/build_hub.review.json ../hub-network --version 26.3 --port 25565 --dry-run
```

- A format 2 scenario map keeps the seed, difficulty, area and protection settings. An exported operations design supplies the three validated controls and game version. The installer derives a fresh map with the usual defaults, including seed 42. A design cannot provide commands, URLs, credentials or permissions. Journal entries have no effect.
- The offline preview uses the exact file version unless you explicitly choose `--version`. It writes nothing and starts no process. **1.20.1 and 26.3** have pinned sets for all 24 scenarios. Across 27 versions the current lock has 355 stable combinations, 84 combinations with a preview server build and 209 blocked combinations. The version matrix checks artifact availability. Custom geometry, platform and free disk can impose additional limits.
- A blocked preview exits with code 2. Check `blockers` and `available_versions`. A missing component blocks the entire set. Pre-release Paper builds require `--allow-preview` in both commands. Use these only in isolated trials. For example, the pinned 26.4.1 Paper build is beta. Fabric has its own release coverage. The boss packs require a matching AdventureZ release.
- Review server and project pins, hashes, plugin settings, `scope_per_server`, `routes`, `process_budget` and `free_required_mb`. Reserve extra disk for exploration and data growth. Check actual RAM and port availability. A game process uses a 512 MiB initial heap and up to 4 GiB, a proxy 256 MiB and up to 1 GiB. Total heap excludes native memory, the OS and the client.
- Verify publisher, terms, licenses and trust before installation. Third-party code runs with the operator's OS permissions. Run without administrator privileges. Only the operator should run the following steps in a private terminal. Substitute the exact `extension_sha256` from the preview for this same command. Never reuse a design, Vanilla, modpack or board approval.

```sh
python -B -m mcagent extension-install examples/guardian_raid.json ../raid-server --version 26.3 --approve EXTENSION_SHA256
python -B -m mcagent extension-check ../raid-server --expect INSTALLATION_SHA256
```

Keep the returned `installation_sha256` separately and use it in the second command **before editing anything, accepting the EULA or starting the server**. The check covers the complete pristine tree and its receipt. A missing, extra, linked or changed file fails verification. The receipt is local and unsigned. Its fingerprint must come from the original installation result. After the first change, use a new baseline and a tested backup procedure.

The installer rechecks the input, destination, version, component pins, runtime, launch templates, configuration and map scope. It prepares a private sibling directory and publishes it after validation. If interrupted, inspect the destination and any leftover private staging directory before retrying. Never merge this output into an existing world. The controller for managed Vanilla servers does not operate this directory.

## What each design installs

Paper uses the built-in server plugin loader. Every recipe starts from the same [gameplay map](vanilla-scenarios.md), including the protected chunk exclusions. Natural terrain is left to the game. Custom flat sites use the version-specific region format. New installations include a matching data pack. A private game session must confirm chunk loading, the map and the plugin or mod behavior.

| Design | Installed integration | What to try privately |
| --- | --- | --- |
| `fishing_isles` | EssentialsX | Sell cod, salmon, pufferfish and tropical fish with `/sell hand`. Check trading signs. |
| `frontier` | GriefPrevention | Use the starting golden shovel to claim land. Check the border and the origin resistance area. |
| `trade_route` | EssentialsX | Complete the last marker for an emerald worth 50. Revisit it after reconnecting. |
| `canal_puzzle` | WorldEdit and WorldGuard | Check the site-sized region against edits, TNT and creeper explosions. The key sequence stays in the data pack. |
| `guardian_raid` | Fabric and AdventureZ | Fight one golem per arena in the last wave. Game 1.20 uses the earlier stone golem ID. |
| `growing_farm` | EssentialsX, VaultUnlocked and GriefPrevention | Sell crops and use `/buyclaimblocks` at one unit per block. |
| `seasonal_ranch` | Fabric and Animal Feeding Trough | Place the starter trough and use the rotating supplies. Fabric Seasons is added where pinned. |
| `drop_course` | GrimAC and a local scoreboard | Compare the highest number of completed landings. Check for false alerts. |
| `parkour_chain` | GrimAC and a local scoreboard | Compare remaining seconds at the finish. Test resets and reconnects. |
| `solo_sky` | GriefPrevention | Claim a starter island. The game server has one player slot. |
| `coop_isles` | GriefPrevention | Mark an island with the shovel and grant trust to a teammate. Check revocation. |
| `tiered_isle` | Fabric and Tech Reborn | Plant rubber and collect tin ingots at island checkpoints. |
| `commons` | GriefPrevention | Claim a plot and test building and container access separately. |
| `town_alliance` | GriefPrevention | Subdivide a district claim and check access after membership changes. |
| `market_district` | EssentialsX, VaultUnlocked and QuickShop-Hikari | Start with 100 units, set up a chest shop and check the per-player limit from `shops`. |
| `resource_cycle` | Veinminer | Try connected ore with a suitable pickaxe in the featured field. |
| `layer_mine` | Veinminer | Check the generated layers. The maximum chain is twice the ore setting, capped at 100. |
| `growth_quarry` | Fabric and Tech Reborn | Use a rubber sapling and earn tin at stone quotas once per tier per cycle. |
| `capture` | EssentialsX | A positive top score awards participating winners one emerald each, worth 10. Ties count. |
| `closing_ring` | GrimAC | Check movement alerts as the safe zone contracts. |
| `coop_defense` | Fabric and AdventureZ | Fight the Blaze Guardian during the final timed wave. Test the timeout cleanup. |
| `build_hub` | Velocity and Paper | Move between `home` and independent `resource2`, `resource3` and subsequent servers. |
| `adventure_region` | Velocity and Paper | Visit `expedition2` and subsequent servers. Progress is local to each. |
| `season_network` | Velocity and Paper | Travel to `camp2` and subsequent servers. Check ordered fallback with one backend stopped. |

## First private session

1. Inspect `map.json`, `design.review.json`, `runtime.json`, the generated scripts and settings. Preserve these identities for an [operations review](operations.md). Prepare an isolated, firewalled test host. The installer uses loopback, allowlists, disabled RCON and disabled query. Keep the directories private. Some runtimes, launchers and plugins can fetch additional libraries at install or first boot. Review their network access, local logs, storage and telemetry settings.
2. The installer leaves all processes stopped. Review the [Minecraft EULA](https://www.minecraft.net/en-us/eula) yourself. Only if you agree, set `eula=true` in each game server's `eula.txt`. Start each game from its own directory with `.\start.cmd` on Windows or `./start.sh` on Unix. Use `server/` for a single game. On a network start the named Paper backends first, then `proxy/`. Keep the parent layout intact for the private Java paths.
3. Check the local consoles and bind addresses. Verify the intended server version, plugins or loader, active data pack, seed, difficulty, world border where applicable and each protected area. Allow only designated test accounts through each game server's console. Use `/trigger mc_hint` in the Overworld. On a proxy network connect through the proxy port only.
4. Exercise the table's checks with non-operator test accounts. Check disconnects, simultaneous events and restart behavior. Record evidence separately. Keep logs, account data, secrets and raw reports out of chat, Git and the public site. Restrict access and limit retention.
5. Stop all writers and back up the entire deployment as a consistent set, including every world, balance, shop, claim, mod, access list and forwarding setting. Test a private restore before admitting players. The requested `backup_hours` remains in the map. This installer does not schedule backups, supervise processes, wipe data, open firewall ports or migrate live servers.

### Paper

The installer downloads a matching [Paper build](https://docs.papermc.io/paper/getting-started/) and checks plugin descriptors, entry class Java requirements and selected configuration resources. The economy uses [EssentialsX](https://essentialsx.net/wiki/modules) with fixed prices, a zero credit floor and local balances. Test `/balance`, `/worth`, `/sell hand` and `/pay`. [QuickShop-Hikari](https://modrinth.com/plugin/quickshop-hikari) uses VaultUnlocked and local storage. The preset's stalls indicate space. The plugin limit applies to each player. Players create and stock their own shops.

[Claims](https://docs.griefprevention.com/configuration/) require player selection. The shovel and starting allowance do not assign owners or synchronize with the resident roster. [WorldGuard](https://worldguard.enginehub.org/en/latest/regions/storage/) receives the puzzle site as an inclusive cuboid. [GrimAC](https://modrinth.com/plugin/grimac) keeps its version's movement checks with updates, Discord and database storage disabled in its templates. [Veinminer](https://github.com/MiraculixxT/Veinminer) uses the same ore-based chain limit in both mines. NPC shops, custom species, global ranking, queue services, machine recovery and automatic territory enforcement across other servers remain separate features.

### Fabric

A deterministic `client.mrpack` references the exact Modrinth releases. Use it in a compatible launcher for clients. It contains a manifest only. The private `pack/` holds an untouched loader installation. The game in `server/` receives checked copies of libraries, mods and launch files, plus the world and data pack. Run `python -B -m mcagent modpack-verify ../raid-server/pack --dry-run` for a separate [loader boot review](modpacks.md#test-startup-on-a-copy) and inspect private startup logs with `modpack-log`. The disposable probe covers the pack. Test the configured map separately for mixin failures, missing registry entries, block changes and gameplay.

[AdventureZ](https://modrinth.com/mod/adventurez) bosses replace the last wave. A failed summon retries. Clearance tests for the absence of the tagged enemy within 42 blocks of the arena center. Despawns and escapes can affect this test. No financial payout relies on a kill claim. [Tech Reborn](https://modrinth.com/mod/techreborn) must supply its embedded RebornCore. [Animal Feeding Trough](https://modrinth.com/mod/animal_feeding_trough) and [Fabric Seasons](https://modrinth.com/mod/fabric-seasons) use their own mechanics. The pack's feed cycle is independent of a climate mod's calendar.

### Velocity

`worlds` counts all game servers including `home`. The proxy listens on the base port and routes to consecutive loopback ports. It authenticates connections with [modern forwarding](https://docs.papermc.io/velocity/player-information-forwarding/). Only the isolated backends have `online-mode=false`. Never expose their ports. Protect `proxy/forwarding.secret` and each backend's `config/paper-global.yml`. A new installation generates fresh forwarding material. Follow [Velocity security guidance](https://docs.papermc.io/velocity/security/) and confirm direct connections are refused.

Each backend gets its own copy of the map and independent saves. Use [`/server`](https://docs.papermc.io/velocity/built-in-commands/) to select a named destination. Gold gates display a transfer command. `/trigger mc_go` remains local. Test fallback, allowlists and reconnects. Player inventories, progression and economies remain independent. This topology does not create party-specific instances, transfer possessions or schedule seasonal replacements.

## Maintaining the lock

The [recipes](../mcagent/extensions/recipes.json) reference only [pinned releases](../mcagent/extensions/versions.json). PaperMC uses a content-addressed URL, file size and SHA-256. Modrinth downloads use approved CDN paths, file size, SHA-512 and SHA-1. The private Temurin runtime and Fabric installer use the existing runtime pins. Publisher metadata and file identity alone cannot establish runtime compatibility.

Run `python -B tools/check_extensions.py` offline. Add `--online` to compare the lock to [PaperMC Fill](https://docs.papermc.io/misc/downloads-service/), [Modrinth](https://docs.modrinth.com/api/operations/getprojectversions/) and [Fabric Meta](https://meta.fabricmc.net/). The tool reads public metadata only. It never changes the lock. Review dependency declarations, plugin APIs, registry names and configuration keys before manually updating any pin. Regenerate the web catalog with `python -B tools/build_catalog.py` and rerun tests.
