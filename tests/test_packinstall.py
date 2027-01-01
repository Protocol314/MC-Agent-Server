"""Temporary synthetic packs only. No live provider, loader or game."""
import hashlib
import io
import json
import stat
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mcagent import packfetch, packfiles, packinstall
from mcagent.__main__ import main
from tools.check_plan import ROOT


def jar(mod_id, **extra):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as file:
        file.writestr("fabric.mod.json", json.dumps({"schemaVersion": 1, "id": mod_id,
                                                    "version": "1.2.0", **extra}))
    return stream.getvalue()


def item(name, content, server="required"):
    return {"path": name, "env": {"client": "required", "server": server},
            "downloads": ["https://cdn.modrinth.com/data/project/versions/id/file.jar"],
            "fileSize": len(content), "hashes": {"sha512": hashlib.sha512(content).hexdigest(),
                                                 "sha1": hashlib.sha1(content).hexdigest()}}


class PackInstallTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.pack = self.root / "test.mrpack"
        self.dest = self.root / "server"
        self.mod = jar("testmod", depends={"minecraft": "1.21.x", "java": ">=21", "library": ">=1.1"})
        self.file = item("mods/test.jar", self.mod)
        self.index = {"game": "minecraft", "formatVersion": 1,
                      "dependencies": {"minecraft": "1.21.1", "fabric-loader": "0.16.9"},
                      "files": [self.file]}
        self.curse = {"manifestType": "minecraftModpack", "manifestVersion": 1,
                      "minecraft": {"version": "1.21.1", "modLoaders": [{"id": "fabric-0.16.9", "primary": True}]},
                      "files": [{"projectID": 12, "fileID": 34, "required": True}]}
        self.http = self.enterContext(patch.object(packfetch, "_response", side_effect=AssertionError))
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError))

    def archive(self, *entries, curse=False):
        if curse:
            self.pack = self.pack.with_suffix(".zip")
        with zipfile.ZipFile(self.pack, "w", zipfile.ZIP_DEFLATED) as file:
            file.writestr("manifest.json" if curse else "modrinth.index.json",
                          json.dumps(self.curse if curse else self.index))
            for name, data in entries:
                file.writestr(name, data)

    def preview(self, **options):
        return packinstall.install_pack(self.pack, self.dest, java=21, **options)

    def cli(self, *args, status=0):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(list(map(str, args))), status, err.getvalue())
        return json.loads(out.getvalue()) if out.getvalue() else None

    def test_transient_windows_share_violation_retries_only_the_final_rename(self):
        self.archive(("overrides/mods/library.jar", jar("library")))
        approval = self.preview()["pack_sha256"]
        self.http.side_effect = [io.BytesIO(self.mod)]
        original = Path.rename
        attempts = []

        def rename(stage, dest):
            attempts.append((stage, dest))
            if len(attempts) == 1:
                error = PermissionError()
                error.winerror = 5
                raise error
            return original(stage, dest)

        with patch.object(Path, "rename", rename), patch.object(packinstall.time, "sleep") as delay:
            result = self.preview(approve=approval)
        self.assertEqual(attempts, [attempts[0]] * 2)
        delay.assert_called_once()
        self.assertEqual(self.http.call_count, 1)
        self.assertEqual(result["installation_sha256"],
                         hashlib.sha256((self.dest / "mcagent-pack.json").read_bytes()).hexdigest())

    def test_publish_retry_stops_on_collision_changed_input_or_permanent_denial(self):
        for scenario in ("collision", "modified", "denied", "repeated"):
            with self.subTest(scenario=scenario):
                stage, dest = self.root / ("stage-" + scenario), self.root / scenario
                (stage / "mods").mkdir(parents=True)
                path = stage / "mods" / "test.jar"
                path.write_bytes(self.mod)
                files, _ = packinstall.packruntime.inventory(stage, None)
                (stage / "mcagent-pack.json").write_bytes(b"receipt")
                error = PermissionError()
                if scenario != "denied":
                    error.winerror = 32

                def change(_):
                    if scenario == "collision":
                        dest.mkdir()
                    if scenario == "modified":
                        path.write_bytes(b"changed")

                with patch.object(Path, "rename", side_effect=error) as move, \
                     patch.object(packinstall.time, "sleep", side_effect=change), \
                     self.assertRaises((ValueError, PermissionError)):
                    packinstall._publish_stage(stage, dest, b"receipt", None, files)
                self.assertEqual(move.call_count, 4 if scenario == "repeated" else 1)
                self.assertTrue(stage.is_dir())
                self.assertEqual(dest.exists(), scenario == "collision")

    def test_preview_and_install_modrinth_then_check_both_cli_modes(self):
        self.index["files"].extend((item("mods/client.jar", b"unused", "unsupported"),
                                    item("mods/optional.jar", b"unused", "optional")))
        self.archive(("overrides/mods/library.jar", jar("library")),
                     ("overrides/config/server.toml", "old"), ("server-overrides/config/server.toml", "new"),
                     ("overrides/mods/client-extra.jar", jar("client_extra", environment="client")),
                     ("client-overrides/config/ui.toml", "unused"),
                     ("overrides/server.properties", "unused"), ("overrides/eula.txt", "unused"))
        cmd = ("modpack-install", self.pack, self.dest, "--java", "21")
        report = self.cli(*cmd, "--dry-run")
        self.assertEqual(report["downloads"], ["mods/test.jar"])
        self.assertEqual(len(report["skipped"]), 4)
        self.assertTrue(report["dry_run"])
        self.assertFalse(report["mods_checked"])
        self.assertFalse(report["installed"])
        self.assertEqual(list(self.root.iterdir()), [self.pack])
        self.http.assert_not_called()
        self.http.side_effect = [io.BytesIO(self.mod)]
        result = self.cli(*cmd, "--approve", report["pack_sha256"])
        self.assertTrue(result["installed"])
        self.assertTrue(result["mods_checked"])
        self.assertEqual(result["blockers"], [])
        self.assertFalse(result["runtime_verified"] or result["loader_installed"])
        self.assertEqual(len(result["skipped"]), 5)
        self.assertEqual((self.dest / "config/server.toml").read_text(), "new")
        self.assertEqual((self.dest / "mods/test.jar").read_bytes(), self.mod)
        self.assertEqual(self.http.call_count, 1)
        receipt = json.loads((self.dest / "mcagent-pack.json").read_bytes())
        self.assertEqual(set(receipt["files"]), {"mods/test.jar", "mods/library.jar", "config/server.toml"})
        self.assertEqual(receipt["files"]["mods/test.jar"], hashlib.sha256(self.mod).hexdigest())
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["config", "mcagent-pack.json", "mods"])
        self.assertEqual(self.cli("modpack-check", self.dest / "mods", "--pack", self.pack,
                                  "--java", "21")["mods"], result["mods"])
        check = self.cli("modpack-check", self.dest / "mods", "--minecraft", "1.20.1",
                         "--loader", "fabric", "--loader-version", "0.16.9", status=2)
        self.assertTrue(any("minecraft" in text for text in check["blockers"]))

    def test_curseforge_resolves_reviewed_ids_after_approval(self):
        self.curse["overrides"] = "pack"
        self.curse["files"].append({"projectID": 77, "fileID": 88, "required": False})
        self.archive(("pack/mods/library.jar", jar("library")), ("pack/config/x.json", "{}"), curse=True)
        plan = self.preview()
        self.assertEqual(plan["curseforge_files"], [(12, 34)])
        self.assertTrue(plan["requires_curseforge_api_key"])
        self.http.assert_not_called()
        project = {"id": 12, "gameId": 432, "isAvailable": True, "allowModDistribution": True}
        remote = {"id": 34, "gameId": 432, "modId": 12, "isAvailable": True, "fileLength": len(self.mod),
                  "downloadUrl": "https://edge.forgecdn.net/files/1/2/test.jar", "fileName": "test.jar",
                  "hashes": [{"algo": 1, "value": hashlib.sha1(self.mod).hexdigest()}]}
        responses = [io.BytesIO(json.dumps({"data": obj}).encode()) for obj in (project, remote)]
        self.http.side_effect = [*responses, io.BytesIO(self.mod)]
        result = self.preview(approve=plan["pack_sha256"])
        self.assertTrue(result["installed"])
        self.assertEqual((self.dest / "mods/test.jar").read_bytes(), self.mod)
        self.assertTrue((self.dest / "config/x.json").is_file())

    def test_curseforge_exact_override_wins_but_case_collisions_fail(self):
        replacement = jar("replacement")
        with (patch.object(packfetch, "curse_file", return_value={"name": "lib.jar", "size": 5}),
              patch.object(packfetch, "fetch_file", side_effect=AssertionError)):
            self.archive(("overrides/mods/LIB.jar", replacement), curse=True)
            with self.assertRaisesRegex(ValueError, "colliding"):
                self.preview(approve=self.preview()["pack_sha256"])
            self.archive(("overrides/mods/lib.jar", replacement), curse=True)
            result = self.preview(approve=self.preview()["pack_sha256"])
            self.assertTrue(result["installed"])
            self.assertEqual((self.dest / "mods/lib.jar").read_bytes(), replacement)

    def test_interrupted_install_does_not_leave_a_partial_destination(self):
        self.archive(("overrides/mods/library.jar", jar("library")))
        approval = self.preview()["pack_sha256"]
        self.http.side_effect = [io.BytesIO(self.mod)]
        with patch.object(packinstall.modcheck, "check_mods", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.preview(approve=approval)
        self.assertEqual(list(self.root.iterdir()), [self.pack])

    def test_archive_destination_and_options_are_bound_before_network(self):
        self.index["files"].append(item("mods/extra.jar", b"unused", "optional"))
        self.archive()
        plan = self.preview()
        self.assertIn("mods/extra.jar", self.preview(include_optional=True)["downloads"])
        for folder, java, optional in ((self.root / "other", 21, False), (self.dest, 25, False),
                                       (self.dest, 21, True)):
            with self.assertRaisesRegex(ValueError, "review"):
                packinstall.install_pack(self.pack, folder, java=java, include_optional=optional,
                                         approve=plan["pack_sha256"])
        self.archive(("overrides/config/changed.json", "{}"))
        with self.assertRaisesRegex(ValueError, "review"):
            self.preview(approve=plan["pack_sha256"])
        self.http.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_checksum_failure_and_missing_dependency_never_publish(self):
        self.archive()
        approval = self.preview()["pack_sha256"]
        self.http.side_effect = [io.BytesIO(bytes(len(self.mod))), io.BytesIO(self.mod)]
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.preview(approve=approval)
        self.assertEqual(list(self.root.iterdir()), [self.pack])
        result = self.cli("modpack-install", self.pack, self.dest, "--java", "21", "--approve", approval, status=2)
        self.assertIn("testmod: missing required dependency library", result["blockers"])
        self.assertFalse(result["installed"])
        self.assertEqual(list(self.root.iterdir()), [self.pack])

    def test_existing_and_managed_targets_rejected(self):
        self.archive()
        self.dest.mkdir()
        marker = self.dest / "existing.txt"
        marker.write_text("keep")
        for folder in (self.dest, ROOT / "pack", Path.home() / ".mcagent"):
            with self.assertRaises(ValueError):
                packinstall.install_pack(self.pack, folder)
        self.assertEqual(marker.read_text(), "keep")
        self.http.assert_not_called()

    def test_unsafe_and_ambiguous_paths(self):
        for path in ("../mods/evil.jar", "/outside", "mods/..", "C:/test",
                     "config/file:stream", "config/nul.json", "mods/dir/file.jar", "mods/bad.jar.",
                     "config/foo//bar", "config/run.sh"):
            self.archive(("overrides/" + path, b"test"))
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.preview()
        # zipfile sanitizes names when writing. Simulate raw archive names on every OS.
        for separator in (b"\\", b"\x00"):
            self.archive(("overrides/mods/escape.jar", b"test"))
            self.pack.write_bytes(self.pack.read_bytes().replace(b"mods/escape.jar", b"mods" + separator + b"escape.jar"))
            with self.assertRaises(ValueError):
                self.preview()
        link = zipfile.ZipInfo("overrides/config/link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for entries in (((link, "outside"),), (("overrides/mods/TEST.jar", b"collision"),),
                        (("overrides/config/name", "file"), ("overrides/config/name/child", "file"))):
            self.archive(*entries)
            with self.assertRaises(ValueError):
                self.preview()
        self.http.assert_not_called()

    def test_malformed_or_excessive_inputs(self):
        for change in ({"downloads": ["http://localhost/"]}, {"env": {"server": "yes"}},
                       {"hashes": {}}, {"fileSize": True}, {"path": "../mods/x.jar"}):
            with self.subTest(change=change), patch.dict(self.file, change):
                self.archive()
                with self.assertRaises(ValueError):
                    self.preview()
        self.archive(("overrides/config/a.json", "12345"))
        with patch.object(packfiles, "MAX_OVERRIDES", 4), self.assertRaises(ValueError):
            self.preview()
        self.cli("modpack-install", self.pack, self.dest, "--dry-run", "--java", "17", status=2)
        self.http.assert_not_called()
