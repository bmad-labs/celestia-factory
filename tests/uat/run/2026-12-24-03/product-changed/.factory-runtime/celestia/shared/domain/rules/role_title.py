"""The Role names of the PRD Glossary (PRD §3), for the surfaces the User reads."""

from celestia.shared.domain.enums.role import Role

ROLE_TITLES = {
    Role.PO: "PO",
    Role.ARCHITECT: "Architect",
    Role.DELIVERY_MANAGER: "Delivery Manager",
    Role.REVIEW_LEAD: "Review Lead",
    Role.OPERATIONS_DIRECTOR: "Operations Director",
    Role.DEV: "Dev Agent",
    Role.VALIDATOR: "App Validator",
}


def role_title(role: Role | None) -> str | None:
    """The Glossary name of a Role; None for no Role."""
    return ROLE_TITLES.get(role) if role is not None else None


# One Role's work in words a reader with no Factory knowledge understands.
ROLE_JOBS = {
    Role.PO: "plans the work",
    Role.ARCHITECT: "decides the technical design",
    Role.DELIVERY_MANAGER: "hands out the work and merges it",
    Role.REVIEW_LEAD: "reviews the code",
    Role.OPERATIONS_DIRECTOR: "keeps the Factory itself healthy",
    Role.DEV: "writes the code",
    Role.VALIDATOR: "tests the product",
}
