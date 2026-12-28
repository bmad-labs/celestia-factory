from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.shared.domain.apis.fakes import FakeQuestionThread
from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import closed_record
from celestia.shared.domain.rules.github_writes import (
    QuestionOpen,
    agent_header,
    agent_marker,
    ask_once,
    body_for,
    category_label,
    comment_once,
    issue_or_pr_number,
    may_assign_user,
    may_open_kind,
    needs_category_label,
    needs_manual_label,
    outside_action_key,
    own_branch,
    pr_base,
    question_waits,
)
from celestia.shared.domain.types.github_objects import Comment, OpenPull
from celestia.shared.domain.types.main_branch import MainBranch

STORY_WORKTREE = Path("/home/work/lab-1/story-1-2")
PO_WORKTREE = Path("/home/work/po")
NOON = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)


def test_should_put_the_header_first_the_text_then_the_marker_when_an_agent_body_is_composed():
    # Arrange
    target = body_for

    # Act
    body = target("Login now locks after 5 tries.", "Nahida", Role.PO, "po", "pr:1-2:abc123abc123")

    # Assert
    assert body == (
        "**[Nahida · PO]**\n\n"
        "Login now locks after 5 tries.\n\n"
        "<!-- factory-agent=po; key=pr:1-2:abc123abc123 -->"
    )


def test_should_name_the_role_title_of_each_fixed_role_when_the_header_is_built():
    # Arrange
    target = agent_header

    # Act
    headers = {role: target("Name", role) for role in Role}

    # Assert
    assert headers[Role.DELIVERY_MANAGER] == "**[Name · Delivery Manager]**"
    assert headers[Role.DEV] == "**[Name · Dev Agent]**"
    assert headers[Role.VALIDATOR] == "**[Name · App Validator]**"


def test_should_keep_the_marker_hidden_when_it_is_built():
    # Arrange
    target = agent_marker

    # Act
    marker = target("lab-1-dev", "comment:pr-42:0123456789ab")

    # Assert
    assert marker == "<!-- factory-agent=lab-1-dev; key=comment:pr-42:0123456789ab -->"


def test_should_keep_one_key_for_a_retry_and_differ_between_calls_when_the_key_is_computed():
    # Arrange
    target = outside_action_key

    # Act
    again = target("pr", "1-2", "lab-1-dev:pr:1-2")
    other = target("pr", "1-2", "lab-1-dev:pr:1-3")

    # Assert
    assert again == target("pr", "1-2", "lab-1-dev:pr:1-2")
    assert again.startswith("pr:1-2:")
    assert len(again.split(":")[2]) == 12
    assert again != other


def test_should_read_the_number_of_an_issue_or_pull_request_url_when_a_link_is_given():
    # Arrange
    target = issue_or_pr_number

    # Act
    numbers = [
        target("https://github.com/acme/shop/issues/57"),
        target("https://github.com/acme/shop/pull/43#pullrequestreview-3001"),
        target("https://example.com/acme/shop/issues/57"),
        target("acme/shop#57"),
    ]

    # Assert
    assert numbers == [57, 43, None, None]


def test_should_choose_the_base_from_the_pr_kind_when_the_kind_is_read():
    # Arrange
    target = pr_base

    # Act
    bases = {
        kind: target(kind, MainBranch())
        for kind in ("story", "plan", "retro", "blueprint", "proposal", "setup")
    }

    # Assert
    assert bases == {
        "story": "staging",
        "plan": "staging",
        "retro": "staging",
        "blueprint": "main",
        "proposal": "main",
        "setup": "main",
    }


@pytest.mark.parametrize(
    ("kind", "base"),
    [
        ("story", "staging"),
        ("plan", "staging"),
        ("retro", "staging"),
        ("blueprint", "idea/x"),
        ("proposal", "idea/x"),
        ("setup", "idea/x"),
    ],
)
def test_should_base_main_kinds_on_the_configured_branch_when_main_branch_is_set(kind, base):
    # Arrange
    main_branch = MainBranch("idea/x")

    # Act
    result = pr_base(kind, main_branch)

    # Assert
    assert result == base


def test_should_allow_only_the_author_role_of_a_kind_when_the_kind_is_checked():
    # Arrange
    allowed = {
        ("dev", "story"),
        ("po", "plan"),
        ("delivery-manager", "retro"),
        ("po", "blueprint"),
        ("architect", "blueprint"),
        ("operations-director", "proposal"),
        ("dev", "setup"),
    }

    # Act
    kinds = ("story", "plan", "retro", "blueprint", "proposal", "setup")
    answers = {(role.value, kind) for role in Role for kind in kinds if may_open_kind(role, kind)}

    # Assert
    assert answers == allowed


def test_should_let_only_three_roles_assign_the_user_when_the_role_is_checked():
    # Arrange
    target = may_assign_user

    # Act
    allowed = {role for role in Role if target(role)}

    # Assert
    assert allowed == {Role.DELIVERY_MANAGER, Role.REVIEW_LEAD, Role.OPERATIONS_DIRECTOR}


def test_should_accept_the_roles_own_branch_kinds_when_the_branch_is_checked():
    # Arrange
    branches = {
        (Role.PO, PO_WORKTREE, "plan/epic-2"),
        (Role.PO, PO_WORKTREE, "blueprint/checkout"),
        (Role.ARCHITECT, Path("/home/work/architect"), "blueprint/design"),
        (Role.DELIVERY_MANAGER, Path("/home/work/delivery-manager"), "retro/epic-1"),
        (Role.OPERATIONS_DIRECTOR, Path("/home/work/operations-director"), "proposal/runtime"),
        (Role.DEV, STORY_WORKTREE, "story/1-2-login-lockout"),
    }

    # Act
    answers = {own_branch(role, worktree, branch) for role, worktree, branch in branches}

    # Assert
    assert answers == {True}


def test_should_refuse_another_roles_branch_when_the_branch_is_checked():
    # Arrange
    refused = [
        (Role.ARCHITECT, Path("/home/work/architect"), "plan/epic-2"),
        (Role.PO, PO_WORKTREE, "retro/epic-1"),
        (Role.REVIEW_LEAD, Path("/home/work/review-lead"), "plan/epic-2"),
        (Role.VALIDATOR, Path("/home/work/lab-1/validator"), "story/1-2-login-lockout"),
        (Role.DEV, STORY_WORKTREE, "story/1-20-other"),
        (Role.DEV, STORY_WORKTREE, "plan/epic-2"),
        (Role.DEV, Path("/home/work/lab-1"), "story/1-2-login-lockout"),
    ]

    # Act
    answers = [own_branch(role, worktree, branch) for role, worktree, branch in refused]

    # Assert
    assert answers == [False] * len(refused)


class FakeGitHub:
    """The two calls `comment_once` makes: the lookup by key, then the post."""

    def __init__(self, existing=None):
        self.existing = existing
        self.lookups = []
        self.posted = []

    def find_comment(self, number, key, review_thread):
        self.lookups.append((number, key, review_thread))
        return self.existing

    def comment(self, number, body, in_reply_to=None):
        self.posted.append((number, body, in_reply_to))
        return Comment(len(self.posted), f"https://github.com/acme/shop/pull/{number}#issuecomment-1")


def test_should_post_the_body_once_when_the_lookup_finds_no_comment():
    # Arrange
    github = FakeGitHub()
    target = comment_once

    # Act
    comment = target(
        github, 51, "pr", "It is Silver.", "Domain Keeper", Role.DELIVERY_MANAGER, "runner", "req-1"
    )

    # Assert
    [(number, body, in_reply_to)] = github.posted
    assert (number, in_reply_to) == (51, None)
    assert (comment.id, comment.url) == (1, "https://github.com/acme/shop/pull/51#issuecomment-1")
    assert body.startswith("**[Domain Keeper · Delivery Manager]**\n\nIt is Silver.")
    assert body.endswith(f"key={outside_action_key('comment', 'pr-51', 'req-1')} -->")


def test_should_return_the_comment_the_key_found_when_the_call_is_a_retry():
    # Arrange
    found = Comment(7, "https://github.com/acme/shop/pull/51#issuecomment-7")
    github = FakeGitHub(existing=found)
    target = comment_once

    # Act
    comment = target(
        github, 51, "pr", "It is Silver.", "Domain Keeper", Role.DELIVERY_MANAGER, "runner", "req-1"
    )

    # Assert
    assert comment is found
    assert (github.posted, github.lookups[0][2]) == ([], False)


def test_should_look_a_review_thread_reply_up_in_the_review_comments_when_the_call_names_one():
    # Arrange
    github = FakeGitHub()
    target = comment_once

    # Act
    target(github, 51, "pr", "One point.", "Domain Keeper", Role.DELIVERY_MANAGER, "runner", "req-2", 1001)

    # Assert
    assert (github.lookups[0][2], github.posted[0][2]) == (True, 1001)


def test_should_accept_only_the_recorded_setup_branch_when_a_setup_storys_worktree_pushes():
    # Arrange
    recorded = "setup/ci-workflow"

    # Act
    answers = {
        "recorded": own_branch(Role.DEV, STORY_WORKTREE, recorded, recorded),
        "another": own_branch(Role.DEV, STORY_WORKTREE, "setup/other-workflow", recorded),
        "unrecorded": own_branch(Role.DEV, STORY_WORKTREE, recorded),
    }

    # Assert
    assert answers == {"recorded": True, "another": False, "unrecorded": False}


def test_should_refuse_a_story_branch_when_a_setup_worktree_is_recorded():
    # Arrange
    target = own_branch

    # Act
    answer = target(Role.DEV, STORY_WORKTREE, "story/1-2-login-lockout", "setup/ci-workflow")

    # Assert
    assert answer is False


@dataclass
class QuestionGitHub(FakeQuestionThread):
    """One PR whose comments and reviews the test writes; `posted` counts the new ones."""

    posted: list[str] = field(default_factory=list)

    def comment(self, number: int, body: str, in_reply_to: int | None = None) -> Comment:
        self.posted.append(body)
        return self.write(number, body)


def _ask(github, text, request_id, agent_id="delivery-manager", escalations=(), target="pr"):
    return ask_once(
        github,
        42,
        target,
        text,
        "Nahida",
        Role.DELIVERY_MANAGER,
        agent_id,
        request_id,
        "octocat",
        escalations,
    )


def _open_escalation(request_id: str, opener: str) -> Escalation:
    fields = {
        "issue": 42,
        "pr": 42,
        "escalation_kind": "rescue",
        "question": "Which rule is right?",
        "context": "Two rules.",
        "options": ["A", "B"],
        "recommendation": "A",
        "default": "Wait",
        "default_safe": True,
    }
    moment = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    return Escalation.of(Record.create(opener, "escalation.opened", request_id, fields, moment))


def test_should_edit_the_open_question_when_another_agent_asks_before_the_user_answers():
    # Arrange
    github = QuestionGitHub()
    first = _ask(github, "Old words?", "dm:q:1")

    # Act
    second = _ask(github, "New words?", "po:q:1", agent_id="po")

    # Assert
    assert (second.id, len(github.posted)) == (first.id, 1)
    [comment] = github.issue_comments(42)
    assert "New words?" in comment.body
    assert "Old words?" not in comment.body
    assert github.assigned == [(42, "octocat"), (42, "octocat")]


def test_should_write_nothing_when_a_late_retry_names_an_earlier_request():
    # Arrange
    github = QuestionGitHub()
    first = _ask(github, "Old words?", "dm:q:1")
    _ask(github, "New words?", "dm:q:2")

    # Act
    late = _ask(github, "Old words?", "dm:q:1")

    # Assert
    assert late == first
    assert (len(github.posted), len(github.edited)) == (1, 1)
    assert "New words?" in github.issue_comments(42)[0].body


@pytest.mark.parametrize("answer", ["comment", "review"])
def test_should_post_a_new_question_when_the_user_wrote_since_the_last_one(answer):
    # Arrange
    github = QuestionGitHub()
    _ask(github, "First?", "dm:q:1")
    if answer == "comment":
        github.write(42, "2: change X", author="OctoCat")
    else:
        github.review(42, "octocat")

    # Act
    _ask(github, "Second?", "dm:q:2")

    # Assert
    assert (len(github.posted), github.edited) == (2, [])


def test_should_edit_the_question_when_only_another_account_or_the_factory_wrote_since():
    # Arrange
    github = QuestionGitHub()
    _ask(github, "First?", "dm:q:1")
    github.write(42, "a passer-by")
    github.write(42, "me too", author="somebody")

    # Act
    _ask(github, "Second?", "dm:q:2")

    # Assert
    assert (len(github.posted), len(github.edited)) == (1, 1)


def test_should_leave_the_comment_alone_when_another_account_pasted_a_question_marker():
    # Arrange
    github = QuestionGitHub()
    github.write(42, "<!-- factory-agent=po; question=true; key=comment:pr-42:abc -->", author="somebody")

    # Act
    _ask(github, "First?", "dm:q:1")

    # Assert
    assert (len(github.posted), github.edited) == (1, [])


def test_should_read_no_reviews_and_assign_nobody_when_the_question_is_on_an_issue():
    # Arrange
    github = QuestionGitHub()
    _ask(github, "First?", "dm:q:1", target="issue")
    github.review(42, "octocat")

    # Act
    _ask(github, "Second?", "dm:q:2", target="issue")

    # Assert
    assert (len(github.posted), len(github.edited), github.assigned) == (1, 1, [])


def test_should_refuse_an_agent_when_its_edit_would_replace_an_open_escalation():
    # Arrange
    github = QuestionGitHub()
    _ask(github, "Which rule is right?", "rl:escalation:1", agent_id="review-lead")
    escalations = (_open_escalation("rl:escalation:1", "review-lead"),)

    # Act
    act = lambda: _ask(github, "Other?", "dm:q:1", escalations=escalations)

    # Assert
    with pytest.raises(QuestionOpen, match="Which rule is right"):
        act()
    assert github.edited == []


def test_should_give_the_runner_its_own_comment_when_an_agents_escalation_is_open():
    # Arrange
    github = QuestionGitHub()
    _ask(github, "Which rule is right?", "rl:escalation:1", agent_id="review-lead")
    escalations = (_open_escalation("rl:escalation:1", "review-lead"),)

    # Act
    first = _ask(github, "May we merge?", "runner:g:1", agent_id="runner", escalations=escalations)
    second = _ask(github, "May we merge now?", "runner:g:2", agent_id="runner", escalations=escalations)

    # Assert
    assert second.id == first.id
    [theirs, ours] = github.issue_comments(42)
    assert "Which rule is right?" in theirs.body
    assert "May we merge now?" in ours.body


def test_should_still_ask_when_the_assignment_fails():
    # Arrange
    github = QuestionGitHub(assign_error=RuntimeError("no such user"))

    # Act
    _ask(github, "First?", "dm:q:1")

    # Assert
    assert len(github.posted) == 1


@pytest.mark.parametrize(
    ("branch", "base", "labels", "by_factory", "expected"),
    [
        ("blueprint/fr-12", "trunk", (), True, True),
        ("proposal/2026-11-02", "trunk", (), True, True),
        ("setup/ci-workflow", "trunk", ("silver",), True, True),
        ("setup/ci-workflow", "trunk", ("silver", "Manual"), True, False),
        ("setup/ci-workflow", "trunk", ("manual",), True, False),
        ("setup/ci-workflow", "staging", (), True, False),
        ("setup/ci-workflow", "trunk", (), False, False),
        ("setup", "trunk", (), True, False),
        ("story/1-2-x", "staging", (), True, False),
        ("plan/epic-3", "staging", (), True, False),
        ("retro/epic-3", "staging", (), True, False),
        ("wiki/publish", "trunk", (), True, False),
    ],
)
def test_should_ask_for_manual_only_when_the_user_alone_can_merge_the_pull(
    branch, base, labels, by_factory, expected
):
    # Arrange
    target = needs_manual_label

    # Act
    answer = target(OpenPull(51, branch, base, labels, by_factory), MainBranch("trunk"))

    # Assert
    assert answer is expected


@pytest.mark.parametrize("answered", [False, True])
def test_should_refuse_an_agent_until_the_user_wrote_even_when_a_newer_question_was_posted(answered):
    # Arrange
    github = QuestionGitHub()
    _ask(github, "Which rule is right?", "rl:escalation:1", agent_id="review-lead")
    escalations = (_open_escalation("rl:escalation:1", "review-lead"),)
    _ask(github, "May we merge?", "runner:g:1", agent_id="runner", escalations=escalations)
    if answered:
        github.write(42, "2: change X", author="octocat")

    # Act
    act = lambda: _ask(github, "Other?", "dm:q:1", escalations=escalations)

    # Assert
    if answered:
        act()
        assert (len(github.posted), github.edited) == (3, [])
    else:
        with pytest.raises(QuestionOpen, match="Which rule is right"):
            act()


def _ended_escalation(request_id: str) -> Escalation:
    escalation = _open_escalation(request_id, "delivery-manager")
    moment = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)
    return replace(escalation, closed=closed_record(escalation, "delivery-manager", "moot", "dm:end", moment))


@pytest.mark.parametrize(
    ("events", "ended", "waits"),
    [
        ((), None, None),
        (("dm:q:1",), None, True),
        (("dm:q:1", "word"), None, False),
        (("dm:q:1", "review"), None, False),
        (("dm:q:1", "word", "dm:q:2"), None, True),
        (("dm:q:1",), "dm:q:1", False),
        (("dm:q:1", "dm:q:2"), "dm:q:1", True),
        (("dm:q:1", "dm:q:2"), "dm:q:2", False),
    ],
)
def test_should_say_whether_the_question_on_the_pr_still_waits_for_the_user(events, ended, waits):
    # Arrange
    github = QuestionGitHub()
    for event in events:
        if event == "word":
            github.write(42, "Yes.", author="octocat")
        elif event == "review":
            github.review(42, "octocat")
        else:
            _ask(github, "May we?", event)
    escalations = () if ended is None else (_ended_escalation(ended),)
    target = question_waits

    # Act
    answer = target(github, 42, "octocat", escalations)

    # Assert
    assert answer is waits


@pytest.mark.parametrize(("kind", "waits"), [("silver-review", True), ("decision", False)])
def test_should_keep_waiting_only_for_an_approval_when_the_default_was_used(kind, waits):
    # Arrange
    github = QuestionGitHub()
    _ask(github, "May we?", "dm:q:1")
    escalation = _open_escalation("dm:q:1", "delivery-manager")
    used = replace(
        escalation, escalation_kind=kind, default_used=closed_record(escalation, "runner", "x", "d", NOON)
    )
    target = question_waits

    # Act
    answer = target(github, 42, "octocat", (used,))

    # Assert
    assert answer is waits


@pytest.mark.parametrize(
    ("branch", "expected"),
    [
        ("proposal/faster-watch", "Factory Enhancement"),
        ("plan/epic-3", "Plan"),
        ("wiki/publish-2026-12-28", "Memory Update"),
        ("story/1-2-login", "Implement"),
        ("setup/ci-workflow", "Implement"),
        ("blueprint/fr-12", "Design"),
        ("retro/epic-3", "Retrospective"),
        ("feature/login", None),
        ("plan", None),
    ],
)
def test_should_name_what_a_pull_is_for_when_its_branch_names_a_factory_kind(branch, expected):
    # Arrange
    target = category_label

    # Act
    answer = target(branch)

    # Assert
    assert answer == expected


@pytest.mark.parametrize(
    ("branch", "labels", "by_factory", "expected"),
    [
        ("plan/epic-3", (), True, True),
        ("story/1-2-login", ("silver",), True, True),
        ("setup/ci-workflow", ("Manual",), True, True),
        ("plan/epic-3", ("Plan",), True, False),
        ("plan/epic-3", ("plan",), True, False),
        ("story/1-2-login", ("Design",), True, False),
        ("plan/epic-3", (), False, False),
        ("feature/login", (), True, False),
    ],
)
def test_should_ask_for_the_category_only_when_a_factory_pull_lacks_it(branch, labels, by_factory, expected):
    # Arrange
    target = needs_category_label

    # Act
    answer = target(OpenPull(51, branch, "staging", labels, by_factory))

    # Assert
    assert answer is expected
