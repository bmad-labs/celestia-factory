"""AD-19: the Stories whose recorded Blueprint sections no longer match the document.

A Story records a hash of every section it implements. When the document changes, that hash stops
matching, so the Story's plan needs a fresh read of the section before a Lab builds it. A section or a
document the plan names but the tree no longer holds counts as drifted, because the Story then names
something a reader cannot find.
"""

import hashlib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from celestia.shared.domain.entities.story import BlueprintRef, Story
from celestia.shared.domain.rules.blueprint_section import section_hash

DRIFT_KEY = "blueprint:drift"
GONE = "gone"


@dataclass(frozen=True)
class Drift:
    """One Story whose Blueprint moved: its id, its changed sections, and their content digest.

    `sections` and `digest` are built from one sorted list, so a reordered `blueprint_refs` answers the
    same drift. The digest changes when a section's current hash does, which is what makes a second ask
    possible for a second drift.
    """

    story_id: str
    sections: tuple[str, ...]
    digest: str


def section_hashes(docs: Mapping[str, str], refs: Iterable[BlueprintRef]) -> dict[str, str]:
    """The hash of each referenced section present in `docs`, keyed `<doc>#<anchor>`.

    A document the mapping does not hold, and a heading its text does not have, are left out: the
    caller treats an absent key as drifted.
    """
    found: dict[str, str] = {}
    for ref in refs:
        document = docs.get(ref.doc)
        if document is None:
            continue
        try:
            found[f"{ref.doc}#{ref.anchor}"] = section_hash(document, ref.anchor)
        except ValueError:
            continue
    return found


def blueprint_drift(stories: Iterable[Story], sections: Mapping[str, str]) -> tuple[Drift, ...]:
    """Each Story with at least one recorded section that differs from, or is gone in, `sections`.

    The order follows the Stories; each Story's sections are sorted, and a repeated
    `<doc>#<anchor>` is named once. `digest` hashes each section with the hash the tree holds today,
    so reordering the refs changes neither the list nor the digest.
    """
    drifted: list[Drift] = []
    for story in stories:
        changed = sorted(
            {
                f"{ref.doc}#{ref.anchor}"
                for ref in story.blueprint_refs
                if sections.get(f"{ref.doc}#{ref.anchor}") != ref.sha256
            }
        )
        if changed:
            pairs = "\n".join(f"{section}={sections.get(section, GONE)}" for section in changed)
            digest = hashlib.sha256(pairs.encode("utf-8")).hexdigest()[:12]
            drifted.append(Drift(story.id, tuple(changed), digest))
    return tuple(drifted)
