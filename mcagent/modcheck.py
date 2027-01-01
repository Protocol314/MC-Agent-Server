"""Read declared server-side mod relationships without loading Java classes."""
import hashlib
import io
import json
import re
import struct
import tomllib
import zipfile
import zlib
from dataclasses import dataclass, field
from graphlib import CycleError, TopologicalSorter
from itertools import islice
from pathlib import Path

from tools.check_plan import reject_number, unique_keys
from .job import require
from .modpack import target as validate_target
from .modranges import match_version

METADATA = {"fabric": "fabric.mod.json", "quilt": "quilt.mod.json",
            "forge": "META-INF/mods.toml", "neoforge": "META-INF/neoforge.mods.toml"}
JARJAR = "META-INF/jarjar/metadata.json"
MANIFEST = "META-INF/MANIFEST.MF"
MAX_JARS = 2048
MAX_JAR_SIZE = 256 << 20
MAX_METADATA = 1 << 20
MAX_NESTED = 64 << 20
MAX_RULES = 32768
# Fabric universal releases can bundle a game adapter, its library and that
# library's own providers. Keep the same cumulative JAR, byte and rule limits.
MAX_FABRIC_DEPTH = 3


@dataclass
class _Mod:
    id: str
    version: str | None
    file: str
    kind: str
    nested: bool
    # (target ID, constraint, relationship, explicit FML order)
    rules: list[tuple[str, object, str, str]] = field(default_factory=list)
    aliases: list[tuple[str, str | None]] = field(default_factory=list)
    parent: int | None = None
    fingerprint: bytes | None = None


def _id(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_-]{1,63}", value), "invalid mod ID")
    return value


def _version(value):
    # Unresolved build variables and opaque strings are not reliable versions.
    require(isinstance(value, str) and value.strip(), "invalid version field")
    if re.fullmatch(r"[a-zA-Z0-9_.+~-]{1,128}", value):
        return value
    return None


def _filename(name):
    return re.sub(r"[^a-zA-Z0-9_.+()\[\] -]", "_", name)[:160]


def _array(data, key):
    array = data.get(key, [])
    require(isinstance(array, list) and len(array) <= MAX_RULES, "invalid metadata array")
    return array


def _member(jar, name, limit):
    entry = jar.getinfo(name)
    require(entry.orig_filename == name and entry.file_size <= limit and not entry.flag_bits & 1
            and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "invalid JAR entry")
    with jar.open(entry) as stream:
        raw = stream.read(limit + 1)
    require(len(raw) == entry.file_size, "incorrect entry length")
    return raw


class _Scan:
    """One budget across the directory, including explicitly declared nested JARs."""

    def __init__(self, loader, minecraft_version=None):
        self.loader = loader
        self.game = minecraft_version
        self.metadata_left = 32 << 20
        self.nested_left = 512 << 20
        self.jars_left = MAX_JARS
        self.rules_left = MAX_RULES
        self.mods = []
        self.inactive = []
        self.parents = {}
        self.uncertain = set()
        self.warnings = []
        self.blockers = []

    def _save(self, mod):
        self.rules_left -= len(mod.rules) + len(mod.aliases)
        require(len(self.mods) < 4096 and self.rules_left >= 0, "too many mod declarations")
        self.mods.append(mod)

    def _metadata(self, jar, name):
        raw = _member(jar, name, min(MAX_METADATA, self.metadata_left))
        self.metadata_left -= len(raw)
        text = raw.decode("utf-8-sig")
        if name == MANIFEST:
            # Ignore package-specific sections and join continuation lines.
            main = text.replace("\r\n", "\n").partition("\n\n")[0].replace("\n ", "")
            match = re.search(r"^Implementation-Version: ([^\r\n]+)", main, re.I | re.M)
            return match[1] if match else None
        if name.endswith(".toml"):
            return tomllib.loads(text)
        data = json.loads(text, object_pairs_hook=unique_keys, parse_constant=reject_number)
        require(isinstance(data, dict), "expected a JSON object")
        return data

    def _fabric(self, data, label, nested, parent):
        mod = _Mod(_id(data["id"]), _version(data["version"]), label, "fabric", nested, parent=parent)
        for key, kind in (("depends", "required"), ("breaks", "incompatible"),
                          ("recommends", "recommended"), ("conflicts", "discouraged")):
            for target, versions in data.get(key, {}).items():
                mod.rules.append((_id(target), versions, kind, "NONE"))
        mod.aliases = [(_id(alias), mod.version) for alias in _array(data, "provides")]
        self._save(mod)
        return [entry["file"] for entry in _array(data, "jars")]

    def _quilt(self, data, label, nested):
        mod = _Mod(_id(data["id"]), _version(data["version"]), label, "quilt", nested)
        for key, kind in (("depends", "required"), ("breaks", "incompatible")):
            for entry in _array(data, key):
                if isinstance(entry, str):
                    entry = {"id": entry}
                if (isinstance(entry, list) or "unless" in entry or "environment" in entry
                        or ":" in entry["id"]):
                    self.warnings.append(f"{mod.id}: conditional or grouped Quilt {key} rule not checked")
                    continue
                optional = entry.get("optional", False)
                require(type(optional) is bool, "invalid optional flag")
                relation = "optional" if optional and kind == "required" else kind
                mod.rules.append((_id(entry["id"]), entry.get("versions", "*"), relation, "NONE"))
        for alias in _array(data, "provides"):
            if isinstance(alias, str):
                alias = {"id": alias}
            version = _version(alias["version"]) if "version" in alias else mod.version
            mod.aliases.append((_id(alias["id"].split(":")[-1]), version))
        self._save(mod)
        return _array(data, "jars")

    def _fml(self, jar, data, label, nested):
        mods = _array(data, "mods")
        require(0 < len(mods) <= 256, "invalid mod count")
        fml = data.get("loaderVersion")
        if fml is not None and (self.loader != "forge" or data.get("modLoader") not in ("javafml", "lowcodefml")):
            # NeoForge's FML language loader version is not the NeoForge release number.
            self.warnings.append(f"{label}: language loader version not checked")
            fml = None
        jar_version = self._metadata(jar, MANIFEST) if MANIFEST in jar.namelist() else None
        for info in mods:
            version = info.get("version", "1")
            if version == "${file.jarVersion}" and jar_version:
                version = jar_version
            mod = _Mod(_id(info["modId"]), _version(version), label, self.loader, nested)
            if fml is not None:
                mod.rules.append(("javafml", fml, "required", "NONE"))
            features = data.get("features", {}).get(mod.id, info.get("features", {}))
            for key in ("java_version", "javaVersion"):
                if key in features:
                    mod.rules.append(("java", features[key], "required", "NONE"))
            for dep in _array(data.get("dependencies", {}), mod.id):
                side = dep.get("side", "BOTH")
                if side == "CLIENT":
                    continue
                require(side in ("BOTH", "SERVER"), "invalid dependency side")
                mandatory = dep.get("mandatory", True)
                require(type(mandatory) is bool, "invalid mandatory flag")
                kind = dep.get("type", "required" if mandatory else "optional")
                require(kind in ("required", "optional", "incompatible", "discouraged"), "invalid type")
                order = dep.get("ordering", "NONE")
                require(order in ("NONE", "BEFORE", "AFTER"), "invalid order")
                mod.rules.append((_id(dep["modId"]), dep.get("versionRange") or "*", kind, order))
            self._save(mod)
        if JARJAR in jar.namelist():
            return [item["path"] for item in _array(self._metadata(jar, JARJAR), "jars")]
        return []

    def _scan(self, source, label, depth=0, client_check=False, parent=None):
        with zipfile.ZipFile(source) as jar:
            names = set(jar.namelist())
            require(len(jar.filelist) <= 65536 and len(names) == len(jar.filelist), "ambiguous archive")
            kind = self.loader
            if kind == "quilt" and METADATA[kind] not in names and METADATA["fabric"] in names:
                self.warnings.append(f"{label}: verify Fabric compatibility with Quilt")
                kind = "fabric"
            if (kind == "neoforge" and METADATA[kind] not in names and METADATA["forge"] in names
                    and self.game in ("1.20.1", "1.20.2", "1.20.3", "1.20.4")):
                kind = "forge"
            if METADATA[kind] not in names:
                if depth:
                    self.warnings.append(f"{label}: embedded library without applicable metadata")
                else:
                    self.blockers.append(f"{label}: no compatible {self.loader} mod metadata")
                return False
            data = self._metadata(jar, METADATA[kind])
            if kind in ("fabric", "quilt"):
                schema = data["schemaVersion" if kind == "fabric" else "schema_version"]
                require(type(schema) is int and schema == 1, "unsupported schema")
                environment = (data if kind == "fabric" else data.get("minecraft", {})).get("environment", "*")
                if environment in ("client", ["client"]):
                    if not depth:
                        self.blockers.append(f"{label}: client-only mod on a server")
                    return True
                require(environment in ("*", "server", "dedicated_server"), "unknown environment")
            if client_check:
                return False
            owner = len(self.mods)
            if kind == "fabric":
                jars = self._fabric(data, label, bool(depth), parent)
                if depth and self.loader == "fabric":
                    # Nested sources are bounded in-memory buffers. Equal labels need not mean equal contents.
                    self.mods[owner].fingerprint = hashlib.sha256(source.getbuffer()).digest()
            elif kind == "quilt":
                jars = self._quilt(data["quilt_loader"], label, bool(depth))
            else:
                jars = self._fml(jar, data, label, bool(depth))
            limit = MAX_FABRIC_DEPTH if self.loader == "fabric" else 2
            require(not jars or (depth < limit and len(jars) <= self.jars_left), "too many nested jars")
            self.jars_left -= len(jars)
            for name in jars:
                require(name.endswith(".jar") and "\\" not in name and not {".", "..", ""} & set(name.split("/")),
                        "invalid nested path")
                raw = _member(jar, name, min(self.nested_left, MAX_NESTED))
                self.nested_left -= len(raw)
                self._scan(io.BytesIO(raw), label + "!" + _filename(name.split("/")[-1]), depth + 1, parent=owner)
        return False

    def read(self, path, client_check=False):
        label = _filename(path.name)
        start = len(self.mods)
        try:
            require(not path.is_symlink() and path.is_file() and path.stat().st_size <= MAX_JAR_SIZE,
                    "invalid JAR")
            return self._scan(path, label, client_check=client_check)
        except (ValueError, KeyError, TypeError, AttributeError, RuntimeError, OSError, OverflowError,
                EOFError, zipfile.BadZipFile, zlib.error, struct.error):
            # Discard partial providers if a nested declaration was malformed.
            del self.mods[start:]
            # Never include arbitrary manifest values, exception strings or local paths in reports.
            raise ValueError(f"{label}: invalid, unsupported or oversized JAR metadata") from None


def is_client_only(path: Path, loader: str) -> bool:
    """Only explicit environment exclusions are safe to drop from a server pack."""
    require(isinstance(loader, str) and loader in METADATA, "unknown mod loader")
    return _Scan(loader).read(path, client_check=True)


def _match(version, constraint, kind, depth=0):
    """Combine alternatives without converting an unknown answer into a failure."""
    if constraint == "*":
        return True
    if not version or depth > 8:
        return None
    if isinstance(constraint, str):
        return match_version(version, constraint, maven=kind in ("forge", "neoforge"), quilt=kind == "quilt")
    every = False
    if kind == "quilt" and isinstance(constraint, dict) and set(constraint) in ({"any"}, {"all"}):
        every = "all" in constraint
        constraint = constraint["all" if every else "any"]
    if kind not in ("fabric", "quilt") or not isinstance(constraint, list) or not 0 < len(constraint) <= 64:
        return None
    results = [_match(version, item, kind, depth + 1) for item in constraint]
    if (not every) in results:
        return not every
    return None if None in results else every


def _fabric_exclusion(mod, versions):
    """Only fixed built-ins can disqualify a whole nested branch before resolving providers."""
    for target, constraint, kind, _ in mod.rules:
        if target not in ("minecraft", "fabricloader") or kind not in ("required", "incompatible"):
            continue
        match = _match(versions[target], constraint, mod.kind)
        if kind == "required" and match is False:
            return f"{target} outside required range"
        if kind == "incompatible" and match is True:
            return f"{target} explicitly incompatible"
    return None


def _candidates(scan, versions):
    """Fabric Loader requires a selected parent for nested JARs. Check every physical occurrence.

    Use traversal indices, never display filenames or IDs, for the parent relationship.
    If another eligible parent bundles the same mod we still consider that copy.
    Java can vary between candidate reports. Leave it and unknown constraints to the normal checks.
    """
    if scan.loader != "fabric":
        return scan.mods
    direct = {mod.id for mod in scan.mods if not mod.nested}
    candidates, fingerprints = {}, {}
    ambiguous = set()
    for index, mod in enumerate(scan.mods):
        reason = None
        if mod.nested:
            if mod.parent not in candidates or candidates[mod.parent].id in versions:
                reason = "inactive parent"
            elif mod.id in versions:
                reason = "provided by runtime"
            elif mod.id in direct:
                reason = "provided by direct JAR"
            else:
                reason = _fabric_exclusion(mod, versions)
        if reason is not None:
            scan.inactive.append({"id": mod.id, "version": mod.version, "file": mod.file, "reason": reason})
            continue
        candidates[index] = mod
        if mod.nested:
            scan.parents.setdefault(mod.id, set()).add(candidates[mod.parent].id)
            if fingerprints.setdefault(mod.id, mod.fingerprint) != mod.fingerprint:
                ambiguous.add(mod.id)

    # Different files may declare even the same ID and version. A child found only in an
    # ambiguous branch must not satisfy an exact adapter pin. Identical copies under a
    # separate unambiguous parent still count, independent of discovery order.
    reliable, supplied = set(), set()
    for index, mod in candidates.items():
        if not mod.nested or (mod.parent in reliable and mod.id not in ambiguous):
            reliable.add(index)
            supplied.add(mod.id)
    scan.uncertain = set(scan.parents) - supplied
    for name in sorted(ambiguous):
        scan.warnings.append(f"{name}: multiple embedded candidates, check loader selection")
    return candidates.values()


def _providers(scan, loader_version):
    versions = {"minecraft": scan.game, "java": None}
    key = {"fabric": "fabricloader", "quilt": "quilt_loader"}.get(scan.loader, scan.loader)
    if scan.loader == "neoforge" and scan.game == "1.20.1":
        key = "forge"  # The neoforge mod ID was introduced in 1.20.2.
    versions[key] = loader_version
    if scan.loader == "forge":
        versions["javafml"] = loader_version.split(".")[0]
    elif scan.loader == "quilt":
        versions["fabricloader"] = None  # The Fabric compatibility layer has its own version.
    # Keep the selected runtime and direct JARs authoritative. A provided alias
    # or embedded candidate must never hide a known game or loader mismatch.
    primary = set(versions)
    selected = []
    for mod in sorted(_candidates(scan, versions), key=lambda m: m.nested):
        if mod.id in versions:
            if not mod.nested:
                scan.blockers.append(f"{mod.id}: duplicate or reserved mod ID in {mod.file}")
            elif mod.id not in primary and mod.id not in scan.uncertain and mod.version != versions[mod.id]:
                scan.warnings.append(f"{mod.id}: multiple embedded candidates, check loader selection")
                versions[mod.id] = None
            continue
        selected.append(mod)
        versions[mod.id] = None if mod.id in scan.uncertain else mod.version
        if not mod.nested:
            primary.add(mod.id)
        if not mod.version:
            scan.warnings.append(f"{mod.id}: unresolved mod version")
    # A shadowed JAR must not provide aliases or impose its own requirements.
    scan.mods = selected
    for mod in selected:
        for alias, version in mod.aliases:
            if mod.id in scan.uncertain:
                version = None
            if alias in versions and versions[alias] != version:
                scan.warnings.append(f"{alias}: ambiguous provided mod version")
                if alias not in primary:
                    versions[alias] = None
            else:
                versions[alias] = version
    return versions


def _optional_nested(mods, parents):
    """Fabric loads nested mods IF_POSSIBLE unless a required chain reaches them."""
    by_id = {mod.id: mod for mod in mods}
    for mod in mods:
        for alias, _ in mod.aliases:
            by_id.setdefault(alias, mod)
    pending = [mod for mod in mods if not mod.nested or mod.kind != "fabric"]
    required = set()
    while pending:
        mod = pending.pop()
        if mod.id in required:
            continue
        required.add(mod.id)
        # A required nested mod needs a parent. Only a unique eligible parent is mandatory.
        owners = parents.get(mod.id, ())
        if len(owners) == 1:
            pending.append(by_id[next(iter(owners))])
        for target, _, kind, _ in mod.rules:
            if kind == "required" and target in by_id:
                pending.append(by_id[target])
    return {name for name, mod in by_id.items() if mod.id not in required}


def _relationships(scan, versions):
    order = TopologicalSorter()
    optional = _optional_nested(scan.mods, scan.parents)
    for mod in scan.mods:
        if mod.nested and versions[mod.id] is None:
            scan.warnings.append(f"{mod.id}: embedded candidate requirements need loader verification")
            continue
        for target, constraint, kind, ordering in mod.rules:
            # Only explicit BEFORE/AFTER edges constrain FML's load order.
            if target in versions and ordering != "NONE":
                if ordering == "AFTER":
                    order.add(mod.id, target)
                else:
                    order.add(target, mod.id)
            conditional = mod.id in optional or target in optional
            soft = conditional or kind in ("recommended", "discouraged")
            label = mod.id + (" (optional embedded mod)" if conditional else "")
            issues = scan.warnings if soft else scan.blockers
            if target not in versions:
                if kind in ("required", "recommended"):
                    issues.append(f"{label}: missing {kind} dependency {target}")
                continue
            actual = versions[target]
            result = _match(actual, constraint, mod.kind)
            if result is None:
                scan.warnings.append(f"{mod.id}: {target} version constraint not checked")
            elif result and kind in ("incompatible", "discouraged"):
                issues.append(f"{label}: {kind} with {target} {actual or '(unknown version)'}")
            elif not result and kind not in ("incompatible", "discouraged"):
                detail = ""
                if isinstance(constraint, str) and re.fullmatch(r"[a-zA-Z0-9 .,*+^~=<>_\[\]()-]{1,128}", constraint):
                    detail = f", expected {constraint}"
                issues.append(f"{label}: {target} version mismatch (found {actual}{detail})")
    try:
        order.prepare()
    except CycleError as exc:
        scan.blockers.append("mod load ordering cycle: " + " -> ".join(exc.args[1][:12]))


def check_mods(folder: Path, loader: str, loader_version: str, minecraft_version: str,
               java: int | None = None) -> dict:
    """Inspect a mods directory. A clean static report cannot establish runtime compatibility."""
    return next(check_candidates(folder, loader, loader_version, minecraft_version, [java]))


def check_candidates(folder, loader, loader_version, minecraft_version, candidates):
    """Read each JAR once, then evaluate the same declarations for each Java candidate."""
    validate_target(minecraft_version, loader, loader_version)
    require(all(java is None or (type(java) is int and 1 <= java <= 999) for java in candidates),
            "expected a Java major version")
    require(folder.is_dir() and not folder.is_symlink(), "expected a local mods directory")
    files = list(islice((path for path in folder.iterdir() if path.suffix.lower() == ".jar"), MAX_JARS + 1))
    require(len(files) <= MAX_JARS, "too many mod JARs")
    scan = _Scan(loader, minecraft_version)
    if not files:
        scan.blockers.append("no JARs found in the mods directory")
    for path in sorted(files, key=lambda path: path.name):
        try:
            scan.read(path)
        except ValueError as exc:
            scan.blockers.append(str(exc))
            if scan.rules_left < 0 or len(scan.mods) >= 4096:
                break
    yield from reports(scan, loader_version, candidates)


def reports(scan, loader_version, candidates):
    """Evaluate a completed scan identically for local packs and in-memory release inspections."""
    versions = _providers(scan, loader_version)
    records = [{"id": mod.id, "version": versions[mod.id], "file": mod.file} for mod in scan.mods]
    blockers, warnings = scan.blockers, scan.warnings
    for java in candidates:
        scan.blockers, scan.warnings = blockers.copy(), warnings.copy()
        versions["java"] = str(java) if java else None
        _relationships(scan, versions)
        yield {"mods": records, "inactive_mods": scan.inactive, "blockers": list(dict.fromkeys(scan.blockers)),
               "warnings": list(dict.fromkeys(scan.warnings)), "runtime_verified": False}
