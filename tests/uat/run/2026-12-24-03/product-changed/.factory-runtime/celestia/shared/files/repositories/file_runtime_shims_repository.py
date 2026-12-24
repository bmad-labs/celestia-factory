from pathlib import Path

from celestia.shared.files.repositories.file_cli_shim_repository import (
    CLI_SHIM,
    HOOK_SHIM,
    STATUSLINE_SHIM,
    FileCliShimRepository,
)
from celestia.shared.files.repositories.file_guard_shim_repository import FileGuardShimRepository

APPS = ("celestia", "apps")
CLI_APP = "cli_app.py"
HOOK_APP = "hook_app.py"
STATUSLINE_APP = "statusline_app.py"


class FileRuntimeShimsRepository:
    """The four commands of one runtime root, so every start and every deploy points them at one SHA (AD-9).

    `celestia`, `celestia-hook` and `celestia-statusline` go in the Factory's `bin/`, which an Agent's `PATH`
    holds; `celestia-guard` is shared by every repo on the Mac.
    """

    def __init__(self, bin_folder: Path, guard_bin_folder: Path, uv: str) -> None:
        self._bin_folder = bin_folder
        self._guard_bin_folder = guard_bin_folder
        self._uv = uv

    def install(self, runtime_root: Path) -> None:
        apps = runtime_root.joinpath(*APPS)
        FileCliShimRepository(self._bin_folder, self._uv, apps / CLI_APP, CLI_SHIM).install()
        FileCliShimRepository(self._bin_folder, self._uv, apps / STATUSLINE_APP, STATUSLINE_SHIM).install()
        FileCliShimRepository(self._bin_folder, self._uv, apps / HOOK_APP, HOOK_SHIM).install()
        FileGuardShimRepository(self._guard_bin_folder, self._uv, apps / HOOK_APP).install()
