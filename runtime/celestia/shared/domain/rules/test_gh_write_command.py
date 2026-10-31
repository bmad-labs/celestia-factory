import pytest

from celestia.shared.domain.rules.gh_write_command import is_gh_write


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("gh pr merge 42 --squash", True),
        ("gh pr create --title x --body y", True),
        ("gh pr comment 42 --body ok", True),
        ("gh pr close 42", True),
        ("gh issue create --title x", True),
        ("gh issue comment 7 --body ok", True),
        ("gh release create v1", True),
        ("gh repo edit --description x", True),
        ("gh label create bug", True),
        ("gh workflow run ci.yml", True),
        ("gh secret set FOO", True),
        ("cd src && gh pr merge 42", True),
        ("cd x&&gh pr merge 42", True),
        ("gh pr view 42 && gh pr merge 43", True),
        ("gh pr view 42 ; gh issue close 7", True),
        ("sudo gh pr merge 42", True),
        ("sudo -E gh pr merge 42", True),
        ("env gh pr merge 42", True),
        ("nohup gh pr merge 42", True),
        ("GH_TOKEN=abc gh pr merge 42", True),
        ("GH_TOKEN=abc sudo -E gh pr merge 42", True),
        ("/opt/homebrew/bin/gh pr merge 42", True),
        ("gh -R acme/shop pr merge 42", True),
        ("gh api -X POST repos/o/r/issues", True),
        ("gh api --method POST repos/o/r/issues", True),
        ("gh api --method=POST repos/o/r/issues", True),
        ("gh api -XPOST repos/o/r/issues", True),
        ("gh api -X delete repos/o/r/issues/1", True),
        ("gh pr view 42", False),
        ("gh pr list", False),
        ("gh pr checks 42", False),
        ("gh pr diff 42", False),
        ("gh issue list", False),
        ("gh issue view 7", False),
        ("gh release view v1", False),
        ("gh repo view", False),
        ("gh repo clone acme/shop", False),
        ("gh label list", False),
        ("gh workflow list", False),
        ("gh api repos/o/r/issues", False),
        ("gh api -X GET repos/o/r/issues", False),
        ("gh api --method=GET repos/o/r/issues", False),
        ("git commit -m 'explain gh pr merge'", False),
        ("git commit -m 'fix; gh pr merge'", False),
        ("echo gh pr merge", False),
        ("git status", False),
        ("cat .ai-aftifacts/planning-artifacts/holdouts/HS-07.md", False),
        ("", False),
    ],
)
def test_should_answer_whether_the_command_writes_to_github_when_it_is_read(command, expected):
    # Arrange
    text = command

    # Act
    result = is_gh_write(text)

    # Assert
    assert result is expected


@pytest.mark.parametrize("command", ['gh pr merge "unclosed', "gh $(echo pr) merge 'x"])
def test_should_deny_when_the_shell_cannot_read_the_command(command):
    # Arrange
    text = command

    # Act
    result = is_gh_write(text)

    # Assert
    assert result is True


def test_should_deny_a_group_whose_subcommand_is_new_when_the_table_does_not_list_it():
    # Arrange
    command = "gh pr someday-new-write"

    # Act
    result = is_gh_write(command)

    # Assert
    assert result is True


def test_should_allow_a_group_alone_when_the_command_prints_its_help():
    # Arrange
    command = "gh pr"

    # Act
    result = is_gh_write(command)

    # Assert
    assert result is False
