from collections.abc import Callable

from celestia.modules.publishing.publishing_controller import PublishingController


def timer_entries(controller: PublishingController) -> dict[str, dict[str, Callable[[], None]]]:
    """Entries per runner timer, each named `<module>.<timer>`."""
    return {"loop": {"publishing.loop": controller.loop}, "token": {"publishing.token": controller.token}}
