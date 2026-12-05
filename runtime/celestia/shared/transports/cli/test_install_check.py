import shutil
from pathlib import Path

import pytest

from celestia.shared.domain.rules.tool_check import check_tool
from celestia.shared.files.repositories.skill_file_repository import FileSkillRepository
from celestia.shared.transports.cli import install_check
from celestia.shared.transports.cli.install_check import (
    check_claude_install,
    claude_requirement,
    run_install_check,
)

TOOLS = Path("/Users/u/.celestia/tools/claude")
PIN = "2.1.308"
ALL_PRESENT = {
    "uv": "uv 0.11.21 (Homebrew 2026-06-11 aarch64-apple-darwin)",
    "tmux": "tmux 3.6b",
    "git": "git version 2.54.0",
    "gh": "gh version 2.103.0 (2026-10-21)",
}


class FakeInstall:
    def __init__(self, pins=()):
        self.pins = set(pins)

    def installed(self, pin):
        return pin in self.pins


def _fake_probe(outputs):
    return lambda name: outputs.get(name)


def _passed_claude(installed=True):
    requirement = claude_requirement(TOOLS, PIN)
    return lambda: check_claude_install(requirement, FakeInstall({PIN} if installed else ()), PIN)


def test_should_print_one_line_per_tool_and_exit_zero_when_all_tools_pass():
    # Arrange
    probe = _fake_probe(ALL_PRESENT)
    target = run_install_check

    # Act
    response, summary = target(probe, _passed_claude(), tools_only=True)

    # Assert
    assert response.exit_code == 0
    assert response.to_dict()["code"] == "CF000"
    assert response.to_dict()["data"]["tools"][1] == {
        "name": "tmux",
        "found_version": "3.6b",
        "minimum_version": "3.6b",
    }
    assert summary.splitlines() == [
        "uv: found 0.11.21, minimum 0.11, ok",
        "tmux: found 3.6b, minimum 3.6b, ok",
        "git: found 2.54.0, minimum any, ok",
        "gh: found 2.103.0, minimum 2.103, ok",
        f"claude ({TOOLS / PIN / 'claude'}): found 2.1.308, minimum any, ok",
        "All 5 tools pass.",
    ]


@pytest.mark.parametrize(
    ("name", "output", "expected_line", "expected_message_part"),
    [
        (
            "tmux",
            None,
            "tmux: missing, minimum 3.6b. Install: brew install tmux",
            "tmux missing (minimum 3.6b); run `brew install tmux`",
        ),
        (
            "uv",
            "uv 0.10.9",
            "uv: found 0.10.9, minimum 0.11, too old. Install: brew install uv",
            "uv found 0.10.9 (minimum 0.11); run `brew install uv`",
        ),
        (
            "tmux",
            "tmux 3.6a",
            "tmux: found 3.6a, minimum 3.6b, too old. Install: brew install tmux",
            "tmux found 3.6a (minimum 3.6b); run `brew install tmux`",
        ),
        (
            "uv",
            "",
            "uv: found, version unreadable, minimum 0.11. Install: brew install uv",
            "uv found, version unreadable (minimum 0.11); run `brew install uv`",
        ),
    ],
)
def test_should_name_tool_and_fail_with_cf607_when_tool_is_missing_or_too_old(
    name, output, expected_line, expected_message_part
):
    # Arrange
    probe = _fake_probe(ALL_PRESENT | {name: output})
    target = run_install_check

    # Act
    response, summary = target(probe, _passed_claude(), tools_only=True)

    # Assert
    result = response.to_dict()
    assert response.exit_code == 3
    assert result["status"] == "refused"
    assert result["code"] == "CF607"
    assert "data" not in result
    assert expected_message_part in result["message"]
    assert expected_line in summary.splitlines()


def test_should_refuse_with_cf607_naming_the_factory_path_when_the_pinned_install_is_absent():
    # Arrange
    probe = _fake_probe(ALL_PRESENT)
    target = run_install_check
    line = (
        f"claude ({TOOLS / PIN / 'claude'}): missing, minimum any. Install: run `celestia start`: "
        "it installs the pinned Claude Code there"
    )

    # Act
    response, summary = target(probe, _passed_claude(installed=False), tools_only=True)

    # Assert
    assert response.exit_code == 3
    assert response.to_dict()["code"] == "CF607"
    assert line in summary.splitlines()
    assert f"claude ({TOOLS / PIN / 'claude'}): missing" in summary


def test_should_never_pass_on_the_users_claude_when_the_factory_install_is_a_symlink():
    # Arrange
    requirement = claude_requirement(TOOLS, PIN)
    target = check_claude_install

    # Act
    result = target(requirement, FakeInstall(), PIN)

    # Assert
    assert result.passed is False
    assert result.found is False


def test_should_pass_when_the_factory_install_answers_the_pin():
    # Arrange
    requirement = claude_requirement(TOOLS, PIN)
    target = check_claude_install

    # Act
    result = target(requirement, FakeInstall({PIN}), PIN)

    # Assert
    assert result.passed is True
    assert str(result.found_version) == PIN


def test_should_judge_a_missing_tool_as_found_when_the_probe_is_none():
    # Arrange
    requirement = claude_requirement(TOOLS, PIN)

    # Act
    result = check_tool(requirement, None)

    # Assert
    assert result.found is False
    assert result.passed is False


def _role_skill(product: Path, role: str, requires: str | None) -> None:
    folder = product / ".claude" / "skills" / role
    folder.mkdir(parents=True)
    line = "" if requires is None else f"requires-skills: {requires}\n"
    (folder / "SKILL.md").write_text(f"---\nname: {role}\n{line}---\n", encoding="utf-8")


def _skill(product: Path, name: str) -> None:
    folder = product / ".claude" / "skills" / name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: a test skill\n---\n", encoding="utf-8")


def test_should_refuse_naming_the_missing_skill_the_product_path_and_the_bmad_command_when_a_role_skill_names_an_absent_skill(
    tmp_path,
):
    # Arrange
    _role_skill(tmp_path, "factory-dev", "bmad-build-auto (fallback bmad-build)")
    target = run_install_check

    # Act
    response, summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)

    # Assert
    result = response.to_dict()
    assert response.exit_code == 3
    assert result["status"] == "refused"
    assert result["code"] == "CF614"
    assert str(tmp_path) in result["message"]
    assert "bmad-build-auto" in result["message"]
    assert "bmad-build" in result["message"]
    assert "npx bmad-method@6.12.4 install" in result["message"]
    assert f"run `npx bmad-method@6.12.4 install` in {tmp_path}" in result["message"]
    assert "\n" not in result["message"]
    assert str(tmp_path) in summary


def test_should_spawn_only_the_tool_probes_when_a_skill_is_missing(tmp_path):
    # Arrange
    _role_skill(tmp_path, "factory-dev", "bmad-build-auto (fallback bmad-build)")
    probed = []

    def probe(name):
        probed.append(name)
        return ALL_PRESENT.get(name)

    target = run_install_check

    # Act
    target(probe, _passed_claude(), FileSkillRepository(), tmp_path)

    # Assert
    assert probed == ["uv", "tmux", "git", "gh"]


def test_should_print_one_line_per_skill_group_when_every_named_skill_exists(tmp_path):
    # Arrange
    _role_skill(tmp_path, "factory-dev", "bmad-build-auto (fallback bmad-build)")
    _role_skill(tmp_path, "factory-po", "bmad-spec")
    _skill(tmp_path, "bmad-build")
    _skill(tmp_path, "bmad-spec")
    target = run_install_check

    # Act
    response, summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)

    # Assert
    assert response.exit_code == 0
    assert [line for line in summary.splitlines() if line.startswith("factory-")] == [
        "factory-dev: bmad-build-auto (fallback bmad-build) ok",
        "factory-po: bmad-spec ok",
    ]
    assert "All 5 tools and 2 skills pass." in summary


def test_should_refuse_naming_the_product_when_the_product_has_no_role_skill(tmp_path):
    # Arrange
    target = run_install_check

    # Act
    response, summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)

    # Assert
    assert response.exit_code == 3
    assert response.to_dict()["code"] == "CF614"
    assert str(tmp_path) in response.to_dict()["message"]
    assert "factory-*" in summary


def test_should_check_tools_only_when_the_installer_asks_and_the_product_has_no_skill(tmp_path):
    # Arrange
    target = run_install_check

    # Act
    response, summary = target(
        _fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path, tools_only=True
    )

    # Assert
    assert response.exit_code == 0
    assert summary.splitlines()[-1] == "All 5 tools pass."


def test_should_refuse_a_full_check_with_no_product_when_the_repository_is_given():
    # Arrange
    target = run_install_check

    # Act
    act = lambda: target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository())

    # Assert
    with pytest.raises(ValueError) as raised:
        act()
    assert "tools_only" in str(raised.value)


def test_should_refuse_a_role_skill_with_no_frontmatter_when_the_product_is_read(tmp_path):
    # Arrange
    folder = tmp_path / ".claude" / "skills" / "factory-dev"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text("# Dev Agent\n", encoding="utf-8")
    target = run_install_check

    # Act
    response, summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)

    # Assert
    assert response.exit_code == 3
    assert response.to_dict()["code"] == "CF614"
    assert "no readable frontmatter" in summary


def test_should_refuse_a_product_whose_role_skills_declare_nothing_when_the_product_is_read(tmp_path):
    # Arrange
    _role_skill(tmp_path, "factory-dev", None)
    target = run_install_check

    # Act
    response, summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)

    # Assert
    assert response.exit_code == 3
    assert response.to_dict()["code"] == "CF614"
    assert "npx celestia-factory install" in response.to_dict()["message"]
    assert "requires-skills" in summary


def test_should_refuse_when_the_users_home_holds_the_skill_and_the_product_does_not(tmp_path, monkeypatch):
    # Arrange
    home = tmp_path / "home"
    _skill(home, "bmad-spec")
    monkeypatch.setenv("HOME", str(home))
    _role_skill(tmp_path, "factory-po", "bmad-spec")
    target = run_install_check

    # Act
    response, _summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)

    # Assert
    assert response.exit_code == 3
    assert response.to_dict()["code"] == "CF614"
    assert "bmad-spec" in response.to_dict()["message"]


def test_should_refuse_a_skill_file_with_no_description_when_the_product_is_read(tmp_path):
    # Arrange
    _role_skill(tmp_path, "factory-po", "bmad-spec")
    folder = tmp_path / ".claude" / "skills" / "bmad-spec"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text("---\nname: bmad-spec\n---\n", encoding="utf-8")
    target = run_install_check

    # Act
    response, _summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)

    # Assert
    assert response.exit_code == 3
    assert response.to_dict()["code"] == "CF614"
    assert "bmad-spec" in response.to_dict()["message"]


def test_should_refuse_a_skill_folder_whose_name_differs_when_the_product_is_read(tmp_path):
    # Arrange
    _role_skill(tmp_path, "factory-po", "bmad-spec")
    folder = tmp_path / ".claude" / "skills" / "bmad-spec"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(
        "---\nname: bmad-other\ndescription: a test skill\n---\n", encoding="utf-8"
    )
    target = run_install_check

    # Act
    response, _summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)

    # Assert
    assert response.exit_code == 3
    assert response.to_dict()["code"] == "CF614"
    assert "bmad-spec" in response.to_dict()["message"]


def test_should_refuse_the_product_the_installer_leaves_when_bmad_is_absent(tmp_path):
    # Arrange
    package = Path(__file__).resolve().parents[5] / "skills"
    shutil.copytree(package, tmp_path / ".claude" / "skills")
    target = run_install_check

    # Act
    response, _summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)
    tools_only, _ = target(
        _fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path, tools_only=True
    )

    # Assert
    assert response.exit_code == 3
    assert response.to_dict()["code"] == "CF614"
    assert "npx bmad-method@6.12.4 install" in response.to_dict()["message"]
    assert tools_only.exit_code == 0


def test_should_refuse_when_a_role_skill_file_cannot_be_read(tmp_path):
    # Arrange
    folder = tmp_path / ".claude" / "skills" / "factory-dev"
    (folder / "SKILL.md").mkdir(parents=True)
    target = run_install_check

    # Act
    response, summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)

    # Assert
    assert response.exit_code == 3
    assert response.to_dict()["code"] == "CF614"
    assert "do not read" in summary


def test_should_run_no_installer_when_a_skill_is_missing(tmp_path, monkeypatch):
    # Arrange
    _role_skill(tmp_path, "factory-dev", "bmad-build-auto (fallback bmad-build)")
    spawned = []
    monkeypatch.setattr(install_check.subprocess, "run", lambda *args, **kwargs: spawned.append(args))
    monkeypatch.setattr(install_check.shutil, "which", lambda name: None)
    target = run_install_check

    # Act
    target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)

    # Assert
    assert spawned == []
