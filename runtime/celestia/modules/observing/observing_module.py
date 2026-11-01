from collections.abc import Callable
from typing import Any

from celestia.modules.observing.models.requests.watch_github_request import WatchGitHubRequest
from celestia.modules.observing.observing_controller import ObservingController
from celestia.modules.observing.usecases.watch_github_usecase import WatchGitHubUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(controller: ObservingController) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "hook.alert": controller.hook_alert,
        "hook.message-sent": controller.hook_message_sent,
    }


def timer_entries(watch_github: WatchGitHubUseCase) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`.

    The GitHub watch is the one `loop` entry of this module (D21): one poll a minute is the interval
    `GITHUB_WATCH_INTERVAL` names.
    """
    return {"loop": {"observing.watch-github": lambda: watch_github.execute(WatchGitHubRequest())}}
