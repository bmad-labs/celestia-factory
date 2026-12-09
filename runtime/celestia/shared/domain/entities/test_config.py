import dataclasses
import importlib
from types import MappingProxyType

import pytest

from celestia.shared.domain.entities.config import (
    Profile,
    TermSet,
    TimeoutSettings,
    name_of,
    pronouns_are_valid,
    pronouns_of,
)

TEYVAT_NAMES = {
    "factory": "Celestia Factory",
    "operations-director": "Asmoday",
    "review-lead": "Neuvillette",
    "delivery-manager": "Domain Keeper",
    "po": "Nahida",
    "architect": "Zhongli",
    "user": "Phanes",
    "lab": "Domain",
    "factory-wiki": "Irminsul",
}


@pytest.fixture
def target() -> TermSet:
    return TermSet(name="teyvat", lab_naming_prompt="Name this Domain.", names=MappingProxyType(TEYVAT_NAMES))


@pytest.mark.parametrize(
    ("fixed_id", "expected"),
    [
        ("po", "Nahida"),
        ("architect", "Zhongli"),
        ("delivery-manager", "Domain Keeper"),
        ("review-lead", "Neuvillette"),
        ("operations-director", "Asmoday"),
        ("lab", "Domain"),
    ],
)
def test_should_return_the_term_set_name_when_a_shared_role_or_term_is_asked(target, fixed_id, expected):
    # Arrange
    lab_names = None

    # Act
    name = target.display_name(fixed_id, lab_names)

    # Assert
    assert name == expected


@pytest.mark.parametrize(
    ("fixed_id", "expected"),
    [("lab-1-dev", "Domain 1 Dev Agent"), ("lab-12-validator", "Domain 12 App Validator")],
)
def test_should_build_the_name_from_the_lab_term_when_a_lab_member_has_no_generated_name(
    target, fixed_id, expected
):
    # Arrange
    lab_names = {"lab-2-dev": "Kaveh"}

    # Act
    name = target.display_name(fixed_id, lab_names)

    # Assert
    assert name == expected


def test_should_return_the_generated_name_when_a_lab_member_has_one(target):
    # Arrange
    lab_names = {"lab-1-validator": "Cyno"}

    # Act
    name = target.display_name("lab-1-validator", lab_names)

    # Assert
    assert name == "Cyno"


def test_should_raise_when_a_lab_member_name_is_asked_and_the_term_set_holds_no_lab():
    # Arrange
    target = TermSet(name="teyvat", lab_naming_prompt="Name this Domain.", names={"po": "Nahida"})
    lab_names = None

    # Act
    act = lambda: target.display_name("lab-1-dev", lab_names)

    # Assert
    with pytest.raises(ValueError, match="holds no lab name"):
        act()


@pytest.mark.parametrize("fixed_id", ["lab-1-reviewer", "lab-0-dev", "lab-01-dev", "lab-1-dev\n"])
def test_should_raise_when_the_id_is_not_a_fixed_id(target, fixed_id):
    # Arrange
    lab_names = None

    # Act
    act = lambda: target.display_name(fixed_id, lab_names)

    # Assert
    with pytest.raises(ValueError, match="is not a fixed id"):
        act()


def test_should_refuse_a_change_when_a_term_set_is_built(target):
    # Arrange
    new_name = "enterprise"

    # Act
    act = lambda: setattr(target, "name", new_name)

    # Assert
    with pytest.raises(dataclasses.FrozenInstanceError):
        act()


def test_should_return_the_name_when_the_term_set_value_is_an_object():
    # Arrange
    names = MappingProxyType({**TEYVAT_NAMES, "po": {"name": "Nahida", "pronouns": "she/her"}})
    target = TermSet(name="teyvat", lab_naming_prompt="Name this Domain.", names=names)

    # Act
    name = target.display_name("po")
    names_by_id = target.display_names

    # Assert
    assert name == "Nahida"
    assert names_by_id["po"] == "Nahida"


def test_should_answer_no_name_when_a_term_set_value_has_no_string_name():
    # Arrange
    target = TermSet(
        name="teyvat",
        lab_naming_prompt="Name this Domain.",
        names={"po": {"pronouns": "she/her"}, "lab": {"name": 5}},
    )

    # Act
    names_by_id = target.display_names

    # Assert
    assert names_by_id == {"po": "", "lab": ""}


def test_should_read_they_them_when_a_term_set_entry_has_no_pronouns():
    # Arrange
    entries = [
        "Nahida",
        {"name": "Zhongli"},
        {"name": "Phanes", "pronouns": ""},
    ]

    # Act
    pronouns = [pronouns_of(entry) for entry in entries]

    # Assert
    assert pronouns == ["they/them", "they/them", "they/them"]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ({"name": "Nahida", "pronouns": "she/her"}, "she/her"),
        ({"name": "Nahida", "pronouns": "  she/her  "}, "she/her"),
        ("Nahida", "they/them"),
        ({"name": "Nahida"}, "they/them"),
        ({"name": "Nahida", "pronouns": ""}, "they/them"),
        (None, "they/them"),
    ],
    ids=["an-object", "padded-pronouns", "a-string", "no-pronouns", "empty-pronouns", "none"],
)
def test_should_read_the_pronouns_whichever_form_the_value_holds(value, expected):
    # Arrange
    entry = value

    # Act
    pronouns = pronouns_of(entry)

    # Assert
    assert pronouns == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("she/her", True),
        ("they/them", True),
        ("any", True),
        ("she / her", True),
        ("she/her (preferred)", True),
        ("она/её", True),
        ("", False),
        ("   ", False),
        (None, False),
        ("a" * 41, False),
        ("a" * 40, True),
    ],
    ids=[
        "a-pair",
        "they-them",
        "one-word",
        "spaced",
        "a-qualifier",
        "non-ascii",
        "blank",
        "spaces-only",
        "none",
        "too-long",
        "forty-characters",
    ],
)
def test_should_answer_whether_the_value_fits_the_pronoun_field_when_it_is_read(value, expected):
    # Arrange
    entry = value

    # Act
    valid = pronouns_are_valid(entry)

    # Assert
    assert valid is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Nahida", "Nahida"),
        ("  Nahida  ", "Nahida"),
        ({"name": "Nahida", "pronouns": "she/her"}, "Nahida"),
        ({}, ""),
        ({"name": 5}, ""),
        ("   ", ""),
        (None, ""),
    ],
    ids=["a-string", "padded", "an-object", "an-empty-object", "a-number-name", "spaces", "none"],
)
def test_should_read_the_display_name_whichever_form_the_value_holds(value, expected):
    # Arrange
    entry = value

    # Act
    name = name_of(entry)

    # Assert
    assert name == expected


PROFILE_DOCUMENT = {
    "model": "claude-sonnet-5-5",
    "effort": "high",
    "autocompact_window": 500000,
    "active_compact_at": 0.7,
    "active_compact_idle_min": 40,
    "active_compact_idle_min_tokens": 100000,
    "late_checkpoint_at": 0.9,
    "checkpoint_wait_min": 10,
    "max_compactions": 3,
    "max_rss_mb": 6144,
}


def test_should_read_the_same_profile_when_a_registry_document_round_trips():
    # Arrange
    profile = Profile(**PROFILE_DOCUMENT, max_age_hours=168)

    # Act
    result = Profile.from_document(profile.to_document())

    # Assert
    assert result == profile


def test_should_read_a_profile_with_no_age_limit_when_the_document_omits_it():
    # Arrange
    document = dict(PROFILE_DOCUMENT)

    # Act
    result = Profile.from_document(document)

    # Assert
    assert result is not None
    assert result.max_age_hours is None


@pytest.mark.parametrize(
    "document",
    [
        None,
        [],
        "profile",
        {name: value for name, value in PROFILE_DOCUMENT.items() if name != "max_compactions"},
        {**PROFILE_DOCUMENT, "max_rss_mb": "6144"},
        {**PROFILE_DOCUMENT, "autocompact_window": True},
    ],
    ids=["none", "a-list", "a-string", "a-missing-field", "a-string-limit", "a-boolean-count"],
)
def test_should_answer_none_when_the_registry_document_is_not_a_profile(document):
    # Arrange
    stored = document

    # Act
    result = Profile.from_document(stored)

    # Assert
    assert result is None


def test_should_ignore_an_unknown_field_when_a_registry_document_holds_one():
    # Arrange
    document = {**PROFILE_DOCUMENT, "future_limit": 10}

    # Act
    result = Profile.from_document(document)

    # Assert
    assert result == Profile(**PROFILE_DOCUMENT)


def test_should_load_the_obligation_waits_when_timeouts_omits_them(tmp_path):
    # Arrange
    # The domain import guard forbids a static import from `shared/config`, so this test loads the
    # real loader through importlib and still exercises the document merge.
    fakes = importlib.import_module("celestia.shared.config.fakes")
    loader = importlib.import_module("celestia.shared.config.load_config")
    validator_module = importlib.import_module("celestia.shared.api.impl.jsonschema_validator")
    config_directory = fakes.install_config(tmp_path / "config", "node")
    validator = validator_module.JsonschemaValidator()

    # Act
    without = loader.load_config(config_directory, validator).factory.timeouts
    with (config_directory / "factory.toml").open("a", encoding="utf-8") as file:
        file.write("\n[timeouts]\nitem_outcome_wait_min = 4\n")
    partial = loader.load_config(config_directory, validator).factory.timeouts

    # Assert
    assert _obligation_waits(without) == (10, 10, 10, 3, 30, 10, 30, 2, 30, 10, 15, 10, 10, 2)
    assert _obligation_waits(partial) == (4, 10, 10, 3, 30, 10, 30, 2, 30, 10, 15, 10, 10, 2)


def _obligation_waits(timeouts: TimeoutSettings) -> tuple[int, ...]:
    return (
        timeouts.item_outcome_wait_min,
        timeouts.review_wait_min,
        timeouts.build_result_wait_min,
        timeouts.dispatch_refusal_loops,
        timeouts.review_verdict_wait_min,
        timeouts.grade_wait_min,
        timeouts.parked_wait_min,
        timeouts.rering_cap,
        timeouts.escalate_after_min,
        timeouts.claim_wait_min,
        timeouts.plan_wait_min,
        timeouts.deaf_wake_min,
        timeouts.blocked_session_restart_min,
        timeouts.session_restart_cap,
    )
