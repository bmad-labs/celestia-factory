import pytest

from celestia.modules.story.models.requests.submit_verdict_request import SubmitVerdictRequest
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REVIEW_LEAD = Caller("review-lead", Role.REVIEW_LEAD, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")
FINDING = {
    "path": "src/auth/lock.py",
    "line": 18,
    "severity": "blocking",
    "cites": "PRD FR-12 AC2",
    "text": "The lock never ends.",
}
PARAMS = {
    "request_id": "review-lead:verdict:42:3f9a1c2b7d4e",
    "story_id": "4-2",
    "pr": 42,
    "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
    "verdict": "send-back",
    "summary": "Send back: 1 finding.",
    "findings": [FINDING],
}


def _params(**changes) -> dict:
    params = {**PARAMS, "findings": [dict(FINDING)]}
    params.update(changes)
    return params


def test_should_build_the_call_when_every_field_is_valid():
    # Arrange
    target = SubmitVerdictRequest

    # Act
    request = target.from_params(_params(), REVIEW_LEAD)

    # Assert
    assert (request.agent_id, request.role, request.verdict, request.pr) == (
        "review-lead",
        Role.REVIEW_LEAD,
        "send-back",
        42,
    )
    assert len(request.findings) == 1


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        (
            {"findings": [{**FINDING, "severity": "blocker"}]},
            "severity: finding 1 names no severity of blocking, should-fix, suggestion",
        ),
        ({"verdict": "reject"}, "verdict: 'reject' is not approve or send-back"),
        ({"pr": 0}, "pr: a verdict names the pull request number"),
        ({"sha": "3f9a1c2b"}, "sha: a verdict names the full 40-hex commit SHA"),
        (
            {"sha": "3F9A1C2B7D4E5F60718293A4B5C6D7E8F9012345"},
            "sha: a verdict names the full 40-hex commit SHA",
        ),
        ({"findings": [{**FINDING, "text": ""}]}, "text: finding 1 says nothing"),
        ({"findings": [{**FINDING, "cites": None}]}, "cites: finding 1 names no citation"),
        ({"findings": [{**FINDING, "line": 0}]}, "line: finding 1 names no line number"),
        ({"findings": [{**FINDING, "path": ""}]}, "path: finding 1 names no file"),
        ({"findings": [{**FINDING, "breaking": "yes"}]}, "breaking: finding 1 says neither true nor false"),
    ],
)
def test_should_refuse_cf101_naming_the_field_when_a_guard_fails(changes, detail):
    # Arrange
    target = SubmitVerdictRequest

    # Act
    act = lambda: target.from_params(_params(**changes), REVIEW_LEAD)

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.INPUT_INVALID
    assert refused.value.message == detail


@pytest.mark.parametrize("name", ["summary", "text", "cites"])
def test_should_refuse_a_raw_record_id_when_a_verdict_shows_one(name):
    # Arrange
    shown = "See 01a24939-546a-76a7-8299-9057865b81a1"
    changes = {"summary": shown} if name == "summary" else {"findings": [{**FINDING, name: shown}]}

    # Act
    act = lambda: SubmitVerdictRequest.from_params(_params(**changes), REVIEW_LEAD)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.message.startswith(f"{name}: ")


@pytest.mark.parametrize(
    ("mark", "expected"), [({"breaking": True}, True), ({"breaking": False}, False), ({}, False)]
)
def test_should_keep_the_breaking_mark_when_a_finding_carries_one(mark, expected):
    # Arrange
    params = _params(findings=[{**FINDING, **mark}])

    # Act
    target = SubmitVerdictRequest.from_params(params, REVIEW_LEAD)

    # Assert
    assert target.findings[0].breaking is expected
