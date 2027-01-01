"""Offline integration of synthetic packs, private runtime selection and boot approval."""
import hashlib
import io
import json
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mcagent import installer, modpack, packboot, packinstall, packloader, packruntime
from mcagent.__main__ import main


class PackRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.pack = self.root / "test.mrpack"
        self.dest = self.root / "server"
        self.receipt = self.dest / packruntime.RECEIPT
        self.platform = "x64_windows" if os.name == "nt" else "x64_linux"
        self.enterContext(patch.object(installer, "_platform", return_value=self.platform))
        for name in ("socket.create_connection", "subprocess.Popen", "mcagent.installer._system_java",
                     "mcagent.installer._download", "mcagent.packloader._fetch"):
            self.enterContext(patch(name, side_effect=AssertionError))
        self.jre = self.enterContext(patch.object(installer, "portable_java", side_effect=self.fake_java))
        self.loader = self.enterContext(patch.object(packloader, "install_loader", side_effect=self.fake_loader))
        self.probe = self.enterContext(patch.object(packboot, "run_probe", side_effect=AssertionError))
        self.archive()

    def archive(self, java=">=21", curse=False, loader="fabric-loader", version="0.16.9", game="1.20.1"):
        jar = io.BytesIO()
        with zipfile.ZipFile(jar, "w") as bundle:
            if loader.endswith("-loader"):
                bundle.writestr("fabric.mod.json", json.dumps({"schemaVersion": 1, "id": "example",
                                 "version": "1.0.0", "depends": {"java": java}}))
            else:
                name = "mods.toml" if loader == "forge" else "neoforge.mods.toml"
                bundle.writestr("META-INF/" + name,
                                '[[mods]]\nmodId="example"\nversion="1"\n[features.example]\njavaVersion="[21,)"')
        if curse:
            self.pack.unlink()
            self.pack = self.pack.with_suffix(".zip")
        with zipfile.ZipFile(self.pack, "w") as bundle:
            if curse:
                bundle.writestr("manifest.json", json.dumps({
                    "manifestType": "minecraftModpack", "manifestVersion": 1, "overrides": "overrides",
                    "minecraft": {"version": "1.20.1", "modLoaders": [{"id": "fabric-0.16.9", "primary": True}]},
                    "files": []}))
            else:
                bundle.writestr("modrinth.index.json", json.dumps({"game": "minecraft", "formatVersion": 1,
                                "dependencies": {"minecraft": game, loader: version}, "files": []}))
            bundle.writestr("overrides/mods/example.jar", jar.getvalue())

    def fake_java(self, assets, major):
        version = installer.TEMURIN[major]
        folder = assets / f"temurin-{version}-{self.platform}" / "jre"
        binary = folder / "bin" / ("java.exe" if os.name == "nt" else "java")
        binary.parent.mkdir(parents=True)
        binary.write_bytes(b"fixture, no executable code")
        if os.name != "nt":
            (folder / "license").write_bytes(b"synthetic license")
            (folder / "license-copy").symlink_to("license")
        return {"java": str(binary), "java_version": version, "java_sha256": installer._sha256(binary),
                "jre_sha256": installer.JRE_SHA256[major][self.platform]}

    def fake_loader(self, stage, java, target):
        self.assertEqual(list(stage.iterdir()), [stage / packruntime.RUNTIME])
        self.assertTrue(java.is_relative_to(stage / packruntime.RUNTIME))
        plan = packloader.loader_plan(target)
        args = plan["launch_args"]
        if args[0] == "-jar":
            (stage / args[1]).write_bytes(b"fixture")
            (stage / "server.jar").write_bytes(b"fixture")
        else:
            entry = stage / args[0].removeprefix("@")
            entry.parent.mkdir(parents=True)
            entry.write_bytes(b"fixture")
            if "shim" in plan:
                (stage / plan["shim"]).write_bytes(b"fixture")
            plan["installer_sha256"] = "a" * 64
        return plan

    def cli(self, *args, status=0):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = main(list(map(str, args)))
        self.assertEqual(code, status, err.getvalue())
        if out.getvalue():
            return json.loads(out.getvalue())

    def install(self, *options, status=0):
        args = ("modpack-install", self.pack, self.dest, "--with-runtime", *options)
        preview = self.cli(*args, "--dry-run")
        self.assertFalse(preview["installed"] or preview["mods_checked"])
        self.assertEqual(list(self.root.iterdir()), [self.pack])
        self.jre.assert_not_called()
        self.loader.assert_not_called()
        return self.cli(*args, "--approve", preview["pack_sha256"], status=status)

    def test_loader_sharing_retry_rechecks_source_and_destination(self):
        error = PermissionError("brief Windows file lock")
        error.winerror = 5
        for variant in ("released", "changed", "occupied", "persistent"):
            src = self.root / variant
            dest = self.root / (variant+"-out")
            src.mkdir()
            (src / "library").write_bytes(b"approved")
            with self.subTest(variant=variant):
                def unlock(delay):
                    if variant == "occupied":
                        dest.mkdir()
                    if variant == "changed":
                        (src / "library").write_bytes(b"changed")

                calls = []
                original = Path.rename

                def rename(path, target):
                    calls.append(path)
                    if variant == "persistent" or len(calls) == 1:
                        raise error
                    return original(path, target)

                with patch.object(Path, "rename", rename), patch.object(packruntime.time, "sleep", unlock):
                    if variant == "released":
                        packruntime.move_staged(src, dest)
                        self.assertEqual((dest / "library").read_bytes(), b"approved")
                        self.assertEqual(len(calls), 2)
                    else:
                        with self.assertRaises(PermissionError if variant=="persistent" else ValueError):
                            packruntime.move_staged(src, dest)
                        self.assertEqual(len(calls), 4 if variant=="persistent" else 1)
                        self.assertTrue(src.is_dir())

    def test_minimums_and_unsupported_targets(self):
        for game, major in (("1.19.4", 17), ("1.20.4", 17), ("1.20.5", 21), ("1.21.11", 21),
                            ("26.1", 25), ("26.4.1", 25)):
            target = modpack.target(game, "fabric", "0.16.9")
            self.assertEqual(packruntime.plan(target, None)["java_candidates"][0]["major"], major)
        for requested in (17, 21, 26):
            with self.assertRaises(ValueError):
                packruntime.plan(target, requested)
        with self.assertRaises(ValueError):
            packruntime.plan(modpack.target("1.18.2", "forge", "40.2.0"), None)
        with patch.object(installer, "_platform", return_value="unknown"), self.assertRaises(ValueError):
            packruntime.plan(target, None)

    def test_approval_binds_runtime_and_candidates(self):
        args = ("modpack-install", self.pack, self.dest)
        basic = self.cli(*args, "--dry-run")
        plan = self.cli(*args, "--with-runtime", "--dry-run")
        self.assertEqual([c["major"] for c in plan["runtime_plan"]["java_candidates"]], [17, 21, 25])
        self.cli(*args, "--with-runtime", "--approve", basic["pack_sha256"], status=1)
        self.cli(*args, "--with-runtime", "--java", 21, "--approve", plan["pack_sha256"], status=1)
        self.jre.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_auto_select_and_receipt(self):
        result = self.install()
        self.assertEqual(result["java"], 21)
        self.assertTrue(result["java_installed"] and result["loader_installed"])
        self.assertFalse(result["runtime_verified"])
        self.assertEqual(self.jre.call_args.args[1], 21)
        self.assertEqual(result["installation_sha256"], installer._sha256(self.receipt))
        check = self.cli("modpack-verify", self.dest, "--dry-run")
        self.assertEqual(check["installation_sha256"], result["installation_sha256"])
        self.assertFalse(check["runtime_verified"])
        self.assertEqual(check["java_path"], result["runtime"]["java"])
        self.assertFalse(any(file.is_symlink() for file in self.dest.rglob("*")))
        self.probe.assert_not_called()

    def test_curseforge_selects_lowest_matching_major(self):
        self.archive(">=17", curse=True)
        self.assertEqual(self.install()["java"], 17)

    def test_other_loaders_make_relocatable_launch_plans(self):
        for loader, version, game, major in (("quilt-loader", "0.27.0", "1.20.1", 21),
                                             ("forge", "49.0.4", "1.20.4", 21),
                                             ("neoforge", "26.4.1.3-beta", "26.4.1", 25)):
            with self.subTest(loader=loader):
                self.archive(loader=loader, version=version, game=game)
                dest = self.root / loader
                plan = packinstall.install_pack(self.pack, dest, with_runtime=True)
                result = packinstall.install_pack(self.pack, dest, with_runtime=True, approve=plan["pack_sha256"])
                review = packruntime.verify_pack(dest)
                self.assertEqual(review["java"], major)
                self.assertEqual(review["loader_version"], version)
                self.assertEqual(review["launch_args"], result["runtime"]["launch_args"])
                self.assertNotIn(str(self.root), str(review["launch_args"]))
                if loader == "forge":
                    loader_plan = plan["runtime_plan"]["loader"]
                    (dest / loader_plan["shim"]).unlink()
                    receipt = dest / packruntime.RECEIPT
                    recorded = json.loads(receipt.read_bytes())
                    del recorded["files"][loader_plan["shim"]]
                    receipt.write_text(json.dumps(recorded), encoding="ascii")
                    with self.assertRaisesRegex(ValueError, "missing Forge shim"):
                        packruntime.verify_pack(dest)
        self.probe.assert_not_called()

    def test_no_matching_java_no_installer_run(self):
        result = self.install("--java", 17, status=2)
        self.assertIn("java version mismatch", str(result["blockers"]))
        self.archive(">=26")
        self.assertFalse(self.install(status=2)["installed"])
        self.jre.assert_not_called()
        self.loader.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [self.pack])

    def test_partial_loader_install_is_discarded(self):
        self.loader.side_effect = ValueError("installer failed")
        self.install(status=1)
        self.assertEqual(list(self.root.iterdir()), [self.pack])

    def test_boot_requires_separate_approval_eula_and_identical_options(self):
        result = self.install()
        preview = packruntime.verify_pack(self.dest)
        for kwargs in ({"accept_eula": True}, {"approve": preview["verify_sha256"]},
                       {"approve": result["pack_sha256"], "accept_eula": True}):
            with self.assertRaises(ValueError):
                packruntime.verify_pack(self.dest, **kwargs)
        for kwargs in ({"port": 25600}, {"timeout": 60}, {"memory_mb": 2048}):
            with self.assertRaises(ValueError):
                packruntime.verify_pack(self.dest, approve=preview["verify_sha256"], accept_eula=True, **kwargs)
        self.probe.assert_not_called()

    def test_offline_operations_probe_import_requires_bound_installation_and_clean_exit(self):
        self.install()
        report = dict(packruntime.verify_pack(self.dest), dry_run=False, runtime_verified=True,
                      done=True, listener_verified=True, stop_requested=True, exit_code=0)
        path = self.root / "report.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        witness = self.cli("ops-pack", self.dest, path)
        self.assertEqual(witness["content_sha256"], report["installation_sha256"])
        self.assertEqual(witness["java_version"], installer.TEMURIN[report["java"]])
        self.assertNotIn("directory", witness)
        for bad in ({"blockers": ["mixin"]}, {"dry_run": True}, {"exit_code": 1}, {"done": False},
                    {"stop_requested": False}, {"listener_verified": False}, {"runtime_verified": False},
                    {"loader_version": "0.0.1"}, {"port": 25000}, {"installation_sha256": "a"*64}):
            path.write_text(json.dumps({**report, **bad}), encoding="utf-8")
            self.cli("ops-pack", self.dest, path, status=1)
        path.write_text(json.dumps(report), encoding="utf-8")
        (self.dest / "mods" / "example.jar").write_bytes(b"modified")
        self.cli("ops-pack", self.dest, path, status=1)
        self.probe.assert_not_called()

    def test_reject_changed_tree_or_receipt_before_probe(self):
        self.install()
        digest = packruntime.verify_pack(self.dest)["verify_sha256"]
        def rejected():
            with self.assertRaises(ValueError):
                packruntime.verify_pack(self.dest, approve=digest, accept_eula=True)
        path = self.dest / "mods/example.jar"
        data = path.read_bytes()
        path.write_bytes(b"changed")
        rejected()
        path.unlink()
        rejected()
        path.write_bytes(data)
        extra = self.dest / "mods/extra.jar"
        extra.write_bytes(b"added")
        rejected()
        extra.unlink()
        raw = self.receipt.read_bytes()
        for key, value in (("java", "../other"), ("java_sha256", None), ("launch_args", ["-jar", "other"])):
            receipt = json.loads(raw)
            receipt["runtime"][key] = value
            self.receipt.write_text(json.dumps(receipt), encoding="ascii")
            with self.assertRaises(ValueError):
                packruntime.verify_pack(self.dest)
        self.receipt.write_bytes(raw + b"\n")
        rejected()
        self.probe.assert_not_called()

    def test_content_only_receipt_cannot_be_booted(self):
        result = packinstall.install_pack(self.pack, self.dest)
        packinstall.install_pack(self.pack, self.dest, approve=result["pack_sha256"])
        with self.assertRaisesRegex(ValueError, "with-runtime"):
            packruntime.verify_pack(self.dest)

    def test_only_copy_used_then_removed_on_success_and_failure(self):
        self.install()
        args = ("modpack-verify", self.dest, "--port", 25777, "--timeout", 30, "--memory-mb", 1024)
        review = self.cli(*args, "--dry-run")
        def simulate(stage, java, launch_args, **options):
            self.assertEqual(stage.parent, self.root)
            self.assertNotEqual(stage, self.dest)
            self.assertEqual(java, stage / review["java_path"])
            self.assertEqual(launch_args, review["launch_args"])
            self.assertEqual(options, {"port": 25777, "timeout": 30, "memory_mb": 1024, "accept_eula": True})
            self.assertFalse((stage / packruntime.RECEIPT).exists())
            (stage / "mods/example.jar").write_bytes(b"probe mutation")
            return {"runtime_verified": not blocked, "blockers": ["Mixin failure"] if blocked else []}
        self.probe.side_effect = simulate
        for blocked in (False, True):
            result = self.cli(*args, "--approve", review["verify_sha256"], "--accept-eula",
                              status=2 if blocked else 0)
            self.assertEqual(result["runtime_verified"], not blocked)
            self.assertEqual(set(self.root.iterdir()), {self.pack, self.dest})
            self.assertEqual(self.cli(*args, "--dry-run"), review)

    def test_log_cli_reports_fatal_mixin_without_raw_log_or_verified_claim(self):
        path = self.root / "latest.log"
        path.write_text('[12:00:00] [Server thread/INFO]: Done (1.2s)! For help, type "help"\n'
                        'MixinApplyError example.mixins.json:Entry from mod example private-data\n')
        result = self.cli("modpack-log", path, status=2)
        self.assertTrue(result["done"])
        self.assertFalse(result["runtime_verified"])
        self.assertNotIn("private-data", str(result))
        self.assertIn("example.mixins.json", result["mixin_configs"])
