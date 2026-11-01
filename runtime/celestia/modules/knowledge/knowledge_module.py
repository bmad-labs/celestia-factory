from collections.abc import Callable
from typing import Any

from celestia.modules.knowledge.knowledge_controller import KnowledgeController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(
    controller: KnowledgeController,
) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "agent.wiki.propose": controller.agent_wiki_propose,
        "agent.wiki.write": controller.agent_wiki_write,
    }
