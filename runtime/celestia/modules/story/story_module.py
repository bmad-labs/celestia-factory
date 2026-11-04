from collections.abc import Callable
from typing import Any

from celestia.modules.story.story_controller import StoryController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(controller: StoryController) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "agent.run.set": controller.run_set,
        "agent.holdout.result": controller.holdout_result,
        "agent.review.verdict": controller.review_verdict,
        "agent.worktree.list": controller.worktree_list,
    }
