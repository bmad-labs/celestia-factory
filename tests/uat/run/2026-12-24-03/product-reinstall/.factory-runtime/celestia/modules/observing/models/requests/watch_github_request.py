from dataclasses import dataclass


@dataclass(frozen=True)
class WatchGitHubRequest:
    """The `loop` timer takes no field: the watch polls every open Escalation (D21)."""
