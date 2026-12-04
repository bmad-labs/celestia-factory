from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.enums.role import SHARED_ROLES, Role


def lab_lists(term_set: TermSet, lab_id: str, dev_name: str, validator_name: str) -> dict[str, list[str]]:
    """The Lab entries a `lab-create` adds: each member reaches the other and the Delivery Manager.

    AD-3 keeps the fixed ids in the file; the generated names are for the Agents, never for `contacts.json`.
    """
    dev = f"{lab_id}-{Role.DEV.value}"
    validator = f"{lab_id}-{Role.VALIDATOR.value}"
    manager = Role.DELIVERY_MANAGER.value
    return {
        dev: [validator, manager],
        validator: [dev, manager],
        manager: [dev, validator],
    }


def seed_lists(term_set: TermSet, started: tuple[Role, ...]) -> dict[str, list[str]]:
    """The lists a `start` writes: every started Role, and every other started Role as its contact.

    The Term Set filter can only be a guard: the term-set schema requires a name for all five shared ids
    (`term-set.schema.json:23-33`), so `config.load()` refuses before the seed writes when one is missing.
    The file keeps fixed ids, because a display name is derived and never stored (AD-3, FR-37).
    """
    roles = [role.value for role in SHARED_ROLES if role in started and role.value in term_set.names]
    return {role: [other for other in roles if other != role] for role in roles}
