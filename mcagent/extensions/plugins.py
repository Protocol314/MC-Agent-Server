"""Trusted, bounded Paper settings. Only scalar edits in hash-pinned vendor templates."""
import re

from ..job import encode, require

PRICES = {
    "trade_route": {"emerald": 50},
    "capture": {"emerald": 10},
    "market_district": {"wheat": 2, "oakplanks": 1},
    "growing_farm": {"wheat": 2, "carrot": 2, "potato": 2, "beetroot": 3, "pumpkin": 4},
    "fishing_isles": {"cod": 5, "salmon": 8, "pufferfish": 10, "tropicalfish": 12},
}


def overrides(spec, projects):
    """Bind both the input resource and every change to the installation approval."""
    result = {}
    if "essentialsx" in projects:
        result["plugins/Essentials/config.yml"] = {
            "project": "essentialsx", "resource": "config.yml",
            "values": {"use-bukkit-permissions": True, "min-money": 0, "max-money": 1000000,
                       "starting-balance": 100 if spec["preset"] == "market_district" else 0,
                       "currency-symbol": "$", "enabledSigns": ["balance", "trade"],
                       "allow-selling-named-items": False}}
    if "quickshop-hikari" in projects:
        result["plugins/QuickShop-Hikari/config.yml"] = {
            "project": "quickshop-hikari", "resource": "config.yml",
            "values": {"economy-type": 0, "database.mysql": False, "database.user": "", "database.password": "",
                       "limits.use": True, "limits.default": spec["options"]["shops"],
                       "shop.cost": 0, "shop.allow-economy-loan": False, "logging.enable": False,
                       "updater": False, "auto-report-errors": False, "transaction-metric.enable": False}}
    if "grimac" in projects:
        for group, changes in (("config", {"check-for-updates": False}),
                               ("database", {"database.enabled": False}), ("discord", {"enabled": False})):
            result[f"plugins/GrimAC/{group}.yml"] = {
                "project": "grimac", "resource": f"{group}/en.yml", "values": changes}
    return result


def configure(template, values):
    """Keep the complete matching release defaults. Fail closed on missing/duplicate keys.

    This edits known lines in the approved vendor files only. Never load or evaluate YAML.
    """
    require(0 < len(template) <= 512 * 1024, "invalid plugin configuration size")
    stack, seen, output = [], set(), []
    for line in template.decode("utf-8-sig").splitlines():
        match = re.fullmatch(r"( *)([a-zA-Z0-9_-]+):(?: *(.*))?", line)
        if match:
            indent, key, _ = match.groups()
            while stack and len(indent) <= stack[-1][0]:
                stack.pop()
            stack.append((len(indent), key))
            path = ".".join(part for _, part in stack)
            if path in values:
                require(path not in seen, "ambiguous plugin configuration key")
                seen.add(path)
                line = indent + key + ": " + encode(values[path])
        output.append(line)
    require(seen == values.keys(), "plugin release has unexpected configuration keys")
    return ("\n".join(output) + "\n").encode("utf-8")


def _claims(spec):
    name, opts = spec["preset"], spec["options"]
    if name == "frontier":
        side = min(128, opts["safe_radius"])
    elif name == "coop_isles":
        side = 37
    elif name == "canal_puzzle":
        side = 0
    else:
        side = opts["width"]
    blocks = side ** 2
    cost = 1 if name == "growing_farm" else 0
    return f"""GriefPrevention:
  Claims:
    Mode:
      world: Survival
    InitialBlocks: {blocks}
    Claim Blocks Accrued Per Hour:
      Default: 0
    Max Accrued Claim Blocks:
      Default: {blocks}
    AutomaticNewPlayerClaimsRadius: -1
    MinimumWidth: 5
    MinimumArea: 25
  Economy:
    ClaimBlocksPurchaseCost: {cost}
    ClaimBlocksSellValue: 0
"""


def _region(spec):
    area = spec["build_areas"][0]
    x, z = area["origin"]
    return f"""regions:
  mcagent_canal:
    type: cuboid
    priority: 10
    min: {{x: {x}, y: -64, z: {z}}}
    max: {{x: {x+area['width']-1}, y: 319, z: {z+area['depth']-1}}}
    owners: {{}}
    members: {{}}
    flags: {{build: deny, creeper-explosion: deny, tnt: deny}}
"""


def files(spec, projects):
    name = spec["preset"]
    result = {"plugins/bStats/config.yml": "enabled: false\nlogFailedRequests: false\nlogSentData: false\n"}
    permissions = []
    if "essentialsx" in projects:
        result["plugins/Essentials/worth.yml"] = "worth:\n" + "".join(
            f"  {item}: {price}.0\n" for item, price in PRICES[name].items())
        permissions.extend("essentials." + action for action in (
            "balance", "pay", "worth", "sell", "sell.hand", "signs.use.balance", "signs.use.trade"))
        if name in ("fishing_isles", "market_district", "growing_farm"):
            permissions.append("essentials.signs.create.trade")
    if "quickshop-hikari" in projects:
        permissions.extend(("quickshop.use", "quickshop.create.sell", "quickshop.create.buy",
                            "quickshop.create.cmd", "quickshop.create.changeprice"))
    if "griefprevention" in projects:
        result["plugins/GriefPreventionData/config.yml"] = _claims(spec)
        if name == "growing_farm":
            permissions.append("griefprevention.buysellclaimblocks")
    if "worldguard" in projects:
        result["plugins/WorldGuard/worlds/world/regions.yml"] = _region(spec)
    if "veinminer" in projects:
        settings = {"maxChain": min(100, spec["options"]["ore"] * 2), "cooldown": 20,
                    "needCorrectTool": True, "decreaseDurability": True, "autoUpdate": False,
                    "permissionRestricted": True}
        if projects["veinminer"]["version"] == "2.14.1":
            settings["metrics"] = False
        result["plugins/Veinminer/settings.json"] = encode(settings) + "\n"
        permissions.append("veinminer.use")
    if permissions:
        result["permissions.yml"] = ("mcagent.player:\n  default: true\n  children:\n"
                                     + "".join(f"    {permission}: true\n" for permission in permissions))
    return {k: v.encode("utf-8") for k, v in result.items()}
