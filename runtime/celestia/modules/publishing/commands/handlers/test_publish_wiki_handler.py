import shutil
from datetime import UTC, datetime

import pytest

from celestia.modules.control.usecases.fakes import FakeBus, FakeLocks, FakeSnapshots
from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.commands.handlers.dispatch_story_handler import DispatchStoryHandler
from celestia.modules.delivery.usecases.dispatch_story_usecase import DispatchStoryUseCase
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.delivery.usecases.reconcile_runs_usecase import ReconcileRunsUseCase
from celestia.modules.publishing.commands.handlers.publish_wiki_handler import PublishWikiHandler
from celestia.modules.publishing.commands.publish_wiki_command import PublishWikiCommand
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.publishing.usecases.publish_wiki_usecase import PublishWikiUseCase
from celestia.modules.publishing.usecases.wiki_pages import factory_wiki_pages
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.modules.sessions.usecases.fakes import FakeProcess, FakeRegistry
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.constants.branches import (
    MERGE_WORKTREE,
    REMOTE_STAGING_BRANCH,
    WIKI_WORKTREE,
)
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.github_writes import agent_marker
from celestia.shared.domain.rules.inbox import RUNNER
from celestia.shared.domain.rules.story_worktree import story_branch, story_worktree
from celestia.shared.domain.rules.wiki_publish import wiki_branch, wiki_digest, wiki_key
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.file_change import FileChange
from celestia.shared.domain.types.github_objects import (
    NewPullRequest,
    PullRequest,
    PullRequestState,
)
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.wiki_publish import WikiPublishPending, WikiPublishState
from celestia.shared.files.repositories.story_spec_files import read_spec_status
from celestia.shared.files.repositories.wiki_file_repository import WikiFileRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

DAY = "2026-11-08"
PREFIX = "docs/wiki/"
HEAD = "c1"
GATE = "gate"
PENDING = "save-pending"
DIGEST = "save-digest"


class FakeJournal:
    def note(self, path):
        pass


class FakeConfig:
    def __init__(self, prefix=PREFIX):
        self._prefix = prefix

    def load(self):
        factory = type("Settings", (), {"factory_wiki_path": self._prefix})()
        return type("Config", (), {"factory": factory})()


class FakeStates:
    def __init__(self, state=None, events=None):
        self.state = state or WikiPublishState()
        self.saved = []
        self._events = events

    def read(self):
        return self.state

    def save(self, state):
        self.saved.append(state)
        self.state = state
        if self._events is not None:
            self._events.append(PENDING if state.pending is not None else DIGEST)


class FakeGitHub:
    def __init__(self, open_prs=None, state=None, events=None, refuse_merge=False):
        self.open_prs = dict(open_prs or {})
        self.state = state
        self.refuse = refuse_merge
        self.opened = []
        self.checks = []
        self.merges = []
        self.categories = []
        self.label_error = None
        self._events = events

    def add_category_label(self, number, category):
        self.categories.append((number, category))
        if self.label_error is not None:
            raise self.label_error

    def find_pr(self, branch):
        return self.open_prs.get(branch)

    def open_pr(self, request: NewPullRequest):
        self.opened.append(request)
        pr = PullRequest(len(self.open_prs) + 7, "https://github.com/acme/shop/pull/7")
        self.open_prs[request.branch] = pr
        return pr

    def read_pr(self, number):
        return self.state

    def post_check_run(self, name, sha, external_id, title, summary):
        self.checks.append((name, sha, external_id, title, summary))
        if self._events is not None:
            self._events.append("check")

    def merge_pr(self, number, sha, subject=None):
        if self._events is not None:
            self._events.append("merge")
        if self.refuse:
            raise FactoryError(ErrorCode.GITHUB_REJECTED, "the merge is refused")
        self.merges.append((number, sha, subject))


class OrderedGit(FakeGit):
    """`FakeGit` that writes its push into the case's one event list, beside the saves and the calls."""

    def __init__(self, events=None, **arguments):
        super().__init__(**arguments)
        self._events = events if events is not None else []

    def push(self, worktree, branch, token):
        self._events.append("push")
        super().push(worktree, branch, token)


def _wiki(tmp_path, pages):
    wiki = WikiFileRepository(tmp_path / ".factory", FakeJournal())
    for name, text in pages.items():
        wiki.write_file(f"wiki/{name}", text)
    return wiki


def _target(tmp_path, pages, *, state=None, github=None, changed=None, events=None, prefix=PREFIX):
    git = OrderedGit(events, repositories={tmp_path / GATE})
    git.refs[f"refs/remotes/{REMOTE_STAGING_BRANCH}"] = "staging1"
    git.changed = list(changed or ())
    git.changes = [FileChange(f"{prefix}{name}", tracked=False, deleted=False) for name in pages]
    target = PublishWikiHandler(
        git,
        FakeAppToken(),
        github or FakeGitHub(events=events),
        FakeConfig(prefix),
        _wiki(tmp_path, pages),
        FakeStates(state, events),
        "https://github.com/acme/shop",
        tmp_path / GATE,
        lambda: datetime(2026, 11, 8, 9, tzinfo=UTC),
    )
    return target, git, target._states


def _run(target):
    target.execute(PublishWikiCommand("changed"))


def _files(worktree):
    return {path.relative_to(worktree).as_posix() for path in worktree.rglob("*") if path.is_file()}


def test_should_copy_only_the_factory_wiki_path_when_a_publish_is_cut(tmp_path):
    # Arrange
    pages = {"index.md": "# Index\n", "testing/a.md": "# A\n"}
    target, _, _ = _target(tmp_path, pages, changed=[f"{PREFIX}index.md", f"{PREFIX}testing/a.md"])

    # Act
    _run(target)

    # Assert
    assert _files(tmp_path / GATE / WIKI_WORKTREE) == {
        "docs/wiki/index.md",
        "docs/wiki/testing/a.md",
    }


def test_should_copy_no_lab_wiki_page_when_a_lab_wiki_has_pages(tmp_path):
    # Arrange
    wiki = _wiki(tmp_path, {"index.md": "# Index\n"})
    wiki.write_file("labs/lab-1/wiki/notes.md", "# Lab notes\n")
    target, git, _ = _target(tmp_path, {}, changed=[f"{PREFIX}index.md"])
    git.changes = [FileChange(f"{PREFIX}index.md", tracked=False, deleted=False)]
    target._wiki = wiki

    # Act
    _run(target)

    # Assert
    assert _files(tmp_path / GATE / WIKI_WORKTREE) == {"docs/wiki/index.md"}


def test_should_push_the_day_branch_and_open_one_pr_to_staging_when_a_publish_is_cut(tmp_path):
    # Arrange
    github = FakeGitHub()
    target, git, _ = _target(
        tmp_path, {"index.md": "# Index\n"}, github=github, changed=[f"{PREFIX}index.md"]
    )

    # Act
    _run(target)

    # Assert
    [request] = github.opened
    assert (request.branch, request.base, request.title) == (
        wiki_branch(DAY),
        "staging",
        f"wiki: publish {DAY}",
    )
    assert agent_marker(RUNNER, wiki_key(DAY, HEAD)) in request.body
    assert [call[1] for call in _pushed(git)] == [wiki_branch(DAY)]


def test_should_post_factory_graded_and_squash_merge_at_the_head_when_the_publish_lands(tmp_path):
    # Arrange
    github = FakeGitHub()
    target, _, states = _target(
        tmp_path, {"index.md": "# Index\n"}, github=github, changed=[f"{PREFIX}index.md"]
    )

    # Act
    _run(target)

    # Assert
    [(name, sha, external_id, title, _summary)] = github.checks
    assert (name, sha, external_id, title) == (
        "factory/graded",
        HEAD,
        wiki_key(DAY, HEAD),
        f"wiki: publish {DAY}",
    )
    assert github.merges == [(7, HEAD, f"wiki: publish {DAY}")]
    pending = WikiPublishPending(DAY, wiki_digest({"index.md": "# Index\n"}), wiki_key(DAY, HEAD))
    assert states.saved == [
        WikiPublishState(pending=pending),
        WikiPublishState(pending=pending, day=DAY),
        WikiPublishState(digest=wiki_digest({"index.md": "# Index\n"}), day=DAY),
    ]


def test_should_save_the_pending_publish_before_the_first_network_call_when_the_wiki_changed(tmp_path):
    # Arrange
    events = []
    pages = {"index.md": "# Index\n"}
    github = FakeGitHub(events=events)
    target, _, states = _target(tmp_path, pages, github=github, changed=[f"{PREFIX}index.md"], events=events)

    # Act
    _run(target)

    # Assert
    pending = WikiPublishPending(DAY, wiki_digest(pages), wiki_key(DAY, HEAD))
    assert events == [PENDING, "push", PENDING, "check", "merge", DIGEST]
    assert states.saved == [
        WikiPublishState(pending=pending),
        WikiPublishState(pending=pending, day=DAY),
        WikiPublishState(digest=wiki_digest(pages), day=DAY),
    ]
    assert github.checks[0][1] == github.merges[0][1] == HEAD


def test_should_keep_the_digest_when_the_merge_is_refused(tmp_path):
    # Arrange
    pages = {"index.md": "# Index\n"}
    digest = wiki_digest(pages)
    github = FakeGitHub(refuse_merge=True)
    github.state = PullRequestState(
        7, "url", HEAD, wiki_branch(DAY), "staging", "OPEN", None, f"wiki: publish {DAY}"
    )
    target, _, states = _target(tmp_path, pages, github=github, changed=[f"{PREFIX}index.md"])

    # Act
    act = lambda: _run(target)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GRADE_BLOCKS_MERGE
    pending = WikiPublishPending(DAY, digest, wiki_key(DAY, HEAD))
    assert states.saved[-1] == WikiPublishState(pending=pending, day=DAY)

    # Act: the next trigger finishes the cut publish at the same head.
    github.refuse = False
    _run(target)

    # Assert
    assert states.saved[-1] == WikiPublishState(digest=digest, day=DAY)
    assert github.merges == [(7, HEAD, f"wiki: publish {DAY}")]


def test_should_refuse_cf604_when_the_wiki_path_is_empty(tmp_path):
    # Arrange
    target, git, states = _target(tmp_path, {"index.md": "# Index\n"}, prefix="")

    # Act
    act = lambda: _run(target)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert (git.calls, git.commits, states.saved) == ([], [], [])


def test_should_publish_the_pages_again_on_the_open_pr_when_a_cut_publish_was_left_pending(tmp_path):
    # Arrange
    pending = WikiPublishPending(DAY, "the copied digest", wiki_key(DAY, "abc1234"))
    github = FakeGitHub(
        open_prs={wiki_branch(DAY): PullRequest(7, "https://github.com/acme/shop/pull/7")},
        state=PullRequestState(
            7, "url", "abc1234", wiki_branch(DAY), "staging", "OPEN", None, "wiki: publish 2026-11-08"
        ),
    )
    target, git, states = _target(
        tmp_path,
        {"index.md": "# Index\n"},
        state=WikiPublishState(digest="old", pending=pending),
        github=github,
        changed=[f"{PREFIX}index.md"],
    )

    # Act
    _run(target)

    # Assert
    assert github.opened == []
    assert github.categories == [(7, "Memory Update")]
    assert [call[1] for call in _pushed(git)] == [wiki_branch(DAY)]
    assert [check[2] for check in github.checks] == [wiki_key(DAY, HEAD)]
    assert github.merges == [(7, HEAD, f"wiki: publish {DAY}")]
    assert states.saved[-1] == WikiPublishState(digest=wiki_digest({"index.md": "# Index\n"}), day=DAY)


def test_should_count_today_when_a_publish_cut_yesterday_merges_today(tmp_path):
    # Arrange
    yesterday = "2026-11-07"
    pending = WikiPublishPending(yesterday, "the copied digest", wiki_key(yesterday, "abc1234"))
    github = FakeGitHub(
        open_prs={wiki_branch(yesterday): PullRequest(7, "https://github.com/acme/shop/pull/7")},
        state=PullRequestState(
            7, "url", "abc1234", wiki_branch(yesterday), "staging", "OPEN", None, "wiki: publish"
        ),
    )
    target, _, states = _target(
        tmp_path,
        {"index.md": "# Index\n"},
        state=WikiPublishState(digest="old", pending=pending, day="2026-11-06"),
        github=github,
        changed=[f"{PREFIX}index.md"],
    )

    # Act
    _run(target)

    # Assert
    assert [state.day for state in states.saved] == ["2026-11-06", DAY, DAY]
    assert states.saved[-1] == WikiPublishState(digest=wiki_digest({"index.md": "# Index\n"}), day=DAY)


@pytest.mark.parametrize("pages", [{}, {"index.md": "# Index\n"}])
def test_should_keep_the_day_when_a_save_merges_nothing(tmp_path, pages):
    # Arrange
    pending = WikiPublishPending(DAY, "the copied digest", wiki_key(DAY, "abc1234")) if pages else None
    target, _, states = _target(
        tmp_path, pages, state=WikiPublishState(digest="old", pending=pending, day="2026-11-07")
    )

    # Act
    _run(target)

    # Assert
    assert [state.day for state in states.saved] == ["2026-11-07"]


def test_should_record_the_digest_without_a_merge_when_the_pending_pr_merged_already(tmp_path):
    # Arrange
    pending = WikiPublishPending(DAY, "the copied digest", wiki_key(DAY, "abc1234"))
    github = FakeGitHub(
        open_prs={wiki_branch(DAY): PullRequest(7, "https://github.com/acme/shop/pull/7")},
        state=PullRequestState(
            7, "url", "abc1234", wiki_branch(DAY), "staging", "MERGED", "2026-11-08T09:00:00Z", "title"
        ),
    )
    target, _, states = _target(
        tmp_path,
        {"index.md": "# Index\n"},
        state=WikiPublishState(digest="old", pending=pending),
        github=github,
    )

    # Act
    _run(target)

    # Assert
    assert (github.opened, github.checks, github.merges) == ([], [], [])
    assert states.saved == [WikiPublishState(digest="the copied digest", day=DAY)]


def test_should_clear_the_pending_cut_when_no_open_pr_names_it(tmp_path):
    # Arrange
    pending = WikiPublishPending(DAY, "the copied digest", wiki_key(DAY, "abc1234"))
    github = FakeGitHub()
    target, _, states = _target(
        tmp_path, {"index.md": "# Index\n"}, state=WikiPublishState(digest="old", pending=pending)
    )
    target._github = github

    # Act
    _run(target)

    # Assert
    assert states.saved == [WikiPublishState(digest="old")]


def test_should_refuse_cf412_naming_the_first_path_outside_the_prefix_when_the_publish_changes_one(
    tmp_path,
):
    # Arrange
    target, git, states = _target(
        tmp_path,
        {"index.md": "# Index\n"},
        changed=[f"{PREFIX}index.md", "src/auth/login.py"],
    )

    # Act
    act = lambda: _run(target)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PLAN_PATH_REFUSED
    assert "src/auth/login.py" in raised.value.message
    assert (_pushed(git), states.saved) == ([], [])


def test_should_write_nothing_when_the_digest_is_the_published_one(tmp_path):
    # Arrange
    wiki = _wiki(tmp_path, {"index.md": "# Index\n"})
    github = FakeGitHub()
    target, git, states = _target(
        tmp_path, {}, state=WikiPublishState(digest=wiki_digest(factory_wiki_pages(wiki))), github=github
    )
    target._wiki = wiki

    # Act
    _run(target)

    # Assert
    assert (github.opened, github.checks, github.merges, states.saved) == ([], [], [], [])
    assert (git.commits, _pushed(git)) == ([], [])


def test_should_record_the_empty_digest_without_a_branch_when_the_factory_wiki_has_no_page(tmp_path):
    # Arrange
    target, _, states = _target(tmp_path, {})

    # Act
    _run(target)

    # Assert
    assert states.saved == [WikiPublishState(digest=wiki_digest({}))]
    assert not (tmp_path / GATE / WIKI_WORKTREE).exists()


def test_should_start_the_second_publish_of_a_day_on_the_day_branch_when_it_published_already(tmp_path):
    # Arrange
    target, git, _ = _target(tmp_path, {"index.md": "# Index 2\n"})
    git.refs[f"refs/remotes/origin/{wiki_branch(DAY)}"] = "published1"

    # Act
    _run(target)

    # Assert
    assert (
        "worktree_add_detached",
        tmp_path / GATE,
        tmp_path / GATE / WIKI_WORKTREE,
        f"origin/{wiki_branch(DAY)}",
    ) in git.calls


def test_should_merge_staging_into_the_day_branch_when_the_day_published_already(tmp_path):
    # Arrange
    target, git, _ = _target(tmp_path, {"index.md": "# Index 2\n"}, changed=[f"{PREFIX}index.md"])
    git.refs[f"refs/remotes/origin/{wiki_branch(DAY)}"] = "published1"
    git.conflicts = [f"{PREFIX}index.md"]

    # Act
    _run(target)

    # Assert
    names = [call[0] for call in git.calls]
    assert names.index("merge") < names.index("merge_keeping_ours") < names.index("commit_all")
    [kept] = [call for call in git.calls if call[0] == "merge_keeping_ours"]
    assert kept[2:4] == (REMOTE_STAGING_BRANCH, (f"{PREFIX}index.md",))


def test_should_push_nothing_when_a_conflict_with_staging_stays(tmp_path):
    # Arrange
    target, git, states = _target(tmp_path, {"index.md": "# Index 2\n"})
    git.refs[f"refs/remotes/origin/{wiki_branch(DAY)}"] = "published1"
    git.conflicts = git.kept_conflicts = ["src/auth/login.py"]

    # Act
    act = lambda: _run(target)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STALE_BASE
    assert "src/auth/login.py" in raised.value.message
    assert (_pushed(git), states.saved) == ([], [])


def test_should_publish_the_head_of_the_day_branch_when_it_holds_the_pages_already(tmp_path):
    # Arrange
    github = FakeGitHub()
    target, git, _ = _target(
        tmp_path, {"index.md": "# Index\n"}, github=github, changed=[f"{PREFIX}index.md"]
    )
    git.changes = []
    git.refs["HEAD"] = "published1"

    # Act
    _run(target)

    # Assert
    assert git.commits == []
    assert github.merges == [(7, "published1", f"wiki: publish {DAY}")]


STORY = "todo-cli.1"
UNIT = "spec-todo-cli"
LAB = "lab-1"
STORY_SPEC = ".ai-aftifacts/specs/spec-todo-cli/stories/1-package-store-entry-point.md"
PLAN_PATH = ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
RUN_LOG = f"runs/{STORY}/state.jsonl"
STAGING_SHA = "staging1"
STORY_HEAD = "2b1c3d4e5f60718293a4b5c6d7e8f90123456789"
DRAFT_SPEC = "---\nstatus: 'draft'\n---\n"
DONE_SPEC = "---\nstatus: 'done'\n---\n"


class WorktreeWritingGit(FakeGit):
    """`FakeGit` whose checkout writes the ref's tree into the worktree, as detach and reset do."""

    def __init__(self, trees=None, **arguments):
        super().__init__(**arguments)
        self.trees = dict(trees or {})

    def worktree_add_detached(self, path, worktree, ref):
        super().worktree_add_detached(path, worktree, ref)
        self._checkout(worktree, ref)

    def reset_hard(self, worktree, ref):
        super().reset_hard(worktree, ref)
        self._checkout(worktree, ref)

    def _checkout(self, worktree, ref):
        tree = self.trees.get(ref)
        if tree is None:
            return
        if worktree.exists():
            shutil.rmtree(worktree)
        for name, text in tree.items():
            target = worktree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")


class MergePlan:
    """The plan read of `gate/merge`: a Story's status is the spec frontmatter at the read tree."""

    def __init__(self, merge):
        self._merge = merge

    def story(self, story_id):
        spec = self._merge / STORY_SPEC
        return Story(
            story_id,
            UNIT,
            "Build the todo CLI",
            "feature",
            (),
            (),
            (),
            1,
            spec,
            read_spec_status(spec),
        )

    def work_units(self):
        return [WorkUnit(UNIT, "quick", f".ai-aftifacts/specs/{UNIT}/SPEC.md", "one folder")]


class DispatchBus(FakeBus):
    """The bus the runner has: the real dispatch answers its command, and a launch is recorded."""

    def __init__(self, dispatch):
        super().__init__()
        self._dispatch = dispatch

    def execute(self, command):
        if isinstance(command, DispatchStoryCommand):
            return self._dispatch.execute(command)
        return super().execute(command)


class NoRequestReplay:
    def execute(self, request):
        pass


def _run_log():
    """The send-back of a Story whose Dev built it to `in-review`, at Lab loop 1."""
    now = datetime(2026, 12, 4, 20, 0, tzinfo=UTC)

    def record(who, request_id, fields):
        return Record.create(who, "run.state-changed", request_id, {"story_id": STORY, **fields}, now)

    return [
        record(
            "delivery-manager",
            "dm:claim:1",
            {
                "from": None,
                "to": "claimed",
                "lab_loop": 0,
                "review_cycle": 0,
                "lab_id": LAB,
                "sha": STAGING_SHA,
            },
        ),
        record(
            "lab-1-dev",
            "dev:building:1",
            {"from": "claimed", "to": "building", "lab_loop": 0, "review_cycle": 0},
        ),
        Record.create(
            "runner",
            "run.build-result",
            f"runner:build:{STORY}:{STORY_HEAD[:12]}:0",
            {"story_id": STORY, "status": "in-review", "head": STORY_HEAD},
            now,
        ),
        record(
            "lab-1-validator",
            "val:1",
            {
                "from": "building",
                "to": "validating",
                "lab_loop": 0,
                "review_cycle": 0,
                "lab_id": LAB,
                "sha": STORY_HEAD,
            },
        ),
        record(
            "delivery-manager",
            "dm:claim:2",
            {
                "from": "validating",
                "to": "claimed",
                "lab_loop": 1,
                "review_cycle": 0,
                "lab_id": LAB,
                "sha": STAGING_SHA,
                "pr": 57,
            },
        ),
    ]


def test_should_launch_the_dev_when_a_sent_back_story_is_reclaimed_after_a_refused_wiki_publish(tmp_path):
    # Arrange
    gate = tmp_path / GATE
    merge = gate / MERGE_WORKTREE
    (merge / STORY_SPEC).parent.mkdir(parents=True)
    (merge / STORY_SPEC).write_text(DRAFT_SPEC, encoding="utf-8")
    wiki_ref = f"origin/{wiki_branch(DAY)}"
    git = WorktreeWritingGit(
        trees={wiki_ref: {STORY_SPEC: DONE_SPEC, PLAN_PATH: "version: 1\n"}},
        repositories={gate, merge},
        refs={
            f"refs/remotes/{REMOTE_STAGING_BRANCH}": STAGING_SHA,
            f"refs/remotes/{wiki_ref}": "wiki1",
            "HEAD": STORY_HEAD,
        },
        changed=[f"{PREFIX}index.md", PLAN_PATH],
    )
    publisher = PublishWikiHandler(
        git,
        FakeAppToken(),
        FakeGitHub(),
        FakeConfig(),
        _wiki(tmp_path, {"index.md": "# Index\n"}),
        FakeStates(),
        "https://github.com/acme/shop",
        gate,
        lambda: datetime(2026, 11, 8, 9, tzinfo=UTC),
    )
    home = FactoryHome(tmp_path / "home")
    worktree = story_worktree(home.work, LAB, STORY)
    (worktree / STORY_SPEC).parent.mkdir(parents=True)
    (worktree / STORY_SPEC).write_text(DRAFT_SPEC, encoding="utf-8")
    git.branches[worktree] = story_branch(STORY, "build-the-todo-cli")
    records = FakeRecords()
    records.paths[RUN_LOG] = _run_log()
    registry = FakeRegistry()
    bus = DispatchBus(None)
    bus._dispatch = DispatchStoryHandler(
        DispatchStoryUseCase(
            MergePlan(merge),
            git,
            FakeAppToken(),
            records,
            FakeSnapshots(),
            registry,
            FakeLocks(),
            FakeProcess(),
            bus,
            home,
            main_branch=MainBranch(),
        ),
    )
    target = ReconcileRunsUseCase(
        records,
        registry,
        git,
        FakeLocks(),
        FakeProcess(),
        FakeSnapshots(),
        bus,
        home,
        NoRequestReplay(),
    )

    # Act
    with pytest.raises(FactoryError) as refused:
        publisher.execute(PublishWikiCommand("changed"))
    target.execute()

    # Assert
    assert refused.value.error_code is ErrorCode.PLAN_PATH_REFUSED
    assert sum(isinstance(command, LaunchSessionCommand) for command in bus.commands) == 1
    assert read_spec_status(merge / STORY_SPEC) == "draft"


def _pushed(git):
    return [call for call in git.calls if call[0] == "push"]


@pytest.mark.parametrize("refused", [None, FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 403")])
def test_should_label_the_publish_and_merge_it_when_the_label_is_set_or_refused(tmp_path, refused):
    # Arrange
    github = FakeGitHub()
    github.label_error = refused
    target, _, _ = _target(tmp_path, {"index.md": "# Index\n"}, github=github, changed=[f"{PREFIX}index.md"])

    # Act
    _run(target)

    # Assert
    assert github.categories == [(7, "Memory Update")]
    assert github.merges == [(7, HEAD, f"wiki: publish {DAY}")]


def _loop_over(handler, states):
    """The `loop` gate over this handler: one state file and one Wiki, as the runner wires them."""
    bus = CommandBus()
    bus.register(PublishWikiCommand, handler.execute)
    return PublishWikiUseCase(handler._wiki, states, bus, lambda: datetime(2026, 11, 8, 9, tzinfo=UTC))


class CrashingGitHub(FakeGitHub):
    """The runner stops right after GitHub merged, before it saves."""

    def merge_pr(self, number, sha, subject=None):
        super().merge_pr(number, sha, subject)
        self.open_prs.clear()
        raise RuntimeError("the runner stopped")


@pytest.mark.parametrize(
    ("github", "crash"),
    [(CrashingGitHub(), RuntimeError), (FakeGitHub(refuse_merge=True), FactoryError)],
    ids=["a crash after the merge", "a PR the User closed"],
)
def test_should_open_no_second_wiki_pr_that_day_when_the_first_one_left_no_merged_save(
    tmp_path, github, crash
):
    # Arrange
    github.state = PullRequestState(
        7, "url", HEAD, wiki_branch(DAY), "staging", "OPEN", None, f"wiki: publish {DAY}"
    )
    handler, _, states = _target(
        tmp_path, {"index.md": "# Index\n"}, github=github, changed=[f"{PREFIX}index.md"]
    )
    target = _loop_over(handler, states)
    with pytest.raises(crash):
        target.execute()
    github.open_prs.clear()
    handler._wiki.write_file("wiki/index.md", "# Index\n\nA second change.\n")

    # Act
    finished, after = target.execute(), target.execute()

    # Assert
    assert len(github.opened) == 1
    assert (states.state.pending, states.state.day) == (None, DAY)
    assert (finished.action, after.action) == ("wiki-published", "wiki-current")
