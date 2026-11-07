from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.wiki import (
    CLOSED,
    EVIDENCE_MAX_LENGTH,
    PROPOSED,
    close_problem,
    close_request_id,
    evidence_problem,
    index_text,
    is_lab_wiki,
    lesson_sections,
    log_line,
    page_problem,
    proposal_path,
    slug_problem,
    wiki_folder,
    write_refusal,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
PROPOSAL_ID = "0199a6f0-0600-7000-8000-000000000600"


def _proposed(record_id=PROPOSAL_ID, agent_id="lab-1-dev"):
    return Record(
        record_id,
        "2026-11-02T09:00:00Z",
        agent_id,
        PROPOSED,
        f"{agent_id}:wiki-propose:seed-user",
        {"proposal_path": "wiki-proposals/seed-user.md", "topic": "one seed user"},
    )


def _closed(proposal_id=PROPOSAL_ID, agent_id="operations-director", request_id=None):
    return Record(
        "0199a6f0-002d-7000-8000-00000000002d",
        "2026-11-02T09:30:00Z",
        agent_id,
        CLOSED,
        request_id or close_request_id(agent_id, proposal_id),
        {"proposal_id": proposal_id, "result": "declined", "reason": "no evidence"},
    )


@pytest.mark.parametrize(
    ("wiki", "expected"),
    [("factory", "wiki"), ("lab-1", "labs/lab-1/wiki"), ("lab-12", "labs/lab-12/wiki")],
)
def test_should_name_the_wiki_folder_of_the_caller_when_the_wiki_is_known(wiki, expected):
    # Arrange
    target = wiki

    # Act
    folder = wiki_folder(target)

    # Assert
    assert folder == expected


@pytest.mark.parametrize(
    ("wiki", "expected"),
    [("lab-1", True), ("lab-40", True), ("factory", False), ("lab-0", False), ("Lab-1", False), ("", False)],
)
def test_should_accept_only_a_lab_id_when_the_wiki_name_is_read(wiki, expected):
    # Arrange
    target = wiki

    # Act
    found = is_lab_wiki(target)

    # Assert
    assert found is expected


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        ("testing/seed-user.md", None),
        ("notes.md", None),
        ("a/deep/page_name-2.md", None),
        ("/etc/hosts.md", "page:"),
        ("../outside.md", "page:"),
        ("testing/seed-user.txt", "page:"),
        ("index.md", "the wiki's own file"),
        ("log.md", "the wiki's own file"),
        ("archive/testing/seed-user.md", "inside archive/"),
    ],
)
def test_should_refuse_any_path_that_is_not_a_page_name_when_the_page_is_checked(page, expected):
    # Arrange
    target = page

    # Act
    problem = page_problem(target)

    # Assert
    if expected is None:
        assert problem is None
    else:
        assert expected in problem


@pytest.mark.parametrize(
    ("agent_id", "role", "wiki", "allowed"),
    [
        ("lab-1-dev", Role.DEV, "lab-1", True),
        ("lab-1-validator", Role.VALIDATOR, "lab-1", True),
        ("delivery-manager", Role.DELIVERY_MANAGER, "lab-1", True),
        ("delivery-manager", Role.DELIVERY_MANAGER, "lab-2", True),
        ("lab-2-dev", Role.DEV, "lab-1", False),
        ("lab-1-dev", Role.DEV, "lab-11", False),
        ("po", Role.PO, "lab-1", False),
        ("operations-director", Role.OPERATIONS_DIRECTOR, "factory", True),
        ("operations-director", Role.OPERATIONS_DIRECTOR, "lab-1", False),
        ("delivery-manager", Role.DELIVERY_MANAGER, "factory", False),
    ],
)
def test_should_allow_only_the_labs_agents_and_the_dm_when_a_lab_wiki_write_is_asked(
    agent_id, role, wiki, allowed
):
    # Arrange
    target = (agent_id, role, wiki)

    # Act
    refusal = write_refusal(*target)

    # Assert
    assert (refusal is None) is allowed


def test_should_name_the_proposal_file_when_a_slug_is_given():
    # Arrange
    target = "seed-user"

    # Act
    path = proposal_path(target)

    # Assert
    assert path == "wiki-proposals/seed-user.md"


@pytest.mark.parametrize(
    ("pages", "expected"),
    [
        ([], "# Index\n"),
        (["b.md"], "# Index\n\n- [b.md](b.md)\n"),
        (["testing/b.md", "a.md"], "# Index\n\n- [a.md](a.md)\n- [testing/b.md](testing/b.md)\n"),
    ],
)
def test_should_list_every_page_when_the_index_is_written(pages, expected):
    # Arrange
    target = pages

    # Act
    text = index_text(target)

    # Assert
    assert text == expected


def test_should_stamp_the_line_with_the_time_when_a_log_line_is_written():
    # Arrange
    target = "testing/seed-user: new page"

    # Act
    line = log_line(NOW, target)

    # Assert
    assert line == "- 2026-11-02T09:00:00Z testing/seed-user: new page"


@pytest.mark.parametrize(
    ("slug", "expected"),
    [
        ("seed-user", None),
        ("lesson-2", None),
        ("../outside", "slug:"),
        ("Seed User", "slug:"),
        ("seed_user", "slug:"),
        ("seed/user", "slug:"),
    ],
)
def test_should_refuse_a_proposal_name_that_is_not_a_slug_when_it_is_checked(slug, expected):
    # Arrange
    target = slug

    # Act
    problem = slug_problem(target)

    # Assert
    if expected is None:
        assert problem is None
    else:
        assert expected in problem


def test_should_find_one_lesson_with_its_own_subsections_when_the_page_holds_one():
    # Arrange
    text = "# Page\n\n## Lesson: seed users\n\nUse one user.\n\n### Why\n\nSpeed.\n\n## Next\n\nOther."

    # Act
    sections = lesson_sections(text)

    # Assert
    assert len(sections) == 1
    assert sections[0].heading == "Lesson: seed users"
    assert "Use one user." in sections[0].body
    assert "Speed." in sections[0].body
    assert "Other." not in sections[0].body


def test_should_find_every_lesson_when_the_page_holds_two():
    # Arrange
    text = "## Lessons learned\n\nOne.\n\n## Design\n\nTwo.\n\n### Lesson two\n\nThree."

    # Act
    sections = lesson_sections(text)

    # Assert
    assert [section.heading for section in sections] == ["Lessons learned", "Lesson two"]
    assert sections[1].body.strip() == "Three."


@pytest.mark.parametrize(
    "text",
    ["# Page\n\nNo lesson here.", "# Page\n\n## Design\n\nNothing taught.", ""],
)
def test_should_find_no_lesson_when_no_heading_names_one(text):
    # Arrange
    target = text

    # Act
    sections = lesson_sections(target)

    # Assert
    assert sections == ()


@pytest.mark.parametrize(
    ("evidence", "expected"),
    [
        (["https://github.com/acme/shop/pull/42"], None),
        (["line\nbreak"], "line break"),
        (["x" * (EVIDENCE_MAX_LENGTH + 1)], f"{EVIDENCE_MAX_LENGTH}"),
    ],
)
def test_should_refuse_a_pasted_body_as_a_ref_when_the_evidence_is_checked(evidence, expected):
    # Arrange
    target = evidence

    # Act
    problem = evidence_problem(target)

    # Assert
    if expected is None:
        assert problem is None
    else:
        assert expected in problem


def test_should_key_the_close_with_the_agent_and_the_proposal_when_the_key_is_built():
    # Arrange
    target = ("operations-director", PROPOSAL_ID)

    # Act
    key = close_request_id(*target)

    # Assert
    assert key == f"operations-director:wiki-close:{PROPOSAL_ID}"


def test_should_answer_none_when_the_named_proposal_is_open():
    # Arrange
    target = ([_proposed()], PROPOSAL_ID)

    # Act
    problem = close_problem(*target)

    # Assert
    assert problem is None


def test_should_refuse_an_unknown_proposal_when_the_named_one_is_closed():
    # Arrange
    target = ([_proposed()], "0199a6f0-0600-7000-8000-0000000006ff")

    # Act
    problem = close_problem(*target)

    # Assert
    assert "is not a Wiki Proposal" in problem


def test_should_name_the_key_that_closed_it_when_the_proposal_is_closed_again():
    # Arrange
    target = ([_proposed(), _closed()], PROPOSAL_ID)

    # Act
    problem = close_problem(*target)

    # Assert
    assert "is closed already" in problem
    assert f"operations-director:wiki-close:{PROPOSAL_ID}" in problem
