"""Resolve CurseForge file IDs and stream verified pack files into private staging."""
import hashlib
import json
import os
import re
from contextlib import contextmanager
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

from tools.check_plan import reject_number, unique_keys

from .job import require

MAX_FILE = 256 << 20
MAX_METADATA = 4 << 20
API = "api.curseforge.com"
EDGE = "edge.forgecdn.net"
HOSTS = {
    "modrinth": {"cdn.modrinth.com"},
    "curseforge": {EDGE, "media.forgecdn.net", "mediafilez.forgecdn.net"},
}
HASHES = {"modrinth": ("sha512", "sha1"), "curseforge": ("sha1",)}


def validate_url(url: str, provider: str) -> None:
    require(isinstance(url, str) and 0 < len(url) <= 4096 and url.isascii()
            and url.isprintable() and not any(c in url for c in " \\?#")
            and not re.search(r"%(?![0-9A-Fa-f]{2})", url), "invalid mod download URL")
    try:
        parts = urlsplit(url)
        path = unquote(parts.path, errors="strict")
    except ValueError:
        raise ValueError("invalid mod download URL") from None
    # Check the entire authority so a userinfo prefix or explicit port cannot pass.
    require(isinstance(provider, str) and provider in HOSTS and parts.scheme == "https"
            and parts.netloc.lower() in HOSTS[provider]
            and path.startswith("/") and path.isprintable() and "\\" not in path
            and not {"", ".", ".."}.intersection(path[1:].split("/")), "unapproved mod download URL")


def validate_hashes(hashes: dict, provider: str) -> None:
    require(isinstance(provider, str) and provider in HASHES and isinstance(hashes, dict), "missing file hashes")
    for algorithm in HASHES[provider]:
        value = hashes.get(algorithm)
        require(isinstance(value, str) and len(value) == hashlib.new(algorithm).digest_size * 2
                and re.fullmatch("[a-fA-F0-9]+", value), f"invalid or missing {algorithm} hash")


@contextmanager
def _response(url, provider=None):
    """API calls never redirect. A CDN redirect starts a fresh, independently checked request."""
    for hop in range(4):
        if provider is not None:
            validate_url(url, provider)
        parts = urlsplit(url)
        host = parts.hostname
        headers = {"User-Agent": "Protocol314/MC-Agent-Server (+https://github.com/Protocol314/MC-Agent-Server)"}
        if host in {API, EDGE}:
            key = os.environ.get("CURSEFORGE_API_KEY", "")
            require(re.fullmatch(r"[!-~]{1,512}", key), "set CURSEFORGE_API_KEY in the private terminal")
            headers["x-api-key"] = key
        if provider is None:
            headers["Accept"] = "application/json"
        connection = HTTPSConnection(host, timeout=30)
        try:
            connection.request("GET", parts.path, headers=headers)
            with connection.getresponse() as response:
                if provider and response.status in {301, 302, 303, 307, 308}:
                    location = response.getheader("Location")
                    require(hop < 3 and location, "invalid or excessive mod download redirects")
                    url = urljoin(url, location)
                    continue
                if response.status in (401, 403) and host in {API, EDGE}:
                    raise ValueError(f"CurseForge HTTP {response.status}, check API access and distribution rights")
                require(response.status == 200, f"mod provider returned HTTP {response.status}")
                yield response
                return
        except (HTTPException, OSError):
            # Never propagate raw HTTP messages, request headers or response text.
            raise ValueError("mod provider request or transfer failed") from None
        finally:
            connection.close()


def _curse_data(route):
    with _response(f"https://{API}/v1/mods/{route}") as response:
        raw = response.read(MAX_METADATA + 1)
    require(len(raw) <= MAX_METADATA, "oversized CurseForge response")
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys, parse_constant=reject_number)
    except (ValueError, RecursionError):
        raise ValueError("invalid CurseForge JSON response") from None
    require(isinstance(result, dict) and isinstance(result.get("data"), dict), "missing CurseForge metadata")
    return result["data"]


def _check_size(size):
    require(type(size) is int and 0 < size <= MAX_FILE, "invalid file size or file over 256 MiB")


def _matches(record, **ids):
    return record.get("isAvailable") is True and all(
        type(record.get(key)) is int and record[key] == value for key, value in ids.items())


def curse_file(project_id: int, file_id: int) -> dict:
    """Use only API-supplied URLs for available Minecraft mods with distribution enabled."""
    require(all(type(i) is int and 0 < i < 2**31 for i in (project_id, file_id)), "invalid CurseForge ID")
    project = _curse_data(project_id)
    require(_matches(project, id=project_id, gameId=432) and project.get("allowModDistribution") is True,
            "CurseForge project unavailable or distribution not permitted")
    item = _curse_data(f"{project_id}/files/{file_id}")
    require(_matches(item, id=file_id, modId=project_id, gameId=432) and item.get("downloadUrl"),
            "CurseForge file unavailable, mismatched or restricted")
    url, size, name = item["downloadUrl"], item.get("fileLength"), item.get("fileName")
    validate_url(url, "curseforge")
    _check_size(size)
    require(isinstance(name, str) and 4 < len(name) <= 255 and name.lower().endswith(".jar")
            and name.isprintable() and not name.startswith((".", " "))
            and not re.search(r'[/\\:*?"<>|]', name), "expected a CurseForge mod JAR filename")
    entries = item.get("hashes")
    require(isinstance(entries, list) and all(isinstance(e, dict) for e in entries),
            "missing CurseForge file hashes")
    values = [e.get("value") for e in entries if type(e.get("algo")) is int and e["algo"] == 1]
    require(len(values) == 1, "expected exactly one CurseForge SHA1")
    hashes = {"sha1": values[0]}
    validate_hashes(hashes, "curseforge")
    return {"name": name, "url": url, "size": size, "hashes": hashes}


def fetch_file(url: str, dest: Path, size: int, hashes: dict, *, provider: str) -> None:
    """The caller supplies a checked path under a new, unpublished staging directory."""
    validate_url(url, provider)
    validate_hashes(hashes, provider)
    _check_size(size)
    checks = {name: hashlib.new(name) for name in HASHES[provider]}
    output = dest.open("xb")
    try:
        with output, _response(url, provider) as source:
            remaining = size
            while chunk := source.read(min(1 << 20, remaining + 1)):
                remaining -= len(chunk)
                require(remaining >= 0, "download exceeds declared size")
                for check in checks.values():
                    check.update(chunk)
                output.write(chunk)
            require(remaining == 0, "truncated mod download")
            for name, check in checks.items():
                require(check.hexdigest() == hashes[name].lower(), f"mod file {name} checksum mismatch")
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
