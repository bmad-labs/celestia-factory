import logging
from pathlib import Path

import pytest

from celestia.modules.control.usecases.fakes import FakeSnapshots
from celestia.modules.github_writes.models.requests.open_pull_request_request import (
    OpenPullRequestRequest,
)
from celestia.modules.github_writes.usecases.fakes import PR, FakeConfig, FakeGitHub, FakeSessions
from celestia.modules.github_writes.usecases.open_pr_usecase import OpenPrUseCase
from celestia.modules.publishing.usecases.fakes import FakeGit
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import PullRequest
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PLAN_INDEX = DEFAULT_LAYOUT.plan_index

PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
ARCHITECT = Caller("architect", Role.ARCHITECT, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
OD = Caller("operations-director", Role.OPERATIONS_DIRECTOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PARAMS = {
    "request_id": "po:pr:epic-2",
    "kind": "plan",
    "branch": "plan/epic-2",
    "title": "Epic 2 plan",
    "summary": "Epic 2 splits into four Stories.",
    "body": "## Decided\nFour Stories.",
}


def _request(caller, branch="plan/epic-2", **changes):
    return OpenPullRequestRequest.from_params({**PARAMS, "branch": branch, **changes}, caller)


PUSHED = "origin/plan/epic-2"
SPEC = ".ai-aftifacts/specs/spec-reset/SPEC.md"


def _plan(tmp_path, layout=DEFAULT_LAYOUT):
    return YamlPlanRepository(tmp_path / "merge", PyYamlParser(), JsonschemaValidator(), layout)


def _plan_text(*units, flow="quick", path=None):
    lines = []
    for unit in units:
        unit_path = path or f".ai-aftifacts/specs/{unit}/SPEC.md"
        lines += [
            f"  - id: {unit}",
            f"    flow: {flow}",
            f"    path: {unit_path}",
            "    reason: One small requirement.",
        ]
    return "version: 1\nwork_units:\n" + "\n".join(lines) + "\nstories: []\n"


def _plan_files(head, fork=None, staging=None, held=(), ref=PUSHED):
    """The plan texts at the refs a Plan PR reads: the pushed head, FakeGit's merge base, `staging`'s tip."""
    files = {} if head is None else {f"{ref}:{PLAN_INDEX}": head}
    if fork is not None:
        files["base:" + PLAN_INDEX] = fork
    if staging is not None:
        files["origin/staging:" + PLAN_INDEX] = staging
    for path in held:
        files[f"{ref}:{path}"] = "# A spec\n"
    return files


def _plan_adds_nothing():
    """A Plan PR that adds no unit: the same plan at the merge base and at the pushed head."""
    text = _plan_text("spec-login")
    return _plan_files(text, fork=text)


def _target(tmp_path, github=None, role="po", config=None, snapshots=None, files=None, layout=DEFAULT_LAYOUT):
    worktree = tmp_path / role
    refs = {"HEAD": "c9", "refs/heads/plan/epic-2": "c9", "refs/heads/blueprint/design": "c9"}
    git = FakeGit(repositories={worktree}, refs=refs, files=_plan_adds_nothing() if files is None else files)
    sessions = FakeSessions((make_session("po", Role.PO, "sid", 4321, display_name="Nahida"),))
    return OpenPrUseCase(
        github or FakeGitHub(),
        sessions,
        git,
        Path(tmp_path),
        config or FakeConfig(),
        snapshots or FakeSnapshots(),
        _plan(tmp_path, layout),
        main_branch=MainBranch(),
        layout=layout,
    )


def test_should_open_a_plan_pr_on_staging_with_the_summary_first_when_the_po_asks(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github)

    # Act
    result = target.execute(_request(PO))

    # Assert
    assert (result.pr, result.url, result.base) == (42, PR.url, "staging")
    [opened] = github.pulled
    assert (opened.branch, opened.base, opened.title) == ("plan/epic-2", "staging", "Epic 2 plan")
    assert opened.body.startswith(
        "**[Nahida · PO]**\n\n**What I understood**\n\nEpic 2 splits into four Stories."
    )
    assert opened.body.endswith("-->")
    assert "key=pr:plan/epic-2:" in opened.body


def test_should_open_a_draft_plan_pr_assigned_to_the_user_when_a_split_is_asked(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github)

    # Act
    result = target.execute(_request(PO, draft=True, assignee="octocat"))

    # Assert
    assert result.pr == 42
    [opened] = github.pulled
    assert (opened.draft, opened.assignee) == (True, "octocat")
    assert opened.body.startswith(
        "**[Nahida · PO]**\n\n**What I understood**\n\nEpic 2 splits into four Stories."
    )


def test_should_open_a_plan_pr_that_is_neither_draft_nor_assigned_when_no_split_is_asked(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github)

    # Act
    target.execute(_request(PO))

    # Assert
    [opened] = github.pulled
    assert (opened.draft, opened.assignee) == (False, None)


def test_should_open_a_blueprint_pr_on_main_when_the_architect_asks(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github, role="architect")

    # Act
    result = target.execute(_request(ARCHITECT, branch="blueprint/design", kind="blueprint"))

    # Assert
    assert result.base == "main"
    assert github.pulled[0].base == "main"


def test_should_assign_the_user_when_the_architect_opens_blueprint_pr_157_with_no_assignee(tmp_path):
    # Arrange: N7's Blueprint Change PR #157 reached `main` with `assignees=[]`.
    github = FakeGitHub()
    target = _target(tmp_path, github, role="architect")

    # Act
    target.execute(_request(ARCHITECT, branch="blueprint/design", kind="blueprint", title="Blueprint Change"))

    # Assert
    [opened] = github.pulled
    assert (opened.base, opened.assignee) == ("main", "phanes")


def test_should_assign_an_enterprise_managed_user_when_the_login_holds_an_underscore(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github)

    # Act
    target.execute(_request(PO, draft=True, assignee="mona_acme"))

    # Assert
    [opened] = github.pulled
    assert opened.assignee == "mona_acme"


def test_should_keep_the_typed_assignee_when_a_draft_plan_asks_its_question(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github)

    # Act
    target.execute(_request(PO, draft=True, assignee="octocat"))

    # Assert
    [opened] = github.pulled
    assert opened.assignee == "octocat"


def test_should_not_assign_when_the_kind_is_story(tmp_path):
    # Arrange
    github = FakeGitHub()
    worktree = tmp_path / "lab-1" / "story-1-2"
    worktree.mkdir(parents=True)
    git = FakeGit(repositories={worktree}, refs={"HEAD": "c9", "refs/heads/story/1-2-login": "c9"})
    sessions = FakeSessions((make_session("lab-1-dev", Role.DEV, "sid", 4321, display_name="Ganyu"),))
    target = OpenPrUseCase(
        github,
        sessions,
        git,
        tmp_path,
        FakeConfig(),
        FakeSnapshots(),
        _plan(tmp_path),
        main_branch=MainBranch(),
    )
    params = {
        **STORY_PARAMS,
        "request_id": "lab-1-dev:pr:1-2",
        "branch": "story/1-2-login",
        "story_id": "1-2",
    }

    # Act
    target.execute(OpenPullRequestRequest.from_params(params, DEV))

    # Assert
    assert github.pulled[0].assignee is None


def test_should_record_the_pr_number_in_the_storys_worktree_entry(tmp_path):
    # Arrange
    github = FakeGitHub()
    worktree = tmp_path / "lab-1" / "story-1-2"
    worktree.mkdir(parents=True)
    git = FakeGit(repositories={worktree}, refs={"HEAD": "c9", "refs/heads/story/1-2-login": "c9"})
    snapshots = FakeSnapshots(
        {
            "worktrees.json": {
                "worktrees": [
                    {
                        "path": str(worktree),
                        "kind": "story",
                        "story_id": "1-2",
                        "branch": "story/1-2-login",
                        "head": "c9",
                        "dirty": False,
                    }
                ]
            }
        }
    )
    sessions = FakeSessions((make_session("lab-1-dev", Role.DEV, "sid", 4321, display_name="Ganyu"),))
    target = OpenPrUseCase(
        github, sessions, git, tmp_path, FakeConfig(), snapshots, _plan(tmp_path), main_branch=MainBranch()
    )
    params = {
        **STORY_PARAMS,
        "request_id": "lab-1-dev:pr:1-2",
        "branch": "story/1-2-login",
        "story_id": "1-2",
    }

    # Act
    target.execute(OpenPullRequestRequest.from_params(params, DEV))

    # Assert
    [entry] = snapshots.read("worktrees.json")["worktrees"]
    assert entry["pr"] == 42


def test_should_answer_the_pr_number_when_the_worktree_store_fails_to_record_it(tmp_path, caplog):
    # Arrange
    github = FakeGitHub()
    worktree = tmp_path / "lab-1" / "story-1-2"
    worktree.mkdir(parents=True)
    git = FakeGit(repositories={worktree}, refs={"HEAD": "c9", "refs/heads/story/1-2-login": "c9"})

    class _UnreadableWorktrees(FakeSnapshots):
        def read(self, name):
            if name == "worktrees.json":
                raise OSError("torn")
            return super().read(name)

    snapshots = _UnreadableWorktrees()
    sessions = FakeSessions((make_session("lab-1-dev", Role.DEV, "sid", 4321, display_name="Ganyu"),))
    target = OpenPrUseCase(
        github, sessions, git, tmp_path, FakeConfig(), snapshots, _plan(tmp_path), main_branch=MainBranch()
    )
    params = {
        **STORY_PARAMS,
        "request_id": "lab-1-dev:pr:1-2",
        "branch": "story/1-2-login",
        "story_id": "1-2",
    }

    # Act
    with caplog.at_level(logging.WARNING):
        result = target.execute(OpenPullRequestRequest.from_params(params, DEV))

    # Assert
    assert result.pr == 42
    assert "worktrees.json" in caplog.text


def test_should_open_a_blueprint_pr_on_main_with_the_summary_first_when_the_po_asks(tmp_path):
    # Arrange
    github = FakeGitHub()
    worktree = tmp_path / "po"
    git = FakeGit(repositories={worktree}, refs={"HEAD": "c9", "refs/heads/blueprint/scope": "c9"})
    sessions = FakeSessions((make_session("po", Role.PO, "sid", 4321, display_name="Nahida"),))
    target = OpenPrUseCase(
        github,
        sessions,
        git,
        tmp_path,
        FakeConfig(),
        FakeSnapshots(),
        _plan(tmp_path),
        main_branch=MainBranch(),
    )
    summary = "The PRD is missing the refund rule."

    # Act
    result = target.execute(_request(PO, branch="blueprint/scope", kind="blueprint", summary=summary))

    # Assert
    [opened] = github.pulled
    assert (result.base, opened.base) == ("main", "main")
    assert opened.assignee == "phanes"
    assert opened.body.startswith(f"**[Nahida · PO]**\n\n{summary}\n\n")
    assert "**What I understood**" not in opened.body


def test_should_refuse_cf201_before_any_github_call_when_the_role_cannot_open_the_kind(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github)

    # Act
    act = lambda: target.execute(_request(PO, kind="story", story_id="1-2"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert (github.lookups, github.pulled) == ([], [])


def test_should_refuse_cf206_before_any_github_call_when_the_branch_is_not_own(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github)

    # Act
    act = lambda: target.execute(_request(PO, branch="story/1-2-login"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.BRANCH_NOT_OWN
    assert (github.lookups, github.pulled) == ([], [])


def test_should_return_the_open_pr_and_write_nothing_when_the_lookup_finds_it(tmp_path):
    # Arrange
    existing = PullRequest(41, "https://github.com/acme/shop/pull/41")
    github = FakeGitHub(existing_pr=existing)
    target = _target(tmp_path, github)

    # Act
    result = target.execute(_request(PO))

    # Assert
    assert (result.pr, result.url, result.base) == (41, existing.url, "staging")
    assert github.lookups == [("pr", "plan/epic-2")]
    assert github.pulled == []


def test_should_assign_the_user_when_a_blueprint_pr_already_exists(tmp_path):
    # Arrange: a retried N7 open finds the PR the first call made, which no assign step reached.
    existing = PullRequest(41, "https://github.com/acme/shop/pull/41")
    github = FakeGitHub(existing_pr=existing)
    target = _target(tmp_path, github, role="architect")

    # Act
    result = target.execute(
        _request(ARCHITECT, branch="blueprint/design", kind="blueprint", title="Blueprint Change")
    )

    # Assert
    assert result.pr == 41
    assert github.assigned == [(41, "phanes")]
    assert github.pulled == []


def test_should_assign_the_user_when_the_po_retries_an_existing_blueprint_pr(tmp_path):
    # Arrange: the same retry from the other Role that may open a Blueprint PR.
    existing = PullRequest(41, "https://github.com/acme/shop/pull/41")
    github = FakeGitHub(existing_pr=existing)
    target = _target(tmp_path, github)

    # Act
    result = target.execute(
        _request(PO, branch="blueprint/design", kind="blueprint", title="Blueprint Change")
    )

    # Assert
    assert result.pr == 41
    assert github.assigned == [(41, "phanes")]
    assert github.pulled == []


def test_should_not_assign_the_user_when_a_plan_pr_already_exists(tmp_path):
    # Arrange: the assign is Blueprint-only, so a plan retry keeps the PR as it is.
    existing = PullRequest(41, "https://github.com/acme/shop/pull/41")
    github = FakeGitHub(existing_pr=existing)
    target = _target(tmp_path, github)

    # Act
    result = target.execute(_request(PO))

    # Assert
    assert result.pr == 41
    assert github.assigned == []
    assert github.pulled == []


def test_should_open_no_second_draft_pr_when_the_first_one_exists(tmp_path):
    # Arrange
    existing = PullRequest(41, "https://github.com/acme/shop/pull/41")
    github = FakeGitHub(existing_pr=existing)
    target = _target(tmp_path, github)

    # Act
    result = target.execute(_request(PO, draft=True, assignee="octocat"))

    # Assert
    assert result.pr == 41
    assert github.pulled == []


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"draft": "true"}, "draft"),
        ({"draft": 1}, "draft"),
        ({"assignee": ""}, "assignee"),
        ({"assignee": "octo cat"}, "assignee"),
        ({"assignee": "_octocat"}, "assignee"),
    ],
    ids=["draft-string", "draft-number", "assignee-empty", "assignee-space", "assignee-leading-underscore"],
)
def test_should_refuse_cf101_naming_the_field_when_draft_or_assignee_is_malformed(changes, field):
    # Arrange
    target = OpenPullRequestRequest

    # Act
    act = lambda: target.from_params({**PARAMS, **changes}, PO)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message.startswith(f"{field}:")


def test_should_refuse_cf101_when_a_story_pr_asks_for_a_draft():
    # Arrange
    target = OpenPullRequestRequest

    # Act
    act = lambda: target.from_params({**PARAMS, "kind": "story", "story_id": "1-2", "draft": True}, PO)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message.startswith("draft:")


def test_should_refuse_cf101_when_a_story_pr_names_no_story(tmp_path):
    # Arrange
    target = OpenPullRequestRequest

    # Act
    act = lambda: target.from_params({**PARAMS, "kind": "story"}, PO)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "story_id" in raised.value.message


def test_should_refuse_cf207_when_the_caller_is_outside_every_factory_session():
    # Arrange
    target = OpenPullRequestRequest

    # Act
    act = lambda: target.from_params(PARAMS, Caller())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_open_a_setup_pr_on_main_when_the_dev_agent_asks(tmp_path):
    # Arrange
    github = FakeGitHub()
    worktree = tmp_path / "lab-1" / "story-3-4"
    worktree.mkdir(parents=True)
    git = FakeGit(repositories={worktree}, refs={"HEAD": "c9", "refs/heads/setup/ci-workflow": "c9"})
    snapshots = FakeSnapshots(
        {
            "worktrees.json": {
                "worktrees": [
                    {
                        "path": str(worktree),
                        "kind": "setup",
                        "branch": "setup/ci-workflow",
                        "head": "c9",
                        "dirty": False,
                    }
                ]
            }
        }
    )
    target = OpenPrUseCase(
        github,
        FakeSessions(()),
        git,
        tmp_path,
        FakeConfig(),
        snapshots,
        _plan(tmp_path),
        main_branch=MainBranch(),
    )
    params = {
        **PARAMS,
        "kind": "setup",
        "branch": "setup/ci-workflow",
        "story_id": "3-4",
    }

    # Act
    result = target.execute(OpenPullRequestRequest.from_params(params, DEV))

    # Assert
    assert (result.base, github.pulled[0].base) == ("main", "main")


def test_should_open_a_setup_pr_on_the_configured_branch_when_main_branch_is_set(tmp_path):
    # Arrange
    github = FakeGitHub()
    worktree = tmp_path / "lab-1" / "story-3-4"
    worktree.mkdir(parents=True)
    git = FakeGit(repositories={worktree}, refs={"HEAD": "c9", "refs/heads/setup/ci-workflow": "c9"})
    snapshots = FakeSnapshots(
        {
            "worktrees.json": {
                "worktrees": [
                    {
                        "path": str(worktree),
                        "kind": "setup",
                        "branch": "setup/ci-workflow",
                        "head": "c9",
                        "dirty": False,
                    }
                ]
            }
        }
    )
    target = OpenPrUseCase(
        github,
        FakeSessions(()),
        git,
        tmp_path,
        FakeConfig(),
        snapshots,
        _plan(tmp_path),
        main_branch=MainBranch("idea/x"),
    )
    params = {
        **PARAMS,
        "kind": "setup",
        "branch": "setup/ci-workflow",
        "story_id": "3-4",
    }

    # Act
    result = target.execute(OpenPullRequestRequest.from_params(params, DEV))

    # Assert
    assert (result.base, github.pulled[0].base) == ("idea/x", "idea/x")


def test_should_open_a_setup_pr_on_main_when_the_agent_named_the_story_kind(tmp_path):
    # Arrange: the live slip, where a setup worktree asked for a `story` PR and got `staging`.
    github = FakeGitHub()
    worktree = tmp_path / "lab-1" / "story-todo-cli.setup"
    worktree.mkdir(parents=True)
    git = FakeGit(
        repositories={worktree},
        refs={"HEAD": "c9", "refs/heads/setup/add-toolchain": "c9"},
    )
    snapshots = FakeSnapshots(
        {
            "worktrees.json": {
                "worktrees": [
                    {
                        "path": str(worktree),
                        "kind": "setup",
                        "branch": "setup/add-toolchain",
                        "head": "c9",
                        "dirty": False,
                    }
                ]
            }
        }
    )
    target = OpenPrUseCase(
        github,
        FakeSessions(()),
        git,
        tmp_path,
        FakeConfig(),
        snapshots,
        _plan(tmp_path),
        main_branch=MainBranch(),
    )
    params = {
        **PARAMS,
        "kind": "story",
        "branch": "setup/add-toolchain",
        "story_id": "todo-cli.setup",
    }

    # Act
    result = target.execute(OpenPullRequestRequest.from_params(params, DEV))

    # Assert
    assert (result.base, github.pulled[0].base) == ("main", "main")


def test_should_refuse_cf101_when_a_setup_pr_names_no_story():
    # Arrange
    target = OpenPullRequestRequest

    # Act
    act = lambda: target.from_params({**PARAMS, "kind": "setup"}, DEV)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "story_id" in raised.value.message


def test_should_name_the_gaps_and_the_always_review_areas_when_the_po_opens_a_plan_pr(tmp_path):
    # Arrange
    github = FakeGitHub()
    config = FakeConfig(always_review=("src/auth/**", "db/migrations/**"))
    target = _target(tmp_path, github, config=config)

    # Act
    target.execute(_request(PO))

    # Assert
    body = github.pulled[0].body
    assert "## Decided\nFour Stories." in body
    assert "**Always review**\n\n- `src/auth/**`\n- `db/migrations/**`" in body
    assert body.index("**What I understood**") < body.index("## Decided") < body.index("**Always review**")


def test_should_say_that_no_area_is_named_when_the_config_sets_none(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github, config=FakeConfig())

    # Act
    target.execute(_request(PO))

    # Assert
    assert (
        "**Always review**\n\nThe Blueprint names no always-review areas. You can add some in "
        "`factory.toml` (`always_review`)." in github.pulled[0].body
    )


def test_should_open_the_plan_when_the_added_unit_path_is_writable_and_in_the_head(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github, files=_plan_files(_plan_text("spec-reset"), held=(SPEC,)))

    # Act
    result = target.execute(_request(PO))

    # Assert
    [opened] = github.pulled
    assert result.pr == 42
    assert f"**The spec**\n\n- `{SPEC}`" in opened.body
    assert "BMAD is not installed in this repo" in opened.body
    assert github.lookups == [("pr", "plan/epic-2")]


def test_should_refuse_cf101_naming_the_path_when_the_branch_does_not_hold_the_added_unit_path(
    tmp_path,
):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github, files=_plan_files(_plan_text("spec-reset")))

    # Act
    act = lambda: target.execute(_request(PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert SPEC in raised.value.message
    assert "commit that file" in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


def test_should_refuse_cf101_naming_the_path_when_the_file_is_committed_but_not_pushed(tmp_path):
    # Arrange
    github = FakeGitHub()
    files = _plan_files(_plan_text("spec-reset"))
    files[f"HEAD:{SPEC}"] = "# A spec\n"
    target = _target(tmp_path, github, files=files)

    # Act
    act = lambda: target.execute(_request(PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert SPEC in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


@pytest.mark.parametrize("head", [None, "   \n"])
def test_should_refuse_cf101_naming_the_plan_when_the_pushed_head_holds_no_plan(tmp_path, head):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github, files=_plan_files(head, held=(SPEC,)))

    # Act
    act = lambda: target.execute(_request(PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert PLAN_INDEX in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


def test_should_refuse_cf101_naming_the_path_when_the_added_unit_path_is_outside_the_plan_globs(
    tmp_path,
):
    # Arrange
    github = FakeGitHub()
    path = "src/reset/SPEC.md"
    files = _plan_files(_plan_text("spec-reset", path=path), held=(path,))
    target = _target(tmp_path, github, files=files)

    # Act
    act = lambda: target.execute(_request(PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert path in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


def test_should_refuse_cf101_as_outside_the_plan_paths_when_the_unit_path_climbs_out(tmp_path):
    # Arrange
    github = FakeGitHub()
    path = ".ai-aftifacts/specs/../planning-artifacts/epics.md"
    target = _target(tmp_path, github, files=_plan_files(_plan_text("spec-reset", path=path)))

    # Act
    act = lambda: target.execute(_request(PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert path in raised.value.message
    assert "not a Plan path" in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


@pytest.mark.parametrize(
    ("path", "named"),
    [
        ("./.ai-aftifacts/specs/spec-reset/SPEC.md", SPEC),
        (".ai-aftifacts/specs/spec-reset", ".ai-aftifacts/specs/spec-reset"),
    ],
)
def test_should_read_a_unit_path_the_head_holds_under_another_spelling(tmp_path, path, named):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github, files=_plan_files(_plan_text("spec-reset", path=path), held=(SPEC,)))

    # Act
    target.execute(_request(PO))

    # Assert
    assert f"- `{named}`" in github.pulled[0].body


def test_should_refuse_cf101_naming_the_spec_when_the_folder_path_holds_only_its_stories(tmp_path):
    # Arrange
    github = FakeGitHub()
    folder = ".ai-aftifacts/specs/spec-reset"
    stories = f"{folder}/stories.yaml"
    target = _target(
        tmp_path, github, files=_plan_files(_plan_text("spec-reset", path=folder), held=(stories,))
    )

    # Act
    act = lambda: target.execute(_request(PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert f"{folder}/SPEC.md" in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


def test_should_refuse_cf101_naming_the_spec_to_commit_when_the_folder_path_is_absent(tmp_path):
    # Arrange
    github = FakeGitHub()
    folder = ".ai-aftifacts/specs/spec-reset"
    target = _target(tmp_path, github, files=_plan_files(_plan_text("spec-reset", path=folder)))

    # Act
    act = lambda: target.execute(_request(PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert f"`{folder}/SPEC.md` is the spec work unit spec-reset names" in raised.value.message
    assert "commit that file" in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


def test_should_refuse_cf101_naming_the_spec_when_a_quick_unit_names_another_file(tmp_path):
    # Arrange
    github = FakeGitHub()
    stories = ".ai-aftifacts/specs/spec-reset/stories.yaml"
    target = _target(
        tmp_path, github, files=_plan_files(_plan_text("spec-reset", path=stories), held=(stories,))
    )

    # Act
    act = lambda: target.execute(_request(PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert f"`{stories}/SPEC.md`" in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


def test_should_name_the_spec_file_when_the_unit_path_is_a_dotted_folder(tmp_path):
    # Arrange
    github = FakeGitHub()
    folder = ".ai-aftifacts/specs/spec-v1.2"
    target = _target(tmp_path, github, files=_plan_files(_plan_text("spec-reset", path=folder)))

    # Act
    act = lambda: target.execute(_request(PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert f"`{folder}/SPEC.md`" in raised.value.message
    assert "commit that file" in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


def test_should_refuse_cf101_naming_the_epics_path_when_a_project_unit_path_is_absent(tmp_path):
    # Arrange
    github = FakeGitHub()
    path = ".ai-aftifacts/planning-artifacts/epics.md"
    target = _target(tmp_path, github, files=_plan_files(_plan_text("epic-1", flow="project", path=path)))

    # Act
    act = lambda: target.execute(_request(PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert path in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


def test_should_name_the_bmad_spec_folder_when_the_repo_installs_it(tmp_path):
    # Arrange
    github = FakeGitHub()
    files = _plan_files(_plan_text("spec-reset"), held=(SPEC, ".claude/skills/bmad-spec/SKILL.md"))
    target = _target(tmp_path, github, files=files)

    # Act
    target.execute(_request(PO))

    # Assert
    body = github.pulled[0].body
    assert "`bmad-spec` comes from `.claude/skills/bmad-spec/`" in body
    assert "BMAD is not installed" not in body


def test_should_name_only_the_added_unit_when_staging_already_holds_another(tmp_path):
    # Arrange
    github = FakeGitHub()
    files = _plan_files(_plan_text("spec-login", "spec-reset"), fork=_plan_text("spec-login"), held=(SPEC,))
    target = _target(tmp_path, github, files=files)

    # Act
    target.execute(_request(PO))

    # Assert
    body = github.pulled[0].body
    assert f"- `{SPEC}`" in body
    assert ".ai-aftifacts/specs/spec-login/" not in body


def test_should_name_the_unit_again_when_the_plan_moves_its_path(tmp_path):
    # Arrange
    github = FakeGitHub()
    old = ".ai-aftifacts/specs/spec-old/SPEC.md"
    files = _plan_files(_plan_text("spec-reset"), fork=_plan_text("spec-reset", path=old), held=(SPEC,))
    target = _target(tmp_path, github, files=files)

    # Act
    target.execute(_request(PO))

    # Assert
    body = github.pulled[0].body
    assert f"- `{SPEC}`" in body
    assert old not in body


def test_should_check_the_merge_base_not_the_staging_tip_when_staging_holds_the_unit(tmp_path):
    # Arrange
    github = FakeGitHub()
    files = _plan_files(
        _plan_text("spec-login", "spec-reset"),
        fork=_plan_text("spec-login"),
        staging=_plan_text("spec-login", "spec-reset"),
        held=(SPEC,),
    )
    target = _target(tmp_path, github, files=files)

    # Act
    target.execute(_request(PO))

    # Assert
    assert f"- `{SPEC}`" in github.pulled[0].body


def test_should_omit_the_spec_part_when_the_plan_adds_no_work_unit(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github, files=_plan_adds_nothing())

    # Act
    target.execute(_request(PO))

    # Assert
    body = github.pulled[0].body
    assert "**The spec**" not in body
    assert "**Always review**" in body


def test_should_refuse_cf101_naming_the_second_path_when_the_second_added_unit_is_absent(tmp_path):
    # Arrange
    github = FakeGitHub()
    second = ".ai-aftifacts/specs/spec-login/SPEC.md"
    target = _target(
        tmp_path, github, files=_plan_files(_plan_text("spec-reset", "spec-login"), held=(SPEC,))
    )

    # Act
    act = lambda: target.execute(_request(PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert second in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


def test_should_name_both_added_quick_units_when_the_plan_adds_two(tmp_path):
    # Arrange
    github = FakeGitHub()
    second = ".ai-aftifacts/specs/spec-login/SPEC.md"
    target = _target(
        tmp_path, github, files=_plan_files(_plan_text("spec-reset", "spec-login"), held=(SPEC, second))
    )

    # Act
    target.execute(_request(PO))

    # Assert
    assert f"- `{SPEC}`\n- `{second}`" in github.pulled[0].body


def test_should_leave_a_project_unit_path_out_of_the_spec_part_when_the_plan_adds_one(tmp_path):
    # Arrange
    github = FakeGitHub()
    path = ".ai-aftifacts/planning-artifacts/epics.md"
    files = _plan_files(_plan_text("epic-1", flow="project", path=path), held=(path,))
    target = _target(tmp_path, github, files=files)

    # Act
    target.execute(_request(PO))

    # Assert
    body = github.pulled[0].body
    assert "**The spec**" not in body
    assert path not in body


STORY_PARAMS = {
    "request_id": "lab-1-dev:pr:4-5",
    "kind": "story",
    "branch": "story/4-5-build",
    "title": "read the build result",
    "summary": "The runner now reads the build from the worktree.",
    "body": "## Built\nThe result read.",
    "story_id": "4-5",
}
BOARD = {
    "owner": "phanes",
    "project_number": 3,
    "items": [{"story_id": "4-5", "issue": 40, "item_id": "PVTI_lAHOAB12cd4F"}],
}


def _story_target(tmp_path, github=None, snapshots=None):
    worktree = tmp_path / "lab-1" / "story-4-5"
    worktree.mkdir(parents=True)
    git = FakeGit(repositories={worktree}, refs={"HEAD": "c9", "refs/heads/story/4-5-build": "c9"})
    sessions = FakeSessions((make_session("lab-1-dev", Role.DEV, "sid", 4321, display_name="Ganyu"),))
    return OpenPrUseCase(
        github or FakeGitHub(),
        sessions,
        git,
        tmp_path,
        FakeConfig(login="phanes", project_number=3),
        snapshots or FakeSnapshots({"board.json": BOARD}),
        _plan(tmp_path),
        main_branch=MainBranch(),
    )


def test_should_put_the_story_id_in_front_of_the_title_when_the_dev_agent_leaves_it_out(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _story_target(tmp_path, github)

    # Act
    target.execute(OpenPullRequestRequest.from_params(STORY_PARAMS, DEV))

    # Assert
    assert github.pulled[0].title == "4-5: read the build result"


def test_should_keep_a_title_that_starts_with_the_story_id_when_the_dev_agent_names_it(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _story_target(tmp_path, github)
    params = {**STORY_PARAMS, "title": "4-5: read the build result"}

    # Act
    target.execute(OpenPullRequestRequest.from_params(params, DEV))

    # Assert
    assert github.pulled[0].title == "4-5: read the build result"


def test_should_close_the_story_issue_when_the_board_cache_names_it(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _story_target(tmp_path, github)

    # Act
    target.execute(OpenPullRequestRequest.from_params(STORY_PARAMS, DEV))

    # Assert
    body = github.pulled[0].body
    assert body.splitlines()[-3] == "Closes #40"
    assert body.endswith("-->")


def test_should_open_the_pr_without_the_link_when_the_factory_has_no_board_cache(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _story_target(tmp_path, github, FakeSnapshots())

    # Act
    target.execute(OpenPullRequestRequest.from_params(STORY_PARAMS, DEV))

    # Assert
    assert "Closes #" not in github.pulled[0].body


def test_should_open_the_pr_without_the_link_when_the_cache_names_another_board(tmp_path):
    # Arrange
    github = FakeGitHub()
    other = {**BOARD, "owner": "someone-else"}
    target = _story_target(tmp_path, github, FakeSnapshots({"board.json": other}))

    # Act
    target.execute(OpenPullRequestRequest.from_params(STORY_PARAMS, DEV))

    # Assert
    assert "Closes #" not in github.pulled[0].body


PROPOSAL_PARAMS = {
    "request_id": "operations-director:pr:cheaper-review",
    "kind": "proposal",
    "branch": "proposal/cheaper-review",
    "title": "Move the Review Lead to Sonnet",
    "summary": "One review costs about 10 % less, and the grade does not move.",
    "body": (
        "## Evidence\n- `reports/2026-11-07.md`\n\n"
        "## Metric\nSM-6: lower by about 10 %.\n\n"
        "## Past cases\n- Stories 4-2 and 4-5 replayed: both merged Gold."
    ),
}


def _proposal_target(tmp_path, github=None, changed=()):
    worktree = tmp_path / "operations-director"
    git = FakeGit(
        repositories={worktree},
        refs={"HEAD": "c9", "refs/heads/proposal/cheaper-review": "c9"},
        changed=changed,
    )
    sessions = FakeSessions((make_session("operations-director", Role.OPERATIONS_DIRECTOR, "sid", 4321),))
    return OpenPrUseCase(
        github or FakeGitHub(),
        sessions,
        git,
        tmp_path,
        FakeConfig(),
        FakeSnapshots(),
        _plan(tmp_path),
        main_branch=MainBranch(),
    )


def test_should_refuse_the_open_when_a_proposal_body_lacks_evidence(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _proposal_target(tmp_path, github)
    params = {**PROPOSAL_PARAMS, "body": "## Metric\nSM-6: lower.\n\n## Past cases\n- Two Stories."}

    # Act
    act = lambda: target.execute(OpenPullRequestRequest.from_params(params, OD))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "## Evidence" in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


def test_should_refuse_the_open_when_a_cost_proposal_names_no_cost(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _proposal_target(
        tmp_path, github, changed=(".factory-runtime/config/profiles/review-lead.toml",)
    )

    # Act
    act = lambda: target.execute(OpenPullRequestRequest.from_params(PROPOSAL_PARAMS, OD))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "## Cost" in raised.value.message
    assert (github.lookups, github.pulled) == ([], [])


def test_should_open_a_proposal_pr_on_main_when_the_operations_director_asks(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _proposal_target(tmp_path, github)

    # Act
    result = target.execute(OpenPullRequestRequest.from_params(PROPOSAL_PARAMS, OD))

    # Assert
    [opened] = github.pulled
    assert (result.base, opened.base) == ("main", "main")
    assert (opened.branch, opened.title) == ("proposal/cheaper-review", "Move the Review Lead to Sonnet")


def test_should_open_the_plan_pr_when_a_quick_unit_sits_under_the_renamed_specs_folder(tmp_path):
    # Arrange
    layout = ProductLayout(
        implementation_artifacts=".ai-artifacts/implementation-artifacts", specs=".ai-artifacts/specs"
    )
    spec = ".ai-artifacts/specs/spec-reset/SPEC.md"
    files = {
        f"{PUSHED}:{layout.plan_index}": _plan_text("spec-reset", path=spec),
        f"{PUSHED}:{spec}": "# A spec\n",
    }
    github = FakeGitHub()
    target = _target(tmp_path, github, files=files, layout=layout)

    # Act
    target.execute(_request(PO))

    # Assert
    assert f"- `{spec}`" in github.pulled[0].body


@pytest.mark.parametrize(
    ("caller", "role", "assignee"),
    [(ARCHITECT, "architect", None), (PO, "po", "phanes")],
    ids=["design", "scope"],
)
def test_should_assign_the_user_only_to_the_scope_when_the_director_merges_design(
    tmp_path, caller, role, assignee
):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github, role=role, config=FakeConfig(director_merges=True))

    # Act
    target.execute(_request(caller, branch="blueprint/design", kind="blueprint"))

    # Assert
    assert github.pulled[0].assignee == assignee


@pytest.mark.parametrize(
    ("caller", "role", "branch", "kind", "draft"),
    [
        (PO, "po", "plan/epic-2", "plan", False),
        (ARCHITECT, "architect", "blueprint/design", "blueprint", False),
    ],
    ids=["a plan with no question", "a design change"],
)
def test_should_assign_nobody_when_an_agent_asks_for_it_on_a_pr_that_does_not_wait_for_the_user(
    tmp_path, caller, role, branch, kind, draft
):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github, role=role, config=FakeConfig(director_merges=True))

    # Act
    target.execute(_request(caller, branch=branch, kind=kind, draft=draft, assignee="phanes"))

    # Assert
    assert github.pulled[0].assignee is None


@pytest.mark.parametrize("field", ["title", "summary", "body"])
def test_should_refuse_cf101_before_any_github_call_when_a_pr_text_mentions_the_user(tmp_path, field):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github)

    # Act
    act = lambda: target.execute(_request(PO, **{field: "Please merge, @phanes."}))

    # Assert
    with pytest.raises(FactoryError, match=f"{field}: the text mentions the User") as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert (github.lookups, github.pulled) == ([], [])


def test_should_label_the_pr_with_its_category_when_it_opens(tmp_path):
    # Arrange
    github = FakeGitHub()
    target = _target(tmp_path, github)

    # Act
    target.execute(_request(PO))

    # Assert
    assert github.categories == [(42, "Plan")]


def test_should_answer_the_open_pr_when_the_category_is_refused(tmp_path):
    # Arrange
    github = FakeGitHub(label_error=FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 403"))
    target = _target(tmp_path, github)

    # Act
    result = target.execute(_request(PO))

    # Assert
    assert (result.pr, github.categories) == (42, [(42, "Plan")])
