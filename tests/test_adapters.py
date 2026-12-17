"""Generated commands and simulated state only. No socket or server access."""
import unittest
from unittest.mock import Mock

from mcagent.adapters import AdapterError, Memory, Vanilla
from mcagent.rcon import Rcon, RconError


AIR = "minecraft:air"
SUPPORT = "minecraft:stone_bricks"
LAMP = "minecraft:lantern[hanging=false,waterlogged=false]"
TICKET = "0123456789abcdef" * 4
POS = (15, 67, -32)
BEFORE = {
    POS: AIR, (15, 66, -32): SUPPORT, (15, 68, -32): AIR,
    (14, 67, -32): AIR, (16, 67, -32): AIR, (15, 67, -33): AIR, (15, 67, -31): AIR,
}
AFTER = {**BEFORE, POS: LAMP}
ACK = "Changed the block at 15, 67, -32"


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock(spec=Rcon)
        self.live = Vanilla(self.client, TICKET)
        self.memory = Memory({(15, 66, -32): SUPPORT})

    def test_guarded_read_write_and_readback(self):
        self.client.command.side_effect = ["The time is 0", ACK, "The time is 45"]
        self.live.check(BEFORE)
        self.live.place(BEFORE, POS, LAMP)
        self.live.check(AFTER)
        probe, change, readback = [call.args[0] for call in self.client.command.call_args_list]
        guard = (
            'execute in minecraft:overworld if data storage mcagent:control '
            f'{{ticket:"{TICKET}"}} unless entity @a'
            ' if loaded 14 67 -32 if loaded 15 66 -32 if loaded 15 67 -33'
            ' if loaded 15 67 -32 if loaded 15 67 -31 if loaded 15 68 -32 if loaded 16 67 -32'
            ' if block 14 67 -32 minecraft:air if block 15 66 -32 minecraft:stone_bricks'
            ' if block 15 67 -33 minecraft:air if block 15 67 -32 minecraft:air'
            ' if block 15 67 -31 minecraft:air if block 15 68 -32 minecraft:air'
            ' if block 16 67 -32 minecraft:air'
        )
        self.assertEqual(probe, guard + " run time query gametime")
        self.assertEqual(change, guard + f" run setblock 15 67 -32 {LAMP} keep")
        self.assertEqual(readback, probe.replace("15 67 -32 minecraft:air", f"15 67 -32 {LAMP}"))

    def test_unrecognized_replies_are_held_and_redacted(self):
        for reply in ("", "Test failed", "The time is 4\nprivate", "The time is ４", ACK):
            self.client.command.return_value = reply
            with self.subTest(reply=reply), self.assertRaises(AdapterError) as error:
                self.live.check(BEFORE)
            self.assertNotIn("private", str(error.exception))
        for reply in ("", ACK + " private", "Changed the block at 16, 67, -32"):
            self.client.command.return_value = reply
            with self.subTest(reply=reply), self.assertRaises(AdapterError) as error:
                self.live.place(BEFORE, POS, LAMP)
            self.assertNotIn("private", str(error.exception))

    def test_lost_response_never_retried(self):
        self.client.command.side_effect = RconError("Lost response")
        with self.assertRaises(RconError):
            self.live.place(BEFORE, POS, LAMP)
        self.client.command.assert_called_once()

    def test_untrusted_input_rejected_before_dispatch(self):
        for ticket in (TICKET[:-1], TICKET + "\n", "x" * 64, None, 'a"} run list'):
            with self.subTest(ticket=ticket), self.assertRaises(AdapterError):
                Vanilla(self.client, ticket)
        for adapter in (self.live, self.memory):
            for cells in ({}, {(0, 0, i): AIR for i in range(8)}, {(True, 1, 0): AIR},
                          {(0, 320, 0): AIR}, {("1", 2, 3): AIR}, {POS: "minecraft:air run list"}):
                with self.subTest(cells=cells), self.assertRaises(AdapterError):
                    adapter.check(cells)
            for cells, pos, desired in (
                (AFTER, POS, LAMP), (BEFORE, POS, AIR), (BEFORE, POS, LAMP + " destroy"),
                (BEFORE, (15, 67, "-32"), LAMP), ({POS: AIR}, POS, LAMP),
                ({**BEFORE, (15, 66, -32): AIR}, POS, LAMP),
                ({**BEFORE, (15, 66, -32): LAMP}, POS, LAMP),
                ({**BEFORE, (15, 66, -32): "minecraft:stone_bricks run list"}, POS, LAMP),
            ):
                with self.subTest(pos=pos, desired=desired), self.assertRaises(AdapterError):
                    adapter.place(cells, pos, desired)
        self.client.command.assert_not_called()
        self.assertNotIn(POS, self.memory.blocks)

    def test_memory_rechecks_and_never_overwrites(self):
        self.memory.check(BEFORE)
        self.memory.blocks[16, 67, -32] = SUPPORT
        with self.assertRaises(AdapterError):
            self.memory.place(BEFORE, POS, LAMP)
        self.assertNotIn(POS, self.memory.blocks)
        del self.memory.blocks[16, 67, -32]
        self.memory.place(BEFORE, POS, LAMP)
        self.memory.check(AFTER)
        with self.assertRaises(AdapterError):
            self.memory.place(BEFORE, POS, LAMP)
        self.assertEqual(self.memory.blocks, {(15, 66, -32): SUPPORT, POS: LAMP})
