"""Conservative, offline matching for common mod dependency versions."""
import operator
import re


_COMPARISONS = {"=": operator.eq, ">": operator.gt, ">=": operator.ge,
                "<": operator.lt, "<=": operator.le}
_NUMBER = r"[0-9]+(?:\.[0-9]+)*"
_SEMVER = re.compile(rf"({_NUMBER})(?:-([0-9A-Za-z.-]*))?(?:\+[0-9A-Za-z._+-]+)?")
_MAVEN = re.compile(rf"({_NUMBER})(?:[.-]?([a-z]+)(?:[.-]?([0-9]+))?)?", re.ASCII)
_QUALIFIERS = ("alpha", "beta", "milestone", "rc", "snapshot", "", "sp")
_INTERVAL = re.compile(r"(\[|\()([^()\[\]]*)(\]|\))")


def _numbers(value):
    # Missing components compare as zero. Keep major and minor for ^ and ~.
    parts = [int(n) for n in value.split(".")]
    if len(parts) == 1:
        parts.append(0)
    while len(parts) > 2 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def _semver(match):
    number, pre = match.groups()
    parts = _numbers(number)
    if max(parts) > 2**31 - 1:
        raise ValueError
    # Numeric identifiers precede text, then the release. A bare '-' is the
    # earliest possible prerelease in the Fabric version scheme.
    if pre is None:
        return parts, ((2, ""),)
    if pre == "":
        return parts, ()
    labels = pre.split(".")
    if "" in labels:
        raise ValueError
    return parts, tuple((0, int(s)) if re.fullmatch(r"0|[1-9][0-9]*", s) else (1, s) for s in labels)


def _term(actual, term, quilt):
    if term == "*":
        return True
    match = re.fullmatch(r"(>=|<=|[=<>^~])?([A-Za-z0-9][A-Za-z0-9._+*-]*)", term)
    if not match:
        raise ValueError
    op, version = match.groups()
    wildcard = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)((?:\.[xX*])+)", version)
    if wildcard:
        version, suffix = wildcard.groups()
        if op not in (None, "=") or (quilt and (op or suffix != ".x")):
            raise ValueError
        op = "~" if "." in version else "^"
        if not quilt:
            version += "-"
    elif "*" in version or re.search(r"\.[xX](?:\.|$)", version):
        raise ValueError

    value, limit = _SEMVER.fullmatch(actual), _SEMVER.fullmatch(version)
    if not value or not limit:
        # A literal, opaque version can still be tested for equality.
        if op in (None, "=") and not (quilt and limit):
            return actual == version
        raise ValueError
    value, limit = _semver(value), _semver(limit)
    op = op or ("^" if quilt else "=")
    if op in _COMPARISONS:
        return _COMPARISONS[op](value, limit)
    major, minor = limit[0][:2]
    ceiling = (major + 1, 0) if op == "^" else (major, minor + 1)
    # Quilt's upper bound is a release. Fabric excludes its prereleases too.
    return limit <= value < (ceiling, ((2, ""),) if quilt else ())


def _maven_key(version):
    match = _MAVEN.fullmatch(version.lower())
    if not match:
        raise ValueError
    number, label, serial = match.groups()
    if serial:
        label = {"a": "alpha", "b": "beta", "m": "milestone"}.get(label, label)
    label = {"ga": "", "final": "", "release": "", "cr": "rc"}.get(label, label)
    return _numbers(number), _QUALIFIERS.index(label or ""), int(serial or 0)


def _maven_range(actual, requirement):
    if requirement == "*":
        return True
    if requirement[0] not in "[(":
        _maven_key(requirement)
        return True  # Unbracketed Maven versions are soft recommendations.
    value = _maven_key(actual)
    matched = False
    previous = None
    while True:
        interval = _INTERVAL.match(requirement)
        if not interval:
            raise ValueError
        left, bounds, right = interval.groups()
        lower, comma, upper = bounds.partition(",")
        low = _maven_key(lower.strip()) if lower.strip() else None
        high = _maven_key(upper.strip()) if upper.strip() else None
        if not comma:
            if left != "[" or right != "]" or not low:
                raise ValueError
            high = low
        if previous and (not low or previous > low):
            raise ValueError
        if low and high and (low > high or (low == high and (left, right) != ("[", "]"))):
            raise ValueError
        above = not low or value > low or (left == "[" and value == low)
        below = not high or value < high or (right == "]" and value == high)
        matched |= above and below
        rest = requirement[interval.end():].lstrip()
        if not rest:
            return matched
        if not high or not rest.startswith(","):
            raise ValueError
        previous, requirement = high, rest[1:].lstrip()


def match_version(actual: str, requirement: str, *, maven: bool = False,
                  quilt: bool = False) -> bool | None:
    """Match one string. The caller combines JSON alternatives. None means unknown."""
    if (not isinstance(actual, str) or not isinstance(requirement, str)
            or not 0 < len(actual) <= 256 or not 0 < len(requirement) <= 512
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", actual)
            or not requirement.strip() or (maven and quilt)):
        return None
    try:
        if maven:
            return _maven_range(actual, requirement.strip())
        terms = requirement.split()
        if quilt and len(terms) != 1:
            return None
        # Evaluate even after a mismatch so malformed terms stay indeterminate.
        results = [_term(actual, term, quilt) for term in terms]
        return all(results)
    except ValueError:
        return None
