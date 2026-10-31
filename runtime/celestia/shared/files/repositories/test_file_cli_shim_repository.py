import stat
from pathlib import Path

from celestia.shared.files.repositories.file_cli_shim_repository import (
    HOOK_SHIM,
    FileCliShimRepository,
)


def test_should_write_an_executable_script_that_runs_the_cli_app_with_the_absolute_uv_when_installed(
    tmp_path,
):
    # Arrange
    target = FileCliShimRepository(
        tmp_path / "bin", "/opt/home brew/uv", Path("/rt/celestia/apps/cli_app.py")
    )

    # Act
    target.install()

    # Assert
    shim = tmp_path / "bin" / "celestia"
    assert shim.read_text() == (
        "#!/bin/sh\nexec '/opt/home brew/uv' run --no-project /rt/celestia/apps/cli_app.py \"$@\"\n"
    )
    assert stat.S_IMODE(shim.stat().st_mode) == 0o755


def test_should_write_the_hook_shim_beside_the_cli_when_the_hook_app_is_named(tmp_path):
    # Arrange
    target = FileCliShimRepository(
        tmp_path / "bin", "/usr/bin/uv", Path("/rt/celestia/apps/hook_app.py"), HOOK_SHIM
    )

    # Act
    target.install()

    # Assert
    shim = tmp_path / "bin" / "celestia-hook"
    assert shim.read_text() == (
        '#!/bin/sh\nexec /usr/bin/uv run --no-project /rt/celestia/apps/hook_app.py "$@"\n'
    )
    assert stat.S_IMODE(shim.stat().st_mode) == 0o755
    assert not (tmp_path / "bin" / "celestia").exists()
