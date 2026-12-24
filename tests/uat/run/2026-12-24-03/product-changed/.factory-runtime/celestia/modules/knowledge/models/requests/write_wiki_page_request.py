from dataclasses import dataclass
from typing import Any

from celestia.modules.knowledge.models.requests.agent_call import bound_caller, refuse_holdout
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.wiki import page_problem
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class WriteWikiPageRequest:
    """`agent.wiki.write`: one page of the Factory Wiki or a Lab Wiki, and its one log line (FR-22)."""

    agent_id: str
    role: Role
    request_id: str
    wiki: str
    page: str
    text: str
    log_line: str
    closes: tuple[str, ...] = ()

    @classmethod
    def from_params(
        cls, params: dict[str, Any], caller: Caller, holdouts: str = DEFAULT_LAYOUT.holdouts_folder
    ) -> WriteWikiPageRequest:
        agent_id, role = bound_caller(caller)
        page = str(params["page"])
        problem = page_problem(page)
        if problem is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, problem)
        text = str(params["text"])
        refuse_holdout(text, holdouts)
        return cls(
            agent_id=agent_id,
            role=role,
            request_id=str(params["request_id"]),
            wiki=str(params["wiki"]),
            page=page,
            text=text,
            log_line=str(params["log_line"]),
            closes=tuple(str(record_id) for record_id in params.get("closes") or ()),
        )
