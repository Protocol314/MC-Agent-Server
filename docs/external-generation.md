# Generate and edit a candidate world

Use offline work for terrain, roads, district shells and other deterministic bulk changes. Compute proposals in parallel where useful. Give one writer exclusive control of a **stopped, isolated candidate**. Never write into a live save, even when a chunk appears unloaded.

## Locate the data

Resolve `level-name`, server distribution, dimension key, storage version, registry and custom world roots from the actual inventory. A search for the first directory named `region` can select the wrong dimension.

| Layout example | Overworld | Nether | End |
| --- | --- | --- | --- |
| Vanilla before 26.1, typical | world root | `DIM-1/` | `DIM1/` |
| Vanilla 26.1 | `dimensions/minecraft/overworld/` | `dimensions/minecraft/the_nether/` | `dimensions/minecraft/the_end/` |
| Earlier Paper, typical | `world/` | `world_nether/DIM-1/` | `world_the_end/DIM1/` |

The Vanilla paths are relative to the selected world. The earlier Paper examples are relative to a server with the default level name. Check [Java 26.1 world storage changes](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-1) and [Paper migration guidance](https://docs.papermc.io/paper/migration/) for the actual release. Inventory custom dimensions separately. Include shared data, player state, points of interest, entities and external plugin stores.

An Anvil region covers 32 by 32 chunks. For block X -17 and Z 32 the chunk is (-2, 2) and region (-1, 0), so terrain belongs in `r.-1.0.mca`. Use floor division twice, by 16 and then 32. See the [chunk format](https://minecraft.wiki/w/Chunk_format) and [region format](https://minecraft.wiki/w/Region_file_format). A task box reserves only its listed chunks. Preserve all other chunks in the physical region file.

## Work in reproducible passes

1. **Freeze and survey.** Confirm writer shutdown, backup integrity and candidate identity. Inventory chunk status, height range, water, biomes, entrances, claims, structures, portals and player storage. Record unknown or absent chunks. An absent chunk is not a column of air.
2. **Design.** Derive deterministic per-feature randomness from a recorded seed reference, stable feature ID and generator version. Reserve terrain, transit routes, buffers and no-build areas first. Keep constraints separate from stylistic preferences.
3. **Terrain.** Resolve cut and fill volumes, support, water outlets and grade at parcel edges. Preserve a seam band to compare adjacent chunks. Keep the original height survey for rollback and diffing.
4. **Access.** Lay out roads, bridges, approaches and walkable connections before structures. Verify clearances and elevations at each crossing. Do not let parcel workers independently redesign shared roads.
5. **Structures.** Transform catalog assets using [placement rules](schematic-library.md). Check the complete footprint, orientation, support, air policy and entities. Produce a proposed delta with an explicit before-state, after-state and count.
6. **Apply and close.** Recheck the candidate revision. Write one bounded pass, flush, close the editor and reopen read-only. Compare the observed diff with the plan and record a checkpoint. Quarantine the candidate if you cannot account for every write.
7. **Verify and hand off.** Check relevant chunk records, block entities, POI, heightmaps, scheduled effects, lighting and neighbors. Queue runtime checks for anything the editor cannot prove. Pass the exact candidate revision and remaining observations to [verification](verification.md).

## Editing an existing district

Compare the last accepted managed state, current observation and proposed result at each affected coordinate. If current equals the result, record a no-op. If current equals the managed baseline and ownership still permits it, propose the delta. If it differs from both, protect the change and open a conflict. Treat unknown ownership as protected by default.

Do not fake a newer DataVersion, set a chunk's status to complete or assume a server load will fix inconsistent data. A version change, chunk transplant or regenerated dimension needs an explicit conversion procedure on a disposable copy. Preserve the pre-conversion recovery set. If the tool cannot preserve a required field, hold the import.
