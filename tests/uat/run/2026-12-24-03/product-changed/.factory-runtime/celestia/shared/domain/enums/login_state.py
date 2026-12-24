from enum import StrEnum


class LoginState(StrEnum):
    """The state `control.auth` and `control.login` answer (FR-39, AD-25)."""

    VERIFIED = "verified"
    PENDING = "pending"
    EXPIRED = "expired"
    NONE = "none"
