import shlex
from pathlib import Path

from celestia.shared.files.repositories.factory_files import replace_file

GUARD_SHIM = "celestia-guard"
# `celestia-guard session-start`: the event name its caller passes, and the app answers.
GUARD_EVENT = "guard-session-start"


class FileGuardShimRepository:
    """`~/.celestia/bin/celestia-guard`: the project SessionStart guard of every repo (05 hooks.md).

    The shim names the event itself, so the `session-start` word of the settings command is not passed on:
    the hook app takes one event and nothing else.
    """

    def __init__(self, bin_folder: Path, uv: str, hook_app: Path) -> None:
        self._bin_folder = bin_folder
        self._uv = uv
        self._hook_app = hook_app

    def install(self) -> None:
        command = shlex.join([self._uv, "run", "--no-project", str(self._hook_app), GUARD_EVENT])
        replace_file(self._bin_folder / GUARD_SHIM, f"#!/bin/sh\nexec {command}\n".encode(), 0o755)
