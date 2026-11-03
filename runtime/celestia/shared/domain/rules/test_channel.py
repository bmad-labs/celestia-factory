from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.channel import (
    REF_MAX_LENGTH,
    common_lab,
    dm_channel,
    header_of,
    members_of,
    name_problem,
    owner_of,
    ref_problem,
    visibility_of,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
LAB = ("lab-1-dev", "lab-1-validator")
SHARED = ("po", "architect")


def _created(members, owner="po", visibility="private"):
    fields = {"channel": "general", "owner": owner, "visibility": visibility, "members": list(members)}
    return Record.create("po", "channel.created", "po:channel:general", fields, NOW)


def _joined(member, writer="po"):
    fields = {"channel": "general", "member": member}
    return Record.create(writer, "channel.member-added", f"{writer}:channel-join:{member}", fields, NOW)


def test_should_answer_the_header_and_its_owner_and_visibility_when_the_file_has_one():
    # Arrange
    header = _created(SHARED, owner="delivery-manager", visibility="public")
    target = [header, _joined("review-lead")]

    # Act
    found = header_of(target)

    # Assert
    assert (found, owner_of(target), visibility_of(target)) == (
        header,
        "delivery-manager",
        "public",
    )


def test_should_answer_no_header_when_the_file_holds_only_join_lines():
    # Arrange
    target = [_joined("architect")]

    # Act
    found = header_of(target)

    # Assert
    assert (found, owner_of(target), visibility_of(target)) == (None, None, None)


def test_should_merge_header_members_and_joins_once_each_when_a_member_joins_twice():
    # Arrange
    target = [_created(SHARED), _joined("po"), _joined("review-lead"), _joined("review-lead")]

    # Act
    members = members_of(target)

    # Assert
    assert members == ("po", "architect", "review-lead")


@pytest.mark.parametrize(
    ("members", "expected"),
    [
        (("lab-1-dev", "lab-1-validator"), "lab-1"),
        (("lab-1-dev", "lab-1-validator", "delivery-manager"), "lab-1"),
        (("lab-1-dev", "delivery-manager"), None),
        (("lab-1-dev", "lab-1-validator", "delivery-manager", "delivery-manager"), "lab-1"),
        (("lab-1-dev", "lab-1-dev", "delivery-manager"), None),
        (("lab-1-dev", "lab-1-validator", "po"), None),
        (("lab-1-dev", "lab-2-dev"), None),
        (("lab-1-dev", "po"), None),
        (("po", "architect"), None),
        (("delivery-manager",), None),
        ((), None),
    ],
    ids=[
        "one-lab",
        "lab-with-the-dm",
        "dm-and-one-lab-agent",
        "lab-twice-the-dm",
        "one-lab-agent-twice",
        "lab-members-and-another-shared-agent",
        "two-labs",
        "lab-and-shared",
        "shared-only",
        "dm-only",
        "no-member",
    ],
)
def test_should_answer_the_shared_lab_only_when_every_member_belongs_to_it(members, expected):
    # Act
    lab = common_lab(members)

    # Assert
    assert lab == expected


@pytest.mark.parametrize(
    ("name", "members", "expected"),
    [
        ("lab-1-general", LAB, None),
        ("lab-1-general", (*LAB, "delivery-manager"), None),
        (dm_channel("delivery-manager", "lab-1-dev"), ("delivery-manager", "lab-1-dev"), None),
        ("general", SHARED, None),
        ("standup", LAB, "lab-1-"),
        ("lab-2-general", LAB, "lab-1-"),
        ("lab-1-general", SHARED, "not every member is in lab-1"),
        ("lab-1-general", ("lab-1-dev", "po"), "not every member is in lab-1"),
        ("lab-1-general", (*LAB, "po"), "drop the prefix"),
    ],
    ids=[
        "lab-channel",
        "lab-channel-with-the-dm",
        "dm-channel-with-one-lab-agent",
        "shared-channel",
        "lab-name-without-prefix",
        "other-lab-prefix",
        "prefix-with-shared-member",
        "prefix-with-mixed-members",
        "prefix-with-another-shared-agent",
    ],
)
def test_should_answer_why_the_name_and_members_disagree_when_they_do(name, members, expected):
    # Act
    problem = name_problem(name, members)

    # Assert
    assert (problem is None) == (expected is None)
    if expected is not None:
        assert expected in problem


@pytest.mark.parametrize(
    ("refs", "expected"),
    [
        ((), None),
        (("docs/spec.md", "https://example.com/pr/42"), None),
        (("docs/spec.md\nbody", "refs"), "line break"),
        (("x" * (REF_MAX_LENGTH + 1),), str(REF_MAX_LENGTH)),
        (("x" * REF_MAX_LENGTH,), None),
    ],
    ids=["none", "path-and-link", "line-break", "over-the-limit", "at-the-limit"],
)
def test_should_answer_why_a_ref_is_not_a_path_or_link_when_it_is_not(refs, expected):
    # Act
    problem = ref_problem(refs)

    # Assert
    if expected is None:
        assert problem is None
    elif expected == "refs":
        assert problem is not None and problem.startswith(expected)
    else:
        assert problem is not None and expected in problem
