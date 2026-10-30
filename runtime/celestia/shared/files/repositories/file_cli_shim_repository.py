import shlex
from pathlib import Path

from celestia.shared.files.repositories.factory_files import replace_file

SHIM = "celestia"


class FileCliShimRepository:
    """`bin/celestia`: runs the CLI app with the absolute `uv`, since an Agent's `PATH` may not hold it."""

    def __init__(self, bin_folder: Path, uv: str, cli_app: Path) -> None:
        self._bin_folder = bin_folder
        self._uv = uv
        self._cli_app = cli_app

    def install(self) -> None:
        command = shlex.join([self._uv, "run", "--no-project", str(self._cli_app)])
        replace_file(self._bin_folder / SHIM, f'#!/bin/sh\nexec {command} "$@"\n'.encode(), 0o755)
