"""AD-20: whether two `touches` glob lists can name one path, so their Stories never run together.

`touches` holds path globs: a whole `**` segment spans any number of segments, `*` and `?` stay inside
one segment. Two globs overlap when some path matches both, which is what a claim refuses on. A glob
that names a directory (`src/auth/`, `./src/auth`) covers its subtree, so it is read as `src/auth/**`.
"""

from collections.abc import Iterable
from fnmatch import fnmatchcase

ANY_SEGMENTS = "**"
WILDCARD_CHARACTERS = "*?["


def touches_overlap(left: str, right: str) -> bool:
    """True when some path matches both globs, so the two Stories cannot run at the same time."""
    one, other = _segments(left), _segments(right)
    return _names_a_folder_of(one, other) or _names_a_folder_of(other, one) or _maybe_matched(one, other)


def any_overlap(left: Iterable[str], right: Iterable[str]) -> bool:
    """True when any glob of one `touches` list overlaps any glob of the other."""
    return any(touches_overlap(one, other) for one in left for other in right)


def _names_a_folder_of(shorter: list[str], longer: list[str]) -> bool:
    """True when `shorter` is a literal folder whose subtree the other glob can name.

    A plan author writes `src/auth` for a folder and expects its files to count, so the folder is read as
    `src/auth/**` against the other glob: `src/**/x.py` names `src/auth/x.py`, which both match. Only
    literal segments qualify, so a pattern such as `src/.*` keeps meaning the entries it names.
    """
    if not shorter or not all(_literal(segment) for segment in shorter):
        return False
    return _maybe_matched([*shorter, ANY_SEGMENTS], longer)


def _literal(segment: str) -> bool:
    return not any(character in WILDCARD_CHARACTERS for character in segment)


def _maybe_matched(left: list[str], right: list[str]) -> bool:
    """Whether a path can match both segment lists; `**` may stand for zero or more segments."""
    if left and left[0] == ANY_SEGMENTS:
        return _maybe_matched(left[1:], right) or (bool(right) and _maybe_matched(left, right[1:]))
    if right and right[0] == ANY_SEGMENTS:
        return _maybe_matched(left, right[1:]) or (bool(left) and _maybe_matched(left[1:], right))
    if not left or not right:
        return not left and not right
    return _segment_overlap(left[0], right[0]) and _maybe_matched(left[1:], right[1:])


def _segment_overlap(left: str, right: str) -> bool:
    """True when one segment can name the other's string; a wildcard segment matches any string.

    A concrete segment is read against the other with `fnmatchcase`, either way round because the
    other may carry the wildcard. Two wildcard segments are matched character by character, so one
    string can satisfy both. A `[` set answers True rather than prove the intersection empty: a false
    "overlap" only keeps two Stories apart, and a false "no overlap" would let them write one file.
    """
    if _wildcard(left) and _wildcard(right):
        return _patterns_meet(left, right, 0, 0, set())
    return fnmatchcase(left, right) or fnmatchcase(right, left)


def _wildcard(segment: str) -> bool:
    return any(character in WILDCARD_CHARACTERS for character in segment)


def _patterns_meet(left: str, right: str, one: int, other: int, seen: set) -> bool:
    """Whether one string can match both wildcard patterns, read from index `one` and `other`."""
    if (one, other) in seen:
        return False
    seen.add((one, other))
    if one == len(left) or other == len(right):
        return _only_stars(left[one:]) and _only_stars(right[other:])
    head, asked = left[one], right[other]
    if head == "*":
        return _patterns_meet(left, right, one + 1, other, seen) or _patterns_meet(
            left, right, one, other + 1, seen
        )
    if asked == "*":
        return _patterns_meet(left, right, one, other + 1, seen) or _patterns_meet(
            left, right, one + 1, other, seen
        )
    if head == "[" or asked == "[":
        return True
    if head != "?" and asked != "?" and head != asked:
        return False
    return _patterns_meet(left, right, one + 1, other + 1, seen)


def _only_stars(rest: str) -> bool:
    return all(character == "*" for character in rest)


def _segments(glob: str) -> list[str]:
    """The glob's segments: `.` and empty segments dropped, and a trailing slash read as `/**`."""
    text = glob.replace("\\", "/")
    segments = [segment for segment in text.split("/") if segment and segment != "."]
    if text.endswith("/") and segments:
        segments.append(ANY_SEGMENTS)
    return segments
