from collections.abc import Mapping
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match

from celestia.shared.domain.types.schema_violation import SchemaViolation


class JsonschemaValidator:
    def first_violation(
        self, document: Mapping[str, Any], schema: Mapping[str, Any]
    ) -> SchemaViolation | None:
        # best_match picks the same error that jsonschema.validate would raise, so the answer
        # does not depend on the order jsonschema walks the schema.
        error = best_match(Draft202012Validator(schema).iter_errors(document))
        if error is None:
            return None
        return SchemaViolation(tuple(error.absolute_path), error.message)
