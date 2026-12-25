import pytest

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.rules.agent_command_catalog import COMMANDS
from celestia.shared.domain.types.schema_violation import SchemaViolation

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "max_labs": {"type": "integer", "minimum": 1},
        "checks": {"type": "object", "additionalProperties": {"type": "object", "required": ["rule"]}},
    },
    "additionalProperties": False,
}


def test_should_return_none_when_the_document_conforms():
    # Arrange
    target = JsonschemaValidator()
    document = {"max_labs": 2, "checks": {"lint": {"rule": "zero"}}}

    # Act
    violation = target.first_violation(document, SCHEMA)

    # Assert
    assert violation is None


def test_should_name_the_key_path_and_reason_when_a_value_has_the_wrong_type():
    # Arrange
    target = JsonschemaValidator()
    document = {"max_labs": "five"}

    # Act
    violation = target.first_violation(document, SCHEMA)

    # Assert
    assert violation == SchemaViolation(("max_labs",), "'five' is not of type 'integer'")


def test_should_give_the_nested_path_when_a_nested_key_is_missing():
    # Arrange
    target = JsonschemaValidator()
    document = {"checks": {"lint": {}}}

    # Act
    violation = target.first_violation(document, SCHEMA)

    # Assert
    assert violation == SchemaViolation(("checks", "lint"), "'rule' is a required property")


def test_should_name_the_key_at_the_root_when_a_key_is_unknown():
    # Arrange
    target = JsonschemaValidator()
    document = {"budget": 5}

    # Act
    violation = target.first_violation(document, SCHEMA)

    # Assert
    assert violation is not None
    assert violation.path == ()
    assert "'budget'" in violation.reason


def test_should_name_the_failing_field_when_unevaluated_properties_also_fail():
    # Arrange
    target = JsonschemaValidator()
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "allOf": [{"properties": {"model": {"type": "string", "minLength": 1}}}],
        "unevaluatedProperties": False,
    }
    document = {"model": ""}

    # Act
    violation = target.first_violation(document, schema)

    # Assert
    assert violation == SchemaViolation(("model",), "'' should be non-empty")


def test_should_name_the_unknown_field_when_unevaluated_properties_is_the_only_failure():
    # Arrange
    target = JsonschemaValidator()
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "allOf": [{"properties": {"model": {"type": "string"}}}],
        "unevaluatedProperties": False,
    }
    document = {"model": "m", "surprise": 1}

    # Act
    violation = target.first_violation(document, schema)

    # Assert
    assert violation == SchemaViolation(
        (), "Unevaluated properties are not allowed ('surprise' was unexpected)"
    )


def test_should_name_the_missing_field_when_the_schema_allows_two_shapes():
    # Arrange
    target = JsonschemaValidator()
    text = {"type": "string"}
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "oneOf": [
            {
                "properties": {"close": text, "outcome": text},
                "required": ["close", "outcome"],
                "additionalProperties": False,
            },
            {
                "properties": {"question": text, "work": text, "steps": text, "effects": text},
                "required": ["question", "work", "steps", "effects"],
                "additionalProperties": False,
            },
        ],
    }

    # Act
    violations = [
        target.first_violation(document, schema)
        for document in ({"question": "q"}, {"close": "c"}, {"question": "q", "steps": "s", "effects": "e"})
    ]

    # Assert
    assert violations == [
        SchemaViolation((), "'work' is a required property"),
        SchemaViolation((), "'outcome' is a required property"),
        SchemaViolation((), "'work' is a required property"),
    ]


def test_should_name_the_misspelled_field_when_an_escalation_call_holds_one():
    # Arrange
    target = JsonschemaValidator()
    [schema] = [entry["schema"] for entry in COMMANDS if entry["method"] == "agent.escalation.open"]
    document = {
        "request_id": "dm:escalation:1",
        "escalation_kind": "rescue",
        "question": "May the Factory go on?",
        "context": "Words",
        "options": ["Yes", "No"],
        "recommendation": "Yes",
        "default": "It waits",
        "default_safe": True,
        "work": "Words",
        "steps": ["One", "Two"],
        "current_step": 1,
        "option_efects": ["It goes on.", "It waits."],
        "recommended_option": 1,
    }

    # Act
    violation = target.first_violation(document, schema)

    # Assert
    assert violation is not None
    assert "option_ef" in violation.reason


@pytest.mark.parametrize("subject", ["split", "new-epic", "silver-pr"])
def test_should_refuse_a_merge_answer_when_it_does_not_say_whether_it_approves(subject):
    # Arrange
    target = JsonschemaValidator()
    [schema] = [entry["schema"] for entry in COMMANDS if entry["method"] == "agent.decision.record"]
    document = {
        "request_id": "po:decision:epic-3:3f9a1c2",
        "subject": subject,
        "question": "Approve it?",
        "user_words": "not yet",
        "where": "https://github.com/acme/shop/pull/51",
        "pr": 51,
        "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
        "work_unit": "epic-3",
    }
    if subject == "silver-pr":
        del document["work_unit"]

    # Act
    violations = [
        target.first_violation(call, schema) for call in (document, {**document, "approves": False})
    ]

    # Assert
    assert violations == [SchemaViolation((), "'approves' is a required property"), None]
