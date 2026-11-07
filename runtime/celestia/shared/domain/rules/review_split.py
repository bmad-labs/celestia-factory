"""AD-13: the Review Lead's cost for one Story, when two reviews overlap.

The Review Lead reviews every Story's PR from one long-lived session, so its reading holds the cost of
more than one review. A window with one open review takes the whole step. A window where two or more
reviews are open splits the step by the input tokens each reviewer subagent read: the transcripts say
which review spent the money. A transcript that cannot be read answers no token count, and that window
is split equally, because a guessed share is worse than an even one.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime

from celestia.shared.domain.rules.shared_overhead import StoryMove, split_overhead

PLACES = 4
REVIEWING = "reviewing"
# A Story id and a short SHA both start at a word edge and may run on into a longer token.
WORD_EDGE = r"(?<![0-9A-Za-z-]){}(?![0-9A-Za-z-])"
SHORT_SHA_EDGE = r"(?<![0-9A-Za-z-]){}"


def review_share(
    delta_usd: float,
    story_id: str,
    tokens_by_story: Mapping[str, int],
    overlaps: Sequence[str],
) -> float:
    """The Story's part of the Review Lead's step; one open review takes all of it."""
    stories = sorted(set(overlaps) | {story_id})
    if len(stories) == 1:
        return round(delta_usd, PLACES)
    tokens = [tokens_by_story.get(other) for other in stories]
    if any(count is None or count <= 0 for count in tokens):
        return split_overhead(delta_usd, stories)[story_id]
    total = sum(tokens)
    shares = {
        other: round(delta_usd * count / total, PLACES) for other, count in zip(stories, tokens, strict=True)
    }
    shares[stories[0]] = round(delta_usd - sum(shares[other] for other in stories[1:]), PLACES)
    return shares[story_id]


def open_reviews(moves: Mapping[str, Sequence[StoryMove]], moments: Iterable[datetime]) -> tuple[str, ...]:
    """Every Story whose run was `reviewing` at one of `moments`, the Story under review included."""
    found = set()
    for story_id, story_moves in moves.items():
        ordered = sorted(story_moves, key=lambda move: move.moment)
        for moment in moments:
            state = next((move.state for move in reversed(ordered) if move.moment <= moment), None)
            if state == REVIEWING:
                found.add(story_id)
                break
    return tuple(sorted(found))


def story_of_prompt(prompt: str, story_ids: Iterable[str], short_shas: Mapping[str, str]) -> str | None:
    """The Story a reviewer prompt names, by its Story id or by a Story's short SHA; None when it names none."""
    ordered = sorted(set(story_ids), key=len, reverse=True)
    for story_id in ordered:
        if re.search(WORD_EDGE.format(re.escape(story_id)), prompt):
            return story_id
    for sha, story_id in short_shas.items():
        if re.search(SHORT_SHA_EDGE.format(re.escape(sha)), prompt):
            return story_id
    return None
