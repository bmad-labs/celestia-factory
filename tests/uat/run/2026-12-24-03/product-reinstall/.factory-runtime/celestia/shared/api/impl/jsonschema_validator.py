from collections.abc import Mapping
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError, best_match

from celestia.shared.domain.types.schema_violation import SchemaViolation


class JsonschemaValidator:
    def first_violation(
        self, document: Mapping[str, Any], schema: Mapping[str, Any]
    ) -> SchemaViolation | None:
        errors = list(Draft202012Validator(schema).iter_errors(document))
        # A failed sub-schema leaves its properties unevaluated, so an `unevaluatedProperties` error
        # then lists every valid field too; report it only when nothing more specific failed.
        specific = [error for error in errors if error.validator != "unevaluatedProperties"]
        # best_match picks the same error that jsonschema.validate would raise, so the answer
        # does not depend on the order jsonschema walks the schema.
        error = best_match(specific or errors)
        if error is None:
            return None
        error = _inside_closest_shape(error)
        return SchemaViolation(tuple(error.absolute_path), error.message)


def _inside_closest_shape(error: ValidationError) -> ValidationError:
    """The failure inside the closest shape of a `oneOf` or `anyOf`, because the outer one names no field.

    `best_match` stops at the outer error when two shapes fail equally deep, and its message then quotes
    the whole document. The closest shape is the one that knows the most given fields, then the one
    with the fewest failures.
    """
    while error.validator in ("oneOf", "anyOf") and error.context:
        shapes: dict[Any, list[ValidationError]] = {}
        for failure in error.context:
            shapes.setdefault(failure.schema_path[0], []).append(failure)
        closest = min(
            shapes.values(),
            key=lambda failures: (
                sum(
                    len(failure.instance.keys() - failure.schema.get("properties", {}).keys())
                    for failure in failures
                    if failure.validator == "additionalProperties"
                ),
                len(failures),
            ),
        )
        error = best_match(closest)
    return error
