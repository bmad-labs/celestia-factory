from enum import StrEnum


class EscalationKind(StrEnum):
    """Why the User is asked (`06-data-modeling/_common.schema.json` `EscalationKind`, FR-16)."""

    DECISION = "decision"
    RESCUE = "rescue"
    SILVER_REVIEW = "silver-review"
