from dataclasses import dataclass


@dataclass(frozen=True)
class RestartSessionsRequest:
    """The `tick` timer takes no field: it restarts the sessions due for one, at an idle safe point."""
