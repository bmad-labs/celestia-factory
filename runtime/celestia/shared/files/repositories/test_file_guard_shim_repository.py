import stat
from pathlib import Path

from celestia.shared.files.repositories.file_guard_shim_repository import (
    GUARD_SHIM,
    FileGuardShimRepository,
)


def test_should_write_an_executable_script_that_runs_the_guard_event_when_installed(tmp_path):
    # Arrange
    target = FileGuardShimRepository(
        tmp_path / "bin", "/opt/homebrew/bin/uv", Path("/rt/celestia/apps/hook_app.py")
    )

    # Act
    target.install()

    # Assert
    shim = tmp_path / "bin" / GUARD_SHIM
    assert GUARD_SHIM == "celestia-guard"
    assert shim.read_text() == (
        "#!/bin/sh\nexec /opt/homebrew/bin/uv run --no-project /rt/celestia/apps/hook_app.py "
        "guard-session-start\n"
    )
    assert stat.S_IMODE(shim.stat().st_mode) == 0o755
