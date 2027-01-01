"""Private pilot for a centered 10,000-block border on all three Vanilla dimensions."""
import re

from .job import require
from .versions import city_release

DIMENSIONS = ("overworld", "the_nether", "the_end")
PILOT = {"center": [0, 0], "side_blocks": 10000}


def supported(spec):
    return spec.get("play_border") == PILOT and city_release(spec).has_dimension_borders


def _width(reply):
    match = re.fullmatch(r"(?:The )?[Ww]orld border is currently ([0-9]{1,8}) (?:blocks|block\(s\)) wide\.?",
                         reply.strip())
    require(match is not None, "private border read-back unconfirmed")
    return int(match[1])


def observe(release, profile, request, *, initialize=False):
    """Only the unused private baseline can change. Later launches are read-only."""
    from . import server

    require(request == PILOT and profile.has_dimension_borders, "unsupported private border")
    with server.client(release) as client:
        for dimension in DIMENSIONS:
            prefix = f"execute in minecraft:{dimension} unless entity @a run worldborder "
            if initialize:
                # The center is exact, not a block position rounded to its midpoint.
                center = client.command(prefix+"center 0.0 0.0").strip().removesuffix(".")
                require(center in {"Nothing changed. The world border is already centered there",
                                   "Set the world border center to 0.00, 0.00",
                                   "Set the world border center to 0.0, 0.0"},
                        "private border center unconfirmed")
                current = _width(client.command(prefix+"get"))
                if current != 10000:
                    require(current == 59999968, "unexpected existing world border")
                    client.command(prefix+"set 10000")
            require(_width(client.command(prefix+"get")) == 10000, "border diameter differs from request")
    return {"dimensions":list(DIMENSIONS), "observed_side_blocks":10000, "center_set_on_baseline":True}
