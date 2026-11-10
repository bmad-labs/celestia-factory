from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.enums.role import SHARED_ROLES, Role


def seed_lists(term_set: TermSet, started: tuple[Role, ...]) -> dict[str, list[str]]:
    """The lists a first `start` writes: every started Role, and every other started Role as its contact.

    The Term Set names each fixed id, so an Agent can address a contact by the display name `SendMessage`
    takes; the file keeps the ids alone, because a name is derived and never stored (AD-3, FR-37).
    """
    roles = [role.value for role in SHARED_ROLES if role in started and role.value in term_set.names]
    return {role: [other for other in roles if other != role] for role in roles}
