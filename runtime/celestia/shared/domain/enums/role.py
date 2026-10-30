from enum import StrEnum


class Role(StrEnum):
    PO = "po"
    ARCHITECT = "architect"
    DELIVERY_MANAGER = "delivery-manager"
    REVIEW_LEAD = "review-lead"
    OPERATIONS_DIRECTOR = "operations-director"
    DEV = "dev"
    VALIDATOR = "validator"


# The five long-lived Agents of AD-1; Lab Roles start per Story.
SHARED_ROLES = (Role.PO, Role.ARCHITECT, Role.DELIVERY_MANAGER, Role.REVIEW_LEAD, Role.OPERATIONS_DIRECTOR)
