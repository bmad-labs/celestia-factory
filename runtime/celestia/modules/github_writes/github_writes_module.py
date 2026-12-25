from collections.abc import Callable
from typing import Any

from celestia.modules.github_writes.github_writes_controller import GithubWritesController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(
    controller: GithubWritesController,
) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "agent.push": controller.agent_push,
        "agent.pr.open": controller.agent_pr_open,
        "agent.pr.show": controller.agent_pr_show,
        "agent.pr.close": controller.agent_pr_close,
        "agent.comment": controller.agent_comment,
        "agent.issue.open": controller.agent_issue_open,
    }
