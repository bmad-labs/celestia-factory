from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.story import BlueprintRef, Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.board import (
    belongs_to_board,
    board_is_behind,
    board_is_missing,
    board_owner_of,
    cache_synced_at,
    issue_body,
    last_plan_merge,
    project_story_text,
    quick_story_text,
    story_issue,
    story_key,
    unit_title,
)

EPICS = """# Epics

Intro text.

## Epic 2: Login and accounts

Some text.

### Story 2.1: Login form

As the User,
I want to log in,
So that I see my work.

**Acceptance Criteria:**

### Story 2.2: Lock the account

As the User,
I want the account to lock after five failures.

## Epic 3: The plan on the board

### Story 3.6: The plan on the GitHub Progress Board

As the User,
I want every Epic and Story to show on my board.
"""

SPEC = """# Password reset by email

Why it exists.

## Scope

Text.
"""

STORIES = [
    {"id": "1", "title": "Reset password by email link", "description": "Send a one-use link.\n"},
    {"id": "2", "title": "Expire the link", "description": "Ten minutes, then refuse."},
]


def _unit(unit_id="epic-3", flow="project", path=".ai-aftifacts/planning-artifacts/epics.md") -> WorkUnit:
    return WorkUnit(unit_id, flow, path, "Several Stories share one design.")


def _story(story_id="3.6", unit="epic-3", order=14, title="The plan on the GitHub Progress Board") -> Story:
    return Story(
        id=story_id,
        unit=unit,
        title=title,
        kind="feature",
        depends_on=("3.5",),
        touches=("runtime/**",),
        blueprint_refs=(BlueprintRef(".ai-aftifacts/prds/prd.md", "fr-6", "9f2c" * 16),),
        order=order,
        spec_file=None,
    )


def test_should_read_the_epic_title_when_the_unit_is_a_project_epic():
    # Arrange
    target = _unit("epic-3")

    # Act
    label = unit_title(target, EPICS)

    # Assert
    assert label == "epic-3 · The plan on the board"


def test_should_read_the_h1_title_when_the_unit_is_a_quick_spec():
    # Arrange
    target = _unit("spec-password-reset", "quick", ".ai-aftifacts/specs/spec-password-reset/SPEC.md")

    # Act
    label = unit_title(target, SPEC)

    # Assert
    assert label == "spec-password-reset · Password reset by email"


def test_should_answer_the_unit_id_when_the_document_is_missing():
    # Arrange
    project = _unit("epic-3")
    quick = _unit("spec-password-reset", "quick", "SPEC.md")

    # Act
    labels = (unit_title(project, None), unit_title(quick, None))

    # Assert
    assert labels == ("epic-3", "spec-password-reset")


def test_should_answer_the_unit_id_when_the_heading_names_another_epic():
    # Arrange
    target = _unit("epic-9")

    # Act
    label = unit_title(target, EPICS)

    # Assert
    assert label == "epic-9"


def test_should_read_the_story_paragraph_when_the_epic_holds_that_story():
    # Arrange
    target = _story("2-2", order=3, title="Lock the account")

    # Act
    text = project_story_text(target, EPICS)

    # Assert
    assert text == "As the User, I want the account to lock after five failures."


def test_should_answer_no_text_when_the_epic_holds_no_story_with_that_id():
    # Arrange
    target = _story("9.9", order=20)

    # Act
    text = project_story_text(target, EPICS)

    # Assert
    assert text == ""


def test_should_answer_no_text_when_the_document_is_missing():
    # Arrange
    target = _story()

    # Act
    text = project_story_text(target, None)

    # Assert
    assert text == ""


def test_should_read_the_description_when_stories_yaml_holds_the_story():
    # Arrange
    target = _story("password-reset.1", "spec-password-reset", order=5)

    # Act
    text = quick_story_text(target, STORIES)

    # Assert
    assert text == "Send a one-use link."


def test_should_answer_no_text_when_stories_yaml_is_not_a_list():
    # Arrange
    target = _story("password-reset.1", "spec-password-reset", order=5)

    # Act
    texts = (quick_story_text(target, None), quick_story_text(target, {"stories": STORIES}))

    # Assert
    assert texts == ("", "")


def test_should_answer_no_text_when_stories_yaml_names_another_story():
    # Arrange
    target = _story("password-reset.3", "spec-password-reset", order=6)

    # Act
    text = quick_story_text(target, STORIES)

    # Assert
    assert text == ""


def test_should_name_the_epic_the_order_and_the_kind_when_the_body_is_composed():
    # Arrange
    target = _story()

    # Act
    body = issue_body("epic-3 · The plan on the board", target, "As the User, I want the plan on my board.")

    # Assert
    assert body == (
        "Epic: epic-3 · The plan on the board\n"
        "Order: 14\n"
        "Kind: feature\n"
        "\n"
        "As the User, I want the plan on my board."
    )


def test_should_leave_no_empty_block_when_the_story_has_no_text():
    # Arrange
    target = _story()

    # Act
    body = issue_body("epic-3", target, "")

    # Assert
    assert body == "Epic: epic-3\nOrder: 14\nKind: feature"


def test_should_name_the_story_in_its_issue_key_when_the_key_is_built():
    # Arrange
    story_id = "3.6"

    # Act
    key = story_key(story_id)

    # Assert
    assert key == "board:story:3.6"


MERGE = datetime(2026, 11, 2, 8, 48, 0, tzinfo=UTC)


def _done(when: datetime, action: str = "merge", kind: str = "request.done") -> Record:
    return Record.create("runner", kind, "runner:request-done:1", {"action": action}, when)


def test_should_answer_the_newest_plan_merge_time_when_the_records_hold_two():
    # Arrange
    records = (
        _done(MERGE - timedelta(minutes=5)),
        _done(MERGE + timedelta(minutes=1)),
        _done(MERGE + timedelta(minutes=2), action="grade"),
    )

    # Act
    moment = last_plan_merge(records)

    # Assert
    assert moment == MERGE + timedelta(minutes=1)


def test_should_answer_no_merge_time_when_no_merge_record_exists():
    # Arrange
    records = (_done(MERGE, action="grade"), _done(MERGE, kind="request.refused"))

    # Act
    moment = last_plan_merge(records)

    # Assert
    assert moment is None


def test_should_answer_behind_when_the_cache_is_older_than_the_merge():
    # Arrange
    synced_at = "2026-11-02T08:40:00Z"

    # Act
    behind = board_is_behind(synced_at, MERGE)

    # Assert
    assert behind is True


def test_should_answer_fresh_when_the_cache_is_newer_than_the_merge():
    # Arrange
    synced_at = "2026-11-02T08:50:00Z"

    # Act
    behind = board_is_behind(synced_at, MERGE)

    # Assert
    assert behind is False


def test_should_answer_behind_when_the_cache_is_missing_or_names_no_time():
    # Arrange
    empties = (None, "", "yesterday")

    # Act
    answers = [board_is_behind(synced_at, MERGE) for synced_at in empties]

    # Assert
    assert answers == [True, True, True]


def test_should_answer_fresh_when_no_plan_merge_has_landed():
    # Arrange
    synced_at = None

    # Act
    behind = board_is_behind(synced_at, None)

    # Assert
    assert behind is False


def test_should_answer_the_cache_time_when_it_names_this_board():
    # Arrange
    document = {"owner": "tannt", "project_number": 3, "synced_at": "2026-11-02T08:50:00Z"}

    # Act
    synced_at = cache_synced_at(document, "tannt", 3)

    # Assert
    assert synced_at == "2026-11-02T08:50:00Z"


def test_should_answer_no_cache_time_when_it_names_another_owner_or_project():
    # Arrange
    document = {"owner": "tannt", "project_number": 3, "synced_at": "2026-11-02T08:50:00Z"}

    # Act
    answers = (cache_synced_at(document, "someone-else", 3), cache_synced_at(document, "tannt", 4))

    # Assert
    assert answers == (None, None)


def test_should_answer_no_cache_time_when_the_document_is_missing_or_has_no_time():
    # Arrange
    documents = (None, {"owner": "tannt", "project_number": 3, "synced_at": 7})

    # Act
    answers = [cache_synced_at(document, "tannt", 3) for document in documents]

    # Assert
    assert answers == [None, None]


@pytest.mark.parametrize(
    ("document", "belongs"),
    [
        ({"owner": "tannt", "project_number": 3}, True),
        ({"owner": "tannt", "project_number": "3"}, True),
        ({"owner": "someone-else", "project_number": 3}, False),
        ({"owner": "tannt", "project_number": 4}, False),
        ({"owner": "tannt"}, False),
        (None, False),
    ],
)
def test_should_name_whether_the_cache_is_this_board_when_its_owner_and_project_are_read(document, belongs):
    # Arrange
    target = belongs_to_board

    # Act
    answer = target(document, "tannt", 3)

    # Assert
    assert answer is belongs


BOARD_ITEMS = {
    "owner": "tannt",
    "project_number": 3,
    "items": [
        {"story_id": "1-2", "issue": 40, "item_id": "PVTI_lAHOAB12cd4F"},
        {"story_id": "1-3", "issue": 41, "item_id": "PVTI_lAHOAB12cd4G"},
    ],
}


def test_should_answer_the_issue_of_a_story_when_the_cache_names_it():
    # Arrange
    document = BOARD_ITEMS

    # Act
    answer = story_issue(document, "tannt", 3, "1-3")

    # Assert
    assert answer == 41


@pytest.mark.parametrize(
    "document",
    [
        None,
        {},
        {"owner": "tannt", "project_number": 4, "items": [{"story_id": "1-2", "issue": 40}]},
        {"owner": "someone-else", "project_number": 3, "items": [{"story_id": "1-2", "issue": 40}]},
        {"owner": "tannt", "project_number": 3},
        {"owner": "tannt", "project_number": 3, "items": []},
        {"owner": "tannt", "project_number": 3, "items": [{"story_id": "1-2", "issue": "40"}]},
    ],
)
def test_should_answer_no_issue_when_the_cache_names_none_for_the_story(document):
    # Arrange
    given = document

    # Act
    answer = story_issue(given, "tannt", 3, "1-2")

    # Assert
    assert answer is None


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("GraphQL: Could not resolve to a ProjectV2 with the number 3.", True),
        ("gh project: HTTP 404: Not Found", True),
        ("GraphQL: Could not resolve to a ProjectV2Item with the ID PVTI_x.", False),
        ("gh issue: HTTP 404: Not Found", False),
        ("gh project: HTTP 403: Resource not accessible by integration", False),
        ("gh project: rate limit exceeded", False),
    ],
)
def test_should_recognise_only_the_projectv2_absence_when_a_board_read_fails(message, expected):
    # Arrange
    given = message

    # Act
    answer = board_is_missing(given)

    # Assert
    assert answer is expected


def test_should_answer_the_login_when_board_owner_is_none():
    # Arrange
    owner, login = None, "tannt"

    # Act
    answer = board_owner_of(owner, login)

    # Assert
    assert answer == "tannt"


def test_should_answer_the_org_when_board_owner_is_set():
    # Arrange
    owner, login = "bmad-labs", "tannt"

    # Act
    answer = board_owner_of(owner, login)

    # Assert
    assert answer == "bmad-labs"
