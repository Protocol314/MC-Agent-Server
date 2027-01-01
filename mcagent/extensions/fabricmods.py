"""Reviewed settings for the two Fabric release targets. No operator-provided paths or YAML."""
import io
import zipfile

from ..job import encode, require
from . import plugins, storage

GP = "plugins/GriefPreventionData/"
GRIM_COMMON = ("META-INF/jars/grimac-fabric-official-2.3.75.jar", "META-INF/jars/common-2.3.75.jar")


def _canal(area):
    """One administrative claim, closed at both ends. No player ownership or claim expansion."""
    x, z = area["origin"]
    right, bottom = x + area["width"] - 1, z + area["depth"] - 1
    return {GP + "_schemaVersion": "14", GP + "ClaimData/_nextClaimID": "2",
            GP + "ClaimData/1.yml": f"""Claim ID: '1'
Lesser Boundary Corner: 'world;{x};-64;{z}'
Greater Boundary Corner: 'world;{right};319;{bottom}'
Owner: ''
Builders: []
Containers: []
Accessors: []
Managers: []
Is3D: false
Explosives Allowed: false
Wither Explosions Allowed: false
"""}


def settings(spec, projects):
    """Plan standalone settings and exact edits to the original mod templates."""
    files, rules = {}, {}
    name = spec["preset"]
    if "griefprevention-3d" in projects:
        files["config/faststats/config.properties"] = "enabled=false\ndebug=false\n"
        files[GP + "config.yml"] = plugins._claims(spec) + (
            "  BlockLandClaimExplosions: true\n"
            "  BlockSurfaceCreeperExplosions: false\n"
            "  BlockSurfaceOtherExplosions: false\n")
        if name == "canal_puzzle":
            files.update(_canal(spec["build_areas"][0]))
    if "veinminer-fabric" in projects:
        files["config/Veinminer/settings.json"] = encode({
            "maxChain": min(100, spec["options"]["ore"] * 2), "cooldown": 20, "needCorrectTool": True,
            "decreaseDurability": True, "permissionRestricted": False, "autoUpdate": False, "metrics": False,
        }) + "\n"
    if "luckperms" in projects:
        # The Fabric adapter reads HOCON, which accepts JSON. Keep permission data local.
        files["config/luckperms/luckperms.conf"] = encode({
            "storage-method": "h2", "messaging-service": "none", "auto-install-translations": False,
            "auto-op": False, "debug-logins": False, "auto-push-updates": False,
            "push-log-entries": False, "broadcast-received-log-entries": False,
            "disable-luckperms-commands": {"players": True, "console": False},
        }) + "\n"
    if "grimac-fabric" in projects:
        require("luckperms" in projects, "the GrimAC Fabric profile requires its reviewed permissions provider")
        files["config/bStats/config.yml"] = "enabled: false\nlogFailedRequests: false\nlogSentData: false\n"
        for group, changes in (("config", {"check-for-updates": False}),
                               ("database", {"database.enabled": False}), ("discord", {"enabled": False})):
            rules[f"config/GrimAC/{group}.yml"] = {
                "project": "grimac-fabric", "nested": list(GRIM_COMMON),
                "resource": f"{group}/en.yml", "values": changes}
    if "ecobal" in projects:
        rules["config/ecobal/message_formatting.yml"] = {
            "project": "ecobal", "resource": "ecobal/message_formatting.yml",
            "values": {"starting_balance": 100 if name == "market_district" else 0, "currency_symbol": "$"}}
    if "shopshelves" in projects:
        rules["config/shopshelves/config.yml"] = {
            "project": "shopshelves", "resource": "config.yml",
            "values": {"default_player_shelf_limit": spec["options"]["shops"],
                       "container_protection": True, "confirm_transactions": True,
                       "web_map.enabled": False, "update_checker": False}}
    if "claimmod" in projects:
        rules["config/claimmod/config.yml"] = {
            "project": "claimmod", "resource": "claimmod/config.yml",
            "values": {"starting_claim_blocks": spec["options"]["width"] ** 2, "min_claim_area": 25,
                       "accrual.blocks_per_hour": 0, "buy_blocks.enabled": True, "buy_blocks.price_per_block": 1,
                       "buy_blocks.max_per_purchase": 10000, "claim_expiry.enabled": False,
                       "web_map.enabled": False, "update_checker": False}}
    return {k: v.encode("ascii") for k, v in files.items()}, rules


def _resource(archive, name, limit):
    info = archive.getinfo(name)
    require(len(archive.filelist) <= 65536 and sum(f.filename == name for f in archive.filelist) == 1
            and 0 < info.file_size <= limit, "ambiguous or oversized Fabric resource")
    return archive.read(info)


def configure(source, rule):
    """Read only the approved resources of a verified JAR. Never extract archive paths."""
    nested = tuple(rule.get("nested", ()))
    require(nested == (GRIM_COMMON if rule["project"] == "grimac-fabric" else ()),
            "unexpected Fabric config source")
    try:
        for inner in nested:
            with zipfile.ZipFile(source) as archive:
                source = io.BytesIO(_resource(archive, inner, 32 << 20))
        with zipfile.ZipFile(source) as archive:
            raw = _resource(archive, rule["resource"], 512 << 10)
        return plugins.configure(raw, rule["values"])
    except (KeyError, UnicodeError, zipfile.BadZipFile, EOFError, NotImplementedError):
        raise ValueError("missing or invalid Fabric configuration resource") from None


def apply_settings(root, server, review):
    projects = {p["project"]: p for p in review["projects"]}
    for path, rule in review["plugin_settings"].items():
        source = root / "mods" / projects[rule["project"]]["filename"]
        storage.write(server, path, configure(source, rule))
