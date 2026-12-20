"""Check per-release downloads and runtime selection with synthetic bytes only."""
import hashlib
import io
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from mcagent import installer
from mcagent.versions import RELEASES, resolve


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.fetch = self.enterContext(patch.object(installer, "urlopen"))
        self.enterContext(patch.object(installer.shutil, "which", return_value=None))
        self.enterContext(patch.object(installer.os, "access", return_value=True))
        self.enterContext(patch.dict(os.environ, JAVA_HOME=str(self.home)))
        self.platform = self.enterContext(patch.object(installer, "_platform", return_value="x64_windows"))

    def respond(self, payload):
        response = io.BytesIO(payload)
        response.geturl = lambda: "https://example.invalid/fixture"
        self.fetch.return_value = response

    def test_java_requirement_and_fallback(self):
        (self.home / "bin").mkdir()
        (self.home / "bin" / ("java.exe" if os.name == "nt" else "java")).write_bytes(b"fixture")
        release = self.home / "release"
        release.write_text('JAVA_VERSION="17.0.21"')
        self.assertEqual(installer.java_source(resolve("1.20.4")), "system")
        self.assertEqual(installer.java_source(resolve("1.20.5")), "temurin")
        release.write_text('JAVA_VERSION="21.0.13"')
        self.assertEqual(installer.java_source(resolve("1.21.7")), "system")
        self.assertEqual(installer.java_source(resolve("26.4")), "temurin")
        self.platform.return_value = "unknown"
        self.assertIsNone(installer.java_source(resolve("26.4.1")))
        release.write_text('JAVA_VERSION="25.0.5"')
        self.assertEqual(installer.java_source(resolve("26.4.1")), "system")
        self.fetch.assert_not_called()

    def test_portable_runtime_cache_is_separate_and_verified(self):
        self.assertEqual(installer.JRE_SHA256[17].keys(), installer.JRE_SHA256[21].keys() - {"aarch64_alpine-linux"})
        self.assertEqual(installer.JRE_SHA256[21].keys(), installer.JRE_SHA256[25].keys())
        for major, version in installer.TEMURIN.items():
            with self.subTest(java=major):
                self.respond(b"wrong JRE")
                with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                    installer._java(self.home, major)
                url = (f"https://github.com/adoptium/temurin{major}-binaries/releases/download/"
                       f"jdk-{version.replace('+', '%2B')}/OpenJDK{major}U-jre_x64_windows_"
                       f"hotspot_{version.replace('+', '_')}.zip")
                self.assertEqual(self.fetch.call_args.args[0].full_url, url)
                self.fetch.reset_mock()
                cache = self.home / f"temurin-{version}-x64_windows"
                launcher = cache / "jre/bin/java.exe"
                launcher.parent.mkdir(parents=True)
                launcher.write_bytes(b"fixture")
                (cache / "sha256").write_text(installer._tree_sha256(cache / "jre"), encoding="ascii")
                info = installer._java(self.home, major)
                self.assertEqual(info["java_version"], version)
                self.assertEqual(info["jre_sha256"], installer.JRE_SHA256[major]["x64_windows"])
                launcher.write_bytes(b"modified")
                with self.assertRaisesRegex(ValueError, "JRE checksum mismatch"):
                    installer._java(self.home, major)
                self.fetch.assert_not_called()

    def test_alpine_arm64_requires_system_java_for_17(self):
        self.platform.return_value = "aarch64_alpine-linux"
        self.assertIsNone(installer.java_source(resolve("1.20.1")))
        self.fetch.assert_not_called()

    @patch.object(installer, "_java", return_value={})
    def test_server_download_and_cache(self, java):
        for version, profile in list(RELEASES.items()):
            data = version.encode("ascii")
            fixture = replace(profile, sha256=hashlib.sha256(data).hexdigest())
            with self.subTest(version=version), patch.dict(RELEASES, {version: fixture}):
                self.respond(data)
                info = installer.install_assets(self.home, fixture)
                self.assertEqual(self.fetch.call_args.args[0].full_url, profile.server_url)
                java.assert_called_with(self.home / "assets", profile.java)
                self.assertEqual(info["version"], version)
                self.assertEqual(Path(info["jar"]).name, f"vanilla-{version}.jar")
                self.fetch.reset_mock()
                self.assertEqual(installer.install_assets(self.home, fixture), info)
                Path(info["jar"]).write_bytes(b"modified")
                with self.assertRaisesRegex(ValueError, "installed server checksum mismatch"):
                    installer.install_assets(self.home, fixture)
                self.fetch.assert_not_called()

    def test_reject_unknown_pins_and_corrupt_download(self):
        profile = resolve("26.4.1")
        with self.assertRaisesRegex(ValueError, "unrecognized"):
            installer.install_assets(self.home, replace(profile, sha256="0" * 64))
        self.fetch.assert_not_called()
        self.respond(b"wrong release")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            installer.install_assets(self.home, profile)
        self.assertEqual(list((self.home / "assets").iterdir()), [])
