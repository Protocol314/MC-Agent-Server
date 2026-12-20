"""Exercise installer boundaries with synthetic profiles and no network, JVM or game."""
import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from mcagent import packloader as loaders
from mcagent.modpack import target
from mcagent.versions import resolve

ARGS = "win_args.txt" if os.name == "nt" else "unix_args.txt"
FABRIC = target("1.20.1", "fabric", "0.16.9")
FORGE = target("1.20.1", "forge", "47.2.0")


def profile(game, identity, suffix="", shim=None, has_args=True):
    stream = io.BytesIO()
    path = "{LIBRARY_DIR}/net/minecraft/server/{MINECRAFT_VERSION}/server-{MINECRAFT_VERSION}"
    with zipfile.ZipFile(stream, "w") as jar:
        jar.writestr("install_profile.json", json.dumps(
            {"minecraft": game, "version": identity, "path": shim, "serverJarPath": path + suffix + ".jar"}))
        if has_args:
            jar.writestr("data/win_args.txt", b"mock")
    return stream.getvalue()


class LoaderTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.http = self.enterContext(patch.object(loaders, "HTTPSConnection", side_effect=AssertionError))
        self.run = self.enterContext(patch.object(loaders.subprocess, "run", side_effect=AssertionError))

    def staging(self, name):
        stage = self.root / name
        java = stage / ".mcagent-runtime" / "bin" / ("java.exe" if os.name == "nt" else "java")
        java.parent.mkdir(parents=True)
        java.write_bytes(b"stub")
        return stage, java

    def test_reject_invalid_versions_and_staging_before_network(self):
        for changes in ({"loader_version": "../bin"}, {"loader_version": "@file"},
                        {"loader": "unknown"}, {"minecraft_version": "1.18.2"},
                        {"minecraft_version": "1.20.5", "loader": "forge"},
                        {"minecraft_version": "1.21.2", "loader": "forge"},
                        {"minecraft_version": "1.20", "loader": "neoforge"}):
            with self.assertRaises(ValueError):
                loaders.loader_plan({**FABRIC, **changes})
        stage, java = self.staging("pack")
        with self.assertRaisesRegex(ValueError, "private Java"):
            loaders.install_loader(stage, self.root / "java", FABRIC)
        (stage / "mods").mkdir()
        with self.assertRaisesRegex(ValueError, "clean loader staging"):
            loaders.install_loader(stage, java, FABRIC)

    def test_fabric_and_quilt_install_without_inherited_options_or_scripts(self):
        for loader, version, args, group, host in (
            ("fabric", "0.16.9", ["server", "-mcversion", "1.20.1", "-loader", "0.16.9"],
             "net/fabricmc", "https://maven.fabricmc.net/"),
            ("quilt", "0.27.0", ["install", "server", "1.20.1", "0.27.0"],
             "org/quiltmc", "https://maven.quiltmc.org/repository/release/"),
        ):
            stage, java = self.staging(loader)
            pack = target("1.20.1", loader, version)
            plan = loaders.loader_plan({**pack, "url": "http://example.invalid", "args": ["--bad"]})
            launch = loader + "-server-launch.jar"
            self.assertTrue(plan["url"].startswith(host))
            self.assertRegex(plan["installer_sha256"], "^[a-f0-9]{64}$")
            self.assertEqual(plan["launch_args"], ["-jar", launch, "nogui"])

            def fake(command, *, cwd, env, shell, timeout, **kwargs):
                self.assertFalse(shell)
                self.assertEqual(command[0], str(java))
                self.assertEqual(command[command.index("-jar"):], ["-jar", "installer.jar", *args])
                self.assertTrue(0 < timeout <= 600)
                self.assertTrue(set(secret).isdisjoint(env))
                self.assertTrue(Path(env["HOME"]).is_relative_to(cwd))
                self.assertFalse((cwd / "mods").exists())
                folder = cwd / "server" if loader == "quilt" else cwd
                name = loader + "-loader"
                lib = folder / "libraries" / group / name / version / f"{name}-{version}.jar"
                lib.parent.mkdir(parents=True)
                lib.write_bytes(b"mock")
                (folder / launch).write_bytes(b"mock")
                (folder / "start.sh").write_bytes(b"ignored")
                return subprocess.CompletedProcess(command, 0)

            secret = dict(CURSEFORGE_API_KEY="value", JAVA_TOOL_OPTIONS="test", CLASSPATH=".")
            self.run.side_effect = fake
            with patch.dict(os.environ, secret), patch.object(
                    loaders, "_fetch", side_effect=lambda url, path, pin: path.write_bytes(b"mock")) as get:
                self.assertEqual(loaders.install_loader(stage, java, pack), plan)
            self.assertEqual(get.call_args_list[0].args[::2], (plan["url"], plan["installer_sha256"]))
            game = resolve(pack["minecraft_version"])
            self.assertEqual(get.call_args_list[1].args[::2], (game.server_url, game.sha256))
            self.assertEqual({p.name for p in stage.iterdir()},
                             {"libraries", "server.jar", launch, ".mcagent-runtime"})

    def test_forge_family_coordinates_game_profiles_and_relocatable_args(self):
        for loader, game, version, base, coordinate, identity, suffix in (
            ("forge", "1.20.1", "47.2.0", loaders.FORGE, "net/minecraftforge/forge/1.20.1-47.2.0",
             "1.20.1-forge-47.2.0", ""),
            ("forge", "1.20.3", "49.0.1", loaders.FORGE, "net/minecraftforge/forge/1.20.3-49.0.1",
             "1.20.3-forge49.0.1", "-bundled"),
            ("forge", "26.4.1", "68.0.1", loaders.FORGE, "net/minecraftforge/forge/26.4.1-68.0.1",
             "26.4.1-forge-68.0.1", "-bundled"),
            ("neoforge", "1.20.1", "47.1.106", loaders.NEOFORGE, "net/neoforged/forge/1.20.1-47.1.106",
             "1.20.1-forge-47.1.106", ""),
            ("neoforge", "1.21.1", "21.1.1", loaders.NEOFORGE, "net/neoforged/neoforge/21.1.1",
             "neoforge-21.1.1", ""),
            ("neoforge", "26.4.1", "26.4.1.3-beta", loaders.NEOFORGE, "net/neoforged/neoforge/26.4.1.3-beta",
             "neoforge-26.4.1.3-beta", ""),
        ):
            stage, java = self.staging(identity)
            pack = target(game, loader, version)
            plan = loaders.loader_plan(pack)
            name, release = coordinate.split("/")[-2:]
            self.assertEqual(plan["url"], f"{base}/{coordinate}/{name}-{release}-installer.jar")
            self.assertIsNone(plan["installer_sha256"])
            entry = f"libraries/{coordinate}/{ARGS}"
            self.assertEqual(plan["launch_args"], ["@" + entry, "nogui"])
            shim = f"forge-{release}-shim.jar" if suffix else None
            self.assertEqual(plan.get("shim"), shim)
            artifact = f"net.minecraftforge:forge:{release}:shim" if shim else None
            early = game == "1.20.3"
            raw = profile(game, identity, suffix, artifact, has_args=not early)
            pin = hashlib.sha256(raw).hexdigest()

            def download(url, path, expected=None):
                if path is None:
                    self.assertEqual(url, plan["url"] + ".sha256")
                    return pin
                if url == plan["url"]:
                    self.assertEqual(expected, pin)
                    path.write_bytes(raw)
                else:
                    self.assertEqual(path.name, f"server-{game}{suffix}.jar")
                    path.write_bytes(b"mock")

            def fake(command, *, cwd, **kwargs):
                self.assertEqual(command[-2:], ["installer.jar", "--installServer"])
                if shim:
                    (cwd / shim).write_bytes(b"shim")
                if not early:
                    (cwd / entry).parent.mkdir(parents=True)
                    (cwd / entry).write_text("mock")
                (cwd / "user_jvm_args.txt").write_text("ignored")
                return subprocess.CompletedProcess(command, 0)

            self.run.side_effect = fake
            with patch.object(loaders, "_fetch", side_effect=download):
                result = loaders.install_loader(stage, java, pack)
            self.assertEqual(result, {**plan, "installer_sha256": pin})
            self.assertTrue((stage / entry).is_file())
            expected = {"libraries", ".mcagent-runtime"}
            if shim:
                expected.add(shim)
            if early:
                self.assertEqual((stage / entry).read_text(), f"-jar {shim}\n")
            self.assertEqual({p.name for p in stage.iterdir()}, expected)

    def test_wrong_game_or_version_and_invalid_layout_are_never_run(self):
        stage, java = self.staging("forge")
        for data in (profile("1.21.1", "1.20.1-forge-47.2.0"), profile("1.20.1", "1.20.1-forge-47.2.1"),
                     profile("1.20.1", "1.20.1-forge-47.2.0", shim="wrong"),
                     profile("1.20.1", "1.20.1-forge-47.2.0", "/../../bad"), b"invalid"):
            with patch.object(loaders, "_fetch", side_effect=lambda url, path, *args:
                              path.write_bytes(data) if path else "d" * 64), self.assertRaises(ValueError):
                loaders.install_loader(stage, java, FORGE)
        self.run.assert_not_called()
        self.assertEqual(list(stage.iterdir()), [stage / ".mcagent-runtime"])

    def test_modern_forge_requires_both_shim_and_platform_args(self):
        stage, java = self.staging("modern")
        pack = target("1.21.1", "forge", "52.0.0")
        plan = loaders.loader_plan(pack)
        raw = profile("1.21.1", "1.21.1-forge-52.0.0", "-bundled",
                      "net.minecraftforge:forge:1.21.1-52.0.0:shim", has_args=False)
        for output in (plan["shim"], plan["launch_args"][0][1:]):
            def incomplete(command, *, cwd, **kwargs):
                (cwd / output).parent.mkdir(exist_ok=True, parents=True)
                (cwd / output).write_bytes(b"only one file")
                return subprocess.CompletedProcess(command, 0)

            self.run.side_effect = incomplete
            with patch.object(loaders, "_fetch", side_effect=lambda url, path, *args:
                              path.write_bytes(raw) if path else "d" * 64), self.assertRaisesRegex(
                                  ValueError, "missing or invalid loader output"):
                loaders.install_loader(stage, java, pack)
            self.assertEqual(list(stage.iterdir()), [stage / ".mcagent-runtime"])

    def test_http_digest_check_and_rejection_of_redirects_and_large_files(self):
        url = loaders.loader_plan(FORGE)["url"]
        pin = hashlib.sha256(b"mock").hexdigest()
        self.http.side_effect = None

        def prepare(data, status=200):
            stream = io.BytesIO(data)
            stream.status = status
            self.http.return_value.getresponse.return_value = stream

        prepare(pin.upper().encode() + b"\n")
        self.assertEqual(loaders._fetch(url + ".sha256", None), pin)
        prepare(b"mock")
        loaders._fetch(url, self.root / "ok", pin)
        self.assertEqual((self.root / "ok").read_bytes(), b"mock")
        prepare(b"invalid")
        with self.assertRaisesRegex(ValueError, "checksum"):
            loaders._fetch(url + ".sha256", None)
        prepare(b"mock", 302)
        with self.assertRaisesRegex(ValueError, "302"):
            loaders._fetch(url, self.root / "redirect", pin)
        prepare(b"mock")
        with patch.object(loaders, "MAX_DOWNLOAD", 2), self.assertRaisesRegex(ValueError, "oversized"):
            loaders._fetch(url, self.root / "large", pin)
        prepare(b"incorrect")
        stage, java = self.staging("fabric")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            loaders.install_loader(stage, java, FABRIC)
        self.run.assert_not_called()

    def test_timeout_nonzero_or_missing_launch_files_never_publish(self):
        stage, java = self.staging("pack")
        self.run.side_effect = [subprocess.TimeoutExpired("stub", 600),
                                subprocess.CompletedProcess([], 1), subprocess.CompletedProcess([], 0)]
        with patch.object(loaders, "_fetch", side_effect=lambda url, path, pin: path.write_bytes(b"mock")):
            for reason in ("timed out", "exit code", "missing"):
                with self.assertRaisesRegex(ValueError, reason):
                    loaders.install_loader(stage, java, FABRIC)
                self.assertEqual(list(stage.iterdir()), [stage / ".mcagent-runtime"])
