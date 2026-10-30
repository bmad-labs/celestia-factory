from collections.abc import Mapping
from typing import Any, Protocol

from celestia.shared.domain.types.schema_violation import SchemaViolation


class SchemaValidator(Protocol):
    def first_violation(
        self, document: Mapping[str, Any], schema: Mapping[str, Any]
    ) -> SchemaViolation | None:
        """Check document against a JSON Schema (draft 2020-12); None when it conforms."""
        ...
