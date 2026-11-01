from typing import Any

from celestia.modules.knowledge.models.requests.propose_wiki_change_request import (
    ProposeWikiChangeRequest,
)
from celestia.modules.knowledge.models.requests.write_wiki_page_request import WriteWikiPageRequest
from celestia.modules.knowledge.usecases.propose_wiki_change_usecase import ProposeWikiChangeUseCase
from celestia.modules.knowledge.usecases.write_wiki_page_usecase import WriteWikiPageUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class KnowledgeController:
    """JSON-RPC `agent.wiki.propose` and `agent.wiki.write` (modules.md)."""

    def __init__(self, propose: ProposeWikiChangeUseCase, write_page: WriteWikiPageUseCase) -> None:
        self._propose = propose
        self._write_page = write_page

    def agent_wiki_propose(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._propose.execute(ProposeWikiChangeRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_wiki_write(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._write_page.execute(WriteWikiPageRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())
