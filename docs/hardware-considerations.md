# Capacity and backpressure

Host labels such as "mini PC" and "workstation" cannot predict a safe bot count. Profile the actual workload. Set independent ceilings for concurrent Codex sessions, connected clients, loaded chunks, block changes, active file writers, tool calls and spending.

## Plan capacity before work

- **Disk.** Reserve room for the active save, candidate, retained local backups, temporary exports, conversion overhead, database snapshots and growth during the window. For a 12 GiB save, one full candidate, two uncompressed local backups and 8 GiB of scratch require 56 GiB total including the original, before reserve. A separate recovery copy needs its own capacity.
- **Memory.** Budget JVM heap and native memory, filesystem cache, plugins, client processes, the controller and peak editor allocations. Avoid running memory-heavy passes simultaneously. Prefer smaller tiles on constrained hosts.
- **CPU and storage.** Measure terrain generation, queue drain, save, compression and restore separately. Parallelize calculation against immutable inputs. Keep a single writer on each stopped candidate.
- **Platform.** On ARM or headless machines, confirm the exact Java build, native dependencies, Node.js libraries and CLI support. Move unsupported offline processing to a compatible host and verify transfer digests.
- **Network.** Account for client traffic, storage transfer, latency and disconnections. Keep administrative traffic private. A lost connection requires reconciliation.

## Example control policy

At the standard 20 ticks per second the target tick interval is 50 ms. [Paper's scheduler guide](https://docs.papermc.io/paper/dev/scheduler/) explains why tick counts stretch under load. Use coordinator time for lease deadlines.

For an authorized deployment, first measure normal player load without automation. Track the 95th percentile of milliseconds per tick (MSPT), queue age, free disk, memory pressure, save time and errors. The following values illustrate a policy for that tick rate. Tune them against the recorded baseline.

| Observation over one-minute windows | Response |
| --- | --- |
| No baseline or stale telemetry | Hold new writes until health is known |
| Below 35 ms for five windows with healthy reserves | Admit one additional live task up to the configured cap |
| 35 to below 45 ms | Keep concurrency steady |
| 45 to below 50 ms for two windows | Halve active dispatch capacity and defer new chunk loads |
| 50 ms or more, storage below reserve, or integrity error | Stop dispatch, drain or fence workers and investigate |

A stop overrides all increases. Reopen only after the fault clears and the recovery window passes. Start with a single live writer. If it overloads the host, lower the per-operation size or move the work to a stopped candidate. Adding Codex workers cannot fix a saturated game loop.
