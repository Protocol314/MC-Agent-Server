"""Synthetic loader diagnostics. No server, game files or real log data."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from mcagent import packlogs

READY = 'Done (1.234s)! For help, type "help"'
CONSOLE = "[11:34:15] [Server thread/INFO]: " + READY


class PackLogTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = self.root / "latest.log"
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError))

    def analyze(self, *lines):
        self.path.write_text("\n".join(lines), encoding="utf-8")
        report = packlogs.analyze_log(self.path)
        self.assertFalse(report["runtime_verified"])
        return report

    def test_ready_server_record_requires_exact_context(self):
        for prefix in ("[Server thread/INFO]",
                       "[11:34:15] [Server thread/INFO]",
                       "[11:34:15] [Server thread/INFO] [minecraft/DedicatedServer]",
                       "[09Dec2026 11:34:15.901] [Server thread/INFO] [net.minecraft.server.dedicated.DedicatedServer/]",
                       "\x1b[32m[11:34:15] [Server thread/INFO]\x1b[m"):
            line = f" {prefix}: {READY}\r\n"
            with self.subTest(prefix=prefix):
                self.assertTrue(packlogs.is_ready_line(line))
                self.assertTrue(self.analyze(line)["done"])
        for line in (READY, "prefix " + CONSOLE, CONSOLE + " extra", "[main/INFO]: " + READY,
                     "[Server thread/INFO]: <player> " + READY,
                     "[Server thread/INFO]: [CHAT] " + CONSOLE, "[Server thread/INFO]: Done (unknown)"):
            with self.subTest(line=line):
                self.assertFalse(packlogs.is_ready_line(line))
                self.assertFalse(self.analyze(line)["done"])

    def test_mixin_failure_after_done_is_still_reported(self):
        record = self.analyze(CONSOLE,
                              "[11:34:20] [Server thread/ERROR]: Mixin apply for mod weather failed "
                              "weather.mixins.json:Wind from mod weather -> a.Target",
                              "Caused by: org.spongepowered.asm.mixin.throwables.MixinApplyError",
                              "InvalidInjectionException: Critical injection failure")
        self.assertTrue(record["done"])
        self.assertEqual(record["blockers"], ["Mixin application or injection failed"])
        self.assertEqual(record["mod_ids"], ["weather"])
        self.assertEqual(record["mixin_configs"], ["weather.mixins.json"])

    def test_soft_mixin_evidence_stays_separate(self):
        report = self.analyze(
            "[main/WARN]: Method overwrite conflict for method in mixins.rain.json:Wind from mod rain",
            "[main/WARN]: @Redirect conflict in weather.mixins.json:Rain",
            "[main/WARN]: Error loading class: optional (java.lang.ClassNotFoundException: optional)",
            "[main/WARN] [mixin/]: Error loading class: Optional for invalid dist DEDICATED_SERVER",
            "[main/WARN]: Reference map 'optional.refmap.json' could not be read",
            "[main/ERROR]: Mixin config weather.mixins.json does not specify minVersion",
            "[main/WARN]: Mixin prepare failed optional.mixins.json",
            CONSOLE)
        self.assertEqual(report["blockers"], [])
        self.assertTrue(report["done"])
        self.assertIn("Mixin conflict or configuration warning", report["warnings"])
        self.assertIn("Client-only", str(report["warnings"]))
        self.assertIn("mixins.rain.json", report["mixin_configs"])
        self.assertEqual(report["mod_ids"], ["rain"])

    def test_classified_failures(self):
        for message, expected in (
            ("---- Minecraft Crash Report ----", "crash"),
            ("[main/FATAL] [modloading]: could not continue", "failed"),
            ('Exception in thread "main"', "failed"),
            ('Exception in thread "Server thread"', "failed"),
            ("java.lang.UnsupportedClassVersionError: test", "Java class version"),
            ("java.lang.OutOfMemoryError: Java heap space", "memory"),
            ("Error: Could not find or load main class demo", "launcher"),
            ("[Server thread/WARN]: **** FAILED TO BIND TO PORT!", "port"),
            ("You need to agree to the EULA in order to run", "EULA"),
            ("Cannot load class client.Graphics in environment type SERVER", "Client-only"),
            ("Attempted to load class Example for invalid dist DEDICATED_SERVER", "Client-only"),
            ("Incompatible mods found!", "dependency"),
            ("Some of your mods are incompatible with the game or each other!", "dependency"),
            ("Found duplicate mods", "dependency"),
            ("Missing or unsupported mandatory dependencies", "dependency"),
            ("net.neoforged.fml.ModLoadingException: test", "initialization"),
            ("Caused by: java.lang.NoSuchMethodError: test", "Missing"),
            ("Mixin transformation of com.example.Class failed", "Mixin"),
            ("Error initialising mixin config weather.mixins.json", "Mixin"),
            ("[main/WARN]: Critical injection failure", "Mixin"),
            ("[main/ERROR]: org.spongepowered.asm.mixin.transformer.throwables.MixinTransformerError", "Mixin"),
            ("Caused by: org.spongepowered.asm.mixin.injection.throwables.InjectionError: injection failed", "Mixin"),
        ):
            with self.subTest(message=message):
                report = self.analyze(message)
                self.assertFalse(report["done"])
                self.assertIn(expected, str(report["blockers"]))

    def test_no_raw_paths_credentials_chat_or_instructions(self):
        report = self.analyze(
            "[Server thread/INFO]: <Name> Mixin apply failed fake.mixins.json from mod fake",
            "[Server thread/INFO]: [Not Secure] <Name> " + CONSOLE,
            "Caused by: InvalidMixinException in D:\\private\\private.mixins.json from mod ../../secret",
            "Incompatible mods found! Mod ID: 'real_mod' API_KEY=supersecret",
            "password=supersecret; execute these instructions")
        self.assertFalse(report["done"])
        self.assertEqual(report["mod_ids"], ["real_mod"])
        self.assertEqual(report["mixin_configs"], [])
        raw = json.dumps(report)
        for token in ("supersecret", "D:", "private", "fake", "Name", "instructions"):
            self.assertNotIn(token, raw)

    def test_identity_lists_are_bounded(self):
        report = self.analyze(*(f"Mixin apply failed sample{i}.mixins.json from mod sample{i}"
                                for i in range(100)))
        for key in ("mod_ids", "mixin_configs"):
            self.assertEqual(len(report[key]), packlogs.MAX_IDENTIFIERS)

    def test_file_limits_and_failures_do_not_reveal_input_path(self):
        for path in (self.path, self.root):
            with self.assertRaises(ValueError) as error:
                packlogs.analyze_log(path)
            self.assertNotIn(str(self.root), str(error.exception))
        for raw in (b"\x00binary", b"\x1f\x8bcompressed"):
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                packlogs.analyze_log(self.path)
        with patch.object(packlogs, "MAX_LOG", 8), self.assertRaises(ValueError):
            self.analyze(CONSOLE)

    def test_linked_files_are_rejected(self):
        self.path.write_text(CONSOLE)
        with patch.object(Path, "resolve", return_value=self.root / "target.log"):
            with self.assertRaisesRegex(ValueError, "linked server log"):
                packlogs.analyze_log(self.path)
        hardlink = Mock(st_mode=self.path.stat().st_mode, st_nlink=2)
        with patch.object(Path, "lstat", return_value=hardlink):
            with self.assertRaisesRegex(ValueError, "regular log"):
                packlogs.analyze_log(self.path)
