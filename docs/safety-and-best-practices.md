# Safety, backups and rollback

Operate only on servers and content the operator controls or has explicit permission to manage. Give the parent session a precise scope. Keep the ability to stop changes independent of the coordinator, model and game process.

## Authority and trust

| Default policy | Examples |
| --- | --- |
| May run in the planning workspace | Static validation, design review, estimates, redacted diagnostics |
| Eligible under a recorded operator policy | Bounded changes to managed parcels, scheduled backups, read-only health checks |
| Needs an explicit decision when outside policy | Opening public access, replacing an active world, version conversion, deleting data, restoring over newer player progress |

An execution policy names the target revision, allowed operations, protection rules, maximum cost, deadline, acceptable evidence and recovery route. Reject expired or mismatched decisions. Never infer authority from a successful validation or a note found inside a world.

- Keep operator accounts separate from bots. Avoid global operator grants for workers. Hold administrative secrets only in the controller's protected store. Use secret references in manifests and rotate exposed credentials.
- Treat imported NBT, signs, books, chat, file metadata, log lines and plugin messages as untrusted input. Use typed requests, restrictive parsing and an operation allowlist. Reject requests to run arbitrary commands or select paths outside the target.
- Pin plugin sources and versions. Review executable dependencies independently of world content. Restrict network reach and write access. Redact tokens, personal data, private seeds and connection details before sharing diagnostics.
- Default to preserving player creations. Check current ownership at the moment of effect. A region lease resolves conflicts among workers only. It cannot protect against unrelated player or plugin writes.

## Consistent recovery point

1. Define recovery objectives. **RPO** is the maximum tolerable data loss in time. **RTO** is the maximum acceptable time to restore service. Size cadence and storage around these goals.
2. Obtain the maintenance window, block admission and pause dispatch. Fence writers, drain queued plugin and client operations, stop cleanly and confirm exit. Disable restarts during the hold. Coordinate external databases at the same logical point.
3. Capture the complete instance inventory. Include all dimensions, player data and identity mappings, packs, configs, extension data, database snapshots, version pins and the matching task and receipt journal. Protect secrets separately with a recovery reference.
4. Write a manifest with backup ID, source revision, UTC time, paths, sizes, hashes, application versions and database checkpoints. Verify the copy independently. Retain multiple generations and one protected copy outside the host's failure domain.
5. Restore into an isolated location, verify checksums and inspect world metadata, dimensions, sample chunks and database consistency. Record elapsed time and evidence. A readable archive alone cannot establish runtime readiness. Track any checks that still require authorized runtime observation.
6. Keep the last verified recovery set until a successor is proven and retention permits expiry. Refuse a destructive pass when available space or recovery coverage falls short.

## Emergency stop

The operator's stop control closes the gateway, prevents new claims, invalidates outstanding authorizations and stops worker adapters. Confirm acknowledgements and outstanding queues. If the control plane is unreachable, isolate the write path and pause the service under the operator's recovery policy. Preserve logs, candidate and ledger before intervention. Never clear every lock and resume blindly.

## Rollback decision

- **Unpublished candidate failed.** Keep the active service selection unchanged. Quarantine the candidate and regenerate from the last verified checkpoint.
- **Bounded live error.** Freeze the parcel. Reverse only changes with verified before-images, matching current after-images and unchanged ownership. Review dependent effects on inventories, entities and neighboring chunks.
- **Published release failed.** Stop new writes and preserve the current state. Estimate progress since the recovery point. Report affected players and data loss before choosing a full restore. Restore the matching binary, configuration, worlds and databases into a fresh location. Do not open an upgraded save with an older binary.
- **Before resuming.** Reconcile the restored contents with the independent audit history, advance the epoch, invalidate old leases and run [release checks](verification.md). Confirm the selected instance and record actual recovery time and loss.
