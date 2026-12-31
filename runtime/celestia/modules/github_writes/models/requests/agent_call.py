from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.silver_review import explained
from celestia.shared.domain.rules.user_message import any_record_id_problem, mention_problem, raw_id_problem
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.change_explanation import ChangeExplanation
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class AgentCall:
    """The caller as the runner bound it at the socket: a fixed id and a Role (AD-2)."""

    agent_id: str
    role: Role


def bound_caller(caller: Caller) -> AgentCall:
    """The caller's fixed id and Role: a process outside every Factory session writes nothing (`CF207`)."""
    if caller.agent_id is None or caller.role is None:
        raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
    return AgentCall(caller.agent_id, caller.role)


def user_text(params: Mapping[str, Any], name: str) -> str:
    """One text the User reads on GitHub; `CF101` names the field when it holds a raw record id."""
    text = str(params[name])
    problem = raw_id_problem(text)
    if problem is not None:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{name}: {problem}")
    return text


def change_explanation(document: Mapping[str, Any]) -> ChangeExplanation:
    """What a PR changes, for the User; `CF101` when a text of it holds a raw record id."""
    explanation = ChangeExplanation.from_document(document)
    problem = next(filter(None, map(any_record_id_problem, explanation.texts())), None)
    if problem is not None:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"explanation: {problem}")
    return explanation


def refuse_mention_in_change(user_login: str, explanation: ChangeExplanation) -> None:
    """`CF101` when a text of the explanation mentions the User.

    Each text is checked alone, then all of them as GitHub shows them: a code fence at the start of a text
    hides the rest of it from the first check, and it is no fence behind the words the runner puts in front.
    """
    for text in (*explanation.texts(), explained(explanation)):
        refuse_mention(user_login, explanation=text)


def refuse_mention(user_login: str, **texts: str) -> None:
    """`CF101` names the field that mentions the User: only a question to the User may send that notice."""
    for name, text in texts.items():
        problem = mention_problem(text, user_login)
        if problem is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"{name}: {problem}")
