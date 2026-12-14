# Adapter selection

Select capabilities for the exact version tuple in the [release inventory](server-provisioning.md). A library name or a successful import is insufficient evidence of save compatibility. Record the tool build, input and output versions, platform, observed result and unsupported fields.

| Need | Candidate and upstream reference | Boundary to verify |
| --- | --- | --- |
| Survey or edit a stopped save | [Amulet Core](https://github.com/Amulet-Team/Amulet-Core) | Check Java save support, translation loss, entity and block entity handling, close and reopen behavior. |
| Select or transfer chunks | [MCA Selector CLI](https://github.com/Querz/mcaselector/wiki/CLI-Mode) | First export and review the selection. Check [supported versions](https://github.com/Querz/mcaselector/wiki/Supported-Versions), dimension root, related stores and offsets. |
| Parse a known NBT document | [nbtlib](https://github.com/vberlier/nbtlib) | NBT parsing alone does not resolve region storage, registry IDs or migrations. |
| Copy a structure | [WorldEdit clipboard](https://worldedit.enginehub.org/en/latest/usage/clipboard/) | Check actor context, relative origin, air mask, biomes and entities. A console may lack the required player selection. |
| Observe or interact as a player | [Mineflayer](https://github.com/PrismarineJS/mineflayer) | Pin Node.js, library, protocol and plugins. Authenticate dedicated authorized accounts. Isolate cached tokens. Validate reach, path and server-side acknowledgement. |
| Inspect server state | [Java 1.21.9 management protocol](https://feedback.minecraft.net/hc/en-us/articles/39966147272589-Minecraft-Java-Edition-1-21-9-The-Copper-Age) | On supported servers inspect `rpc.discover` and allowlist required methods. The JSON-RPC WebSocket API covers management functions. Do not assume block-edit access. |
| Profile an active Paper instance | [Paper profiling](https://docs.papermc.io/paper/profiling/) | Paper bundles spark starting in 1.21. Review report contents and sharing destinations before capture. |
| Serialize local task claims | [SQLite transactions](https://www.sqlite.org/lang_transaction.html) | Use a short local write transaction, explicit conflict checks and bounded retry on contention. |

## Choosing a live path

- A server-side plugin can check coordinates, ownership, lease generation and current state at mutation time. Prefer it where enforcement must be immediate. Validate thread and scheduling requirements for the chosen server.
- A player client is useful for reachability or context-sensitive placement. A client-side "stop" cannot retract actions already accepted by the server. Combine it with server-side protections and isolate the work area.
- Local console and RCON are privileged command surfaces. Keep RCON off unless the operator needs it. An isolated controller may render a small allowlist of commands from validated typed arguments. Never give workers a general command channel. Scope, coordinate system and actor context must be explicit.
- Where management is necessary, prefer authenticated, protected local access. Verify transport security, peer identity and secret storage for the actual adapter. Do not expose administrative listeners to players.

## Compatibility decision

For each required operation record **supported**, **unsupported** or **unknown**. A supported operation needs evidence from the same combination of version, dimension layout, registry, tool and feature. A schematic reader that drops inventories may be acceptable for a plain wall with no block entities. It cannot import a stocked shop. When a required operation is unknown, keep it blocked and propose a smaller supported change or a different adapter.

Optional pregeneration, audit plugins and rollback tools can reduce load or help investigations. Include their queues and data stores in drain, backup and recovery procedures. None substitutes for a consistent baseline.
