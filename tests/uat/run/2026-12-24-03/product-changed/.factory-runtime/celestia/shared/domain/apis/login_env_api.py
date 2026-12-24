from typing import Protocol


class LoginEnvApi(Protocol):
    def environment(self) -> dict[str, str]:
        """The User's login-shell environment (AD-15); the runner's own when the shell does not answer."""
        ...
