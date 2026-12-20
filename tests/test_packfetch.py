"""Exercise pack downloads with synthetic metadata and in-memory HTTP responses only."""
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from mcagent import packfetch

MODRINTH = "https://cdn.modrinth.com/data/example/versions/abc/file.jar"
EDGE = "https://edge.forgecdn.net/files/1234/567/file.jar"
MEDIA = "https://mediafilez.forgecdn.net/files/1234/567/file.jar"
PAYLOAD = b"fixture"
SHA1 = hashlib.sha1(PAYLOAD).hexdigest()
HASHES = {"sha1": SHA1, "sha512": hashlib.sha512(PAYLOAD).hexdigest()}


class FetchTests(unittest.TestCase):
    def setUp(self):
        self.dest = Path(self.enterContext(tempfile.TemporaryDirectory())) / "download"
        self.enterContext(patch.dict(os.environ, CURSEFORGE_API_KEY="synthetic-key"))
        self.connections = []
        self.https = self.enterContext(patch.object(packfetch, "HTTPSConnection", side_effect=self.connections))
        self.project = {"id": 555, "gameId": 432, "isAvailable": True, "allowModDistribution": True}
        self.file = {"id": 1234567, "modId": 555, "gameId": 432, "isAvailable": True,
                     "downloadUrl": EDGE, "fileName": "file.jar", "fileLength": len(PAYLOAD),
                     "hashes": [{"algo": 2, "value": "ignored"}, {"algo": 1, "value": SHA1}]}

    def respond(self, body=PAYLOAD, status=200, location=None):
        if isinstance(body, dict):
            body = json.dumps({"data": body}).encode("utf-8")
        response = io.BytesIO(body)
        response.status = status
        response.getheader = lambda name: location if name == "Location" else None
        connection = Mock()
        connection.getresponse.return_value = response
        self.connections.append(connection)
        return connection

    def fetch(self, url=MODRINTH, size=len(PAYLOAD), hashes=HASHES):
        packfetch.fetch_file(url, self.dest, size, hashes, provider="modrinth")

    def test_modrinth_validates_every_declared_hash_and_never_overwrites(self):
        connection = self.respond()
        self.fetch(hashes={k: v.upper() for k, v in HASHES.items()})
        self.assertEqual(self.dest.read_bytes(), PAYLOAD)
        self.assertNotIn("x-api-key", connection.request.call_args.kwargs["headers"])
        with self.assertRaises(FileExistsError):
            self.fetch()
        self.assertEqual(self.dest.read_bytes(), PAYLOAD)
        self.https.assert_called_once()

    def test_curseforge_resolves_exact_file_and_confines_key_to_api_and_edge(self):
        project, file = self.respond(self.project), self.respond(self.file)
        meta = packfetch.curse_file(555, 1234567)
        self.assertEqual(meta, {"name": "file.jar", "url": EDGE, "size": len(PAYLOAD), "hashes": {"sha1": SHA1}})
        self.assertEqual(project.request.call_args.args, ("GET", "/v1/mods/555"))
        self.assertEqual(file.request.call_args.args, ("GET", "/v1/mods/555/files/1234567"))
        edge, media = self.respond(status=302, location=MEDIA), self.respond()
        packfetch.fetch_file(meta["url"], self.dest, meta["size"], meta["hashes"], provider="curseforge")
        self.assertEqual(self.dest.read_bytes(), PAYLOAD)
        self.assertEqual([c.args[0] for c in self.https.call_args_list],
                         ["api.curseforge.com", "api.curseforge.com", "edge.forgecdn.net", "mediafilez.forgecdn.net"])
        for connection in (project, file, edge):
            self.assertEqual(connection.request.call_args.kwargs["headers"]["x-api-key"], "synthetic-key")
        self.assertNotIn("x-api-key", media.request.call_args.kwargs["headers"])

    def test_unavailable_or_restricted_data(self):
        for change in ({"id": 556}, {"isAvailable": False}, {"gameId": 123},
                       {"allowModDistribution": False}, {"allowModDistribution": None}):
            self.respond({**self.project, **change})
            with self.subTest(project=change), self.assertRaises(ValueError):
                packfetch.curse_file(555, 1234567)
        for change in ({"id": 1234568}, {"modId": 556}, {"gameId": 123}, {"downloadUrl": None},
                       {"downloadUrl": MODRINTH}, {"isAvailable": False}, {"fileName": "../file.jar"},
                       {"fileName": "mods\\file.jar"}, {"fileName": "client.exe"}, {"fileLength": -1},
                       {"hashes": [{"algo": 2, "value": SHA1}]}, {"hashes": self.file["hashes"] * 2}):
            self.respond(self.project)
            self.respond({**self.file, **change})
            with self.subTest(file=change), self.assertRaises(ValueError):
                packfetch.curse_file(555, 1234567)

    def test_reject_untrusted_inputs_before_transfer(self):
        for url in ("http://cdn.modrinth.com/file.jar", "https://cdn.modrinth.com.example.org/file.jar",
                    "https://user@cdn.modrinth.com/file.jar", "https://cdn.modrinth.com:81/file.jar",
                    "https://cdn.modrinth.com/%2e%2e/file.jar", "https://cdn.modrinth.com/%5cfile.jar",
                    MODRINTH + "#foo", MODRINTH + "?q=key", MODRINTH + "\r", EDGE, None):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.fetch(url=url)
        for hashes in ({}, {"sha1": SHA1}, {"sha512": HASHES["sha512"]}, {**HASHES, "sha512": "g" * 128}):
            with self.subTest(hashes=hashes), self.assertRaises(ValueError):
                self.fetch(hashes=hashes)
        for size in (0, True, 1.5, packfetch.MAX_FILE + 1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                self.fetch(size=size)
        for id_value in (-1, True, "2", 1 << 31):
            with self.subTest(id_value=id_value), self.assertRaises(ValueError):
                packfetch.curse_file(555, id_value)
        self.https.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_reject_bad_hash_or_length_and_remove_partial_file(self):
        for size, hashes in ((1, HASHES), (100, HASHES), (len(PAYLOAD), {**HASHES, "sha512": "a" * 128}),
                             (len(PAYLOAD), {**HASHES, "sha1": "a" * 40})):
            self.respond()
            with self.subTest(size=size, hashes=hashes), self.assertRaises(ValueError):
                self.fetch(size=size, hashes=hashes)
            self.assertFalse(self.dest.exists())

    def test_streaming_and_interruption(self):
        payload = PAYLOAD * 200000
        hashes = {k: hashlib.new(k, payload).hexdigest() for k in HASHES}
        connection = self.respond(payload)
        response = connection.getresponse.return_value
        response.read = Mock(wraps=response.read)
        self.fetch(size=len(payload), hashes=hashes)
        self.assertEqual(self.dest.read_bytes(), payload)
        self.assertEqual([call.args[0] for call in response.read.call_args_list],
                         [1 << 20, len(payload) - (1 << 20) + 1, 1])
        self.dest.unlink()
        self.respond().getresponse.return_value.read = Mock(side_effect=[b"part", TimeoutError()])
        with self.assertRaisesRegex(ValueError, "transfer failed"):
            self.fetch()
        self.assertFalse(self.dest.exists())

    def test_redirects_checked_before_following(self):
        self.respond(status=302, location=EDGE)
        with self.assertRaises(ValueError):
            packfetch.curse_file(555, 1234567)
        for url in ("https://untrusted.invalid/file", "//localhost/file", EDGE, "file:///tmp"):
            self.respond(status=307, location=url)
            with self.subTest(location=url), self.assertRaises(ValueError):
                self.fetch()
        self.assertEqual(self.https.call_count, 5)
        for _ in range(4):
            self.respond(status=302, location=MODRINTH)
        with self.assertRaisesRegex(ValueError, "redirect"):
            self.fetch()
        self.assertFalse(self.dest.exists())

    def test_missing_key_and_errors_do_not_expose_secrets(self):
        with patch.dict(os.environ, CURSEFORGE_API_KEY=""), self.assertRaisesRegex(ValueError, "CURSEFORGE_API_KEY"):
            packfetch.curse_file(555, 1234567)
        self.https.assert_not_called()
        self.respond(b"synthetic-key", status=401)
        self.respond(b'{"data":{},"data":"synthetic-key"}')
        self.respond().request.side_effect = OSError("synthetic-key")
        for _ in range(3):
            with self.assertRaises(ValueError) as caught:
                packfetch.curse_file(555, 1234567)
            self.assertNotIn("synthetic-key", str(caught.exception))
