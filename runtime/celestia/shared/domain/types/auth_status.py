from dataclasses import dataclass


@dataclass(frozen=True)
class AuthStatus:
    """What `claude auth status --json` says (FR-39, AD-25): `loggedIn` and `authMethod`."""

    logged_in: bool
    method: str
