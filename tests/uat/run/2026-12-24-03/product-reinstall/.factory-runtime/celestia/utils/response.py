from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode, Status


@dataclass(frozen=True)
class Response:
    error_code: ErrorCode
    message: str
    data: dict[str, Any] | None = None

    @classmethod
    def ok(cls, message: str, data: dict[str, Any]) -> Response:
        return cls(ErrorCode.OK, message, data)

    @classmethod
    def failure(cls, error_code: ErrorCode, message: str | None = None) -> Response:
        return cls(error_code, message or error_code.message)

    @classmethod
    def from_dict(cls, document: dict[str, Any]) -> Response:
        """The response object as the runner socket sends it in `result`.

        A code this CLI does not know (a newer runner) becomes CF999 with the runner's message.
        """
        error_code = next((code for code in ErrorCode if code.code == document["code"]), ErrorCode.UNKNOWN)
        return cls(error_code, document["message"], document.get("data"))

    @property
    def status(self) -> Status:
        return self.error_code.status

    @property
    def exit_code(self) -> int:
        return self.error_code.exit_code

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "status": str(self.status),
            "code": self.error_code.code,
            "message": self.message,
        }
        if self.status is Status.OK:
            result["data"] = self.data
        return result
