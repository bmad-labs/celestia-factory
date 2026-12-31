import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import pytest

from celestia.modules.github_writes.usecases.fakes import FakeConfig
from celestia.modules.story.models.requests.submit_verdict_request import SubmitVerdictRequest
from celestia.modules.story.usecases.submit_verdict_usecase import SubmitVerdictUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.apis.fakes import finding_thread
from celestia.shared.domain.apis.github_api import ReviewLineRefused
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.review_packet import GATE_CHECK
from celestia.shared.domain.rules.review_verdict import STILL_OPEN_LINE
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.github_objects import CheckRun, Comment, PullRequestState, Review
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.files.repositories.schema_files import bundled_schema
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 4, 9, 0, tzinfo=UTC)
FIXED_ID = UUID("0199a6f0-0530-7000-8000-000000000053")
REVIEW_LEAD = Caller("review-lead", Role.REVIEW_LEAD, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")
SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
OTHER_SHA = "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"
STORY = "4-2"
PR = 42
REQUEST_ID = "review-lead:verdict:42:3f9a1c2b7d4e"
REVIEW_URL = "https://github.com/acme/shop/pull/42#pullrequestreview-1000"
COMMENT_URL = "https://github.com/acme/shop/pull/42#issuecomment-3001"
GREEN = (CheckRun(GATE_CHECK, "completed", "success"),)
RED = (CheckRun(GATE_CHECK, "completed", "failure"),)
LOCK = {
    "path": "src/auth/lock.py",
    "line": 18,
    "severity": "blocking",
    "cites": "PRD FR-12 AC2",
    "text": "The lock never ends; FR-12 AC2 says the User decides the unlock rule.",
}
COUNT = {
    "path": "src/auth/lock.py",
    "line": 7,
    "severity": "should-fix",
    "cites": "architecture §4.3",
    "text": "Keep the counter in the session store, not a new table.",
}
WHOLE_PR = {
    "severity": "suggestion",
    "cites": "Story 4-2 criterion 3",
    "text": "The PR title does not name the Story id.",
}
NO_STORY = {
    "severity": "should-fix",
    "cites": "architecture §4.3",
    "text": "The PR body does not name the Story either.",
}
PATH_ONLY = {
    "path": "src/auth/lock.py",
    "severity": "suggestion",
    "cites": "Story 4-2 criterion 2",
    "text": "This file has no test for the unlock rule.",
}
LOCK_BODY = (
    "1. [blocking] PRD FR-12 AC2: The lock never ends; FR-12 AC2 says the User decides the unlock rule."
)
COUNT_BODY = "2. [should-fix] architecture §4.3: Keep the counter in the session store, not a new table."
WHOLE_BODY = "2. [suggestion] Story 4-2 criterion 3: The PR title does not name the Story id."
EXPLANATION = {
    "headline": "A locked person can sign in again after 15 minutes.",
    "before": ["5 wrong passwords", "It stays locked"],
    "after": ["5 wrong passwords", "It opens after 15 minutes"],
    "changes": [{"what": "The lock ends after 15 minutes", "why": "The old lock never ended"}],
    "watch_out": "Tested with a simulated clock only.",
}
KEY = f"review.verdict:{STORY}:{PR}-{SHA[:12]}"


def _agent_body(number: int, text: str) -> str:
    """The Agent body a PR comment carries: header, rendered text, canon marker."""
    return f"**[Aether · Review Lead]**\n\n{text}\n\n<!-- factory-agent=review-lead; key={KEY}#{number} -->"


@dataclass
class FakeReviewGitHub:
    """The review calls and the check runs the gate reads; `refusals` are the 422 answers left.

    `lookup_refusal` plays the adapter's `CF104` for a review of this SHA that holds another body.
    `review_error` plays the one `CF502` a review-comment read can raise. `review_reads` and
    `comment_reads` record the arguments each repair read got.
    """

    checks: tuple = GREEN
    head_sha: str = SHA
    head_branch: str = "story/4-2-login"
    existing_review: Review | None = None
    lookup_refusal: FactoryError | None = None
    comment_bodies: tuple = ()
    comments_by_review: dict = field(default_factory=dict)
    comment_error: FactoryError | None = None
    review_error: FactoryError | None = None
    review_reads: list = field(default_factory=list)
    comment_reads: list = field(default_factory=list)
    check_reads: list = field(default_factory=list)
    pr_reads: list = field(default_factory=list)
    refusals: int = 0
    reviews: list = field(default_factory=list)
    attempts: list = field(default_factory=list)
    comments: list = field(default_factory=list)
    lookups: list = field(default_factory=list)
    creates: int = 0
    threads: tuple = ()

    def review_threads(self, number):
        return self.threads

    def check_runs(self, sha):
        self.check_reads.append(sha)
        return self.checks

    def read_pr(self, number):
        self.pr_reads.append(number)
        return PullRequestState(
            number,
            f"https://github.com/acme/shop/pull/{number}",
            self.head_sha,
            self.head_branch,
            "staging",
            "OPEN",
            None,
            "Add login",
        )

    def find_review(self, number, sha, body):
        self.lookups.append(("review", number, sha, body))
        if self.lookup_refusal is not None:
            raise self.lookup_refusal
        return self.existing_review

    def pull_comment_bodies(self, number):
        self.comment_reads.append(number)
        return self.comment_bodies

    def review_comments(self, number, review_id):
        self.review_reads.append((number, review_id))
        if self.review_error is not None:
            raise self.review_error
        return self.comments_by_review.get(review_id, ())

    def bot_login(self):
        return "celestia-factory[bot]"

    def create_review(self, number, review):
        self.creates += 1
        self.attempts.append(review)
        if self.refusals:
            self.refusals -= 1
            raise ReviewLineRefused("gh api: HTTP 422: Validation Failed")
        self.reviews.append((number, review))
        self.comments_by_review[1000] = tuple(
            (1001 + index, comment.path, comment.line, comment.body)
            for index, comment in enumerate(review.comments)
        )
        self.existing_review = Review(1000, REVIEW_URL)
        return self.existing_review

    def comment(self, number, body, in_reply_to=None):
        if self.comment_error is not None:
            raise self.comment_error
        self.comments.append((number, body))
        return Comment(3001, COMMENT_URL)


@dataclass
class FakeBus:
    """The command bus as a wake or a dispatch writes it: one entry per command.

    `error` makes every call fail after it is recorded; `probe` records whether the verdict file
    existed when the wake ran.
    """

    executed: list = field(default_factory=list)
    error: Exception | None = None
    probe: object = None
    present: list = field(default_factory=list)

    def execute(self, command):
        if self.probe is not None:
            self.present.append(self.probe())
        self.executed.append(command)
        if self.error is not None:
            raise self.error


@dataclass
class World:
    records: JsonlRecordRepository
    snapshots: JsonSnapshotRepository
    github: FakeReviewGitHub
    bus: FakeBus
    target: SubmitVerdictUseCase
    root: object


def _world(tmp_path, *, checks=GREEN, github=None) -> World:
    factory = tmp_path / "factory"
    journal = FileWriteJournal(tmp_path / "journal.txt")
    records = JsonlRecordRepository(factory, journal, JsonschemaValidator(), lambda: NOW)
    snapshots = JsonSnapshotRepository(factory, journal, lambda: NOW)
    fake = github or FakeReviewGitHub(checks)
    sessions = SimpleNamespace(
        sessions=lambda: [SimpleNamespace(agent_id="review-lead", display_name="Aether")]
    )
    bus = FakeBus()
    target = SubmitVerdictUseCase(fake, records, snapshots, sessions, bus, FakeConfig(), lambda: NOW)
    return World(records, snapshots, fake, bus, target, factory)


def _seed_validating(world, sha=SHA, story=STORY):
    """The Validator's own `validating` move: the SHA the gate reads as validated."""
    world.records.append(
        f"runs/{story}/state.jsonl",
        Record.create(
            "lab-1-validator",
            "run.state-changed",
            "seed:validating",
            {"story_id": story, "from": "building", "to": "validating", "lab_id": "lab-1", "sha": sha},
            NOW,
        ),
    )


def _seed_holdout(world, result="pass", sha=SHA, scenario="HS-07", story=STORY):
    world.records.append(
        f"runs/{story}/holdouts.jsonl",
        Record.create(
            "lab-1-validator",
            "holdout.result",
            f"seed:holdout:{scenario}",
            {"target": "story", "scenario_id": scenario, "sha": sha, "result": result, "story_id": story},
            NOW,
        ),
    )


def _ready_world(tmp_path, *, checks=GREEN, github=None) -> World:
    world = _world(tmp_path, checks=checks, github=github)
    _seed_validating(world)
    _seed_holdout(world)
    return world


def _request(**changes) -> SubmitVerdictRequest:
    params = {
        "request_id": REQUEST_ID,
        "story_id": STORY,
        "pr": PR,
        "sha": SHA,
        "verdict": "send-back",
        "summary": "Send back: 2 findings.",
        "findings": [LOCK, COUNT],
    }
    params.update(changes)
    if params["verdict"] == "approve" and params.get("story_id") is not None:
        params.setdefault("explanation", EXPLANATION)
    return SubmitVerdictRequest.from_params(params, REVIEW_LEAD)


def _file_path(request) -> str:
    return f"reviews/{request.pr}/{request.sha}.json"


def _write_file(world, request, review_url=REVIEW_URL):
    """A verdict file as an earlier call wrote it, so the file checks have one to read."""
    fields = {
        "story_id": request.story_id,
        "pr": request.pr,
        "sha": request.sha,
        "verdict": request.verdict,
        "review_url": review_url,
        "findings": [finding.recorded(n) for n, finding in enumerate(request.findings, start=1)],
    }
    record = Record.create(request.agent_id, "review.verdict", request.request_id, fields, NOW)
    world.snapshots.replace(_file_path(request), record.to_dict())


def _nothing_posted(world) -> bool:
    return world.github.creates == 0 and world.github.comments == []


def _items(world) -> list:
    """The DM's inbox items, oldest first."""
    return [record for record in world.records.records("agents/delivery-manager/inbox.jsonl")]


def _wakes(world) -> list:
    """The commands the runner sent, in order."""
    return world.bus.executed


def test_should_post_one_comment_review_with_two_inline_comments_when_the_review_lead_sends_back(
    tmp_path,
):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request()

    # Act
    presented = world.target.execute(request)

    # Assert
    [(number, review)] = world.github.reviews
    assert number == PR
    assert review.commit_id == SHA
    assert review.body == "Send back: 2 findings."
    assert [(comment.path, comment.line, comment.body) for comment in review.comments] == [
        ("src/auth/lock.py", 18, LOCK_BODY),
        ("src/auth/lock.py", 7, COUNT_BODY),
    ]
    assert presented.to_data() == {"verdict_path": _file_path(request), "review_url": REVIEW_URL}


def test_should_hold_the_same_two_findings_numbered_from_one_when_the_verdict_file_is_written(
    tmp_path,
):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request()

    # Act
    world.target.execute(request)

    # Assert
    document = json.loads((world.root / _file_path(request)).read_text(encoding="utf-8"))
    assert document == {
        "id": document["id"],
        "time": "2026-11-04T09:00:00.000Z",
        "agent": "review-lead",
        "kind": "review.verdict",
        "request_id": REQUEST_ID,
        "story_id": STORY,
        "pr": PR,
        "sha": SHA,
        "verdict": "send-back",
        "review_url": REVIEW_URL,
        "findings": [
            {"n": 1, **LOCK, "comment_id": 1001},
            {"n": 2, **COUNT, "comment_id": 1002},
        ],
    }


def test_should_write_bytes_that_the_design_schema_accepts_when_the_file_is_written(tmp_path, monkeypatch):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request()
    monkeypatch.setattr("celestia.shared.domain.entities.record.uuid.uuid7", lambda: FIXED_ID)
    expected = {
        "id": str(FIXED_ID),
        "time": "2026-11-04T09:00:00.000Z",
        "agent": "review-lead",
        "kind": "review.verdict",
        "request_id": REQUEST_ID,
        "story_id": STORY,
        "pr": PR,
        "sha": SHA,
        "verdict": "send-back",
        "review_url": REVIEW_URL,
        "findings": [
            {"n": 1, **LOCK, "comment_id": 1001},
            {"n": 2, **COUNT, "comment_id": 1002},
        ],
    }

    # Act
    world.target.execute(request)

    # Assert
    text = (world.root / _file_path(request)).read_text(encoding="utf-8")
    assert text == json.dumps(expected, ensure_ascii=False, indent=2) + "\n"
    violation = JsonschemaValidator().first_violation(
        expected, bundled_schema("02-factory-records/P_VERDICT.schema.json")
    )
    assert violation is None


def test_should_send_one_comment_review_with_no_inline_comment_when_the_verdict_is_approve(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request(verdict="approve", summary="Approve.", findings=[])

    # Act
    world.target.execute(request)

    # Assert
    [(_, review)] = world.github.reviews
    assert review.comments == ()
    assert review.body == "Approve."
    assert world.github.comments == []
    document = json.loads((world.root / _file_path(request)).read_text(encoding="utf-8"))
    assert (document["verdict"], document["findings"]) == ("approve", [])


def test_should_comment_on_the_pr_when_a_finding_names_no_line(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request(findings=[LOCK, WHOLE_PR])

    # Act
    world.target.execute(request)

    # Assert
    [(_, review)] = world.github.reviews
    assert [comment.body for comment in review.comments] == [LOCK_BODY]
    [(number, body)] = world.github.comments
    assert number == PR
    assert body == _agent_body(2, WHOLE_BODY)


@pytest.mark.parametrize("cites", ["", " ", "   "])
def test_should_refuse_cf101_naming_the_finding_when_a_citation_is_blank(tmp_path, cites):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request(summary="Send back: 1 finding.", findings=[{**LOCK, "cites": cites}])

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message.startswith("cites: finding 1 names no citation")
    assert _nothing_posted(world)
    assert not (world.root / _file_path(request)).exists()


@pytest.mark.parametrize("field", ["text", "cites"])
def test_should_refuse_cf101_and_post_nothing_when_a_finding_mentions_the_user(tmp_path, field):
    # Arrange
    world = _ready_world(tmp_path)
    finding = {**LOCK, field: "@phanes must decide this."}
    request = _request(summary="Send back: 1 finding.", findings=[finding])

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError, match="finding 1: the text mentions the User") as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert _nothing_posted(world)


def test_should_refuse_cf101_naming_the_path_when_a_line_has_no_path(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    findings = [{"line": 18, "severity": "blocking", "cites": "PRD FR-12", "text": "x"}]

    # Act
    act = lambda: world.target.execute(_request(summary="Send back: 1 finding.", findings=findings))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message == "path: finding 1 names a line but no path"
    assert _nothing_posted(world)
    assert not (world.root / f"reviews/{PR}/{SHA}.json").exists()


def test_should_refuse_cf101_naming_the_line_it_expects_when_the_summary_differs(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request(summary="Two things to fix.")

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "`Send back: 2 findings.`" in raised.value.message
    assert _nothing_posted(world)


@pytest.mark.parametrize("case", ["red-check", "other-sha", "no-holdout", "no-move"])
def test_should_refuse_cf304_and_post_nothing_when_the_review_is_not_ready(tmp_path, case):
    # Arrange
    world = _world(tmp_path, checks=RED if case == "red-check" else GREEN)
    if case != "no-move":
        _seed_validating(world, sha=OTHER_SHA if case == "other-sha" else SHA)
    _seed_holdout(world, sha=OTHER_SHA if case == "no-holdout" else SHA)
    request = _request()

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REVIEW_NOT_READY
    assert _nothing_posted(world)
    assert not (world.root / _file_path(request)).exists()


def test_should_refuse_cf304_before_reading_github_when_a_story_verdict_is_not_ready(tmp_path):
    # Arrange
    world = _world(tmp_path)
    request = _request()

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REVIEW_NOT_READY
    assert world.github.pr_reads == []


def test_should_refuse_cf304_before_any_github_read_when_no_move_validated_the_sha(tmp_path):
    # Arrange
    world = _world(tmp_path)
    request = _request()

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REVIEW_NOT_READY
    assert world.github.check_reads == []
    assert world.github.lookups == []


def test_should_retry_once_without_inline_comments_when_github_refuses_the_review_with_422(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.refusals = 1
    request = _request(findings=[LOCK, WHOLE_PR])

    # Act
    world.target.execute(request)

    # Assert
    assert world.github.creates == 2
    first_review, retry = world.github.attempts
    assert len(first_review.comments) == 1
    assert retry.comments == ()
    assert (retry.commit_id, retry.body) == (SHA, "Send back: 2 findings.")
    assert len(world.github.comments) == 2
    first, second = world.github.comments
    assert first[1] == _agent_body(1, f"src/auth/lock.py:18\n\n{LOCK_BODY}")
    assert second[1] == _agent_body(2, WHOLE_BODY)
    assert (world.root / _file_path(request)).exists()


def test_should_refuse_cf502_and_write_no_file_when_the_retry_also_answers_422(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.refusals = 2
    request = _request()

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED
    assert "Validation Failed" in raised.value.message
    assert world.github.creates == 2
    assert world.github.comments == []
    assert not (world.root / _file_path(request)).exists()


def test_should_write_the_file_from_the_found_review_when_the_call_was_cut_after_the_post(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    world.github.comments_by_review = {
        1000: ((1001, "src/auth/lock.py", 18, LOCK_BODY), (1002, "src/auth/lock.py", 7, COUNT_BODY)),
    }
    request = _request()

    # Act
    presented = world.target.execute(request)

    # Assert
    assert presented.to_data() == {"verdict_path": _file_path(request), "review_url": REVIEW_URL}
    assert world.github.creates == 0
    assert world.github.comments == []
    assert world.github.lookups == [("review", PR, SHA, "Send back: 2 findings.")]
    assert world.github.review_reads == [(PR, 1000)]
    assert world.github.comment_reads == [PR]
    document = json.loads((world.root / _file_path(request)).read_text(encoding="utf-8"))
    assert (document["request_id"], document["review_url"]) == (REQUEST_ID, REVIEW_URL)
    assert (document["verdict"], len(document["findings"])) == ("send-back", 2)


def test_should_rebuild_the_file_when_it_is_deleted_and_a_new_request_id_calls(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.comments_by_review = {
        1000: ((1001, "src/auth/lock.py", 18, LOCK_BODY), (1002, "src/auth/lock.py", 7, COUNT_BODY)),
    }
    first = _request()
    world.target.execute(first)
    (world.root / _file_path(first)).unlink()
    second = _request(request_id="review-lead:verdict:42:rebuilt")

    # Act
    presented = world.target.execute(second)

    # Assert
    assert presented.to_data() == {"verdict_path": _file_path(first), "review_url": REVIEW_URL}
    assert world.github.creates == 1
    document = json.loads((world.root / _file_path(first)).read_text(encoding="utf-8"))
    assert document["request_id"] == "review-lead:verdict:42:rebuilt"


def test_should_answer_the_stored_file_when_the_gate_is_red(tmp_path):
    # Arrange
    world = _world(tmp_path, checks=RED)
    world.github.comments_by_review = {
        1000: ((1001, "src/auth/lock.py", 18, LOCK_BODY), (1002, "src/auth/lock.py", 7, COUNT_BODY)),
    }
    request = _request()
    _write_file(world, request)
    expected = (world.root / _file_path(request)).read_bytes()

    # Act
    presented = world.target.execute(request)

    # Assert
    assert presented.to_data() == {"verdict_path": _file_path(request), "review_url": REVIEW_URL}
    assert _nothing_posted(world)
    assert world.github.lookups == []
    assert (world.root / _file_path(request)).read_bytes() == expected


def test_should_adopt_the_review_when_the_gate_is_red(tmp_path):
    # Arrange
    world = _world(tmp_path, checks=RED)
    _seed_validating(world)
    world.github.existing_review = Review(1000, REVIEW_URL)
    world.github.comments_by_review = {
        1000: ((1001, "src/auth/lock.py", 18, LOCK_BODY), (1002, "src/auth/lock.py", 7, COUNT_BODY)),
    }
    request = _request()

    # Act
    presented = world.target.execute(request)

    # Assert
    assert presented.to_data() == {"verdict_path": _file_path(request), "review_url": REVIEW_URL}
    assert world.github.creates == 0
    assert world.github.comments == []
    assert (world.root / _file_path(request)).exists()


def test_should_post_every_missing_pr_comment_when_the_review_is_adopted(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    request = _request(summary="Send back: 2 findings.", findings=[WHOLE_PR, NO_STORY])

    # Act
    world.target.execute(request)

    # Assert
    assert world.github.creates == 0
    assert [body for _, body in world.github.comments] == [
        _agent_body(1, "1. [suggestion] Story 4-2 criterion 3: The PR title does not name the Story id."),
        _agent_body(2, "2. [should-fix] architecture §4.3: The PR body does not name the Story either."),
    ]


def test_should_comment_the_demoted_findings_when_a_review_without_inline_comments_is_adopted(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    request = _request()

    # Act
    world.target.execute(request)

    # Assert
    assert world.github.creates == 0
    assert [body for _, body in world.github.comments] == [
        _agent_body(1, f"src/auth/lock.py:18\n\n{LOCK_BODY}"),
        _agent_body(2, f"src/auth/lock.py:7\n\n{COUNT_BODY}"),
    ]
    assert world.github.review_reads == [(PR, 1000)]
    assert world.github.comment_reads == [PR]


def test_should_not_suppress_a_finding_with_no_line_when_an_inline_comment_shares_its_file(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    world.github.comments_by_review = {1000: ((1001, "src/auth/lock.py", 18, LOCK_BODY),)}
    request = _request(findings=[LOCK, PATH_ONLY])

    # Act
    world.target.execute(request)

    # Assert
    assert [body for _, body in world.github.comments] == [
        _agent_body(
            2,
            "src/auth/lock.py\n\n"
            "2. [suggestion] Story 4-2 criterion 2: This file has no test for the unlock rule.",
        )
    ]


def test_should_anchor_a_lined_finding_by_its_body_when_github_names_no_line(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    world.github.comments_by_review = {1000: ((1001, "src/auth/lock.py", None, LOCK_BODY),)}
    request = _request(findings=[LOCK, COUNT])

    # Act
    world.target.execute(request)

    # Assert
    assert [body for _, body in world.github.comments] == [
        _agent_body(2, "src/auth/lock.py:7\n\n" + COUNT_BODY)
    ]


def test_should_read_only_the_adopted_review_s_comments_when_completing(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    world.github.comments_by_review = {
        999: ((1001, "src/auth/lock.py", 18, LOCK_BODY), (1002, "src/auth/lock.py", 7, COUNT_BODY))
    }
    request = _request()

    # Act
    world.target.execute(request)

    # Assert
    assert len(world.github.comments) == 2


def test_should_keep_the_file_and_refuse_cf502_when_a_pr_comment_fails_after_the_post(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.comment_error = FactoryError(ErrorCode.GITHUB_REJECTED, "gh issue comment: HTTP 500")
    request = _request(findings=[LOCK, WHOLE_PR])

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED
    assert (world.root / _file_path(request)).exists()


def test_should_keep_the_file_and_refuse_cf502_when_a_pr_comment_fails_after_adoption(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    world.github.comment_error = FactoryError(ErrorCode.GITHUB_REJECTED, "gh issue comment: HTTP 500")
    request = _request()

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED
    assert (world.root / _file_path(request)).exists()


def test_should_still_comment_a_path_only_finding_when_an_anchorless_comment_shares_its_file(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    world.github.comments_by_review = {1000: ((1001, "src/auth/lock.py", None, LOCK_BODY),)}
    request = _request(findings=[LOCK, PATH_ONLY])

    # Act
    world.target.execute(request)

    # Assert
    assert [body for _, body in world.github.comments] == [
        _agent_body(
            2,
            "src/auth/lock.py\n\n"
            "2. [suggestion] Story 4-2 criterion 2: This file has no test for the unlock rule.",
        )
    ]


def test_should_answer_the_stored_file_when_a_pr_comment_fails_on_a_retry(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request(findings=[LOCK, WHOLE_PR])
    _write_file(world, request)
    world.github.comments_by_review = {1000: ((1001, "src/auth/lock.py", 18, LOCK_BODY),)}
    world.github.comment_error = FactoryError(ErrorCode.GITHUB_REJECTED, "gh issue comment: HTTP 500")

    # Act
    presented = world.target.execute(request)

    # Assert
    assert presented.to_data() == {"verdict_path": _file_path(request), "review_url": REVIEW_URL}
    assert world.github.comments == []


def test_should_post_only_the_missing_pr_comment_when_one_marker_is_already_on_the_pr(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    request = _request(summary="Send back: 2 findings.", findings=[WHOLE_PR, NO_STORY])
    world.github.comment_bodies = (
        (
            "celestia-factory[bot]",
            _agent_body(1, "1. [suggestion] Story 4-2 criterion 3: The PR title does not name the Story id."),
        ),
    )

    # Act
    world.target.execute(request)

    # Assert
    [(_, body)] = world.github.comments
    assert "The PR body does not name the Story either." in body
    assert "The PR title does not name the Story id." not in body


def test_should_not_let_a_comment_without_a_marker_suppress_the_comment(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    request = _request(summary="Send back: 2 findings.", findings=[WHOLE_PR, NO_STORY])
    world.github.comment_bodies = (
        (
            "celestia-factory[bot]",
            "1. [suggestion] Story 4-2 criterion 3: The PR title does not name the Story id.",
        ),
    )

    # Act
    world.target.execute(request)

    # Assert
    assert len(world.github.comments) == 2


def test_should_not_let_a_marker_from_a_person_suppress_the_comment(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    request = _request(summary="Send back: 2 findings.", findings=[WHOLE_PR, NO_STORY])
    world.github.comment_bodies = (
        (
            "octocat",
            _agent_body(1, "1. [suggestion] Story 4-2 criterion 3: The PR title does not name the Story id."),
        ),
    )

    # Act
    world.target.execute(request)

    # Assert
    assert len(world.github.comments) == 2


def test_should_post_no_pr_comment_when_every_marker_is_already_on_the_pr(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    request = _request(summary="Send back: 2 findings.", findings=[WHOLE_PR, NO_STORY])
    world.github.comment_bodies = tuple(
        ("celestia-factory[bot]", _agent_body(number, commented))
        for number, commented in [
            (1, "1. [suggestion] Story 4-2 criterion 3: The PR title does not name the Story id."),
            (2, "2. [should-fix] architecture §4.3: The PR body does not name the Story either."),
        ]
    )

    # Act
    world.target.execute(request)

    # Assert
    assert world.github.comments == []
    assert (world.root / _file_path(request)).exists()


def test_should_refuse_cf104_and_post_nothing_when_the_sha_holds_a_review_with_another_body(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.lookup_refusal = FactoryError(
        ErrorCode.REQUEST_ID_REUSED, f"sha: a review of {SHA} already holds another verdict"
    )
    request = _request()

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert _nothing_posted(world)
    assert not (world.root / _file_path(request)).exists()


def test_should_refuse_cf104_when_the_same_key_names_a_flipped_verdict(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    first = _request()
    _write_file(world, first)
    flipped = _request(verdict="approve", summary="Approve.")

    # Act
    act = lambda: world.target.execute(flipped)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert _file_path(first) in raised.value.message
    assert _nothing_posted(world)


def test_should_read_the_file_when_the_same_request_id_and_input_call_again(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.comments_by_review = {
        1000: ((1001, "src/auth/lock.py", 18, LOCK_BODY), (1002, "src/auth/lock.py", 7, COUNT_BODY)),
    }
    request = _request()
    _write_file(world, request)
    path = world.root / _file_path(request)
    before = path.read_bytes()

    # Act
    presented = world.target.execute(request)

    # Assert
    assert presented.to_data() == {"verdict_path": _file_path(request), "review_url": REVIEW_URL}
    assert (world.github.creates, world.github.lookups, world.github.comments) == (0, [], [])
    assert world.github.review_reads == [(PR, 1000)]
    assert path.read_bytes() == before


def test_should_refuse_cf104_naming_the_file_when_the_request_id_has_other_input(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request()
    _write_file(world, request)
    other = _request(summary="Send back: 2 findings.", findings=[{**LOCK, "text": "Another finding."}, COUNT])

    # Act
    act = lambda: world.target.execute(other)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert _file_path(request) in raised.value.message
    assert _nothing_posted(world)


def test_should_refuse_cf104_naming_the_file_and_the_sha_when_the_pr_sha_has_a_verdict(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request()
    _write_file(world, request)
    other = _request(request_id="review-lead:verdict:42:second")

    # Act
    act = lambda: world.target.execute(other)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert _file_path(request) in raised.value.message
    assert SHA in raised.value.message
    assert _nothing_posted(world)


def test_should_ring_the_dm_once_with_a_verdict_item_when_a_send_back_verdict_is_written(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request()

    # Act
    world.target.execute(request)

    # Assert
    [item] = _items(world)
    [wake] = _wakes(world)
    assert item.kind == "inbox.item"
    assert item.agent == "runner"
    assert item.request_id.startswith(f"runner:verdict:{SHA[:12]}:")
    assert len(item.request_id) < 128
    assert dict(item.fields) == {
        "to": "delivery-manager",
        "item": "verdict",
        "ref": _file_path(request),
        "summary": "Review verdict: send-back, 2 findings.",
    }
    assert (wake.agent_id, wake.item) == ("delivery-manager", "verdict")


@pytest.mark.parametrize("branch", ["story/4-2-login", "plan/epic-5", "proposal/names"])
def test_should_refuse_the_approve_and_post_nothing_when_an_earlier_finding_is_open(tmp_path, branch):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.head_branch = branch
    world.github.threads = (finding_thread(1001),)
    story_id = STORY if branch.startswith("story/") else None
    request = _request(story_id=story_id, verdict="approve", summary="Approve.", findings=[])

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError, match="#discussion_r1001") as raised:
        act()
    assert raised.value.error_code is ErrorCode.REVIEW_COMMENT_OPEN
    assert (world.github.reviews, _items(world)) == ([], [])


def test_should_write_the_approve_when_a_cut_call_left_its_own_finding_open(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.threads = (finding_thread(1001),)
    world.github.existing_review = Review(1000, REVIEW_URL)
    request = _request(verdict="approve", summary="Approve.", findings=[COUNT])

    # Act
    world.target.execute(request)

    # Assert
    assert (world.root / _file_path(request)).exists()
    assert (world.github.reviews, len(_items(world))) == ([], 1)


@pytest.mark.parametrize(
    ("changes", "settled"),
    [({}, False), ({"verdict": "approve", "summary": "Approve.", "findings": []}, True)],
)
def test_should_post_the_verdict_when_it_sends_back_or_every_finding_is_settled(tmp_path, changes, settled):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.threads = (finding_thread(1001, settled=settled),)

    # Act
    world.target.execute(_request(**changes))

    # Assert
    assert len(world.github.reviews) == 1


def test_should_name_the_verdict_and_zero_findings_when_an_approve_is_written(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request(verdict="approve", summary="Approve.", findings=[])

    # Act
    world.target.execute(request)

    # Assert
    [item] = _items(world)
    assert item.fields["summary"] == "Review verdict: approve, 0 findings."


def test_should_write_no_second_item_when_the_same_call_retries(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request()
    world.target.execute(request)

    # Act
    world.target.execute(request)

    # Assert
    assert len(_items(world)) == 1
    assert len(_wakes(world)) == 1
    assert world.github.creates == 1


def test_should_write_one_item_when_the_file_exists_and_the_dm_has_no_item(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request()
    _write_file(world, request)
    world.github.comments_by_review = {
        1000: ((1001, "src/auth/lock.py", 18, LOCK_BODY), (1002, "src/auth/lock.py", 7, COUNT_BODY)),
    }

    # Act
    world.target.execute(request)

    # Assert
    assert len(_items(world)) == 1
    assert len(_wakes(world)) == 1
    assert _items(world)[0].fields["ref"] == _file_path(request)
    assert _nothing_posted(world)


def test_should_hold_no_comment_id_when_the_finding_names_no_line(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request(findings=[LOCK, WHOLE_PR])

    # Act
    world.target.execute(request)

    # Assert
    document = json.loads((world.root / _file_path(request)).read_text(encoding="utf-8"))
    first, second = document["findings"]
    assert first["comment_id"] == 1001
    assert "comment_id" not in second


def test_should_write_the_file_and_the_item_when_the_review_answers_no_comment_id(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.refusals = 1
    request = _request()

    # Act
    presented = world.target.execute(request)

    # Assert
    assert presented.to_data() == {"verdict_path": _file_path(request), "review_url": REVIEW_URL}
    document = json.loads((world.root / _file_path(request)).read_text(encoding="utf-8"))
    assert [finding.get("comment_id") for finding in document["findings"]] == [None, None]
    assert len(_items(world)) == 1


def test_should_refuse_cf502_and_write_nothing_when_the_reviews_comments_do_not_read(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.review_error = FactoryError(ErrorCode.GITHUB_REJECTED, "gh api: HTTP 502: no readable id")
    request = _request()

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED
    assert "no readable id" in raised.value.message
    assert not (world.root / _file_path(request)).exists()
    assert _items(world) == []
    assert _wakes(world) == []


def test_should_write_the_file_and_the_item_when_the_retry_adopts_the_review(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.review_error = FactoryError(ErrorCode.GITHUB_REJECTED, "gh api: HTTP 502: no readable id")
    request = _request()
    with pytest.raises(FactoryError):
        world.target.execute(request)
    world.github.review_error = None

    # Act
    presented = world.target.execute(request)

    # Assert
    assert presented.to_data() == {"verdict_path": _file_path(request), "review_url": REVIEW_URL}
    assert world.github.creates == 1
    assert (world.root / _file_path(request)).exists()
    assert len(_items(world)) == 1


def test_should_keep_the_file_and_answer_ok_when_the_wake_fails(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request()
    path = world.root / _file_path(request)
    world.bus.probe = lambda: path.exists()
    world.bus.error = RuntimeError("no live session to wake")

    # Act
    presented = world.target.execute(request)

    # Assert
    assert presented.to_data() == {"verdict_path": _file_path(request), "review_url": REVIEW_URL}
    assert world.bus.present == [True]
    assert len(_items(world)) == 1
    assert path.exists()


def test_should_write_the_file_when_one_review_comment_answers_no_id(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    world.github.comments_by_review = {
        1000: ((1001, "src/auth/lock.py", 18, LOCK_BODY), (None, "src/auth/lock.py", 7, COUNT_BODY)),
    }
    request = _request()

    # Act
    presented = world.target.execute(request)

    # Assert
    assert presented.to_data() == {"verdict_path": _file_path(request), "review_url": REVIEW_URL}
    document = json.loads((world.root / _file_path(request)).read_text(encoding="utf-8"))
    first, second = document["findings"]
    assert first["comment_id"] == 1001
    assert "comment_id" not in second
    assert len(_items(world)) == 1


def test_should_refuse_cf101_when_a_send_back_names_no_finding(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request(verdict="send-back", summary=STILL_OPEN_LINE, findings=[])

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message.startswith("findings: a send-back with no finding needs an earlier one")
    assert _nothing_posted(world)
    assert not (world.root / _file_path(request)).exists()
    assert _items(world) == []


def test_should_send_back_with_no_new_finding_when_an_earlier_one_is_still_open(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.threads = (finding_thread(1001),)
    request = _request(verdict="send-back", summary=STILL_OPEN_LINE, findings=[])

    # Act
    first = world.target.execute(request)
    second = world.target.execute(request)

    # Assert
    [(_, review)] = world.github.reviews
    assert (review.body, review.comments) == (STILL_OPEN_LINE, ())
    assert first == second
    assert len(_items(world)) == 1


def test_should_write_a_repair_with_findings_when_no_file_holds_the_verdict(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    repair = _request(request_id="review-lead:verdict:42:3f9a1c2b7d4e:repair")

    # Act
    world.target.execute(repair)

    # Assert
    document = json.loads((world.root / _file_path(repair)).read_text(encoding="utf-8"))
    assert (document["request_id"], len(document["findings"])) == (repair.request_id, 2)


def test_should_ring_a_new_item_when_the_file_is_deleted_and_the_verdict_is_reissued(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    first = _request()
    world.target.execute(first)
    (world.root / _file_path(first)).unlink()
    second = _request(request_id="review-lead:verdict:42:reissued")

    # Act
    world.target.execute(second)

    # Assert
    assert len(_items(world)) == 2
    assert len(_wakes(world)) == 2
    assert _items(world)[1].fields["ref"] == _file_path(second)
    assert (world.root / _file_path(second)).exists()


def test_should_attach_each_id_by_body_when_the_review_answers_out_of_report_order(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    world.github.comments_by_review = {
        1000: (
            (1002, "src/auth/lock.py", 7, COUNT_BODY),
            (1001, "src/auth/lock.py", 18, LOCK_BODY),
        ),
    }
    request = _request()

    # Act
    world.target.execute(request)

    # Assert
    document = json.loads((world.root / _file_path(request)).read_text(encoding="utf-8"))
    first, second = document["findings"]
    assert (first["n"], first["comment_id"]) == (1, 1001)
    assert (second["n"], second["comment_id"]) == (2, 1002)


def test_should_leave_a_finding_bare_when_no_comment_body_answers_it(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.github.existing_review = Review(1000, REVIEW_URL)
    world.github.comments_by_review = {
        1000: ((1001, "src/auth/lock.py", 18, LOCK_BODY), (1002, "src/auth/lock.py", 7, "Another body.")),
    }
    request = _request()

    # Act
    world.target.execute(request)

    # Assert
    document = json.loads((world.root / _file_path(request)).read_text(encoding="utf-8"))
    first, second = document["findings"]
    assert first["comment_id"] == 1001
    assert "comment_id" not in second


def test_should_ring_one_bounded_item_when_the_request_id_and_the_story_id_are_long(tmp_path):
    # Arrange
    long_story = "a" * 100 + ".1"
    long_request = "r" * 128
    world = _world(tmp_path)
    _seed_validating(world, story=long_story)
    _seed_holdout(world, story=long_story)
    request = _request(story_id=long_story, request_id=long_request)

    # Act
    world.target.execute(request)

    # Assert
    [item] = _items(world)
    assert len(item.request_id) < 128
    assert item.request_id.startswith(f"runner:verdict:{SHA[:12]}:")
    assert len(_wakes(world)) == 1


def test_should_refuse_cf104_when_the_stored_verdict_contradicts_the_summary(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    stored = _request()
    _write_file(world, stored)
    wrong = _request(summary="Send back: 1 finding.")

    # Act
    act = lambda: world.target.execute(wrong)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert _file_path(stored) in raised.value.message
    assert _items(world) == []
    assert _wakes(world) == []


def test_should_write_a_verdict_with_no_story_id_when_a_plan_pr_is_approved(tmp_path):
    # Arrange
    world = _world(tmp_path, github=FakeReviewGitHub(head_branch="plan/epic-5"))
    request = _request(story_id=None, verdict="approve", summary="Approve.", findings=[])

    # Act
    result = world.target.execute(request)

    # Assert
    document = world.snapshots.read(_file_path(request))
    assert result.to_data()["verdict_path"] == _file_path(request)
    assert document["verdict"] == "approve"
    assert "story_id" not in document
    assert (document["pr"], document["sha"]) == (PR, SHA)


def test_should_skip_the_run_ci_and_the_holdouts_when_a_plan_pr_verdict_is_posted(tmp_path):
    # Arrange
    world = _world(tmp_path, github=FakeReviewGitHub(head_branch="plan/epic-5"))
    request = _request(story_id=None, verdict="approve", summary="Approve.", findings=[])

    # Act
    world.target.execute(request)

    # Assert
    assert world.github.creates == 1
    assert world.github.check_reads == []
    assert world.records.records(f"runs/{STORY}/state.jsonl") == []


def test_should_refuse_cf414_and_post_nothing_when_the_reviewed_sha_is_not_the_head(tmp_path):
    # Arrange
    world = _ready_world(tmp_path, github=FakeReviewGitHub(GREEN, head_sha=OTHER_SHA))
    request = _request()

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.VERDICT_SHA_NOT_HEAD
    assert OTHER_SHA[:12] in raised.value.message
    assert world.snapshots.read(_file_path(request)) is None
    assert _nothing_posted(world)


def test_should_key_the_plan_verdict_item_and_comment_by_the_pr_when_there_is_no_story(tmp_path):
    # Arrange
    world = _world(tmp_path, github=FakeReviewGitHub(head_branch="plan/epic-5"))
    finding = dict(WHOLE_PR)
    request = _request(
        story_id=None, verdict="send-back", summary="Send back: 1 finding.", findings=[finding]
    )

    # Act
    world.target.execute(request)

    # Assert
    [item] = _items(world)
    assert item.fields["ref"] == _file_path(request)
    assert world.github.comments[0][0] == PR


def test_should_refuse_cf101_when_a_verdict_with_no_story_names_a_story_pr(tmp_path):
    # Arrange
    world = _world(tmp_path)
    request = _request(story_id=None, verdict="approve", summary="Approve.", findings=[])

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "plan/<slug>" in raised.value.message
    assert _nothing_posted(world)
    assert world.snapshots.read(_file_path(request)) is None


def test_should_refuse_cf101_when_a_retro_verdict_names_a_story_id(tmp_path):
    # Arrange
    world = _ready_world(tmp_path, github=FakeReviewGitHub(head_branch="retro/epic-5"))
    request = _request(story_id=STORY, verdict="approve", summary="Approve.", findings=[])

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "retro/<slug>" in raised.value.message
    assert _nothing_posted(world)
    assert world.snapshots.read(_file_path(request)) is None


def test_should_refuse_cf101_when_a_plan_verdict_names_a_story_id(tmp_path):
    # Arrange
    world = _ready_world(tmp_path, github=FakeReviewGitHub(head_branch="plan/epic-5"))
    request = _request(story_id=STORY, verdict="approve", summary="Approve.", findings=[])

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "plan/<slug>" in raised.value.message
    assert _nothing_posted(world)
    assert world.snapshots.read(_file_path(request)) is None


def test_should_accept_a_verdict_with_no_story_id_when_the_pr_is_a_retro_branch(tmp_path):
    # Arrange
    world = _world(tmp_path, github=FakeReviewGitHub(head_branch="retro/epic-5"))
    request = _request(story_id=None, verdict="approve", summary="Approve.", findings=[])

    # Act
    result = world.target.execute(request)

    # Assert
    document = world.snapshots.read(_file_path(request))
    assert result.to_data()["verdict_path"] == _file_path(request)
    assert (document["verdict"], "story_id" in document) == ("approve", False)
    assert world.github.check_reads == []


@pytest.mark.parametrize("branch", ["proposal/names", "blueprint/design"])
def test_should_send_the_verdict_to_the_director_once_when_the_director_merges_the_pr(tmp_path, branch):
    # Arrange
    world = _world(tmp_path, github=FakeReviewGitHub(head_branch=branch))
    request = _request(story_id=None, verdict="approve", summary="Approve.", findings=[])

    # Act
    world.target.execute(request)
    world.target.execute(request)

    # Assert
    assert len(world.records.records("agents/operations-director/inbox.jsonl")) == 1
    assert world.records.records("agents/delivery-manager/inbox.jsonl") == []
    assert [command.agent_id for command in world.bus.executed] == ["operations-director"]
    assert world.github.pr_reads == [PR]


def test_should_ring_the_director_when_the_item_was_lost_after_the_verdict_file(tmp_path, monkeypatch):
    # Arrange
    world = _world(tmp_path, github=FakeReviewGitHub(head_branch="proposal/names"))
    request = _request(story_id=None, verdict="approve", summary="Approve.", findings=[])

    def cut(path, record):
        raise OSError("the disk is full")

    with monkeypatch.context() as broken:
        broken.setattr(world.records, "append", cut)
        with pytest.raises(OSError, match="full"):
            world.target.execute(request)

    # Act
    world.target.execute(request)

    # Assert
    assert len(world.records.records("agents/operations-director/inbox.jsonl")) == 1


def test_should_refuse_cf101_when_a_proposal_verdict_names_a_story_id(tmp_path):
    # Arrange
    world = _ready_world(tmp_path, github=FakeReviewGitHub(head_branch="proposal/names"))

    # Act
    act = lambda: world.target.execute(_request())

    # Assert
    with pytest.raises(FactoryError, match="carries no Story id"):
        act()
    assert _nothing_posted(world)


def test_should_keep_the_explanation_in_the_file_when_a_story_pr_is_approved(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request(verdict="approve", summary="Approve.", findings=[])

    # Act
    world.target.execute(request)
    again = world.target.execute(request)

    # Assert
    document = world.snapshots.read(_file_path(request))
    violation = JsonschemaValidator().first_violation(
        document, bundled_schema("02-factory-records/P_VERDICT.schema.json")
    )
    assert (document["explanation"], violation) == (EXPLANATION, None)
    assert (again.to_data()["review_url"], world.github.creates) == (REVIEW_URL, 1)


@pytest.mark.parametrize(
    ("explanation", "named"),
    [
        (None, "has not read this code"),
        ({**EXPLANATION, "headline": "See @phanes"}, "mentions the User"),
        ({**EXPLANATION, "before": ["``` starts"], "watch_out": "See @phanes"}, "mentions the User"),
        ({**EXPLANATION, "watch_out": "```@phanes"}, "mentions the User"),
    ],
)
def test_should_refuse_the_approval_when_the_user_cannot_use_its_explanation(tmp_path, explanation, named):
    # Arrange
    world = _ready_world(tmp_path)
    request = _request(verdict="approve", summary="Approve.", findings=[], explanation=explanation)

    # Act
    act = lambda: world.target.execute(request)

    # Assert
    with pytest.raises(FactoryError, match=named) as refused:
        act()
    assert refused.value.error_code is ErrorCode.INPUT_INVALID
    assert _nothing_posted(world)


def test_should_refuse_the_explanation_when_it_holds_a_raw_record_id():
    # Arrange
    words = {**EXPLANATION, "before": ["``` starts"], "watch_out": f"See {FIXED_ID}."}

    # Act
    act = lambda: _request(verdict="approve", summary="Approve.", findings=[], explanation=words)

    # Assert
    with pytest.raises(FactoryError, match="explanation: the text holds the record id"):
        act()


def test_should_refuse_a_reused_request_when_only_the_explanation_differs(tmp_path):
    # Arrange
    world = _ready_world(tmp_path)
    world.target.execute(_request(verdict="approve", summary="Approve.", findings=[]))
    other = _request(
        verdict="approve", summary="Approve.", findings=[], explanation={**EXPLANATION, "headline": "Other."}
    )

    # Act
    act = lambda: world.target.execute(other)

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.REQUEST_ID_REUSED
