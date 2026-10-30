from enum import StrEnum


class Role(StrEnum):
    PO = "po"
    ARCHITECT = "architect"
    DELIVERY_MANAGER = "delivery-manager"
    REVIEW_LEAD = "review-lead"
    OPERATIONS_DIRECTOR = "operations-director"
    DEV = "dev"
    VALIDATOR = "validator"
