from typing import Any, Protocol


class RunnerApi(Protocol):
    def is_running(self) -> bool:
        """True when the runner accepts a connection on its socket."""
        ...

    def call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        """Send one JSON-RPC call to the runner socket; return the response object of `result`.

        Raises `FactoryError` `CF601` when the runner does not answer.
        """
        ...
