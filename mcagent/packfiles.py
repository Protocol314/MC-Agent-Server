"""Select server files from a modpack. No extraction, network or game access."""
import re
import stat
import unicodedata
from zipfile import ZIP_DEFLATED, ZIP_STORED

from . import modpack, packfetch
from .job import require

MAX_ENTRIES = 10000
MAX_TOTAL = 8 << 30
MAX_OVERRIDES = 2 << 30
DATA_DIRS = {"config", "defaultconfigs", "global_packs", "kubejs", "scripts",
             "openloader", "patchouli_books", "datapacks"}
RESERVED = re.compile(r"(?:con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[0-9¹²³])", re.I)


def safe_path(name):
    """Keep the same relative path on POSIX and Windows, including NTFS streams."""
    require(isinstance(name, str) and 0 < len(name) <= 512
            and unicodedata.normalize("NFC", name) == name
            and not re.search(r'[\\:<>"|?*\x00-\x1f\x7f]', name), "unsafe pack path")
    parts = name.split("/")
    require(len(parts) <= 20 and all(
        0 < len(part) <= 255 and not part.endswith((" ", "."))
        and not RESERVED.fullmatch(part.partition(".")[0].rstrip())
        for part in parts), "unsafe pack path")
    return name


def _server_file(name):
    root, slash, rest = name.partition("/")
    if root == "mods":
        if rest.lower().endswith((".txt", ".md", ".disabled")):
            return False
        require(slash and "/" not in rest and rest.lower().endswith(".jar")
                and not rest.startswith((".", " ")), "expected a direct mods/*.jar file")
        return True
    if root not in DATA_DIRS or not slash:
        return False
    require(not rest.lower().endswith((".jar", ".exe", ".dll", ".so", ".bat", ".cmd", ".ps1", ".sh")),
            "unexpected executable in pack data")
    return True


def _required(file, provider, include_optional):
    if provider == "curseforge":
        required = file.get("required", True)
        require(type(required) is bool, "invalid CurseForge required flag")
        side = "required" if required else "optional"
    else:
        env = file.get("env", {})
        require(isinstance(env, dict), "invalid Modrinth environment")
        side = env.get("server", "required")
        require(side in ("required", "unsupported", "optional"), "invalid Modrinth server environment")
    return side == "required" or (include_optional and side == "optional")


def _modrinth(file):
    hashes = file.get("hashes")
    packfetch.validate_hashes(hashes, "modrinth")
    size = file.get("fileSize")
    require(type(size) is int and 0 < size <= packfetch.MAX_FILE, "invalid Modrinth file size")
    sources = file.get("downloads")
    require(isinstance(sources, list) and 1 <= len(sources) <= 16, "missing or excessive download URLs")
    for url in sources:
        try:
            packfetch.validate_url(url, "modrinth")
        except ValueError:
            continue
        return {"url": url, "size": size, "hashes": hashes}
    raise ValueError("no allowed Modrinth CDN URL for " + file["path"])


def _layers(bundle, provider, manifest):
    if provider == "modrinth":
        roots = ["overrides", "server-overrides"]
    else:
        root = safe_path(manifest.get("overrides", "overrides"))
        require("/" not in root, "expected one CurseForge overrides folder")
        roots = [root]
    layers = {root: {} for root in roots}
    seen = set()
    require(len(bundle.infolist()) <= MAX_ENTRIES, "too many pack entries")
    for entry in bundle.infolist():
        name = entry.orig_filename
        require(entry.filename == name, "invalid ZIP filename")
        key = safe_path(name.removesuffix("/")).casefold()
        require(key not in seen, "duplicate archive path")
        seen.add(key)
        mode = stat.S_IFMT(entry.external_attr >> 16)
        require(mode in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG)
                and not entry.flag_bits & 1, "links, special files and encrypted entries are not allowed")
        root, _, relative = name.partition("/")
        if entry.is_dir() or not relative or root not in layers:
            continue
        require(entry.compress_type in (ZIP_STORED, ZIP_DEFLATED)
                and entry.file_size <= packfetch.MAX_FILE, "unsupported or oversized override")
        layers[root][relative] = entry
    return layers.values()


def select_files(bundle, provider, manifest, include_optional):
    """Preserve official override precedence. Never infer a CurseForge CDN URL."""
    files = manifest.get("files")
    require(isinstance(files, list) and len(files) <= MAX_ENTRIES, "invalid pack files list")
    downloads, projects, overrides, skipped = {}, [], {}, []
    seen = set()
    for file in files:
        require(isinstance(file, dict), "invalid modpack file entry")
        if provider == "curseforge":
            ids = (file.get("projectID"), file.get("fileID"))
            require(all(type(i) is int and 0 < i < 2**31 for i in ids), "invalid CurseForge project or file ID")
            key = ids[0]
            name = f"{ids[0]}/{ids[1]}"
        else:
            name = safe_path(file.get("path"))
            key = name.casefold()
        require(key not in seen, "duplicate modpack file or project")
        seen.add(key)
        if not _required(file, provider, include_optional):
            skipped.append({"file": name, "reason": "optional or unsupported on a server"})
        elif provider == "curseforge":
            projects.append(ids)
        elif _server_file(name):
            downloads[name] = _modrinth(file)
        else:
            skipped.append({"file": name, "reason": "outside supported server folders"})

    for layer in _layers(bundle, provider, manifest):
        for name, entry in layer.items():
            if _server_file(name):
                overrides[name] = entry
                downloads.pop(name, None)
            else:
                skipped.append({"file": name, "reason": "outside supported server folders"})
    require(len(projects) + len(downloads) <= 2048, "too many downloads")
    check_files(downloads, overrides)
    require(projects or any(name.startswith("mods/") for name in (*downloads, *overrides)),
            "pack has no selected server mod JARs")
    return downloads, projects, overrides, skipped


def check_files(downloads, overrides):
    paths = [*downloads, *overrides]
    require(len(paths) <= MAX_ENTRIES and sum(name.startswith("mods/") for name in paths) <= 2048,
            "too many selected pack files")
    keys = {name.casefold() for name in paths}
    require(len(keys) == len(paths), "colliding pack filenames")
    for key in keys:
        parts = key.split("/")
        require(not any("/".join(parts[:i]) in keys for i in range(1, len(parts))),
                "pack path is both a file and a directory")
    embedded = sum(entry.file_size for entry in overrides.values())
    total = embedded + sum(item["size"] for item in downloads.values())
    require(embedded <= MAX_OVERRIDES and total <= MAX_TOTAL, "expanded pack exceeds size limits")
    return total
