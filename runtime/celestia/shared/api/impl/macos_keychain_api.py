import re
import subprocess
from collections.abc import Callable

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# `security` exits 44 when no item matches (errSecItemNotFound).
ITEM_NOT_FOUND_EXIT = 44
# A keychain read answers at once; only a locked keychain prompt could hang it.
SECURITY_TIMEOUT_SECONDS = 10
PEM_MARKER = "-----BEGIN"
_HEX = re.compile(r"(?:[0-9a-f]{2})+")

type Run = Callable[..., subprocess.CompletedProcess[str]]


class MacosKeychainApi:
    def __init__(self, run: Run = subprocess.run) -> None:
        self._run = run

    def read(self, service: str, account: str) -> str | None:
        try:
            completed = self._run(
                ["security", "find-generic-password", "-s", service, "-a", account, "-w"],
                capture_output=True,
                encoding="utf-8",
                timeout=SECURITY_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING, f"keychain item {service} cannot be read: timed out"
            ) from None
        if completed.returncode == ITEM_NOT_FOUND_EXIT:
            return None
        if completed.returncode != 0:
            # A locked keychain, or no user to answer its prompt: the item is out of reach.
            reason = completed.stderr.strip()
            raise FactoryError(ErrorCode.CONFIG_MISSING, f"keychain item {service} cannot be read: {reason}")
        return _decoded(completed.stdout.removesuffix("\n"))


def _decoded(secret: str) -> str:
    """`security -w` prints a secret with a non-printable character, such as a PEM's newlines, as hex."""
    if not _HEX.fullmatch(secret):
        return secret
    try:
        text = bytes.fromhex(secret).decode("utf-8")
    except UnicodeDecodeError:
        return secret
    return text if PEM_MARKER in text else secret
