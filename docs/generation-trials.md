# Capacity and recovery for managed Vanilla maps

## Select the boundary independently

Choose **Play border** on a format 2 example such as Harbor. Set the center to `[0, 0]` and the full width to `10000` for the optional border. Check the chosen file with `python -B -m mcagent deploy my-harbor.json --dry-run`. Natural terrain writes zero offline chunks. A 1,024-square harbor inside this border with the four protected chunks edits 4,092.

Vanilla introduced per-dimension borders in [Java Edition 1.21.9](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21-9). Frontier requires a centered width of 1,024 to 400,000. Resource Cycle requires 512 to 100,000. On earlier releases the controller sets and checks their shared border from the Overworld. On 1.21.9 and newer it checks all three dimensions. Other format 2 maps allow an optional centered width of 10,000 on 1.21.9 and newer. Other boundary requests remain in review.

Only a fresh private installation may initialize the boundary. The controller requires an empty server, a confirmed center and a read-back of the diameter for every applicable dimension. Later boots check the diameter without changing it. An unrecognized reply, failed query or difference holds the release. The private operator must confirm the center, portals, spawn safety, relog and restored boundary on a matching server before admission. No in-game observation is bundled with these tests.

## Check the workspace

The `border_geometry` section counts intersecting chunks by rounding outward. The `disk_budget` section separately counts editable chunks. The theoretical minimum is one 4 KiB sector per edited chunk plus two header sectors per region. The initial working budget allows four sectors per edited chunk, an additional candidate, a backup, a recovery copy, space for the largest temporary region and 4 GiB of reserve. The first preview has no private baseline inventory. Generation measures it before the copy and rechecks free space before each publication.

These figures exclude future exploration and additional backups. Account for the actual host, dimensions, mods and retention. If space drops, pause and provision space outside the release tree. Do not delete a baseline to enable a job.

## Resume a stopped candidate

The format 2 writer records the source revision, approval, candidate identity and before/after hashes of every affected region, entity store and POI store. The input revision also binds the generator and protection. Only one writer may publish changes while the server is stopped.

1. Re-run the original preview and inspect status. Never reuse an approval after changing a setting.
2. After an ordinary interruption, the operator can repeat the same approved command. A completed region is skipped only after its checksums match. If a write stopped between stores, each file must match its original or its approved replacement. The writer re-creates and compares the proposed group before finishing a partial group.
3. An unknown file state or corrupt checkpoint creates a local `generation.held.json` hold during execution. No release is switched. Preserve the original, private candidate and checkpoint for reconciliation. Recover a matching verified backup in a separate private home if necessary. Never bypass a hold by blindly deleting the marker.
4. `status` and `daemon status` report `backup_schedule` with UTC Unix timestamps for last success and due time, seconds overdue and an attention flag. If a session keeps the server busy, plan an empty window. No forced exit is scheduled. A completed restore records elapsed seconds. Verify the restored release privately before admission.

The [recovery tests](../tests/test_generation_recovery.py) inject failures before and after each store swap, loss of the completion record, a low-space check, an altered proposal and a corrupt journal. They compare retained records and the original inputs. The original unversioned deployment format keeps its previous checkpoint contract.

## Reproduce the offline experiment

From the repository root, run the [measurement tool](../tools/measure_generation.py). It discards each in-memory region after parsing and comparison. It writes no saves, launches no JVM and cannot approve a production job.

```sh
python -B tools/measure_generation.py --mode sample
python -B tools/measure_generation.py --mode selected --workers 1
python -B tools/measure_generation.py --mode full --workers 2
```

The sample covers grass, housing, water and stairs. The selected test uses a 1,024-square harbor with four protected chunks. The full experiment pads the central three-district layout with flat terrain to 8,192 × 8,192, with no exclusion in that synthetic input. Identical plain columns share one independently decoded template per release. Only their two coordinate tags vary. [The capacity tests](../tests/test_capacity.py) compare this path byte-for-byte with standard encoding, independently decode both boundary coordinates and compare one and two workers.

On 2027-01-01, Windows AMD64, 16 logical CPUs, Java Edition data format 26.4.1, seed 42. Time includes generation, encoding, serialization and read-back in memory. The RSS column is the highest per-process sample at a batch boundary. These local measurements reflect the test machine.

| Test | Chunks | Batches | Workers | Total serialized bytes | Time | Chunks/s | Sampled RSS bytes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sample | 36 | 4 | 1 | 180,224 | 0.285 s | 126.2 | 43,565,056 |
| Selected | 4,092 | 4 | 1 | 16,793,600 | 17.268 s | 237.0 | 44,236,800 |
| Full | 262,144 | 256 | 2 | 1,075,838,976 | 278.597 s | 940.9 | 50,671,616 |

The full in-memory run produced `650ef12369cab7edbe52063550f1bb89935fdc82d50397f9cf8a8e3d40e8de63` over ordered region identities and content digests. The geometry comparison retained four chunk rectangles and two region rectangles at both 10,000 and 400,000 blocks. The peak allocations measured by Python during the comparison were 3,096 and 2,528 bytes respectively. The border intersected 391,876 versus 625,000,000 chunks.

The 4,096 side and 65,536 writable chunk limits remain active. The lab does not qualify an 8,192 or 16,384 production write. Disk flush time, backup and restore time, memory under play and real server performance require operator measurements on the intended hardware. See [verification](verification.md).
