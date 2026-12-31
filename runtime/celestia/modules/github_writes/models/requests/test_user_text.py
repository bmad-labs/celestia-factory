"""Every text an Agent puts on GitHub goes through the raw-id check before anything is written."""

import pytest

from celestia.modules.github_writes.models.requests.open_issue_request import OpenIssueRequest
from celestia.modules.github_writes.models.requests.open_pull_request_request import OpenPullRequestRequest
from celestia.modules.github_writes.models.requests.post_comment_request import PostCommentRequest
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

RECORD_ID = "01a24939-546a-76a7-8299-9057865b81a1"
CALLER = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
ISSUE = {"request_id": "dm:issue:1", "title": "A title", "body": "Words"}
COMMENT = {"request_id": "dm:comment:1", "target": "issue", "number": 7, "text": "Words"}
PULL = {
    "request_id": "dm:pr:1",
    "title": "A title",
    "summary": "Words",
    "body": "Words",
    "kind": "story",
    "branch": "story/1-2-lockout",
    "story_id": "1-2",
    "explanation": {
        "headline": "A locked account opens again.",
        "before": ["It stays locked"],
        "after": ["It opens"],
        "changes": [{"what": "The lock ends", "why": "It never ended"}],
    },
}
CASES = [
    (OpenIssueRequest, ISSUE, "title"),
    (OpenIssueRequest, ISSUE, "body"),
    (OpenPullRequestRequest, PULL, "title"),
    (OpenPullRequestRequest, PULL, "summary"),
    (OpenPullRequestRequest, PULL, "body"),
    (PostCommentRequest, COMMENT, "text"),
]


@pytest.mark.parametrize(("request_class", "params", "name"), CASES)
def test_should_refuse_the_request_when_a_text_shows_a_record_id(request_class, params, name):
    # Arrange
    call = {**params, name: f"See {RECORD_ID}"}

    # Act
    act = lambda: request_class.from_params(call, CALLER)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message.startswith(f"{name}: ")
    assert RECORD_ID in raised.value.message


@pytest.mark.parametrize(("request_class", "params", "name"), CASES)
def test_should_accept_the_request_when_the_record_id_is_in_a_details_block(request_class, params, name):
    # Arrange
    text = f"Words <details>{RECORD_ID}</details>"

    # Act
    request = request_class.from_params({**params, name: text}, CALLER)

    # Assert
    assert getattr(request, name) == text


@pytest.mark.parametrize(
    "words",
    [
        {"headline": f"See {RECORD_ID}"},
        {"after": [f"It opens {RECORD_ID}"]},
        {"changes": [{"what": "The lock ends", "why": f"See {RECORD_ID}"}]},
        {"headline": "```", "watch_out": f"See {RECORD_ID}"},
        {"watch_out": f"``` {RECORD_ID}"},
        {"before": [f"``` {RECORD_ID}"]},
        {"before": [f"~~~ {RECORD_ID}"]},
        {"changes": [{"what": f"`<details>{RECORD_ID}</details>`", "why": "It never ended"}]},
    ],
    ids=[
        "headline",
        "after",
        "why",
        "after an open fence",
        "behind a fence in a sentence",
        "behind a fence in the picture",
        "behind a tilde fence in the picture",
        "in a details tag in the table",
    ],
)
def test_should_refuse_the_pull_request_when_its_explanation_shows_a_record_id(words):
    # Arrange
    call = {**PULL, "explanation": {**PULL["explanation"], **words}}

    # Act
    act = lambda: OpenPullRequestRequest.from_params(call, CALLER)

    # Assert
    with pytest.raises(FactoryError, match=f"^explanation: .*{RECORD_ID}") as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
