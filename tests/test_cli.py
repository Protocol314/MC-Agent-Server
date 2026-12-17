"""Exercise commands down to the transport without opening a socket."""
import contextlib
import io
import os
import re
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mcagent.__main__ import main
from tools.check_plan import ROOT


class Peer:
    """In-memory wire fixture for one placement with a separate operator marker."""
    def __init__(self):
        self.marker = None
        self.block = "minecraft:air"
        self.writes = 0
        self.incoming = b""

    def settimeout(self, timeout):
        pass

    def close(self):
        pass

    def sendall(self, packet):
        size, request, kind = struct.unpack_from("<iii", packet)
        assert size == len(packet)-4 and packet[-2:] == b"\0\0"
        message = packet[12:-2].decode("ascii")
        if kind == 3:
            assert message == "synthetic-password"
            response_type, response = 2, b""
        else:
            assert kind == 2
            response_type, response = 0, self.command(message).encode("ascii")
        self.incoming = struct.pack("<iii", 10 + len(response), request, response_type) + response + b"\0\0"

    def recv(self, count):
        part, self.incoming = self.incoming[:count], self.incoming[count:]
        return part

    def command(self, text):
        assert text.startswith("execute in minecraft:overworld if data storage mcagent:control ")
        if f'{{ticket:"{self.marker}"}} unless entity @a ' not in text:
            return "untrusted-server-response"
        assert text.count(" if loaded ") == 7 and text.count(" if block ") == 7
        assert " if block 24 66 -30 minecraft:stone_bricks " in text
        assert f" if block 24 67 -30 {self.block} " in text
        if text.endswith(" run time query gametime"):
            return "The time is 56"
        expected = "minecraft:lantern[hanging=false,waterlogged=false]"
        assert text.endswith(f" run setblock 24 67 -30 {expected} keep")
        assert self.block == "minecraft:air"
        self.block = expected
        self.writes += 1
        return "Changed the block at 24, 67, -30"


class CliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.job = str(self.home / "new job")
        self.peer = Peer()
        self.enterContext(patch("mcagent.__main__.Path.home", return_value=self.home))
        self.connect = self.enterContext(patch("mcagent.rcon.socket.create_connection", return_value=self.peer))
        self.enterContext(patch.dict(os.environ, {"MCAGENT_RCON_PASSWORD": "synthetic-password"}))

    def invoke(self, *args, result=0):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            code = main(list(args))
        output = stream.getvalue()
        self.assertEqual(code, result, output)
        self.assertNotIn("synthetic-password", output)
        self.assertNotIn("untrusted-server-response", output)
        return output

    def draft(self):
        self.invoke("draft", self.job, "--server", "harbor", "--world", "old-town",
                    "--revision", "r42", "--at", "24", "67", "-30", "--support", "stone_bricks")

    def prepare(self):
        self.draft()
        output = self.invoke("prepare", self.job, "--backup", "b42", "--build", "vanilla-1.21.7",
                             "--protection", "p42", "--protect", "-1", "-1", "1", "1")
        return re.search(r"Ticket ([a-f0-9]{64})", output)[1]

    def test_offline_commands_and_invalid_approval_never_connect(self):
        self.assertIn("SIMULATION", self.invoke("demo"))
        self.invoke("preview", str(ROOT / "examples/live"))
        self.assertFalse((self.home / ".mcagent").exists())
        ticket = self.prepare()
        self.invoke("status")
        self.invoke("apply", "--approve", "bad", result=1)
        self.invoke("verify", result=1)
        self.invoke("close", "--revoked", ticket, "--outcome", "cancelled")
        self.connect.assert_not_called()

    def test_end_to_end_single_effect(self):
        ticket = self.prepare()
        self.invoke("probe", result=1)
        self.invoke("apply", "--approve", ticket, result=1)
        self.assertEqual(self.peer.writes, 0)
        self.peer.marker = ticket
        self.invoke("probe")
        self.assertEqual(self.peer.writes, 0)
        self.invoke("apply", "--approve", ticket)
        self.invoke("apply", "--approve", ticket, result=1)
        self.assertIn("readback=", self.invoke("status"))
        self.invoke("verify")
        self.peer.marker = None
        self.invoke("close", "--revoked", ticket, "--outcome", "reviewed")
        self.assertIn("verified reviewed", self.invoke("status", "--ticket", ticket))
        self.assertEqual(self.peer.writes, 1)
        self.assertEqual(self.connect.call_count, 5)
        self.assertNotIn(b"synthetic-password", (self.home / ".mcagent/ledger.sqlite3").read_bytes())

    def guided(self, approve):
        self.draft()

        def operator(_):
            if not approve:
                return ""
            status = self.invoke("status")
            self.peer.marker = re.search(r"Ticket ([a-f0-9]{64})", status)[1]
            return self.peer.marker

        with patch("builtins.input", side_effect=operator), patch("sys.stdin.isatty", return_value=True), \
                patch("mcagent.__main__.time.sleep"):
            self.invoke("run", self.job, "--backup", "b42", "--build", "vanilla-1.21.7",
                        "--protection", "p42", "--clear", result=0 if approve else 1)

    def test_guided_run_requires_interactive_approval(self):
        self.guided(False)
        self.connect.assert_not_called()
        self.assertIn("State prepared", self.invoke("status"))

    def test_expired_window_does_not_display_install_command_or_connect(self):
        ticket = self.prepare()
        with patch("mcagent.ledger.time.time", return_value=0):
            output = self.invoke("status")
            self.assertNotIn("data merge", output)
            self.assertIn("data remove", output)
            self.invoke("apply", "--approve", ticket, result=1)
        self.connect.assert_not_called()

    def test_guided_run_uses_two_connections_and_stops_before_release(self):
        self.guided(True)
        self.assertEqual(self.connect.call_count, 2)
        self.assertEqual(self.peer.writes, 1)
        self.assertIn("verified (open)", self.invoke("status"))
