from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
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
