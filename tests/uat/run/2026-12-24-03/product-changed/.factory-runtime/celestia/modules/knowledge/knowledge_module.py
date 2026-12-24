from collections.abc import Callable
from typing import Any

from celestia.modules.knowledge.knowledge_controller import KnowledgeController
from celestia.modules.knowledge.models.requests.lint_wikis_request import LintWikisRequest
from celestia.modules.knowledge.usecases.announce_daily_review_usecase import (
    AnnounceDailyReviewUseCase,
)
from celestia.modules.knowledge.usecases.lint_wikis_usecase import LintWikisUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(
    controller: KnowledgeController,
) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "agent.wiki.propose": controller.agent_wiki_propose,
        "agent.wiki.write": controller.agent_wiki_write,
        "agent.wiki.decline": controller.agent_wiki_decline,
    }


def timer_entries(
    lint: LintWikisUseCase, daily_review: AnnounceDailyReviewUseCase
) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`."""
    return {
        "loop": {
            "knowledge.wiki-lint": lambda: lint.execute(LintWikisRequest()),
            "knowledge.daily-review": daily_review.execute,
        }
    }
