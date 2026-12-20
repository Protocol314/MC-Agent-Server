# Java server controller

The [controller](../mcagent/controller.py) applies small jobs to an existing, isolated **Minecraft Java Edition Overworld**. It also has a network-free simulator. It never starts a server, loads a save, grants permissions, edits a player inventory or opens admission.

## Try it offline

From a reviewed clone, use Python 3.11 or newer. On systems with multiple Python installations use the same interpreter throughout.

```sh
python -m pip install -r requirements-check.txt
python -B -m mcagent demo
```

The demo runs the [two-post plan](../examples/live/plan.json) and [four steps](../examples/live/steps.json) through the real controller with a temporary in-memory ledger and synthetic blocks. It assumes two stone supports and otherwise empty space. `preview` runs the same checks on your own job. Neither uses credentials or sockets.

For a single placement, replace the synthetic identifiers and coordinates below with your survey. The command creates a **new directory** with `plan.json` and `steps.json`. Use a private path outside the clone for real locations. On Windows, a relative path such as `../lamp-job` works in PowerShell too.

```sh
python -B -m mcagent draft ../lamp-job --server harbor --world old-town --revision survey-0042 --at 24 67 -30 --support stone_bricks --block lantern
python -B -m mcagent preview ../lamp-job
```

This proposal needs stone bricks at (24, 66, -30), air at (24, 67, -30), at its four horizontal neighbors and at (24, 68, -30). It touches chunk (1, -2). A sign, a missing support or a neighboring wall fails the check. Preview prints the ordered effects and SHA-256 of the combined job. Hand the reviewed files and digest to the operator. Keep privileged work in a separate account with a trusted copy of this code and dependencies.

## Server prerequisites

1. Start with a private disposable candidate you control. Confirm the exact [build, server, world, dimension and revision](server-provisioning.md), current protection map, tested [recovery point](safety-and-best-practices.md) and exclusive maintenance access. **Close player admission**, drain players and exclude competing consoles, plugins, game mechanics and other writers. Inspect beyond the six neighbors for fluids, redstone, entities, lighting effects and other indirect changes. If containment is uncertain, stop.
2. The target command profiles are **Vanilla Java 1.19.4 through 1.21.11 and 26.1 through 26.4.1** with English console responses. The implementation is tested against synthetic replies. `--build` records an operator-supplied identifier and does not detect compatibility. [Check a modpack's metadata](server-provisioning.md#existing-multiplayer-modpacks) separately. Confirm the exact build on an isolated instance before using it on valuable data. Mods, translated or decorated replies and command overrides may fail. See the [1.19.4 loaded-chunk condition](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-19-4), English message keys for [1.20.1](https://raw.githubusercontent.com/misode/mcmeta/1.20.1-assets/assets/minecraft/lang/en_us.json), [26.1](https://raw.githubusercontent.com/misode/mcmeta/26.1-assets/assets/minecraft/lang/en_us.json), [26.3](https://raw.githubusercontent.com/misode/mcmeta/26.3-assets/assets/minecraft/lang/en_us.json) and [26.4.1](https://raw.githubusercontent.com/misode/mcmeta/26.4.1-assets/assets/minecraft/lang/en_us.json), and [setblock](https://minecraft.wiki/w/Commands/setblock).
3. Configure [RCON](https://minecraft.wiki/w/Remote_console) privately on the server and restart under operator control. Use `enable-rcon=true`, `rcon.port=25575`, `broadcast-rcon-to-ops=false` and a strong unique printable ASCII `rcon.password` in the server's protected configuration outside the checkout. Keep authentication enabled. [RCON carries the password in clear text](https://minecraft.wiki/w/Server.properties). Block external access **before enabling it**. The client connects only to **127.0.0.1**. Use an authenticated encrypted local tunnel for a remote host. The client restriction leaves the server firewall up to you.
4. Keep the server ticking without players. For builds with [empty-server pause](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21-2), use `pause-when-empty-seconds=-1` during maintenance. Ensure all affected chunks are already generated, surveyed and ticking. [Spawn behavior varies by version](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21-9). At the server console, check `execute in minecraft:overworld run forceload query 24 -30` for the example. If needed, after confirming that chunk exists and is yours, use `execute in minecraft:overworld run forceload add 24 -30` and wait for it to load. These arguments are **block** X and Z. Keep track of tickets you added. The adapter never loads chunks itself.

## Guided application

In a private operator terminal from the trusted clone, use the job you reviewed. Replace all sample evidence IDs. Supply authoritative protected **chunk** boxes as repeated `--protect X0 Z0 X1 Z1` arguments with exclusive upper bounds. Only use `--clear` instead when the survey confirms no protected land in scope. A writer intersecting either the plan or operator protections is rejected. Use `--port` for a different local port. The independent `--limit` defaults to 16 and is capped at 128.

```sh
python -B -m mcagent run ../lamp-job --build vanilla-1.21.7 --backup backup-42 --protection claims-17 --protect -1 -1 1 1 --limit 1
```

1. Compare the printed **Job SHA-256**, target, every coordinate and material, operator policy and deadline with the reviewed job and the actual server. The operator attests the supplied IDs and ownership. The controller cannot inspect your backup system, plugin claims or server process identity.
2. If approved, copy the single printed `data merge storage mcagent:control ...` line into the **target server console**. This stores a fresh ticket with the save. Reserve that [command storage](https://minecraft.wiki/w/Commands/data) key for this controller. Never reuse the marker after a copy, restart, restore or policy change. A cloned save can carry the same marker.
3. Paste just the full 64-character **Ticket** value into the waiting controller and enter the RCON password at its hidden prompt. An empty approval leaves the window prepared and sends nothing. Do not paste credentials into chat, command arguments or a project file. A private operator process may supply `MCAGENT_RCON_PASSWORD` from a secret store. Keep it out of Codex environments.
4. The controller checks every site before the first write. Each guarded `setblock ... keep` checks the marker, absence of players, loaded cells, air, support and neighbors in the same command. It requires the exact position acknowledgment and reads back each change. Guided mode waits two seconds, reconnects and checks the combined result. This delay cannot prove deferred updates have finished.
5. **Revoke the marker at the server console** when done, on cancellation or for an emergency stop.

```text
data remove storage mcagent:control ticket
```

Confirm revocation, drain in-flight operations and inspect `python -B -m mcagent status`. Remove only temporary loads you added, for example `execute in minecraft:overworld run forceload remove 24 -30`. Restore the prior maintenance settings including RCON and pause behavior. Have an independent reviewer inspect the result and surrounding area against the original criteria. Only after those checks, run the printed closure command with your ticket in place of `TICKET`.

```sh
python -B -m mcagent close --revoked TICKET --outcome reviewed
```

`close` records an operator attestation locally. It cannot revoke a server marker, restore a world or grant release. Follow [verification and release](verification.md) separately.

## Individual commands and recovery

Use `prepare` **instead of** `run` with the same arguments to freeze the snapshot offline. Install the printed marker as above, then use the following commands in a private operator terminal. Continue an existing prepared window with these commands as well.

```sh
python -B -m mcagent status
python -B -m mcagent probe
python -B -m mcagent apply --approve TICKET
python -B -m mcagent verify
```

- **Prepared** means no block write has been attempted. `probe` checks the guarded initial states without editing blocks. `apply` always repeats the preflight. On a mismatch check the marker, players, ticking chunks, exact support and adjacent air, then version and response formatting. A failed preflight leaves the prepared snapshot intact. Edits to the input files do not change it. To replace it, revoke and drain, then close with `--outcome cancelled`.
- **Running**, **checking** or **held** after interruption requires investigation. A receipt marked `UNKNOWN` might have reached the world. Stop the writer, revoke, drain and independently compare every affected position with both snapshots. Preserve player changes. Never rerun a partial job or blindly reverse it. Use [recovery procedures](safety-and-best-practices.md) if necessary. After resolving all effects record `--outcome reconciled` with the revoked ticket and take a new survey.
- **Review** means all immediate reads matched. Run `verify` while the original marker and window are active. **Verified** means the new connection observed all expected final cells. Independent acceptance remains outstanding. If a window expires or the target changes, revoke and reconcile.
- Use a single OS account, host and private local ledger at `~/.mcagent/ledger.sqlite3` across jobs. Protect it with filesystem permissions and back it up separately. `status --ticket TICKET` shows historical receipts. Timestamps in receipts are Unix seconds. Each snapshot includes the job, build, recovery and protection references, local port, cap, random epoch and a 30-minute deadline. The SHA-256 ticket binds these fields. The server marker is an operator-controlled fence. Local expiry prevents new dispatch and cannot recall an in-flight command.
- SQLite permits one open window, one claim and one attempt. Intent commits before each send. Any intent consumes that server/world/dimension baseline, even after closure. An old process cannot reclaim the window by timeout. Never reset this history to bypass a hold. Use fresh canonical identities for a genuinely new target and a fresh revision for a new survey.

## Job contract

[Plan v1](plan-format.md) stays inert. The runtime accepts independent live writers plus the final read-only review. It serializes the checker's order and keeps array order within each writer. Split at offline passes or writer dependencies requiring independent acceptance. The larger [city plan](../examples/sample-city-config.json) remains a design example.

`steps.json` is an array of 1 to 128 [typed proposals](../examples/lantern-proposal.json). Each writer needs at least one step. The controller rejects unknown fields, duplicate JSON keys, duplicate positions or step IDs within a task, stale identities, missing support, out-of-parcel neighbors and over-budget work. Use integer coordinates and lowercase IDs matching `[a-z0-9][a-z0-9_.-]{0,95}`. Use `minecraft:air` as the expected target. Every immediate neighbor must initially be air or a declared existing support. Stacked placements must build the matching support first. The target and six neighbors must fit the writer, the plan height interval and Overworld Y range -64 through 319.

For a dry standing lantern use the example properties. For the [listed solids](../mcagent/job.py) use a namespaced block ID and empty properties `{}`. The CLI draft arguments omit the namespace. Opaque commands, NBT, destructively replacing blocks, entities and inventory actions are outside this profile.
