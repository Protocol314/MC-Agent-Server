# Install and check multiplayer modpacks

Use a trusted server pack outside the checkout. Install mods and supported configuration files into a new directory. Add `--with-runtime` for a private Java runtime and the pack's exact server loader. Installation leaves the game stopped. A [separate startup test](#test-startup-on-a-copy) runs only on a temporary copy. Keep modded saves out of the [managed Vanilla installer](server-provisioning.md#managed-versions).

## Preview a pack

Run from the repository root after [installing the Python dependencies](../README.md#quick-start). Choose the command for your archive. The examples include Java and the loader. Omit `--with-runtime` for the original content-only workflow.

```sh
python -B -m mcagent modpack-install ../pack.mrpack ../modded-server --with-runtime --dry-run
python -B -m mcagent modpack-install ../pack.zip ../modded-server --with-runtime --dry-run
```

Preview reads the local ZIP without downloads, extraction or writes. The parent folder must exist. Choose a **new destination** outside the repository and `~/.mcagent`. Review the Minecraft version, loader, selected files, `overrides`, `skipped` and `blockers`. Only trust a pack from a source you have verified. Check the Java candidates, loader and game downloads in `runtime_plan`. The preview digest identifies the input and options. It cannot establish that third-party code is safe.

| Archive | What gets installed |
| --- | --- |
| [Modrinth .mrpack](https://support.modrinth.com/en/articles/8802351-modrinth-modpack-format-mrpack) | The installer reads `modrinth.index.json`, selects server files and checks length, SHA-512 and SHA-1 against the manifest. It accepts HTTPS links on `cdn.modrinth.com`. General overrides apply first, then matching paths under `server-overrides/` take precedence. |
| [CurseForge ZIP export](https://support.curseforge.com/support/solutions/articles/9000198500-exporting-a-modpack-for-curseforge-project-submission) | The preview lists project and file IDs from `manifest.json`. During installation the [official API](https://docs.curseforge.com/rest-api/) resolves available Minecraft JARs with distribution explicitly enabled. The installer uses the returned URL, size and SHA-1, then applies the pack's overrides. |

Both formats require v1 metadata and one exact loader. Optional files are skipped by default. Add `--include-optional` to both commands to include them. Modrinth files marked unsupported on servers stay excluded. Explicit Fabric and Quilt client-only JARs are removed during staging. Some mods lack reliable side metadata, especially in client packs.

## Install after review

In a **private operator terminal**, repeat the selected command, replacing `--dry-run` with `--approve` and the reviewed `pack_sha256`. For CurseForge downloads supply `CURSEFORGE_API_KEY` through the private process environment. Keep the key out of chat, command arguments and repository files. The client sends it only to the API and [authenticated edge CDN](https://blog.curseforge.com/introducing-api-key-authentication-for-curseforge-file-downloads/). A [distribution restriction](https://support.curseforge.com/support/solutions/articles/9000207877-project-distribution-toggle), missing official link or disallowed host stops installation.

```sh
python -B -m mcagent modpack-install ../pack.mrpack ../modded-server --with-runtime --approve PACK_SHA256
```

Changes to the archive, destination, Java target or optional-file selection require another preview. Files are staged in a temporary sibling folder. The installer checks the JARs together and publishes the directory only after the checks complete without blockers. On success `installed` is true. The destination contains `mods/`, supported pack data and `mcagent-pack.json` with SHA-256 hashes for installed files and the static report.

- Supported paths include direct `mods/*.jar` and data under `config`, `defaultconfigs`, `global_packs`, `kubejs`, `scripts`, `openloader`, `patchouli_books` and `datapacks`. Inspect the listed exclusions and review all code and scripts before starting a loader. Treat a pack requiring unsupported content as incomplete. World saves, server properties, EULA files and launchers at the pack root are excluded.
- Use only the approved pack in a private, trusted parent directory. Avoid concurrent installers targeting the same path. Archive limits are 256 MiB input, 4 MiB manifest, 10,000 entries, 256 MiB per file, 2 GiB of selected overrides, 8 GiB total payload and 2,048 top-level JARs. Unsupported paths, links and ambiguous filenames are rejected.
- A normal failure cleans up staging. After an abrupt process or host failure, inspect the destination and any `.mcagent-pack-*` staging folder before retrying. To update a pack, install a fresh copy elsewhere and preserve the previous instance for rollback.

## Automatic Java and loader setup

With `--with-runtime`, use an [exact supported game release](server-provisioning.md#managed-versions) and a platform with a pinned Temurin archive. The installer checks the available Java majors in order. It starts at 17 for 1.19.4 through 1.20.4, 21 for 1.20.5 through 1.21.11 and 25 for 26.1 through 26.4.1. It selects the lowest reviewed candidate that passes the static mod checks. Use `--java 21` on both commands to restrict selection to 21, for example if a pack documents a requirement missing from its metadata. Check warnings for unresolved conditions. No matching candidate means no installation.

- Java is local to `.mcagent-runtime/`. The installer checks the pinned Temurin and Mojang SHA-256 hashes. It leaves system Java and `JAVA_HOME` unchanged. An unsupported game or platform can still use content-only installation and offline checks.
- The official [Fabric](https://fabricmc.net/use/server/) and [Quilt](https://quiltmc.org/en/install/server/) installers have pinned versions and hashes. For [Forge](https://files.minecraftforge.net/) and [NeoForge](https://docs.neoforged.net/user/docs/server/), the installer checks the exact artifact against its official Maven SHA-256 and checks the game and loader in its profile. Availability depends on the requested pair. A missing artifact, checksum or unsupported layout stops installation. No alternate loader is substituted.
- Within the supported releases, Forge skips 1.20.5 and 1.21.2. NeoForge starts at 1.20.1. For that release, `neoforge-1.20.1-47.1.106` in a CurseForge export and `47.1.106` in a Modrinth index select the same NeoForge build.
- Installation runs the official loader installer in a clean staging directory. It may download additional libraries. The pack's launch scripts and JVM options are ignored. Review the result's `java`, `runtime.java` (relative executable path), `runtime.launch_args` (relative to the destination), `loader_installed` and `java_installed`. Keep the returned `installation_sha256` privately for comparison before testing.
- **Use a disposable VM or an isolated, low-privilege account without secrets.** Installers and mods run code with that account's privileges. They can access files, the network and other ports. File hashes, a temporary directory and a loopback game listener do not provide an OS sandbox. Inspect mods, scripts and server requirements before proceeding.

## Test startup on a copy

Start with a pristine `--with-runtime` installation. Install again into a new directory if you have a content-only pack or have already run the server. Run these commands in a private operator terminal.

```sh
python -B -m mcagent modpack-verify ../modded-server --dry-run
```

The offline preview checks the receipt, file list, hashes, installed Java and loader arguments. Compare `installation_sha256` with the value you saved at install time. The local receipt is unsigned. Stop if it changed. Check `copy_bytes`, allow extra space for world generation, and choose a free port. Defaults are `--port 25565 --memory-mb 4096 --timeout 300` (startup seconds). Keep any custom options identical on both commands.

Only after reviewing the pack and agreeing to the [Minecraft EULA](https://www.minecraft.net/en-us/eula), substitute the new `verify_sha256` for `VERIFY_SHA256`. The installation approval cannot start the game.

```sh
python -B -m mcagent modpack-verify ../modded-server --approve VERIFY_SHA256 --accept-eula
```

The test rechecks the temporary copy, writes EULA acceptance there and starts the server with online mode, an empty allowlist, a game bind of `127.0.0.1` and remote administration disabled. The copy can generate a world. The test requires a server-thread `Done` record and a stable local listening socket owned by that JVM. It sends `stop` over standard input and allows 60 seconds for clean shutdown. An unavailable process inspection API, crash report, fatal log evidence, timeout or abnormal exit blocks success. Inspect the host after interruptions for leftover processes and `.mcagent-probe-*` folders.

`runtime_verified: true` covers this startup and shutdown only. Test client connections, gameplay, later world generation and restarts separately. The temporary files are removed after the test. The installation remains stopped and has no saved EULA acceptance. Configure any persistent server and review its EULA separately.

For a [private operations design](operations.md#evidence-per-combination), keep a local JSON copy of the exact verification result. Run `python -B -m mcagent ops-pack ../modded-server PROBE.json` to compare the installation and probe without launching another JVM. The result binds one loader, Java build and content fingerprint. Rehearsals cannot promote a pack into the managed map registry.

If Windows temporarily locks the final installation directory, the installer retries only the last same-volume rename up to three times. It rechecks the receipt, file hashes and new destination, and stops on any change. Downloads and installers are never retried by this step.

## Diagnose an existing server offline

```sh
python -B -m mcagent modpack-log ../server/logs/latest.log
```

Pass a plain text console log, debug log or crash report up to 32 MiB. The same analyzer examines console output, latest and debug logs and a crash report during a startup test. It separates fatal Mixin injection and application errors, dependency failures, client-only classes, JVM version mismatches and memory errors from warnings such as overwrite conflicts. Use `mod_ids` and `mixin_configs` as leads. They do not prove which mod caused the failure. Keep raw logs private. A log alone always reports `runtime_verified: false`, including when it contains `Done`. Unusual log formats, missing lines and unreported errors can escape detection.

## Check individual mods

Run offline on a `mods` directory, with or without the original pack. The `--pack` option reads the target game and loader versions. The checker looks at the actual JARs in the directory. It does not audit completeness against the original archive.

```sh
python -B -m mcagent modpack-check ../modded-server/mods --pack ../pack.mrpack --java 21
python -B -m mcagent modpack-check ../server/mods --minecraft 1.20.1 --loader forge --loader-version 47.2.0 --java 17
```

The checker reads [Fabric](https://wiki.fabricmc.net/documentation:fabric_mod_json_spec), [Quilt](https://github.com/QuiltMC/rfcs/blob/main/specification/0002-quilt.mod.json.md), [Forge](https://docs.minecraftforge.net/en/latest/gettingstarted/modfiles/) and [NeoForge](https://docs.neoforged.net/docs/gettingstarted/modfiles/) declarations, including supported embedded JARs. Fabric permits up to three embedded levels for multi-version mods. Other loaders permit two. Total entry, nested archive count and decompression limits still apply.

The checker follows [Fabric Loader's parent rule](https://github.com/FabricMC/fabric-loader/blob/0.20.1/src/main/java/net/fabricmc/loader/impl/discovery/ModSolver.java#L790-L814). A nested declaration is inactive if its hard Minecraft or Fabric Loader constraint rules it out, a direct JAR provides its ID, or its parent is inactive. Copies under other eligible parents still count. Required dependencies include a nested mod’s only eligible parent. Missing required dependencies and aliases still block a direct mod. Distinct embedded files with the same ID can be ambiguous even when they declare the same version. Verify actual selection privately.

The checker evaluates common version predicates and [Maven ranges](https://maven.apache.org/pom.html#version-requirement-specification). Give `--java` to evaluate Java requirements against a target major version. This does not inspect the system JVM.

| Result | How to use it |
| --- | --- |
| `mods_checked` | A local installation preview returns false. The JAR check runs after the files are available or when you use `modpack-check`. |
| `blockers` | Resolve missing required dependencies, duplicate mod IDs, incompatible versions, hard conflicts, unsupported server JARs and explicit load order cycles. For example, a mod requiring library 2 or newer with only library 1 installed blocks publication. |
| `inactive_mods` | For Fabric, review the ID, version, file and reason for each excluded embedded occurrence. Multiple copies may have the same ID. No files are removed. |
| `warnings` | Review recommendations, soft conflicts, ambiguous versions, advanced rules and [optional Fabric submodules](https://wiki.fabricmc.net/documentation:fabric_loader). A warning can coexist with a successful installation. |
| `runtime_verified: false` | Static rules cannot prove successful startup, mixin compatibility, client handshakes or correct gameplay. Verify those on an isolated copy before admitting players. |

Exit code 0 means the requested check, preview or installation completed with no blockers. Code 2 with a JSON report indicates blockers. Input, transfer and integrity errors stop the command with a diagnostic and a nonzero exit code. No missing dependency is silently added or upgraded.
