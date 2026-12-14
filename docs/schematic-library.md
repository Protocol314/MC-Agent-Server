# Structure catalog

Treat each structure as a versioned input. Keep third-party binaries outside this repository unless redistribution rights are confirmed. A catalog entry points to immutable content by digest. Resolve each requested template in the city brief against the catalog before planning its placement.

| Field group | Required information |
| --- | --- |
| Identity | Stable ID and revision, source, author, license, attribution, file digest and byte size |
| Compatibility | Format and format version, Minecraft DataVersion, required registries, packs, editor and target versions |
| Geometry | Dimensions in blocks, origin, stored offset, facing, allowed rotations, mirror policy, entrances and supports |
| Contents | Air handling, block entities, inventory policy, entities, biomes, scheduled effects, allowed palette |
| Placement | Foundation depth, maximum slope, clearance, neighbor buffer, terrain tags, per-instance change cap |
| Review | Reviewer, evidence revision, approved operations and known exclusions |

## Placement example

Suppose a 7 by 5 by 9 structure has local block corners from (0, 0, 0) to (6, 4, 8). With an unrotated origin at (-20, 64, -35) and stored offset (-3, 0, -4), the first block is (-23, 64, -39). The last is (-17, 68, -31). Its horizontal chunk box is `[-2, -3, -1, -1]` before adding any buffer.

1. Confirm the adapter's origin semantics. Apply the stored offset exactly once. Rotate or mirror around the recorded pivot and transform every corner, door, directional state and connector.
2. Compute the enclosing integer block box and expand it for foundation, clearance and side effects. Convert to the [plan's chunk coordinates](plan-format.md). Reject collisions with protected land or another reservation.
3. Validate block states, palette, inventories, references and world height. Strip or quarantine unexpected commands, executable text events, unknown data and duplicate entity identities. Reject an asset when sanitizing would change required behavior.
4. Compare the proposed replacement mask with the current survey. Pasting air can erase interiors. Ignoring air can seal a stairwell. Choose a mask for the intended structure and inspect the resulting delta.
5. Record the instance ID, asset digest, transform, location, changed count and observed entrances. A retry must recognize an existing instance.

See the [Sponge schematic v3 specification](https://github.com/SpongePowered/Schematic-Specification/blob/master/versions/schematic-3.md) for DataVersion, offset and optional data, and [WorldEdit clipboard behavior](https://worldedit.enginehub.org/en/latest/usage/clipboard/) for relative placement. A structure NBT file and a Sponge schematic require distinct readers.
