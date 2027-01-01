"""Render a course as Vanilla advancements, without commands or rewards."""
from .job import encode, require
from .versions import VanillaRelease, resolve
from .world.quest import RUINS_X, WAYPOINTS


# Pin the data pack versions, including minor revisions, from Vanilla version.json.
# The pack format is independent of the world's DataVersion and network protocol.
_FORMATS = {
    "1.19.4": (12, 0),
    "1.20": (15, 0), "1.20.1": (15, 0), "1.20.2": (18, 0),
    "1.20.3": (26, 0), "1.20.4": (26, 0), "1.20.5": (41, 0), "1.20.6": (41, 0),
    "1.21": (48, 0), "1.21.1": (48, 0), "1.21.2": (57, 0), "1.21.3": (57, 0),
    "1.21.4": (61, 0), "1.21.5": (71, 0), "1.21.6": (80, 0),
    "1.21.7": (81, 0), "1.21.8": (81, 0), "1.21.9": (88, 0),
    "1.21.10": (88, 0), "1.21.11": (94, 1),
    "26.1": (101, 1), "26.1.1": (101, 1), "26.1.2": (101, 1),
    "26.2": (107, 1), "26.3": (121, 0), "26.4": (129, 0), "26.4.1": (129, 0),
}


def _visit(major, x, y=65, z=0, *, returning=False, after=None):
    # Allow walking off-centre and jumping. Vanilla samples location every 20 ticks.
    radius = 8 if returning else 3
    location = {
        "dimension": "minecraft:overworld",
        "position": {
            "x": {"min": x - radius, "max": x + radius},
            "y": {"min": y, "max": y + 2},
            "z": {"min": z - radius, "max": z + radius},
        },
    }
    # 26.2 moved type-specific predicates to namespaced top-level keys.
    predicate = {"minecraft:location" if major >= 107 else "location": location}
    if returning or after:
        # The parent field only controls display. Gate the return on this player's
        # completed trail so their first spawn never counts as returning home.
        player = {"advancements": {"mcagent:" + (after or "ruins"): True}}
        if major >= 107:
            predicate["minecraft:type_specific/player"] = player
        else:
            predicate["type_specific"] = {"type": "minecraft:player", **player}
    # 26.3 replaced the list of loot conditions with a single typed condition.
    condition = {"entity": "this", "predicate": predicate}
    if major >= 121:
        check = {"type": "minecraft:entity_properties", **condition}
    else:
        check = [{"condition": "minecraft:entity_properties", **condition}]
    return {"trigger": "minecraft:location", "conditions": {"player": check}}


def metadata(profile: VanillaRelease, description):
    """Use one release table for both advancement and gameplay packs."""
    require(resolve(profile.version) == profile and profile.version in _FORMATS,
            "missing quest data pack profile")
    version = _FORMATS[profile.version]
    major = version[0]
    pack = {"description": description}
    if major >= 82:  # 1.21.9 introduced major/minor pack versions.
        pack.update(min_format=version, max_format=version)
    else:
        pack["pack_format"] = major
    return major, pack


def files(profile: VanillaRelease, spec=None) -> dict[str, bytes]:
    """Return deterministic JSON files relative to the new quest data pack root."""
    major, pack = metadata(profile, "Sun Gate / 태양의 문")
    folder = "advancement" if major >= 48 else "advancements"
    documents = {"pack.mcmeta": {"pack": pack}}

    def add(name, parent, item, title, description, criteria):
        icon = {"id": item, "count": 1} if major >= 41 else {"item": item}
        display = {
            "icon": icon, "title": {"text": title}, "description": {"text": description},
            "announce_to_chat": False, "show_toast": True,
        }
        advancement = {
            "display": display, "criteria": criteria,
            # Each group is an OR. Separate groups require all visits in any order.
            "requirements": [[key] for key in criteria],
        }
        if parent:
            advancement["parent"] = f"mcagent:{parent}"
        else:
            display["background"] = ("minecraft:gui/advancements/backgrounds/adventure"
                                     if major >= 71 else
                                     "minecraft:textures/gui/advancements/backgrounds/adventure.png")
        documents[f"data/mcagent/{folder}/{name}.json"] = advancement

    if spec and "deployment_format" in spec:
        from .catalog import PRESETS
        from .world.layout import compile_layout
        course = compile_layout(spec).course
        require(course and profile.version == spec["minecraft_version"], "missing or mismatched course")
        meta = PRESETS[spec["preset"]]
        pack["description"] = meta["name"] + " / " + meta["ko"]
        add("guide", None, "minecraft:compass", pack["description"],
            "Pause on gold in order. Blue is optional. / 노란 표지 순서대로 정지하세요. 파란색은 선택입니다.",
            {"start": {"trigger": "minecraft:tick"}})
        last = "guide"
        for name, position in course.visits.items():
            optional = name not in course.required
            parent = "guide" if optional else last
            number = name.split("_")[-1]
            title = ("Detour / 샛길 " if optional else "Stop / 필수 ") + number
            add(name, parent, "minecraft:blue_wool" if optional else "minecraft:yellow_wool",
                title, f"XYZ {position} / 잠시 멈추세요.",
                {"visit": _visit(major, *position, after=parent)})
            if not optional:
                last = name
        add("return", last, "minecraft:sea_lantern", "Home / 귀환",
            "Return to spawn (0, 0). / 출발지 (0, 0)으로 돌아오세요.",
            {"home": _visit(major, 0, after=last, returning=True)})
        return {path: encode(data).encode("ascii") for path, data in documents.items()}

    add("guide", None, "minecraft:compass", "East trail / 동쪽 길",
        "Follow the lights east (+X). / 동쪽(+X) 불빛을 따라가세요.",
        {"start": {"trigger": "minecraft:tick"}})
    trail = {f"marker_{i}": _visit(major, x) for i, x in enumerate(WAYPOINTS, 1)}
    trail["sun_gate"] = _visit(major, RUINS_X)
    add("ruins", "guide", "minecraft:sea_lantern", "Sun Gate / 태양의 문",
        "Pause at 3 markers and the center of the ruins. / 표식 3곳과 유적 중앙에서 잠시 멈추세요.", trail)
    add("return", "ruins", "minecraft:stone_bricks", "Home / 귀환",
        "Return to spawn (0, 0). / 출발지 (0, 0)으로 돌아오세요.",
        {"home": _visit(major, 0, returning=True)})
    return {path: encode(data).encode("ascii") for path, data in documents.items()}
