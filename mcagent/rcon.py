"""Single-session Java Edition RCON transport for short, generated commands."""
import re
import socket
import struct
import time
from contextlib import suppress


class RconError(RuntimeError):
    """A failed exchange leaves any submitted command's outcome uncertain."""


def gametime_ok(reply: str) -> bool:
    """Require an entire English Vanilla response to time query gametime."""
    return type(reply) is str and re.fullmatch(
        r"The time is [0-9]+|The game time is [0-9]+ tick\(s\)", reply
    ) is not None


def _payload(text: str) -> bytes:
    if (type(text) is not str or len(text) > 1446 or not text.strip()
            or not text.isascii() or not text.isprintable()):
        raise RconError("RCON requires 1-1446 printable ASCII bytes")
    return text.encode("ascii")


def _read(sock: socket.socket, count: int, deadline: float) -> bytes:
    data = bytearray()
    while len(data) < count:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RconError("RCON deadline expired")
        sock.settimeout(remaining)
        part = sock.recv(count - len(data))
        if not part:
            raise RconError("Incomplete RCON reply")
        data.extend(part)
    return bytes(data)


class Rcon:
    """One loopback connection. Never reconnect or resend after a failure."""

    def __init__(self, port: int, password: str, timeout: float = 5.0):
        if type(port) is not int or not 1 <= port <= 65535:
            raise RconError("Invalid RCON port")
        if type(timeout) not in (float, int) or not 0 < timeout <= 60:
            raise RconError("Invalid RCON timeout")
        self._port = port
        self._password = _payload(password)
        self._timeout = timeout
        self._sock = None
        self._request_id = 0

    def __enter__(self):
        if self._password is None:
            raise RconError("RCON session already used")
        password, self._password = self._password, None
        try:
            self._sock = socket.create_connection(("127.0.0.1", self._port), self._timeout)
        except OSError:
            raise RconError("Could not connect to local RCON") from None
        self._exchange(3, password)
        return self

    def __exit__(self, *exc):
        self._close()

    def _close(self):
        if self._sock is not None:
            with suppress(OSError):
                self._sock.close()
            self._sock = None

    def command(self, text: str) -> str:
        return self._exchange(2, _payload(text))

    def _exchange(self, kind: int, payload: bytes) -> str:
        sock = self._sock
        if sock is None:
            raise RconError("RCON session is closed")
        self._request_id += 1
        request = struct.pack("<iii", 10 + len(payload), self._request_id, kind)
        deadline = time.monotonic() + self._timeout
        try:
            sock.settimeout(self._timeout)
            sock.sendall(request + payload + b"\0\0")
            size, = struct.unpack("<i", _read(sock, 4, deadline))
            # The adapter expects one short frame. Reject large replies before
            # the server's 4096-byte split point instead of guessing the end.
            if not 10 <= size <= 10 + 1024:
                raise RconError("Unexpected RCON frame size")
            frame = _read(sock, size, deadline)
            reply_id, reply_type = struct.unpack_from("<ii", frame)
            if reply_id == -1:
                raise RconError("RCON authentication rejected")
            if reply_id != self._request_id or reply_type != (2 if kind == 3 else 0):
                raise RconError("Mismatched RCON reply")
            if frame[-2:] != b"\0\0" or (kind == 3 and size != 10):
                raise RconError("Malformed RCON reply")
            text = frame[8:-2].decode("utf-8")
            if text.endswith("\n"):
                text = text[:-1].removesuffix("\r")
            lines = [text]
            if kind == 2 and payload == b"tick query":
                text = text.replace("\r\n", "\n")
                lines = text.split("\n")
            if len(lines) > 4 or any(not line.isprintable() for line in lines):
                raise RconError("Unexpected control character in RCON reply")
            return text
        except RconError:
            self._close()
            raise
        except (OSError, UnicodeDecodeError):
            self._close()
            raise RconError("RCON exchange failed") from None
