"""Byte-level tests using an in-memory peer. Never connect to a server."""
import struct
import unittest
from unittest.mock import patch

from mcagent.rcon import Rcon, RconError


def packet(request_id, kind, data=b""):
    return struct.pack("<iii", len(data) + 10, request_id, kind) + data + b"\0\0"


AUTH_OK = packet(1, 2)


class FakeSocket:
    def __init__(self, incoming):
        self.incoming = incoming
        self.sent = []
        self.closed = False

    def settimeout(self, value):
        assert value > 0

    def recv(self, count):
        # Force the length prefix and body to span multiple TCP reads.
        size = min(count, 3)
        data, self.incoming = self.incoming[:size], self.incoming[size:]
        return data

    def sendall(self, data):
        self.sent.append(data)

    def close(self):
        self.closed = True


class RconTests(unittest.TestCase):
    def setUp(self):
        self.connect = self.enterContext(patch("mcagent.rcon.socket.create_connection"))

    def test_fragmented_exchange(self):
        peer = FakeSocket(AUTH_OK + packet(2, 0, b"ok\r\n") + packet(3, 0))
        self.connect.return_value = peer
        with Rcon(25575, "synthetic") as client:
            self.assertEqual(client.command("time query daytime"), "ok")
            self.assertEqual(client.command("list"), "")
        self.connect.assert_called_once_with(("127.0.0.1", 25575), 5.0)
        self.assertTrue(peer.closed)
        self.assertEqual(peer.sent, [
            packet(1, 3, b"synthetic"),
            packet(2, 2, b"time query daytime"),
            packet(3, 2, b"list"),
        ])
        with self.assertRaises(RconError):
            client.command("list")

    def test_invalid_configuration_never_connects(self):
        for port in (True, 0, 65536, "25575"):
            with self.assertRaises(RconError):
                Rcon(port, "synthetic")
        for timeout in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(RconError):
                Rcon(25575, "synthetic", timeout)
        for password in ("", " ", "abc\0", "abc\n", "a" * 1447, None):
            with self.assertRaises(RconError):
                Rcon(25575, password)
        self.connect.assert_not_called()

    def test_auth_failure_closes_before_command(self):
        for reply in (packet(-1, 2), packet(2, 2), packet(1, 0),
                      packet(1, 2, b"synthetic"), AUTH_OK[:-1]):
            with self.subTest(reply=reply):
                peer = self.connect.return_value = FakeSocket(reply)
                with self.assertRaises(RconError) as caught:
                    with Rcon(25575, "synthetic"):
                        self.fail("Invalid login was accepted")
                self.assertNotIn("synthetic", str(caught.exception))
                self.assertTrue(peer.closed)
                self.assertEqual(len(peer.sent), 1)

    def test_reject_bad_command_before_sending(self):
        peer = self.connect.return_value = FakeSocket(AUTH_OK)
        with Rcon(25575, "synthetic") as client:
            for command in ("", "list\nlist", "x\r", "x\0", "x\t", "x" * 1447):
                with self.assertRaises(RconError):
                    client.command(command)
        self.assertEqual(len(peer.sent), 1)

    def test_bad_frame_invalidates_session_without_retry(self):
        replies = (
            b"", b"\x01", struct.pack("<i", -1), struct.pack("<i", 9),
            packet(2, 0, b"x" * 4096), packet(2, 0)[:-1], packet(2, 0)[:-1] + b"x",
            packet(1, 0), packet(2, 2), packet(2, 0, b"private\0"),
            packet(2, 0, b"ok\nprivate"), packet(2, 0, b"\xffprivate"), packet(2, 0, b"ok\r"),
        )
        for index, reply in enumerate(replies):
            with self.subTest(case=index):
                peer = self.connect.return_value = FakeSocket(AUTH_OK + reply)
                with Rcon(25575, "synthetic") as client:
                    with self.assertRaises(RconError) as caught:
                        client.command("list")
                    self.assertNotIn("private", str(caught.exception))
                    self.assertTrue(peer.closed)
                    with self.assertRaises(RconError):
                        client.command("list")
                self.assertEqual(len(peer.sent), 2)

    def test_deadline_covers_all_partial_reads(self):
        peer = self.connect.return_value = FakeSocket(AUTH_OK + packet(2, 0))
        with Rcon(25575, "synthetic", 1) as client:
            with patch("mcagent.rcon.time.monotonic", side_effect=[1, 1.4, 1.8, 2.1]):
                with self.assertRaisesRegex(RconError, "deadline"):
                    client.command("list")
        self.assertTrue(peer.closed)
        self.assertEqual(len(peer.sent), 2)

    def test_socket_errors_redacted(self):
        self.connect.side_effect = OSError("private")
        with self.assertRaises(RconError) as caught:
            with Rcon(25575, "synthetic"):
                self.fail("Unexpected connection")
        self.assertNotIn("private", str(caught.exception))
        self.connect.assert_called_once()
