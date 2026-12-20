import hashlib
import os
import platform
import re
import shutil
import stat
import tarfile
import tempfile
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

from tools.check_plan import ROOT

from .job import require
from .versions import VanillaRelease, resolve

TEMURIN = {17: "17.0.21.1+2", 21: "21.0.13.1+2", 25: "25.0.5.1+2"}
JRE_SHA256 = {
    17: {
        "x64_windows": "739d8f2fd286dc2736d55cc8c9260980baefd275ad48cda242335bb0f08e0795",
        "x64_linux": "5a092a0bc21de4c3d855480edd7945be9cfe157b38cdb84dac280511893bb009",
        "aarch64_linux": "ed968eb2cde06ba38c3d957956cab7faced9181aaeebed4904f89e2e6efa8d11",
        "x64_alpine-linux": "99fabb8e2517861fbbf1fc26103ee62240ec693340c4c7a812f7043e82acb203",
        "x64_mac": "5b92ba9954ca63470e896cb50acd17c94dc95d03208803617d04dc53ea2c845b",
        "aarch64_mac": "398046289ca1acef2d3800d74c55a31f08b2fee32a17ee7c1c4e4ad7489f8311",
    },
    21: {
        "x64_windows": "e15ee1e54a5a3b38027a09cedfa87bc3348d7dd3ce50866dd3d9671d7fffc6c1",
        "x64_linux": "18f44fab9065217f3ba61d0eef8a7b5f3c3713aa7293001b0d4ac10ede3850f0",
        "aarch64_linux": "52bc58323d9266538a6361a3cf8365fc1186dd9510d7f33f623681c4aabb7e72",
        "x64_alpine-linux": "72835f41a468ae949fc058f8ec6a73d303ca3e5ea165621e08aacb36bb537bba",
        "aarch64_alpine-linux": "0236751150c82f1ef91be8cc32a36091a95e97650285fea848f2bb82311e5da7",
        "x64_mac": "10cee6ba4cd83fd4613a3f0bb3ef9dddd68c68d5f3ccfcc7e456707c9e1eafe0",
        "aarch64_mac": "848feb1906c7de79de4f8391636042193fbd46eff86e26299506c4656f62c260",
    },
    25: {
        "x64_windows": "3260a1b9899f30ac80d737daafc053042c525249f52d066101fbf81d78d73f25",
        "x64_linux": "2edef9e4f81ec5ee426d023336d4cfbd7b4644e99884e7a73a6a867b70b17acf",
        "aarch64_linux": "c6161dcfb365024fbfbcda265343d562d6f821c78dd8e7aeaeaf294893f6ff8b",
        "x64_alpine-linux": "b3d29ef8453da5e29c86b1ae08d8ed2a02597782b4ab5637e87f87b6bcc4cba9",
        "aarch64_alpine-linux": "2d50e05c4120fb1f35ced1a3cc53aa83040e5732c4e5955461cf2749db69cc2f",
        "x64_mac": "fac7e81bba96b45cfc3381dbc8bbca6ffd129e3e30aed70493245b61dde7d639",
        "aarch64_mac": "70adbb3ce5cf924c8b60dd84272fdd5fba6d021014aa0c1f5cf66a198bd270c5",
    },
}


def _sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _download(url, path, checksum):
    request = Request(url, headers={"User-Agent": "MC-Agent-Server/1"})
    with urlopen(request, timeout=60) as source, path.open("xb") as output:
        require(source.geturl().startswith("https://"), "insecure download redirect")
        while chunk := source.read(1024 * 1024):
            require(output.tell() + len(chunk) <= 100_000_000, "unexpected download size")
            output.write(chunk)
    require(_sha256(path) == checksum, f"{path.name} checksum mismatch")


def _platform():
    system = platform.system().lower()
    if system == "darwin":
        system = "mac"
    if system == "linux" and Path("/etc/alpine-release").exists():
        system = "alpine-linux"
    machine = platform.machine().lower()
    arch = {"amd64": "x64", "x86_64": "x64", "arm64": "aarch64"}.get(machine, machine)
    return f"{arch}_{system}"


def _system_java(major):
    name = "java.exe" if os.name == "nt" else "java"
    home = os.environ.get("JAVA_HOME")
    for path in (Path(home) / "bin" / name if home else None, shutil.which(name)):
        if not path or not Path(path).is_absolute():
            continue
        java = Path(path).resolve()
        release = java.parent.parent / "release"
        if (java.is_relative_to(ROOT) or not java.is_file() or not os.access(java, os.X_OK)
                or not release.is_file()):
            continue
        try:
            metadata = release.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        version = re.search(r'^JAVA_VERSION="(\d+(?:\.\d+)*)"$', metadata, re.M)
        if version and int(version[1].split(".")[0]) >= major:
            return {"java": str(java), "java_version": version[1], "java_sha256": _sha256(java)}


def _portable_target(major):
    target = _platform()
    if target in JRE_SHA256[major] and (target.endswith("_windows") or hasattr(tarfile, "data_filter")):
        return target


def java_source(profile: VanillaRelease):
    if _system_java(profile.java):
        return "system"
    return "temurin" if _portable_target(profile.java) else None


def _extract(archive, destination):
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as bundle:
            for entry in bundle.infolist():
                name = entry.filename
                require(not name.startswith("/") and ".." not in name.split("/")
                        and "\\" not in name and ":" not in name
                        and not stat.S_ISLNK(entry.external_attr >> 16), "unsafe JRE archive")
            bundle.extractall(destination)
    else:
        require(hasattr(tarfile, "data_filter"), "update Python to enable safe tar extraction")
        with tarfile.open(archive, "r:gz") as bundle:
            bundle.extractall(destination, filter="data")


def _tree_sha256(root):
    checksum = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        require(path.resolve(strict=True).is_relative_to(root), "linked file outside JRE")
        if path.is_file():
            checksum.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0")
            checksum.update(_sha256(path).encode("ascii"))
    return checksum.hexdigest()


def _java(assets, major):
    system = _system_java(major)
    if system:
        return system
    return portable_java(assets, major)


def portable_java(assets, major):
    """Provision the exact pinned major independently of JAVA_HOME and PATH."""
    target = _portable_target(major)
    require(target, f"no portable JRE for this platform, set JAVA_HOME to Java {major}")
    version = TEMURIN[major]
    checksum = JRE_SHA256[major][target]
    runtime = assets / f"temurin-{version}-{target}"
    require(runtime.resolve() == runtime, "linked JRE directory")
    extension = "zip" if target.endswith("_windows") else "tar.gz"
    name = f"OpenJDK{major}U-jre_{target}_hotspot_{version.replace('+', '_')}.{extension}"
    tag = "jdk-" + version.replace("+", "%2B")
    url = f"https://github.com/adoptium/temurin{major}-binaries/releases/download/{tag}/{name}"
    if not runtime.exists():
        with tempfile.TemporaryDirectory(dir=assets) as temporary:
            archive = Path(temporary) / name
            _download(url, archive, checksum)
            staging = Path(temporary) / "staging"
            _extract(archive, staging / "jre")
            (staging / "sha256").write_text(_tree_sha256(staging / "jre"), encoding="ascii")
            staging.rename(runtime)
    root = runtime / "jre"
    require(_tree_sha256(root) == (runtime / "sha256").read_text(encoding="ascii"),
            "installed JRE checksum mismatch")
    matches = list(root.rglob("bin/java.exe" if extension == "zip" else "bin/java"))
    require(len(matches) == 1 and os.access(matches[0], os.X_OK), "JRE launcher missing")
    java = matches[0]
    return {"java": str(java), "java_version": version, "java_sha256": _sha256(java),
            "jre_url": url, "jre_sha256": checksum}


def install_assets(home: Path, profile: VanillaRelease) -> dict:
    require(profile == resolve(profile.version), "unrecognized Vanilla release pins")
    assets = home.resolve(strict=True) / "assets"
    require(not assets.is_relative_to(ROOT) and assets.resolve() == assets,
            "use a private assets directory outside the checkout")
    assets.mkdir(mode=0o700, exist_ok=True)
    jar = assets / f"vanilla-{profile.version}.jar"
    require(jar.resolve() == jar, "linked server jar")
    if jar.exists():
        require(_sha256(jar) == profile.sha256, "installed server checksum mismatch")
    else:
        with tempfile.TemporaryDirectory(dir=assets) as temporary:
            staged = Path(temporary) / jar.name
            _download(profile.server_url, staged, profile.sha256)
            staged.rename(jar)
    return {"version": profile.version, "jar": str(jar), "sha256": profile.sha256,
            "server_url": profile.server_url, **_java(assets, profile.java)}
