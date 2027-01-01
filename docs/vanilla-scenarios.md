# Deploy a Vanilla scenario

Each row links to a complete, versioned map for a **fresh private Vanilla server**. The [full catalog](map-presets.md) has 36 maps. The 24 below use a bundled server data pack. No client mod is required. Names shared with an [operations design](operations.md) identify the activity. The design file, its rehearsal and any external service remain separate.

## First session

1. Select a map in [Design your map](https://protocol314.github.io/MC-Agent-Server/?lang=en#example). Alternatively, choose **Open as Vanilla map** in the operations planner. Check the copied version, settings and suggested site. In a flat scenario the suggested dimensions adapt until you edit the size or center. Choose **Fit site to settings at X 32** to resize and reposition the site. Check protection again after moving it.
2. Save the map or use the bundled file. Review the scope, server settings, required disk and Java, `gameplay`, `quest_pack`, `city_sha256` and any blockers. The gameplay section lists available triggers, the player limit and temporary chunk loading budget. A successful dry run does not prove a server boot or a playable round.
3. In a private operator terminal, after clearing blockers and accepting the [Minecraft EULA](https://www.minecraft.net/en-us/eula), use the same file and replace `CITY_SHA256` with the reviewed digest. The controller installs Vanilla, stages the map and pack, backs it up, starts the private service and starts supervision. Follow the [provisioning guide](server-provisioning.md) before admitting players.

```sh
python -B -m mcagent deploy examples/parkour_chain.json --dry-run
python -B -m mcagent deploy examples/parkour_chain.json --approve CITY_SHA256 --accept-eula
```

To turn an existing review into a **new file**, choose an unused name and review the result. The converter keeps the release and the three numerical controls. It starts with seed 42, 12-hour backups and the map's default difficulty. A border control goes into `play_border`. The remaining controls go into `options`. Source designs and operator records are unchanged.

```sh
python -B -m mcagent catalog --from-design examples/designs/capture.review.json --output my-match.json
python -B -m mcagent deploy my-match.json --dry-run
```

## Playing

- Players receive instructions on first entry. In the Overworld use `/trigger mc_hint` to repeat them. Use `/trigger mc_go set 1` for the first destination and change the number for another unlocked gate. Use `/trigger mc_home` to return to the flat spawn. Frontier has a compass and a resistance zone instead of fixed landing coordinates.
- On Commons, Town Alliance and Seasonal Ranch, `/trigger mc_join set 1` registers a resident in lot 1. Use `/trigger mc_leave` to withdraw. These lists have limited places and persist across disconnects. They do not enforce build permissions.
- On the two obstacle courses, `/trigger mc_reset` starts over. In team games the gate number selects a team. At least two teams start a round. Rejoin the same gate after respawn. The home command leaves the team. A disconnect frees the seat. Highest scores, including ties, are announced at the end.
- One cycle day counts 20 minutes of occupied Overworld play. Featured destinations, supplies or individual mining counters change by cycle. Land, inventories and saves are never automatically wiped. Starter kits are issued once. A kit can be lost on death under Vanilla rules.
- The island maps have open air beneath the platforms and a catch floor at Y=-64 **inside the site**. The rest of the world is flat. Island access, lot registration and tier unlocks guide play. Physical travel can bypass gates on a shared world. Use trusted players and a separate integration for enforceable isolation.

The third column lists features outside each Vanilla map. [External installation by design](extensions.md#what-each-design-installs) shows the specific parts the installer supplies and the remaining limits.

| Map | Vanilla gameplay | Outside the Vanilla map |
| --- | --- | --- |
| [Fishing islands](../examples/fishing_isles.json) | Fish from wooden piers, visit waterfront homes and stalls or take a boat across the lake. | Custom fish and trading |
| [Frontier expedition](../examples/frontier.json) | Explore natural terrain with structures. Resistance applies inside a square around the origin. The world spawn can be elsewhere. | Claim protection and party permissions |
| [Trade route survey](../examples/trade_route.json) | Visit gold checkpoints along the measured road. Blue detours record separately. | NPC trading and payouts |
| [Canal puzzle](../examples/canal_puzzle.json) | Find paired gold keys and orange locks in roofed galleries. Solving a gallery unlocks the next transfer. The locks track progress without moving blocks. | Physical lock plugins and dungeon resets |
| [Guardian expedition](../examples/guardian_raid.json) | Enter separate walled arenas and clear waves of husks. Each arena shares one wave counter. | Modded bosses and isolated copies |
| [Growing farm](../examples/growing_farm.json) | Till the irrigated plots and follow the first plot's gold markers for seed and crop supplies. | Land purchase and claim enforcement |
| [Seasonal ranch](../examples/seasonal_ranch.json) | Stock the pens with starter eggs. Register residents and collect rotating feed supplies. | Seasonal climate and livestock mods |
| [Drop course](../examples/drop_course.json) | Launch from the current runway, pass through the ring and land in water. Deaths consume lives. Exhausting them resets the run. | Matchmaking and ranked records |
| [Parkour series](../examples/parkour_chain.json) | Jump between raised platforms in order. Use gate 1 to resume at the last checkpoint on a personal timer. | Anti-cheat and leaderboards |
| [Solo sky island](../examples/solo_sky.json) | Start alone with a kit. Reach the gold marker to unlock the next island. | Private island provisioning and resets |
| [Cooperative islands](../examples/coop_isles.json) | Build together on spaced islands with a landing capacity check. | Team claims and island lockouts |
| [Tiered resource island](../examples/tiered_isle.json) | Unlock transfers to higher ore islands by reaching the markers in order. Progress is individual. | Modded resource tiers and party permissions |
| [Shared building district](../examples/commons.json) | Visit numbered lots along common streets and join a resident roster. | Block protection and claim rollback |
| [Town alliance](../examples/town_alliance.json) | Choose a walled district with gatehouses, entrances and a resident list. | Diplomacy and territory permissions |
| [Market district](../examples/market_district.json) | Visit groups of roofed stalls and trade directly with other players. | Shop transactions and account balances |
| [Rotating resource world](../examples/resource_cycle.json) | Mine four measured ore fields. The recommended field rotates inside a fixed border. | Automatic world wipes and regeneration |
| [Layered mine](../examples/layer_mine.json) | Descend by stairs to 20 by 20 seams at different depths. The requested ore percentage applies to the seam volume. | Custom ore loot and regeneration |
| [Progressive quarry](../examples/growth_quarry.json) | Mining stone unlocks quarry transfers. The personal stone counter resets each cycle and counts stone mined across the world. | Resource mods and terrain resets |
| [Symmetric capture](../examples/capture.json) | Join a colored team. Score one point per uncontested second in the center. | Ranked matchmaking and economy rewards |
| [Closing border](../examples/closing_ring.json) | Score each second your team occupies the safe zone. The radius contracts every minute for five phases. Staying outside causes damage. | Tournament queues and spectator service |
| [Cooperative defense](../examples/coop_defense.json) | Clear timed waves of husks. A timeout retires the tagged attackers and returns the group to spawn. | Custom enemies and party matchmaking |
| [Building and gathering hub](../examples/build_hub.json) | Use gold gates to move between building and gathering districts with a rotating recommendation. | Velocity transfers and separate worlds |
| [Adventure region](../examples/adventure_region.json) | Travel to each town and visit numbered challenge arches in order. | Proxy routing and isolated instances |
| [Seasonal expeditions](../examples/season_network.json) | Use numbered transfers and gold gates between camps. The featured camp changes with the cycle. | Network failover and cross-server inventory |

## What the controls mean

- `worlds` means districts of one Overworld. `channels` counts gate lanes per district. `instances` counts walled arenas in Guardian Raid or challenge arches per district in Adventure Region. There is no proxy, world switch or cross-server state transfer.
- `party` sets a server player limit, multiplied by the number of arenas or islands for Guardian Raid and Co-op Isles. These two also check occupancy at entry. The limit applies to the aggregate server. Teams use `teams × team_size`. Solo Sky allows one player. The other maps default to 20 when no party limit is configured. A setting is not a load qualification.
- The site excludes spawn and protected chunks. Larger settings must fit within 4,096 blocks per axis and 65,536 total chunks. Layer Mine requires `layers × depth ≤ 120`. A market lot must fit a square grid with at least 3 blocks per stall per axis. Ore shares apply only to the placed seams. A cycle never regenerates a mine.
- Frontier and Resource Cycle require a centered, fixed world border. Closing Ring uses local scoring and damage. Its final safe diameter is `diameter`, and the starting diameter is 32 blocks wider. The world border does not move. Wave modes require a difficulty above peaceful. Other adventure scenarios use peaceful difficulty.

## Review and recovery

The map digest includes the settings, release, generator revision, template, gameplay settings, pack inventory and the ordered block recipe for flat scenarios. The pack is generated from fixed functions and validated numbers. Review files cannot supply commands. Vanilla's [function directories](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21) changed in 1.21. The generator pins the directory and pack format for each supported version. The oldest profile already provides [the execute conditions used for dimension and chunk checks](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-19-4).

The controller checks file hashes and rejects other packs in the world's `datapacks` directory before launch, backup and restore. A partial Frontier install resumes only matching files. Startup requires an enabled pack and an advancing tick counter. A missing signal holds the service. During play, a stalled counter sets `gameplay_active` to false in `daemon status` and defers scheduled maintenance. This check does not exercise player commands. On private test accounts check trigger access, landings and exits, multi-player joins, death, reconnect, cycle or round completion and a matching backup restore. Keep players out until these are observed. The Minecraft server stores player progress in its own private world.

For survival transfers the pack checks the expected floor and two clear blocks above it. It can temporarily request one destination chunk for up to 60 ticks and removes only a load it successfully added. Sky rescue checks the island before it attempts the same guarded route to spawn. If neither landing is clear, the pack applies slow falling and retries inside the site. If release cannot be confirmed, the pack records the gate number in `#held_gate`, suspends travel and stops the heartbeat. Inspect temporary loads and restore a verified backup if necessary. After an interrupted server or disabled pack, reconcile any remaining temporary load before reopening. Avoid other pack or administration changes during a transfer. Check spawn, growth and automatic backups regularly. Use the [recovery guide](generation-trials.md) for interrupted generation.
