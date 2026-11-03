import json
import stat
from pathlib import Path

import pytest

from celestia.shared.domain.enums.role import Role
from celestia.shared.files.repositories.file_settings_repository import FileSettingsRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


def test_should_read_the_role_template_when_it_exists(tmp_path):
    # Arrange
    (tmp_path / "po.json").write_text('{"a": "{{home}}"}')
    target = FileSettingsRepository(tmp_path, tmp_path / "out")

    # Act
    result = target.template(Role.PO)

    # Assert
    assert result == '{"a": "{{home}}"}'


def test_should_refuse_with_cf608_naming_the_file_when_the_role_template_is_missing(tmp_path):
    # Arrange
    target = FileSettingsRepository(tmp_path, tmp_path / "out")

    # Act
    act = lambda: target.template(Role.ARCHITECT)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert (raised.value.error_code, raised.value.message) == (
        ErrorCode.CONFIG_INVALID,
        "settings/architect.json is missing",
    )


def test_should_write_the_agent_file_with_mode_0600_and_return_its_path_when_settings_are_written(tmp_path):
    # Arrange
    target = FileSettingsRepository(tmp_path, tmp_path / "out")

    # Act
    result = target.write("po", {"env": {"FACTORY_SETTINGS_MARKER": "n-1"}})

    # Assert
    assert result == tmp_path / "out" / "po.json"
    assert json.loads(result.read_text()) == {"env": {"FACTORY_SETTINGS_MARKER": "n-1"}}
    assert stat.S_IMODE(result.stat().st_mode) == 0o600


@pytest.mark.parametrize("role", [Role.VALIDATOR, Role.DEV])
def test_should_find_the_lab_role_template_when_the_runtime_templates_are_read(role):
    # Arrange
    templates = Path(__file__).resolve().parents[4] / "settings"
    target = FileSettingsRepository(templates, templates)

    # Act
    result = json.loads(target.template(role))

    # Assert
    assert result["env"]["FACTORY_ROLE"] == "{{role}}"
    assert result["permissions"]["defaultMode"] != "bypassPermissions"
