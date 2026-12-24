import shlex
from pathlib import Path

from celestia.shared.files.repositories.factory_files import replace_file

CLI_SHIM = "celestia"
HOOK_SHIM = "celestia-hook"
STATUSLINE_SHIM = "celestia-statusline"


class FileCliShimRepository:
    """`bin/<name>`: runs an app with the absolute `uv`, since an Agent's `PATH` may not hold it."""

    def __init__(self, bin_folder: Path, uv: str, app: Path, name: str = CLI_SHIM) -> None:
        self._bin_folder = bin_folder
        self._uv = uv
        self._app = app
        self._name = name

    def install(self) -> None:
        command = shlex.join([self._uv, "run", "--no-project", str(self._app)])
        replace_file(self._bin_folder / self._name, f'#!/bin/sh\nexec {command} "$@"\n'.encode(), 0o755)
