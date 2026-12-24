from celestia.utils.error_codes import ErrorCode


class FactoryError(Exception):
    """A refused or failed Factory call; the caller turns it into a `Response`."""

    def __init__(self, error_code: ErrorCode, message: str | None = None) -> None:
        self.error_code = error_code
        self.message = message or error_code.message
        super().__init__(self.message)
