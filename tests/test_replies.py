"""Offline English command responses across the managed Vanilla releases."""
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from mcagent import monitor
from mcagent.adapters import AdapterError, Vanilla
from mcagent.rcon import Rcon, gametime_ok
from mcagent.versions import RELEASES, resolve

LEGACY = "The time is 0"
MODERN = "The game time is 12345 tick(s)"
CLOCK = "Clock minecraft:overworld is at 12345 tick(s)"
TIMELINE = "Timeline minecraft:day is at 12345 tick(s)"
TICKS = (
    "The game is running normally\nTarget tick rate: 20.0 per second.\n"
    "Average time per tick: 3.1ms (Target: 50.0ms)\n"
    "Percentiles: P50: 2.2ms P95: 6.5ms P99: 9.0ms. Sample: 100"
)


class ReplyTests(unittest.TestCase):
    def test_guard_accepts_only_exact_gametime_replies(self):
        client = Mock(spec=Rcon)
        adapter = Vanilla(client, "a" * 64)
        cells = {(1, 64, 1): "minecraft:air"}
        for reply in (LEGACY, MODERN):
            client.command.return_value = reply
            self.assertTrue(gametime_ok(reply))
            adapter.check(cells)
        for reply in (None, "", CLOCK, TIMELINE, "The time is 5 tick(s)", "The game time is 5",
                      "The game time is ５ tick(s)", "The game time is -1 tick(s)",
                      MODERN + "\n", "unexpected " + MODERN, MODERN + " extra"):
            with self.subTest(reply=reply):
                client.command.return_value = reply
                self.assertFalse(gametime_ok(reply))
                with self.assertRaises(AdapterError):
                    adapter.check(cells)

    def observe(self, *replies, version="26.4.1", elapsed=1, **resources):
        capacity = {"available_mb": 2048, "disk_free_mb": 4096, **resources}
        with (patch.object(monitor.server, "process") as process,
              patch.object(monitor.server, "client") as client,
              patch.object(monitor, "time") as clock,
              patch.object(monitor.runtime, "capacity", return_value=capacity)):
            process.return_value.memory_info.return_value.rss = 512 << 20
            clock.monotonic.side_effect = [10, 10 + elapsed]
            self.command = client.return_value.__enter__.return_value.command
            self.command.side_effect = replies
            self.sleep = clock.sleep
            return monitor.observe(Path("home"), Path("release"), resolve(version))

    def test_health_with_tick_formats(self):
        legacy = TICKS.replace(". Sample:", ", sample:")
        legacy = legacy.replace("\nTarget", "Target").replace("\nPercent", "Percent")
        first = legacy.replace("is running normally", "runs normally")
        for version in RELEASES:
            parts = tuple(map(int, version.split(".")))
            if parts < (1, 20, 3):
                continue
            time = MODERN if parts >= (26, 1) else LEGACY
            if parts < (1, 20, 5):
                ticks = first
            elif parts < (1, 21, 9):
                ticks = legacy
            else:
                ticks = TICKS
            with self.subTest(version=version):
                result = self.observe(time, ticks, time, version=version)
                self.assertTrue(result["ready"] and result["empty"] and result["healthy"])
                self.assertEqual(result["health_probe"], "tick_query")
                self.assertEqual(result["p95_mspt"], 6.5)
                self.assertEqual(result["target_tps"], 20)
                self.sleep.assert_not_called()

    def test_pre_tick_query_versions_measure_advancement(self):
        for version in ("1.19.4", "1.20", "1.20.1", "1.20.2"):
            with self.subTest(version=version):
                result = self.observe(LEGACY, "The time is 25", "The time is 26", version=version, elapsed=1.25)
                self.assertTrue(result["ready"] and result["empty"] and result["healthy"])
                self.assertEqual(result["health_probe"], "gametime")
                self.assertEqual(result["estimated_tps"], 20)
                self.assertIsNone(result["mspt"])
                self.assertIsNone(result["p95_mspt"])
                self.sleep.assert_called_once_with(1)
                self.assertEqual(self.command.call_args_list, [
                    call("time query gametime"), call("time query gametime"),
                    call("execute unless entity @a run time query gametime")])

    def test_gametime_stalls_errors_resources_and_players(self):
        start, end = "The time is 10", "The time is 30"
        for second, elapsed in ((start, 1), (LEGACY, 1), ("The time is 45", 1), ("The time is 22", 1),
                                (end, 0), ("The time is 70", 3), (MODERN, 1), (end + " extra", 1),
                                ("The time is 2147483647", 1), (RuntimeError(), 1)):
            with self.subTest(reply=second, elapsed=elapsed):
                result = self.observe(start, second, end, version="1.20.1", elapsed=elapsed)
                self.assertFalse(result["healthy"])
        for resources in ({"disk_free_mb": 10}, {"available_mb": 12}):
            self.assertFalse(self.observe(start, end, end, version="1.20.1", **resources)["healthy"])
        self.assertFalse(self.observe(MODERN, version="1.20.1")["ready"])
        self.assertFalse(self.observe(start, end, "Test failed", version="1.20.1")["empty"])

    def test_unknown_messages_never_confirm_health_or_absence(self):
        for reply in (CLOCK, TIMELINE, MODERN + " extra", "Test failed"):
            with self.subTest(reply=reply):
                self.assertFalse(self.observe(reply)["ready"])
                self.assertFalse(self.observe(MODERN, TICKS, reply)["empty"])
        for ticks in (TICKS + " extra", TICKS.replace(". Sample", "X Sample"),
                      TICKS.replace(". Sample", ", Sample"), TICKS.replace("100", "0")):
            with self.subTest(reply=ticks):
                self.assertFalse(self.observe(MODERN, ticks, MODERN)["healthy"])
                self.sleep.assert_not_called()
