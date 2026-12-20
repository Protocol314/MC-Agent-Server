"""Simulate console, process identity and sockets. Never run a JVM or a mod."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import psutil

from mcagent import packboot

DONE = b'[12:00:00] [Server thread/INFO]: Done (2.123s)! For help, type "help"\n'
ERROR = (b"[12:00:01] [main/ERROR]: Mixin apply failed example.mixins.json:ThingMixin -> "
         b"game.Class: org.spongepowered.asm.mixin.transformer.throwables.InvalidMixinException: PRIVATE\n")


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.stage = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.java = self.stage / "placeholder"
        self.java.touch()
        self.now = 0
        self.port = 25864
        self.output = DONE
        self.clock = self.enterContext(patch.object(packboot, "time"))
        self.clock.monotonic.side_effect = lambda: self.now
        self.clock.sleep.side_effect = self.tick
        self.bind = self.enterContext(patch.object(packboot.socket, "socket"))
        self.start = self.enterContext(patch.object(packboot.subprocess, "Popen"))
        self.start.side_effect = self.launch
        self.child = Mock(pid=42, returncode=None)
        self.child.poll.side_effect = lambda: self.child.returncode
        self.child.stdin.write.side_effect = self.stop
        self.child.kill.side_effect = lambda: setattr(self.child, "returncode", -9)
        self.proc = self.enterContext(patch.object(packboot.psutil, "Process")).return_value
        self.proc.children.return_value = []
        self.listener = SimpleNamespace(status=psutil.CONN_LISTEN, laddr=("127.0.0.1", self.port))
        self.proc.net_connections.return_value = [self.listener]
        self.wait = self.enterContext(patch.object(packboot.psutil, "wait_procs", return_value=([], [])))

    def tick(self, delay):
        self.now += delay

    def launch(self, argv, **kwargs):
        self.console = kwargs["stdout"]
        self.console.write(self.output)
        self.console.flush()
        return self.child

    def stop(self, command):
        self.child.returncode = 0

    def probe(self, **params):
        options = dict(accept_eula=True, timeout=10, memory_mb=2048, port=self.port)
        return packboot.run_probe(self.stage, self.java, ["-jar", "fabric-server-launch.jar", "nogui"],
                                  **{**options, **params})

    def test_requires_eula_fresh_stage_and_bounds_before_writing(self):
        for invalid in ({"accept_eula": False}, {"accept_eula": 1}, {"port": 5}, {"timeout": 0},
                        {"timeout": 1801}, {"memory_mb": 10}, {"memory_mb": 65536}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.probe(**invalid)
        (self.stage / "server.properties").write_text("keep")
        with self.assertRaises(ValueError):
            self.probe()
        self.assertEqual((self.stage / "server.properties").read_text(), "keep")
        self.assertFalse((self.stage / "eula.txt").exists())
        self.start.assert_not_called()

    def test_private_scope_clean_environment_and_controlled_stop(self):
        secrets = {k: "PRIVATE" for k in ("CURSEFORGE_API_KEY", "MCAGENT_RCON_PASSWORD", "JAVA_TOOL_OPTIONS",
                                           "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "CLASSPATH")}
        with patch.dict(os.environ, secrets):
            result = self.probe()
        self.assertTrue(result["runtime_verified"])
        self.assertEqual(result["exit_code"], 0)
        self.assertTrue(result["listener_verified"] and result["stop_requested"])
        self.assertGreaterEqual(self.now, packboot.STABLE_SECONDS)
        args, kwargs = self.start.call_args
        self.assertEqual(args[0][0], str(self.java))
        self.assertIn("-Xmx2048M", args[0])
        self.assertEqual(args[0][-3:], ["-jar", "fabric-server-launch.jar", "nogui"])
        self.assertFalse(kwargs["shell"])
        self.assertEqual(kwargs["cwd"], self.stage)
        self.assertEqual(kwargs["stdin"], subprocess.PIPE)
        self.assertEqual(kwargs["stderr"], subprocess.STDOUT)
        self.assertFalse(secrets.keys() & kwargs["env"].keys())
        self.assertTrue(Path(kwargs["env"]["HOME"]).is_relative_to(self.stage))
        self.assertEqual((self.stage / "eula.txt").read_text(), "eula=true\n")
        self.assertEqual((self.stage / "whitelist.json").read_text(), "[]\n")
        settings = (self.stage / "server.properties").read_text().splitlines()
        for item in ("server-ip=127.0.0.1", "server-port=25864", "enable-rcon=false",
                     "enable-query=false", "management-server-enabled=false", "online-mode=true",
                     "white-list=true", "enforce-whitelist=true"):
            self.assertIn(item, settings)
        self.child.stdin.write.assert_called_once_with(b"stop\n")
        self.child.kill.assert_not_called()

    def test_port_conflict_stays_offline(self):
        self.bind.return_value.__enter__.return_value.bind.side_effect = OSError
        with self.assertRaisesRegex(ValueError, "port unavailable"):
            self.probe()
        self.start.assert_not_called()

    def test_fatal_mixin_written_during_stop_overrides_done(self):
        def shutdown(command):
            self.console.write(ERROR)
            self.console.flush()
            self.stop(command)

        self.child.stdin.write.side_effect = shutdown
        report = self.probe()
        self.assertTrue(report["done"])
        self.assertFalse(report["runtime_verified"])
        self.assertIn("Mixin", str(report["blockers"]))
        self.assertIn("example.mixins.json", report["mixin_configs"])
        self.assertNotIn("PRIVATE", str(report))

    def test_inspect_file_only_crash_evidence(self):
        def shutdown(command):
            logs = self.stage / "logs"
            logs.mkdir()
            (logs / "latest.log").write_bytes(ERROR)
            (logs / "debug.log").write_bytes(b"java.lang.UnsupportedClassVersionError PRIVATE\n")
            crashes = self.stage / "crash-reports"
            crashes.mkdir()
            (crashes / "crash-1-server.txt").write_text("MixinApplyError crash.mixins.json:Entry PRIVATE")
            self.stop(command)

        self.child.stdin.write.side_effect = shutdown
        report = self.probe()
        self.assertFalse(report["runtime_verified"])
        for message in ("Mixin", "Java", "crash"):
            self.assertIn(message, str(report["blockers"]))
        self.assertIn("crash.mixins.json", report["mixin_configs"])
        self.assertNotIn("PRIVATE", str(report))

    def test_done_without_own_listener_times_out_and_reaps_descendants(self):
        self.proc.net_connections.return_value = []
        other = Mock()
        self.proc.children.return_value = [other]
        result = self.probe()
        self.assertTrue(result["done"])
        self.assertFalse(result["runtime_verified"])
        self.assertIn("startup timed out", str(result["blockers"]))
        self.child.stdin.write.assert_not_called()
        self.child.kill.assert_called_once()
        other.kill.assert_called_once()
        self.wait.assert_called_once()

    def test_listener_without_server_record_does_not_pass(self):
        self.output = b"<someone> " + DONE
        result = self.probe()
        self.assertFalse(result["done"] or result["runtime_verified"])

    def test_children_lingering_after_clean_exit_are_reaped_and_block_verification(self):
        other = Mock()
        self.proc.children.return_value = [other]
        result = self.probe()
        self.assertEqual(result["exit_code"], 0)
        self.assertFalse(result["runtime_verified"])
        self.assertIn("child processes", str(result["blockers"]))
        self.child.kill.assert_not_called()
        other.kill.assert_called_once()
        self.wait.assert_called_once()

    def test_console_truncated_on_shutdown_is_unverifiable(self):
        def truncate(command):
            self.console.truncate(0)
            self.stop(command)

        self.child.stdin.write.side_effect = truncate
        report = self.probe()
        self.assertFalse(report["runtime_verified"])
        self.assertIn("console changed", str(report["blockers"]))

    def test_listener_access_denied_fails_closed(self):
        self.proc.net_connections.side_effect = psutil.AccessDenied(42, "PRIVATE")
        result = self.probe()
        self.assertFalse(result["runtime_verified"])
        self.assertNotIn("PRIVATE", str(result))
        self.child.kill.assert_called_once()

    def test_unexpected_listener_aborts(self):
        self.listener.laddr = ("0.0.0.0", self.port)
        result = self.probe()
        self.assertFalse(result["runtime_verified"])
        self.assertIn("non-loopback", str(result["blockers"]))
        self.child.kill.assert_called_once()

    def test_exit_and_stop_must_be_clean(self):
        self.child.stdin.write.side_effect = lambda command: setattr(self.child, "returncode", 4)
        result = self.probe()
        self.assertTrue(result["done"] and result["stop_requested"])
        self.assertFalse(result["runtime_verified"])
        self.assertEqual(result["exit_code"], 4)

    def test_exit_before_stop_is_a_failure_even_on_zero(self):
        self.child.returncode = 0
        result = self.probe()
        self.assertFalse(result["runtime_verified"])
        self.assertIn("exited before", str(result["blockers"]))

    def test_shutdown_timeout_is_a_failure(self):
        self.child.stdin.write.side_effect = None
        result = self.probe()
        self.assertFalse(result["runtime_verified"])
        self.assertIn("shutdown timed out", str(result["blockers"]))
        self.child.kill.assert_called_once()

    def test_interrupt_cleans_up_and_propagates(self):
        self.clock.sleep.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.probe()
        self.child.kill.assert_called_once()
        self.child.wait.assert_called_once()

    def test_console_bound(self):
        with patch.object(packboot.packlogs, "MAX_LOG", 16):
            report = self.probe()
        self.assertFalse(report["runtime_verified"])
        self.assertIn("log limit", str(report["blockers"]))
        self.child.kill.assert_called_once()
