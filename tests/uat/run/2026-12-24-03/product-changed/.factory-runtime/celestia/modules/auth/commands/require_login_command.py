from dataclasses import dataclass


@dataclass(frozen=True)
class RequireLoginCommand:
    """`start` asks the auth module to refuse `CF612` before it launches anything (FR-39, AD-25)."""
