# Map presets and deployment format 2

Use the local catalog without a server, network access or configuration changes.

```sh
python -B -m mcagent catalog
python -B -m mcagent catalog farmstead
python -B -m mcagent deploy examples/farmstead.json --dry-run
```

The [registry](../examples/catalog.json) maps trusted preset IDs to local example files. `managed` identifies the four original deployment paths. `design` permits offline review only. A successful dry run can still list blockers. No map setting, validation result or catalog entry grants operator privileges.

## Contract

- The [format 2 schema](../schemas/deployment-v2.schema.json) requires an exact supported Minecraft version, a preset and revision, a signed 64-bit seed and an integer backup interval of 1 to 168 hours. The UTF-8 input must be smaller than 64 KiB. Duplicate keys, fractional numbers and unknown fields are rejected.
- A build area uses an ID, an inclusive block origin in X and Z, and positive width and depth. Its end is exclusive. Protected boxes use half-open **chunk** coordinates. A play border describes the requested center and full side in blocks. It does not authorize generation of that area.
- The controller validates the input again, including any selected version. The review digest binds the config, generator revision, preset content and pinned server file. Change the map or version and repeat the review. Runtime observations like free RAM stay outside this identity.
- Keep the [original examples](server-types.md) unchanged. Do not add a format marker to a legacy map. [Plan v1](plan-format.md) and controller jobs have separate schemas and no deployment rights. Use `deploy` for format 2. Standalone `generate` remains for original flat maps.

## Footprints

The [farmstead](../examples/farmstead.json) uses a 51 by 51 block field east of the protected center. Its four beds, solid rim and irrigation channels fit within 2,601 columns. Sixteen chunks touch this field. The other 1,495 columns must stay intact. A protected chunk is excluded in full. Move a required site instead of clipping it against protected land.

The dry run counts the union of the rectangles before and after protection. The `minimum_bytes` estimate includes one 4 KiB sector per edited chunk and 8 KiB per touched region. It excludes larger compressed records, side stores, extra copies and backups. A centered border with side 10,000 is separate from a request to edit the full 626 by 626 chunks it touches.

The partial-chunk check is limited to a newly surveyed, pristine flat candidate. It checks the original and proposed edge columns against the managed flat layers, preserves empty side records and stops on unknown or nonempty side effects. This is not a tool for modifying existing worlds.
