"""The caller a knowledge command is bound to, and the holdout refusal every wiki request makes."""

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.holdout_path import first_holdout
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


def bound_caller(caller: Caller) -> tuple[str, Role]:
    """The caller's fixed id and Role: a process outside every Factory session writes nothing (`CF207`)."""
    if caller.agent_id is None or caller.role is None:
        raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
    return caller.agent_id, caller.role


def refuse_holdout(text: str, evidence: tuple[str, ...] = ()) -> None:
    """`CF103` when the page text or a ref names a holdout path; the runner serves none of them (AD-10)."""
    found = first_holdout(text)
    if found is not None:
        raise FactoryError(
            ErrorCode.HOLDOUT_PATH_REFUSED,
            f"text: {found} names a holdout path; Factory commands do not serve it",
        )
    found = first_holdout(evidence)
    if found is not None:
        raise FactoryError(
            ErrorCode.HOLDOUT_PATH_REFUSED,
            f"evidence: {found} names a holdout path; Factory commands do not serve it",
        )
