"""Story 6.6: the Stories whose recorded Blueprint sections moved (AD-19).

The rule reads the section hashes of one tree and compares them with what each Story recorded. A
missing document and a missing anchor are both drifted, because the Story then names something a
reader cannot find.
"""

import hashlib

from celestia.shared.domain.entities.story import BlueprintRef, Story
from celestia.shared.domain.rules.blueprint_drift import (
    Drift,
    blueprint_drift,
    section_hashes,
)
from celestia.shared.domain.rules.blueprint_refs import with_new_hashes
from celestia.shared.domain.rules.blueprint_section import section_hash

DOC = ".ai-aftifacts/planning-artifacts/prds/prd.md"
OTHER = ".ai-aftifacts/planning-artifacts/epics.md"
TEXT = "## Login\n\nOnly one rule.\n\n## Signup\n\nAnother rule.\n"
HASH = "a" * 64


def _story(story_id="6-6", *refs):
    return Story(
        id=story_id,
        unit="epic-6",
        title="A Story",
        kind="feature",
        depends_on=(),
        touches=("src/**",),
        blueprint_refs=tuple(refs),
        order=1,
        spec_file=None,
    )


def _ref(doc=DOC, anchor="login", sha256=HASH):
    return BlueprintRef(doc, anchor, sha256)


def _digest(pairs):
    text = "\n".join(f"{section}={pairs[section]}" for section in sorted(pairs))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def test_should_list_the_story_when_a_recorded_hash_differs():
    # Arrange
    stories = [_story("6-6", _ref())]
    sections = section_hashes({DOC: TEXT}, [_ref()])

    # Act
    found = blueprint_drift(stories, sections)

    # Assert
    assert found == (Drift("6-6", (f"{DOC}#login",), _digest({f"{DOC}#login": section_hash(TEXT, "login")})),)


def test_should_list_the_story_when_the_referenced_anchor_is_gone():
    # Arrange
    stories = [_story("6-6", _ref(anchor="signup"))]
    sections = section_hashes({DOC: "## Login\n\nOnly one rule.\n"}, [_ref(anchor="signup")])

    # Act
    found = blueprint_drift(stories, sections)

    # Assert
    assert found == (Drift("6-6", (f"{DOC}#signup",), _digest({f"{DOC}#signup": "gone"})),)


def test_should_list_the_story_when_the_referenced_document_is_gone():
    # Arrange
    stories = [_story("6-6", _ref())]
    sections = section_hashes({}, [_ref()])

    # Act
    found = blueprint_drift(stories, sections)

    # Assert
    assert found == (Drift("6-6", (f"{DOC}#login",), _digest({f"{DOC}#login": "gone"})),)


def test_should_report_nothing_when_every_recorded_hash_matches():
    # Arrange
    ref = _ref(sha256=section_hash(TEXT, "login"))
    stories = [_story("6-6", ref)]
    sections = section_hashes({DOC: TEXT}, [ref])

    # Act
    found = blueprint_drift(stories, sections)

    # Assert
    assert found == ()


def test_should_name_every_changed_section_of_one_story_once():
    # Arrange
    refs = [_ref(), _ref(anchor="signup"), _ref(doc=OTHER, anchor="fr-1")]
    stories = [_story("6-6", *refs)]
    sections = section_hashes({DOC: TEXT}, refs)

    # Act
    found = blueprint_drift(stories, sections)

    # Assert
    pairs = {
        f"{DOC}#login": section_hash(TEXT, "login"),
        f"{DOC}#signup": section_hash(TEXT, "signup"),
        f"{OTHER}#fr-1": "gone",
    }
    assert found == (Drift("6-6", (f"{OTHER}#fr-1", f"{DOC}#login", f"{DOC}#signup"), _digest(pairs)),)


def test_should_name_one_drift_for_each_story_when_two_share_a_document():
    # Arrange
    stories = [_story("6-6", _ref()), _story("6-7", _ref(anchor="signup"))]
    sections = section_hashes({DOC: TEXT}, [_ref(), _ref(anchor="signup")])

    # Act
    found = blueprint_drift(stories, sections)

    # Assert
    assert [drift.story_id for drift in found] == ["6-6", "6-7"]


def test_should_name_one_section_once_when_the_refs_repeat_it():
    # Arrange
    repeated = _ref()
    stories = [_story("6-6", repeated, repeated)]
    sections = section_hashes({DOC: TEXT}, [repeated])

    # Act
    found = blueprint_drift(stories, sections)

    # Assert
    assert found == (Drift("6-6", (f"{DOC}#login",), _digest({f"{DOC}#login": section_hash(TEXT, "login")})),)


def test_should_keep_a_story_drifted_when_only_another_story_got_the_new_hash():
    # Arrange
    current = section_hash(TEXT, "login")
    plan = f"  - id: 6-6\n    sha256: {HASH}\n  - id: 6-7\n    sha256: {HASH}\n"
    written = with_new_hashes(plan, "6-6", {HASH: current})
    stories = [
        _story(story_id, _ref(sha256=current if f"{story_id}\n    sha256: {current}" in written else HASH))
        for story_id in ("6-6", "6-7")
    ]

    # Act
    found = blueprint_drift(stories, section_hashes({DOC: TEXT}, [_ref()]))

    # Assert
    assert [drift.story_id for drift in found] == ["6-7"]
