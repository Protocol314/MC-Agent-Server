# Operations designs and private rehearsals

## Try a design

Use [Plan server operations](https://protocol314.github.io/MC-Agent-Server/?lang=en#scenarios) to filter 24 scenarios by goal. For example, select **Symmetric capture** and change the players per team. The headcount and JSON update together. Save the design locally. **Import design** reopens it. The page keeps one draft per scenario in memory.

Each scenario also has a [single-world Vanilla map](vanilla-scenarios.md) in the [36-map catalog](map-presets.md). Choose **Open as Vanilla map** or run `python -B -m mcagent catalog --from-design examples/designs/build_hub.review.json --output my-hub.json`. Review it with `python -B -m mcagent deploy my-hub.json --dry-run`. The original design file remains a rehearsal input. Its hash cannot approve a deployment. The Vanilla variant does not configure external plugins, proxies, mod loaders or economies.

To set up a separate local distribution from the same settings, use [automatic installation](extensions.md). Run `python -B -m mcagent extension-install examples/designs/build_hub.review.json ../hub-network --version 26.3 --dry-run`. The installer validates the whole design, derives a fresh map and requires its own approval. It never consumes journal events, roster slots, rights or credentials. `design-check` and `ops-rehearse` stay offline.

Run a rehearsal without a server from the clone.

```sh
python -B -m mcagent designs
python -B -m mcagent designs build_hub
python -B -m mcagent design-check examples/designs/build_hub.review.json
python -B -m mcagent ops-rehearse examples/designs/build_hub.review.json
python -B -m mcagent ops-rehearse examples/designs/capture.review.json
```

Use your exported file in either of the last two commands. The [catalog](../examples/operations-catalog.json) gives each field's minimum, default and maximum, in that order. Inputs are UTF-8 JSON under 64 KiB. Only the exact design revision, supported release, three declared whole-number parameters and `review_only` set to true are accepted. Neither `deploy` nor the Plan v1 checker accepts these files.

The [practice runner](../mcagent/opsdemo.py) creates an isolated SQLite database in memory. It checks event ordering, repeats each event with the same review digest and verifies that outstanding holds clear. A hub practice run grants and revokes a local plot role, returns a failed transfer and rehearses restoration. A capture run compares team slots and course measurements, pauses, resumes and voids every synthetic award. All identities and fingerprints in `sample_open` are artificial. In particular, placeholder loader and Java builds carry no compatibility claim.

| Local check | Still requires the operator's own integration |
| --- | --- |
| Bounds, adjacency, ownership and revocation | Surveyed boundary and actual build, chest and visit enforcement |
| Team size, roster, reported distance, equipment and objective sequence | Map geometry, clocks, checkpoints, combat and player eligibility |
| Award intent and a unique reconciliation record | External balances, item effects and recovery receipts |
| Transfer hold, evacuation and complete backup set | Proxy authentication, server-side route lock, actual evacuation and data restoration |
| Exact installation and a saved probe report | Trusted private host, mod-specific gameplay, load and restore tests |

Parameters such as ore targets, duration, water geometry, equipment, worlds and channels express design requirements. The local trial models one permanent home and one replaceable destination. Multi-world topologies, content generation, scheduling, stock control and gameplay enforcement require dedicated integrations. A reported route length or digest cannot establish that an external action took place.

## Private event journal

Use only a private operator terminal and a dedicated OS account. Keep working files, installation reports and records outside the repository. Use random local board names and anonymous slots such as `p1`. Never use player names, contacts, real IDs, secrets or raw logs. Keep any mapping and original evidence separately. Store private backups and set retention appropriate to the operation. The only authority here is access to the local operator account.

Each board pins one policy. File input can propose a change, never grant server rights. All commands below operate on local records only. A first dry run creates no file. Each approved event changes the journal and its snapshot in one SQLite transaction. The digest binds the board, the previous receipt, revision, event and resulting state. A changed policy needs a new board. A stale digest or a reused event ID with different data is rejected. Repeating an identical request returns the previous receipt, even after later activity. Inspect current status for unresolved work.

```sh
python -B -m mcagent ops trial_a EVENT.json --dry-run
python -B -m mcagent ops trial_a EVENT.json --approve OPS_SHA256
python -B -m mcagent ops-status trial_a
python -B -m mcagent ops-status trial_a --access quay p2
python -B -m mcagent ops-status trial_a --previous
```

Replace `OPS_SHA256` with the returned `ops_sha256` after comparing `review` with the intended change. The digest checks consistency. It cannot authenticate a person. An operator who can rewrite both databases can also rewrite their checksums. Protect the OS account, folder and backups.

### Check the preceding state

The journal lives under the user's home in `.mcagent/operations/`, separate from the placement controller. A successful change updates `records.sqlite3` and keeps the preceding board revision in `previous.sqlite3` in one SQLite transaction. Each file has a distinct role. Keep both together and use a local filesystem that supports SQLite locking. The first event has no previous revision. `ops-status trial_a --previous` reads historical data for comparison only. Historical membership never grants access. Current lookups stop on a receipt mismatch.

If either file is missing or damaged, stop writers. Preserve both files and any SQLite sidecars before investigating. Read the prior snapshot separately if available. Match revision and receipt IDs with external evidence and independent private backups. A local previous snapshot cannot recover from loss of the entire disk. Resolve ambiguous claims, transfers and awards before resuming. Never silently substitute the older file, replay a payment or delete a hold.

Every event contains exactly `event`, `action` and `data`. IDs start with a lowercase letter and use up to 32 lowercase ASCII letters, digits or underscores. A fingerprint is a lowercase 64-digit SHA-256 hex string. Slot IDs are `p1` through `p999`. Extract `sample_open` from a rehearsal for the exact shape of an opening request. Replace the entire sample policy with reviewed facts for a private record.

- `open` requires `design`, `runtime`, `roster`, `home`, `resource` and `land`. Use 1 to 64 distinct slots. For travel supply a separate resource ID, otherwise null. For plot scenarios supply an object with `bounds`, `roads` and `protected`, otherwise null. Every box is `[x0,z0,x1,z1]` in blocks with exclusive upper ends. Both exclusion lists are required. Leave unknown ownership out of the available bounds.
- `runtime` contains `java_version`, `distribution`, `build`, `content_sha256` and `integration_sha256`. Use exact builds. For modpacks the distribution is the loader ID and the content hash is the installation receipt fingerprint. For Paper or Velocity pin the server build and content manifest. The integration hash identifies the reviewed bridge, plugins and policy. No special compatibility is inferred for forks.
- With `extension-install`, take the matching pair from `design.review.json` and `runtime.json` under the new root. A standalone Fabric witness uses its pristine `pack/` subdirectory. For `--profile fabric`, preserve the generated `profile` field. It binds the installation to an eligible game and loader, even for a design usually run on Paper. Velocity also binds its pinned proxy build and hash and a separate `backend` object with the Fabric build and pack fingerprint. Keep gameplay and restore evidence for the configured `server/` or network separately. After a material change, capture new identities and review the integration again.
- `ops-status` includes the immutable matrix, state, current revision, pending award IDs, roster hashes, transfer holds, swap lock and next required observation. A board is bounded to 128 rounds, 2,048 reserved award slots, 128 rotations and a 4 MiB snapshot. Stop outbound trips at 4,096 recorded or in-flight transfers. Return trips remain available. Use separate boards for separate epochs after reconciliation. Keep prior receipts.

### Plot access

For a hub with a clear plot in the reviewed bounds, submit each JSON object in its own file. The event that creates the plot also names it.

```json
{"event":"quay","action":"claim","data":{"owner":"p1","bounds":[16,16,67,67]}}
```

```json
{"event":"join","action":"membership","data":{"plot":"quay","owner":"p1","player":"p2","role":"editor"}}
```

```json
{"event":"leave","action":"membership","data":{"plot":"quay","owner":"p1","player":"p2","role":"remove"}}
```

A visitor may visit, an editor may also edit. Removal is immediate in the local access check. Only the pinned owner can be named as owner. New plots stay within the policy and outside roads, exclusions and occupied land. When the scenario specifies a width it is an exact square. An owner's additional plots must share part of an edge.

### Rounds and reconciliation

Use these exact fields in `data`. Round IDs are the opening event IDs. Party and team objectives advance all members of the group together. Individual awards remain separate.

| Action | Data and effect |
| --- | --- |
| `start_round` | `template_sha256`, `players`, `courses`. Each player slot maps to `team` (integer starting at 1), `eligible_sha256` and `return_sha256`. Use an empty courses object outside competitive play. For each competitive team number, provide `start` (distinct ID), `walk_steps` and `kit_sha256`. Team sizes, lengths and kit must match. |
| `pause_round`, `resume_round` | `round` and `roster_sha256` from `rosters`. Pause on departure. Resume only for the same party and return points. |
| `complete` | `round`, `player`, `objective` (next integer starting at 1) and a fresh `observation_sha256`. The first winning team closes scoring. Each recipient gets one local pending intent per round and objective. |
| `reconcile` | `round`, `intent`, `outcome` (`delivered` or `void`), `receipt_sha256`. Use a distinct verified receipt for each outcome. Leave unknown results pending. There is no dispatch or automatic resend. |
| `end_round` | `round`, `outcome` (`finished` or `cancelled`), `returns` mapping all slots to the original return fingerprints. Cancellation and return never erase outstanding intents. |

### Travel and world replacement

| Action | Data and effect |
| --- | --- |
| `depart` | `player`, `source`, `destination`, `inventory_sha256` and `return_sha256`. The event ID reserves a single ticket and blocks another departure. |
| `arrive` or `return_transfer` | `player`, `ticket`, `world`, `inventory_sha256`, `return_sha256`, `receipt_sha256`. Confirm the destination or the original source with identical inventory and return data. Each receipt is single-use across transfers and awards. |
| `notice` | `current`, `next` and `notice_sha256`. Use an unused world ID. New outbound trips stop. Drain prior tickets and evacuate everyone. The event ID names the swap. |
| `cancel_notice` | `swap`. Available only before staging. |
| `stage_swap` | `swap`, `home`, `current`, `players` and `in_flight` (both zero), `evacuation_sha256`, `backup` and `candidate_sha256`. End rounds and settle intents first. Backup maps `home`, `resource`, `players`, `inventory`, `returns` and `storage` to fingerprints. Keep all originals. |
| `rollback` | `swap` and the complete original `backup`. The lock remains until reconciliation. |
| `confirm_swap` | `swap`, `home`, `resource`, `observed` and `check_sha256`. On success provide the candidate ID and the full backup map with just its resource fingerprint replaced. On rollback provide the previous ID and exact original map. A mismatch holds the board. |

### Evidence per combination

After a private test, use `observe` with `matrix_sha256`, `phase` and `proofs`. Status lists the required proof names. Supply a separate fingerprint for each required artifact, in order from `boot` to `play` and then `restore`. `withdraw` with `matrix_sha256` clears the current observations and preserves the historical event records. A board's evidence is scoped to the design, features, policy and specific builds. It never promotes a design, authorizes deployment or opens player admission.

For a Velocity network on Fabric, record both `boot` for the proxy and `backend_boot` for the set of named game servers. Also supply `direct_login_rejected` and `fallback` in the play phase. Do not submit a standalone pack probe as a network observation. Keep private evidence for each backend and its forwarding configuration.

For a standalone modpack, including the Fabric alternative to a Paper design, use the exact [private probe](modpacks.md) report from the operator's own isolated test. Keep the JSON local.

```sh
python -B -m mcagent ops-pack PACK_FOLDER PROBE.json
python -B -m mcagent ops trial_a BOOT.json --pack PACK_FOLDER --probe PROBE.json --dry-run
```

Use the returned `boot_sha256` as `proofs.boot`. Include both path flags again for the reviewed local record. This rechecks the inventory and compares loader, Java, installation, probe settings, readiness, listener and clean shutdown. Only hashes and the selected build identifiers enter the board. A changed file, blocked probe or mismatched combination stops review. A report is operator-provided evidence and is not independently authenticated. An offline log alone is insufficient. No JVM starts during these checks.
