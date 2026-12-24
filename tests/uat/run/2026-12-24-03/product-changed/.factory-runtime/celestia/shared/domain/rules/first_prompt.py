from celestia.shared.domain.enums.role import Role


def first_prompt(role: Role) -> str:
    """The first prompt of a shared Agent session names its Role skill (AD-1 Boot)."""
    return f"Load the factory-{role} skill and follow its boot read order."
