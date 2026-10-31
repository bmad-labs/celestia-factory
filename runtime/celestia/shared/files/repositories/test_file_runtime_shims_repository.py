import stat
from pathlib import Path

from celestia.shared.files.repositories.file_runtime_shims_repository import FileRuntimeShimsRepository

ROOT = Path("/home/.celestia/acme-shop/runtime/b7e2c9d0")
APPS = ROOT / "celestia" / "apps"


def _shims(tmp_path):
    return FileRuntimeShimsRepository(tmp_path / "bin", tmp_path / "guard-bin", "/usr/local/bin/uv")


def test_should_point_the_four_commands_at_one_runtime_when_the_shims_install(tmp_path):
    # Arrange
    target = _shims(tmp_path)

    # Act
    target.install(ROOT)

    # Assert
    bin_folder = tmp_path / "bin"
    expected = {
        "celestia": APPS / "cli_app.py",
        "celestia-statusline": APPS / "statusline_app.py",
        "celestia-hook": APPS / "hook_app.py",
    }
    for name, app in expected.items():
        text = (bin_folder / name).read_text()
        assert text.startswith("#!/bin/sh\nexec /usr/local/bin/uv run --no-project ")
        assert str(app) in text
        assert stat.S_IMODE((bin_folder / name).stat().st_mode) == 0o755
    guard = (tmp_path / "guard-bin" / "celestia-guard").read_text()
    assert str(APPS / "hook_app.py") in guard
    assert guard.endswith(" guard-session-start\n")


def test_should_replace_the_paths_when_another_runtime_installs(tmp_path):
    # Arrange
    target = _shims(tmp_path)
    target.install(ROOT)

    # Act
    target.install(Path("/home/.celestia/acme-shop/runtime/ffffffff"))

    # Assert
    text = (tmp_path / "bin" / "celestia").read_text()
    assert "/runtime/ffffffff/celestia/apps/cli_app.py" in text
    assert "/runtime/b7e2c9d0/" not in text
