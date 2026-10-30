from typing import Protocol


class KeychainApi(Protocol):
    def read(self, service: str, account: str) -> str | None:
        """The secret of a generic keychain item, or None when the item does not exist."""
        ...
