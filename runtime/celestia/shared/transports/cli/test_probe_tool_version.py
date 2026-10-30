from celestia.shared.transports.cli.install_check import probe_tool_version


def _write_script(path, body):
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


def test_should_read_version_with_tool_flag_and_mark_silent_tools_when_probing(tmp_path, monkeypatch):
    # Arrange
    _write_script(tmp_path / "tmux", 'if [ "$1" = "-V" ]; then echo "tmux 3.6b"; else exit 1; fi')
    _write_script(tmp_path / "gh", "exit 1")
    monkeypatch.setenv("PATH", str(tmp_path))
    target = probe_tool_version

    # Act
    tmux_output = target("tmux")
    uv_output = target("uv")
    gh_output = target("gh")

    # Assert
    assert "3.6b" in tmux_output
    assert uv_output is None
    assert gh_output == ""
