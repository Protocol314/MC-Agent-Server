# Automatic setup for external servers

Choose a [design](https://protocol314.github.io/MC-Agent-Server/?lang=en#scenarios) or [map](https://protocol314.github.io/MC-Agent-Server/?lang=en#example) and look for **Automatic setup**. The 24 scenario maps each have a separate install option. The other 12 use the [managed Vanilla workflow](server-provisioning.md). Everything on the web page runs locally. It shows the chosen distribution, required components, supported game versions and a command to review the saved JSON.

## Preview and install

Run from the clone with the [check dependencies](../requirements-check.txt) installed. Use a private OS account with a short, private path outside the checkout and `~/.mcagent`. The parent must already exist. The destination must be new. Keep inputs, reports and the installation private.

```sh
python -B -m mcagent extensions
python -B -m mcagent extensions guardian_raid
python -B -m mcagent extension-install examples/guardian_raid.json ../raid-server --version 26.4.1 --profile fabric --dry-run
python -B -m mcagent extension-install examples/market_district.json ../market-server --version 1.20.1 --dry-run
python -B -m mcagent extension-install examples/designs/build_hub.review.json ../hub-network --version 26.4 --profile fabric --port 25565 --dry-run
```

- A format 2 scenario map keeps the seed, difficulty, area and protection settings. An exported operations design supplies the three validated controls and game version. The installer derives a fresh map with the usual defaults, including seed 42. A design cannot provide commands, URLs, credentials or permissions. Journal entries have no effect.
- The offline preview uses the exact file version unless you explicitly choose `--version`. It writes nothing and starts no process. **1.20.1 and 26.3** have original release sets for all 24 scenarios. **26.4 and 26.4.1** offer [release sets through Fabric](#fabric-release-profiles) for all 24. Across 27 versions the original profile has 355 stable combinations, 84 with a preview build and 209 blocked combinations. The version matrix checks artifact availability. Custom geometry, platform and free disk can impose additional limits.
- A blocked preview exits with code 2. Check `blockers` and `available_versions`. A missing component blocks the entire set. Pre-release Paper builds require `--allow-preview` in both commands. Use these only in isolated trials. When present, `alternative` describes a different set of components for the same game. Select it explicitly. Use `--profile fabric` without `--allow-preview`. `extensions SCENARIO` lists the original `stable` and `preview` versions separately from the `fabric` options.
- Review server and project pins, hashes, plugin settings, `scope_per_server`, `routes`, `process_budget` and `free_required_mb`. Reserve extra disk for exploration and data growth. Check actual RAM and port availability. A game process uses a 512 MiB initial heap and up to 4 GiB, a proxy 256 MiB and up to 1 GiB. Total heap excludes native memory, the OS and the client.
- Verify publisher, terms, licenses and trust before installation. Third-party code runs with the operator's OS permissions. Run without administrator privileges. Only the operator should run the following steps in a private terminal. Substitute the exact `extension_sha256` from the preview for this same command. Never reuse a design, Vanilla, modpack or board approval.

```sh
python -B -m mcagent extension-install examples/guardian_raid.json ../raid-server --version 26.4.1 --profile fabric --approve EXTENSION_SHA256
python -B -m mcagent extension-check ../raid-server --expect INSTALLATION_SHA256
```

Keep the returned `installation_sha256` separately and use it in the second command **before editing anything, accepting the EULA or starting the server**. The check covers the complete pristine tree and its receipt. A missing, extra, linked or changed file fails verification. The receipt is local and unsigned. Its fingerprint must come from the original installation result. After the first change, use a new baseline and a tested backup procedure.

The installer rechecks the input, destination, version, component pins, runtime, launch templates, configuration and map scope. It prepares a private sibling directory and publishes it after validation. If interrupted, inspect the destination and any leftover private staging directory before retrying. Never merge this output into an existing world. The controller for managed Vanilla servers does not operate this directory.

## Fabric release profiles

For **26.4 and 26.4.1**, choose **Installation profile → Fabric · Release** in either editor, or add `--profile fabric` to the command. The same 24 designs are available on each game version with Java 25 and Fabric Loader 0.20.1. Both Tech Reborn designs and the 26.4.1 ranch already use those releases in their original profile. The editors omit redundant choices. The profile travels in the command only. Select it again after importing JSON. Keep the flag for approval and repeat the preview after changing the profile, target game, port, input or destination.

| Game | Original stable | Original trial | Original unavailable | New release options | Designs with a release option |
| --- | ---: | ---: | ---: | ---: | ---: |
| 26.4 | 2 | 13 | 9 | 22 | 24 |
| 26.4.1 | 3 | 12 | 9 | 21 | 24 |

The lock records the publisher's release channels for the server, loader and directly selected mods. The original profiles still require the named providers. Paper 26.4 and 26.4.1 have only alpha and beta pins respectively. A missing original release still blocks that profile even with `--allow-preview`. Keep the original game and use the explicit Fabric profile if the following differences fit the server.

| Design | Fabric release integration | Private checks |
| --- | --- | --- |
| `fishing_isles`, `trade_route`, `capture` | [EcoBal](https://modrinth.com/mod/ecobal) | Try `/balance`, `/pay` and `/trigger mc_sell set N`. Read item numbers in `/trigger mc_hint`. One cod, salmon, pufferfish or tropical fish earns 5, 8, 10 or 12. An emerald earns 50 on the route or 10 in capture. |
| `market_district` | EcoBal and [ShopShelves](https://modrinth.com/mod/shopshelves) | Start at 100. Place a shelf against a chest while sneaking, stock it and confirm a purchase. Check the per-player `shops` limit. The server buys wheat for 2 and oak planks for 1. |
| `growing_farm` | EcoBal and [ClaimMod](https://modrinth.com/mod/claimmod) | Check the initial square allowance, trust, crop sales and `/claim buy` at 1 per block. Wheat, carrots and potatoes earn 2 each, beetroot 3 and pumpkins 4. |
| `frontier`, `solo_sky`, `coop_isles`, `commons`, `town_alliance` | [GriefPrevention3D](https://modrinth.com/plugin/griefprevention-3d) | Use a golden shovel. Test adjacent lots, shared roads and chest access. Check trust and revocation separately from membership. |
| `canal_puzzle` | GriefPrevention3D administrative claim | Check the ownerless claim at both inclusive corners of the edited site, building, explosives and the puzzle route. No world editor is installed. |
| `guardian_raid`, `coop_defense` | [Icy Foes](https://modrinth.com/mod/icy-foes) on server and clients | Each final wave uses `iceologermod:frost_emperor`. Check spawn, minions, arena isolation, escape and timeout. Cleanup targets only the tagged boss within 42 blocks. |
| `seasonal_ranch` | [Feeding Trough](https://modrinth.com/mod/feeding-trough) on 26.4, Animal Feeding Trough on 26.4.1 | Verify the starter trough and feeding cycle. Only the latter needs a client pack. |
| `tiered_isle`, `growth_quarry` | Tech Reborn on server and clients | Test machine recipes and progression. Keep the matching client pack. |
| `drop_course`, `parkour_chain`, `closing_ring` | [GrimAC 2.3.75](https://modrinth.com/plugin/grimac/version/EL2HfjI0) and [LuckPerms 5.5.98](https://modrinth.com/plugin/luckperms/version/v5.5.98-fabric) | Follow the [movement and permission checks](#movement-and-permissions) with a non-operator account. |
| `resource_cycle`, `layer_mine` | Veinminer for Fabric and Fabric Language Kotlin | Verify correct tools and durability. The chain limit is twice `ore`, capped at 100. |
| `build_hub`, `adventure_region`, `season_network` | Stable Velocity and [FabricProxy-Lite](https://modrinth.com/mod/fabricproxy-lite) | Test each named server, direct connection refusal, fallback and reconnection through the proxy. |

Sales accept one item per request. The player selects an item number. A fixed function removes one eligible item and credits only that player. Custom names and custom data exclude an item. Check the balance and permissions with a private test account before enabling sales. A pending `mc_due` holds further sales when the credit is unconfirmed. Reconcile inventory and balance privately before clearing a hold. A game command and a mod ledger cannot guarantee a single atomic transaction across a crash. Keep player identifiers, transaction records and rankings private and review their retention.

Across both profiles, 398 of 648 design and game pairs have a release option, 59 have only trial builds and 191 are unavailable. Counts exclude duplicate choices. This is release-file coverage. Only a private session can establish actual startup, client compatibility, play and recovery.

### Movement and permissions

For these three designs on 26.4 and 26.4.1, `--profile fabric` installs the permission provider recommended by GrimAC's matching adapter. Players need no extra client pack. Review the new `extension_sha256` in a fresh destination. Existing installations and the original Paper recipes stay unchanged.

- Before installation, read `review_notes`. The release JAR still bundles Cloud beta and a PacketEvents snapshot. Its bytes stay intact. The check requires the pinned GrimAC and PacketEvents adapters for 26.4, the matching Cloud libraries and the permissions API embedded in LuckPerms.
- After installation, inspect `mod_warnings` and [`inactive_mods`](modpacks.md). The second list includes other game versions and their descendants. This classification comes from the files on disk. Check the loader’s actual choices in a private startup log before opening.
- LuckPerms uses local H2 storage and console-only permission commands. The installer grants no roles, operator status or GrimAC exemptions. Protect `config/luckperms/luckperms.conf`, player identifiers and permission data in `mods/luckperms/`. Include them in restricted full-server backups and test recovery before admission.
- Use a non-operator to try ring traversal and water landings in `drop_course`, checkpoint returns in `parkour_chain` and safe-zone changes and returns to spawn in `closing_ring`. Verify ordinary movement does not trigger setbacks and players cannot change permissions.

## What each design installs

The following table describes the original profile. Use `--profile original` or omit the flag.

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
2. The installer leaves all processes stopped. Review the [Minecraft EULA](https://www.minecraft.net/en-us/eula) yourself. Only if you agree, set `eula=true` in each game server's `eula.txt`. Start each game from its own directory with `.\start.cmd` on Windows or `./start.sh` on Unix. Use `server/` for a single game. On a network start the named Paper or Fabric backends first, then `proxy/`. Keep the parent layout intact for the private Java paths.
3. Check the local consoles and bind addresses. Verify the intended server version, plugins or loader, active data pack, seed, difficulty, world border where applicable and each protected area. Allow only designated test accounts through each game server's console. Use `/trigger mc_hint` in the Overworld. On a proxy network connect through the proxy port only.
4. Exercise the table's checks with non-operator test accounts. Check disconnects, simultaneous events and restart behavior. Record evidence separately. Keep logs, account data, secrets and raw reports out of chat, Git and the public site. Restrict access and limit retention.
5. Stop all writers and back up the entire deployment as a consistent set, including every world, balance, shop, claim, mod, access list and forwarding setting. Test a private restore before admitting players. The requested `backup_hours` remains in the map. This installer does not schedule backups, supervise processes, wipe data, open firewall ports or migrate live servers.

### Paper

The installer downloads a matching [Paper build](https://docs.papermc.io/paper/getting-started/) and checks plugin descriptors, entry class Java requirements and selected configuration resources. The economy uses [EssentialsX](https://essentialsx.net/wiki/modules) with fixed prices, a zero credit floor and local balances. Test `/balance`, `/worth`, `/sell hand` and `/pay`. [QuickShop-Hikari](https://modrinth.com/plugin/quickshop-hikari) uses VaultUnlocked and local storage. The preset's stalls indicate space. The plugin limit applies to each player. Players create and stock their own shops.

[Claims](https://docs.griefprevention.com/configuration/) require player selection. The shovel and starting allowance do not assign owners or synchronize with the resident roster. [WorldGuard](https://worldguard.enginehub.org/en/latest/regions/storage/) receives the puzzle site as an inclusive cuboid. [GrimAC](https://modrinth.com/plugin/grimac) keeps its version's movement checks with updates, Discord and database storage disabled in its templates. [Veinminer](https://github.com/MiraculixxT/Veinminer) uses the same ore-based chain limit in both mines. NPC shops, custom species, global ranking, queue services, machine recovery and automatic territory enforcement across other servers remain separate features.

### Fabric

When `client_pack` is true, open `client.mrpack` in a compatible launcher on each client. Server-only installations produce `server.mrpack` with client installation disabled. Both contain a manifest only. Never distribute the server tree. The private `pack/` holds an untouched loader installation. Each game directory receives checked copies of libraries, mods and launch files, plus the world and data pack. Run `python -B -m mcagent modpack-verify ../raid-server/pack --dry-run` for a separate [loader boot review](modpacks.md#test-startup-on-a-copy) and inspect private startup logs with `modpack-log`. The disposable probe covers the pack. Test the configured map separately for mixin failures, missing registry entries, block changes and gameplay.

The original [AdventureZ](https://modrinth.com/mod/adventurez) and alternate Icy Foes packs replace the last wave. A failed summon retries. Clearance tests for the absence of the tagged enemy within 42 blocks of the arena center. Despawns and escapes can affect this test. No financial payout relies on a kill claim. [Tech Reborn](https://modrinth.com/mod/techreborn) must supply its embedded RebornCore. [Animal Feeding Trough](https://modrinth.com/mod/animal_feeding_trough) and [Fabric Seasons](https://modrinth.com/mod/fabric-seasons) use their own mechanics. The pack's feed cycle is independent of a climate mod's calendar.

### Velocity

`worlds` counts all game servers including `home`. The proxy listens on the base port and routes to consecutive loopback ports. It authenticates connections with [modern forwarding](https://docs.papermc.io/velocity/player-information-forwarding/). The original Paper backends use `online-mode=false`. Fabric backends retain `online-mode=true` in the properties and use FabricProxy-Lite for forwarded identities. Restrict access to the trusted proxy in both cases. Never expose backend ports. Protect `proxy/forwarding.secret` and each backend's `config/paper-global.yml` or `config/FabricProxy-Lite.toml`. A new installation generates fresh forwarding material. Follow [Velocity security guidance](https://docs.papermc.io/velocity/security/) and confirm direct connections are refused.

Each backend gets its own copy of the map and independent saves. Use [`/server`](https://docs.papermc.io/velocity/built-in-commands/) to select a named destination. Gold gates display a transfer command. `/trigger mc_go` remains local. Test fallback, allowlists and reconnects. Player inventories, progression and economies remain independent. This topology does not create party-specific instances, transfer possessions or schedule seasonal replacements.

## Maintaining the lock

The [recipes](../mcagent/extensions/recipes.json) reference only [pinned releases](../mcagent/extensions/versions.json). PaperMC uses a content-addressed URL, file size and SHA-256. Modrinth downloads use approved CDN paths, file size, SHA-512 and SHA-1. The private Temurin runtime and Fabric installer use the existing runtime pins. Publisher metadata and file identity alone cannot establish runtime compatibility.

Run `python -B tools/check_extensions.py` offline. Add `--online` to compare the lock to [PaperMC Fill](https://docs.papermc.io/misc/downloads-service/), [Modrinth](https://docs.modrinth.com/api/operations/getprojectversions/) and [Fabric Meta](https://meta.fabricmc.net/). The `--online` check reads public metadata only. To also inspect the two release profiles, run `python -B tools/check_extensions.py --online --inspect-fabric`. It downloads the pinned Fabric mods into memory (128 MiB total download limit), verifies size and checksums and inspects declarations, embedded providers and configuration resources. It counts inactive embedded declarations separately and lists profiles with static warnings. Neither check changes the lock, extracts JARs or starts Java. Review dependency declarations, plugin APIs, registry names and configuration keys before manually updating any pin. Regenerate the web catalog with `python -B tools/build_catalog.py` and rerun tests.
