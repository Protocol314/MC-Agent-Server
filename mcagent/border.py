"""Apply a reviewed centered border on a pristine, empty Vanilla installation."""
import re

from .job import require
from .versions import city_release

DIMENSIONS = ("overworld", "the_nether", "the_end")
PILOT = {"center": [0, 0], "side_blocks": 10000}


def _allowed(profile, request, preset):
    if preset in ("resource_cycle", "frontier"):
        from .opsdesign import card
        low, _, high = card(preset)["controls"]["border"]
        width = request.get("side_blocks")
        return type(width) is int and low <= width <= high and request.get("center") == [0, 0]
    return request == PILOT and profile.has_dimension_borders


def supported(spec):
    return _allowed(city_release(spec), spec.get("play_border", {}), spec.get("preset"))


def _width(reply):
    match = re.fullmatch(r"(?:The )?[Ww]orld border is currently ([0-9]{1,8}) (?:blocks|block\(s\)) wide\.?",
                         reply.strip())
    require(match is not None, "private border read-back unconfirmed")
    return int(match[1])


def observe(release, profile, request, *, initialize=False, preset=None):
    """Only the unused private baseline can change. Later launches are read-only."""
    from . import server

    require(_allowed(profile, request, preset), "unsupported private border")
    width = request["side_blocks"]
    dimensions = DIMENSIONS if profile.has_dimension_borders else ("overworld",)
    with server.client(release) as client:
        for dimension in dimensions:
            prefix = f"execute in minecraft:{dimension} unless entity @a run worldborder "
            if initialize:
                # The center is exact, not a block position rounded to its midpoint.
                center = client.command(prefix+"center 0.0 0.0").strip().removesuffix(".")
                require(center in {"Nothing changed. The world border is already centered there",
                                   "Set the world border center to 0.00, 0.00",
                                   "Set the world border center to 0.0, 0.0"},
                        "private border center unconfirmed")
                current = _width(client.command(prefix+"get"))
                if current != width:
                    require(current == 59999968, "unexpected existing world border")
                    client.command(prefix + f"set {width}")
            require(_width(client.command(prefix+"get")) == width, "border diameter differs from request")
    return {"dimensions": list(dimensions), "observed_side_blocks": width, "center_set_on_baseline": True}
