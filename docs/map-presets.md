# Map presets and deployment format 2

Use the local catalog without a server, network access or configuration changes.

```sh
python -B -m mcagent catalog
python -B -m mcagent catalog farmstead
python -B -m mcagent deploy examples/farmstead.json --dry-run
```

The [registry](../examples/catalog.json) maps trusted preset IDs to local example files. `managed` identifies the four original deployment paths. `design` permits offline review only. A successful dry run can still list blockers. No map setting, validation result or catalog entry grants operator privileges.

For plots, islands, expeditions, resource rotation or competitive play, use the separate [operations design format](operations.md). Its 24 scenarios stay out of this deployment registry. Use `design-check` and `ops-rehearse` for those files.

## Contract

- The [format 2 schema](../schemas/deployment-v2.schema.json) requires an exact supported Minecraft version, a preset and revision, a signed 64-bit seed and an integer backup interval of 1 to 168 hours. The UTF-8 input must be smaller than 64 KiB. Duplicate keys, fractional numbers and unknown fields are rejected.
- A build area uses an ID, an inclusive block origin in X and Z, and positive width and depth. Its end is exclusive. Protected boxes use half-open **chunk** coordinates. A play border describes the requested center and full side in blocks. It does not authorize generation of that area.
- The controller validates the input again, including any selected version. The review digest binds the config, generator revision, preset content and pinned server file. Change the map or version and repeat the review. Runtime observations like free RAM stay outside this identity.
- Keep the [original examples](server-types.md) unchanged. Do not add a format marker to a legacy map. [Plan v1](plan-format.md) and controller jobs have separate schemas and no deployment rights. Use `deploy` for format 2. Standalone `generate` remains for original flat maps.

## Private trials

The catalog labels implemented format 2 maps as `trial`. A dry run validates a design. It does not claim a successful boot, playable course or public release. Keep `play_border` out of a candidate unless its boundary can be applied and observed. For a new private trial start with one example, change its options and repeat the same preview after any changes.

| Preset | Geometry and options |
| --- | --- |
| [Community farm](../examples/farmstead.json) | One or more isolated plots. Set `beds_per_side` from 2 to 6. The soil and channels mark beds for players. |
| [Harbor](../examples/harbor.json) | At least 320 by 224, either orientation. A market, two crossings and 2 to 5 piers, each 12 to 48 blocks long. |
| [Three districts](../examples/three_centers.json) | Name each center, choose its radius and house count, and connect all centers with links. Roads can be 3, 5 or 7 blocks wide. Maximum 640 houses across all districts. |
| [Terrace village](../examples/hillside.json) | 2 to 5 levels with 2 to 10 houses each. The stair rises 2 to 6 blocks between roads. |
| [Unbuilt wilderness](../examples/wild_no_structures.json) | Normal Vanilla terrain with structure generation disabled. Choose survival difficulty. No offline terrain edits. |
| [Forked trail](../examples/forked_trail.json) | Set `required_stops` to 3 or 6, with 0 to 3 optional `side_trails`. Pick a `path_width` of 3, 5 or 7. |
| [Courtyard maze](../examples/courtyard_maze.json) | Seven open-air rooms including two detours. Set `room_radius` from 5 to 10 and `corridor_width` to 3, 5 or 7. |
| [Roof walk](../examples/roof_walk.json) | Five rooftop markers and two return stairs. Choose a `height` of 2 or 3 and a `path_width` of 3, 5 or 7. |

For trial maps the operator must explicitly choose `--private-trial` in addition to the matching approval digest and EULA option. Use a fresh operator home and a private terminal. For example, **only the operator** can run the second line with the actual digest after reviewing the first.

```sh
python -B -m mcagent deploy examples/harbor.json --dry-run
python -B -m mcagent deploy examples/harbor.json --private-trial --approve CITY_SHA256 --accept-eula
```

Review `blockers`, markers and `walk_samples` first. The path checks measure floor support and headroom at sampled footsteps. Independently observe spawn, entrances, stairs and water after loading. Treat any unconfirmed observation as a hold on admission. Keep a backup with matching preset, generation revision, settings and digest. The empty flat baseline cannot replace a generated trial map.

## Checking a course

Use `python -B -m mcagent deploy examples/courtyard_maze.json --dry-run`. In `districts`, read the XYZ feet coordinates in `markers` and the return point. The peaceful adventure profiles pin their exact generated advancement files in the review. They check each player's previous advancement, including the final gate back to spawn. Optional stops do not gate progress. There are no rewards, teleport checkpoints, combat objectives or private instances.

After a private boot the operator can check advancement loading, then walk the yellow markers in order. Pause on the lantern at each for a few seconds. Visit blue markers in any order. Return to (0, 0). Test one player reconnecting mid-route while a second starts at zero, and retry the last stop after recovery. Static route checks and simulated individual progress cannot establish in-game movement or persistence.

## Browser verification

The [catalog checks](../examples/catalog-checks.json) pair each example with a failing change, a reference XZ position where available and a test suite. There are ten bounded template layouts, two Vanilla-generated survival variants, six objective labels and four survival difficulties. Across 27 pinned releases, the four original presets yield 108 static combinations. The eight trials yield another 216. This count excludes gameplay or load qualifications. Use the seed lock to prevent accidental edits and the site list to zoom directly to a marker.

With Playwright and Chrome installed, run `python -B tools/check_editor.py --samples 30`. It opens the checkout offline, checks English and Korean at 320, 768 and 1,440 pixels and uses temporary JSON downloads. On 2027-01-01 with headless Chrome 159.0.8154.113, Windows 11 AMD64, 16 logical CPUs and a 1,440 × 900 viewport, the 30 sample run changed seeds from 43 to 72. It measured input to canvas readiness and then a jump to detail, excluding page load and server time.

| Example | Overview p50 / p95 | Detail p50 / p95 |
| --- | --- | --- |
| River city | 86 / 92 ms | 2 / 3 ms |
| Three districts | 270 / 285 ms | 4 / 6 ms |

## Footprints

See [capacity and recovery](generation-trials.md) for the centered 10,000-block private border, its supported versions and the larger in-memory experiments.

Use the browser controls or import a local JSON file. Area centers use `origin + floor(length / 2)` on each axis. For odd lengths the center block is the middle column. Protective boxes use chunk coordinates with exclusive upper ends. Changing a district name also updates road references. Original city and village inputs share the same untagged format. When importing an unlabelled flat map the editor uses the file name, then the dimensions and features to select a tab. This leaves the input geometry intact.

The shipped [read-only catalog](../assets/map-catalog.js) contains validated examples, bounded schema fields and building surfaces exported by [the catalog builder](../tools/build_catalog.py). Run `python -B tools/build_catalog.py` after changes and `python -B tools/build_catalog.py --check` to detect drift. The CLI always validates the file again. The website has no authority to approve it.

The [farmstead](../examples/farmstead.json) uses a 51 by 51 block field east of the protected center. Its four beds, solid rim and irrigation channels fit within 2,601 columns. Sixteen chunks touch this field. The other 1,495 columns must stay intact. A protected chunk is excluded in full. Move a required site instead of clipping it against protected land.

The dry run counts the union of the rectangles before and after protection. The `minimum_bytes` estimate includes one 4 KiB sector per edited chunk and 8 KiB per touched region. It excludes larger compressed records, side stores, extra copies and backups. A centered border with side 10,000 is separate from a request to edit the full 626 by 626 chunks it touches.

The partial-chunk check is limited to a newly surveyed, pristine flat candidate. It checks the original and proposed edge columns against the managed flat layers, preserves empty side records and stops on unknown or nonempty side effects. This is not a tool for modifying existing worlds.
