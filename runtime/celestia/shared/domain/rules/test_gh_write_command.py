import pytest

from celestia.shared.domain.rules import gh_write_command
from celestia.shared.domain.rules.gh_write_command import GhCommand, gh_command, program_calls


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("gh pr merge 42 --squash", GhCommand.WRITE),
        ("gh pr create --title x --body y", GhCommand.WRITE),
        ("gh pr comment 42 --body ok", GhCommand.WRITE),
        ("gh pr close 42", GhCommand.WRITE),
        ("gh issue create --title x", GhCommand.WRITE),
        ("gh issue comment 7 --body ok", GhCommand.WRITE),
        ("gh release create v1", GhCommand.WRITE),
        ("gh repo edit --description x", GhCommand.WRITE),
        ("gh label create bug", GhCommand.WRITE),
        ("gh workflow run ci.yml", GhCommand.WRITE),
        ("gh secret set FOO", GhCommand.WRITE),
        ("gh run cancel 12", GhCommand.WRITE),
        ("cd src && gh pr merge 42", GhCommand.WRITE),
        ("cd x&&gh pr merge 42", GhCommand.WRITE),
        ("gh pr view 42 && gh pr merge 43", GhCommand.WRITE),
        ("gh pr view 42 ; gh issue close 7", GhCommand.WRITE),
        ("sudo gh pr merge 42", GhCommand.WRITE),
        ("sudo -E gh pr merge 42", GhCommand.WRITE),
        ("env gh pr merge 42", GhCommand.WRITE),
        ("nohup gh pr merge 42", GhCommand.WRITE),
        ("GH_TOKEN=abc gh pr merge 42", GhCommand.WRITE),
        ("GH_TOKEN=abc sudo -E gh pr merge 42", GhCommand.WRITE),
        ("/opt/homebrew/bin/gh pr merge 42", GhCommand.WRITE),
        ("gh -R acme/shop pr merge 42", GhCommand.WRITE),
        ("gh api -X POST repos/o/r/issues", GhCommand.WRITE),
        ("gh api --method POST repos/o/r/issues", GhCommand.WRITE),
        ("gh api --method=POST repos/o/r/issues", GhCommand.WRITE),
        ("gh api -XPOST repos/o/r/issues", GhCommand.WRITE),
        ("gh api -X delete repos/o/r/issues/1", GhCommand.WRITE),
        ("gh api repos/o/r/issues -f title=x", GhCommand.WRITE),
        ("gh api repos/o/r/issues -ftitle=x", GhCommand.WRITE),
        ("gh api repos/o/r/issues -F number=1", GhCommand.WRITE),
        ("gh api repos/o/r/issues --field title=x", GhCommand.WRITE),
        ("gh api repos/o/r/issues --raw-field=title=x", GhCommand.WRITE),
        ("gh api repos/o/r/issues --input body.json", GhCommand.WRITE),
        ("gh api -iX PUT repos/o/r/issues/1/lock", GhCommand.WRITE),
        ("gh api -X GET repos/o/r/issues -X POST", GhCommand.WRITE),
        ("gh pr view 42", GhCommand.READ),
        ("gh pr list", GhCommand.READ),
        ("gh pr checks 42", GhCommand.READ),
        ("gh pr diff 42", GhCommand.READ),
        ("gh issue list", GhCommand.READ),
        ("gh issue view 7", GhCommand.READ),
        ("gh release view v1", GhCommand.READ),
        ("gh repo view", GhCommand.READ),
        ("gh repo clone acme/shop", GhCommand.READ),
        ("gh label list", GhCommand.READ),
        ("gh workflow list", GhCommand.READ),
        ("gh run list", GhCommand.READ),
        ("gh run view 12", GhCommand.READ),
        ("git status\ngh pr merge 42", GhCommand.WRITE),
        ("gh pr view 42\ngh pr merge 43", GhCommand.WRITE),
        ("gh pr \\\n merge 42", GhCommand.WRITE),
        ('git commit -m "subject\n\nbody"', GhCommand.READ),
        ('git commit -m "subject\n\nbody"\ngh pr merge 42', GhCommand.WRITE),
        ("cat <<EOF\nx\nEOF\ngh pr merge 42", GhCommand.WRITE),
        ('echo "a <<EOF"', GhCommand.READ),
        ("git commit -m 'prose <<EOF here'", GhCommand.READ),
        ('grep -n "<<EOF" design.md', GhCommand.READ),
        ('python3 -c "print(1<<2)"', GhCommand.READ),
        ('grep x <<<"$y"', GhCommand.READ),
        ("echo $((1<<3))", GhCommand.READ),
        ("echo $(( 1 << 3 ))", GhCommand.READ),
        ("celestia wiki write << EOF\nThe User's board is missing.\nEOF", GhCommand.READ),
        ('celestia wiki write << "MD"\nThe User\'s board is missing.\nMD', GhCommand.READ),
        ('grep -c "gh pr merge" log', GhCommand.READ),
        ("zsh -c 'gh pr merge 42'", GhCommand.WRITE),
        ("dash -c 'gh pr merge 42'", GhCommand.WRITE),
        ("bash -o pipefail -c 'gh pr merge 42'", GhCommand.WRITE),
        ("sh -lc 'gh pr merge 42'", GhCommand.WRITE),
        ("sh -c'gh pr merge 42'", GhCommand.WRITE),
        ("grep -F '<<' a\ngh pr merge 42\na", GhCommand.WRITE),
        ('grep -F "<<" a\ngh pr merge 42\na', GhCommand.WRITE),
        ("grep -n '<<' design.md", GhCommand.READ),
        ("echo '<<'", GhCommand.READ),
        ("echo $[1<<2]\ngh pr merge 42\n2]", GhCommand.WRITE),
        ("echo ${x:-<<EOF}\ngh pr merge 42\nEOF", GhCommand.WRITE),
        ("echo a \\<\\< b\ngh pr merge 42\nb", GhCommand.WRITE),
        ("echo done \\\\\ngh pr merge 42", GhCommand.WRITE),
        ('echo "((" ; cat <<EOF\nThe User\'s board is missing.\nEOF', GhCommand.READ),
        ('echo "$((1))" ; cat <<EOF\nIt\'s prose.\nEOF', GhCommand.READ),
        ("cat <<'-EOF'\nx\n-EOF", GhCommand.READ),
        ("bash -C -c 'gh pr merge 42'", GhCommand.WRITE),
        ("dash -C -c 'gh pr merge 42'", GhCommand.WRITE),
        ("zsh -C -c 'gh pr merge 42'", GhCommand.WRITE),
        ("zsh -O -c 'gh pr merge 42'", GhCommand.WRITE),
        ("ksh -o -c 'gh pr merge 42'", GhCommand.WRITE),
        ("bash -O extglob -c 'gh pr merge 42'", GhCommand.WRITE),
        ("ksh -c 'gh pr merge 42'", GhCommand.WRITE),
        ("sh -ce 'gh pr merge 42'", GhCommand.WRITE),
        ("sh -cl 'gh pr merge 42'", GhCommand.WRITE),
        ("gh api repos/o/r/issues", GhCommand.READ),
        ("gh api -X GET repos/o/r/issues", GhCommand.READ),
        ("gh api --method=GET repos/o/r/issues", GhCommand.READ),
        ("gh api -X GET search/issues -f q=login", GhCommand.READ),
        ("gh api -i repos/o/r/issues", GhCommand.READ),
        ("gh api repos/o/r/issues --jq .[].title", GhCommand.READ),
        ("git commit -m 'explain gh pr merge'", GhCommand.READ),
        ("git commit -m 'fix; gh pr merge'", GhCommand.READ),
        ("echo gh pr merge", GhCommand.READ),
        ("git status", GhCommand.READ),
        ("cat .ai-aftifacts/planning-artifacts/holdouts/HS-07.md", GhCommand.READ),
        ("", GhCommand.READ),
    ],
)
def test_should_answer_the_command_verdict_when_the_line_is_read(command, expected):
    # Arrange
    text = command

    # Act
    result = gh_command(text)

    # Assert
    assert result is expected


def test_should_allow_a_wiki_write_with_a_heredoc_body_when_the_body_holds_an_apostrophe():
    # Arrange
    command = "celestia wiki write <<'MD'\nThe User's board is missing.\nMD"

    # Act
    result = gh_command(command)

    # Assert
    assert result is GhCommand.READ


def test_should_allow_the_write_when_its_heredoc_body_holds_a_gh_write():
    # Arrange
    command = "celestia wiki write <<'MD'\nThe run closed with gh pr merge 42.\nMD"

    # Act
    result = gh_command(command)

    # Assert
    assert result is GhCommand.READ


def test_should_allow_the_write_when_a_dash_heredoc_body_is_indented_with_tabs():
    # Arrange
    command = "celestia wiki write <<-EOF\n\tThe User's board is missing.\n\tEOF"

    # Act
    result = gh_command(command)

    # Assert
    assert result is GhCommand.READ


def test_should_deny_a_gh_write_when_it_runs_before_a_heredoc_body():
    # Arrange
    command = "gh pr merge 42 && celestia wiki write <<'MD'\nThe User's board.\nMD"

    # Act
    result = gh_command(command)

    # Assert
    assert result is GhCommand.WRITE


@pytest.mark.parametrize("command", ['gh pr merge "unclosed', "gh $(echo pr) merge 'x", "echo 'x"])
def test_should_answer_unparseable_when_a_quote_is_unclosed(command):
    # Arrange
    text = command

    # Act
    result = gh_command(text)

    # Assert
    assert result is GhCommand.UNPARSEABLE


def test_should_answer_unparseable_when_a_heredoc_has_no_closing_word():
    # Arrange
    command = "celestia wiki write <<'MD'\nThe User's board is missing.\n"

    # Act
    result = gh_command(command)

    # Assert
    assert result is GhCommand.UNPARSEABLE


@pytest.mark.parametrize("command", ["sh -c 'gh pr merge 42'", 'bash -c "gh pr merge 42"'])
def test_should_deny_a_gh_write_when_it_runs_inside_a_nested_shell(command):
    # Arrange
    text = command

    # Act
    result = gh_command(text)

    # Assert
    assert result is GhCommand.WRITE


def test_should_deny_a_group_whose_subcommand_is_new_when_the_table_does_not_list_it():
    # Arrange
    command = "gh pr someday-new-write"

    # Act
    result = gh_command(command)

    # Assert
    assert result is GhCommand.WRITE


def test_should_allow_a_group_alone_when_the_command_prints_its_help():
    # Arrange
    command = "gh pr"

    # Act
    result = gh_command(command)

    # Assert
    assert result is GhCommand.READ


@pytest.mark.parametrize(
    "command",
    [
        "if gh pr merge 42; then echo merged; fi",
        "while gh pr merge 42; do sleep 1; done",
        "(git status); gh pr merge 42",
        "(git status)&&gh pr merge 42",
        "gh api repos/o/r/issues/$((n)) -X POST",
        "gh api repos/o/r/issues/$((n + 1))/labels --method DELETE",
        "diff <(gh pr merge 42) out.txt",
    ],
)
def test_should_deny_the_write_when_an_operator_or_a_condition_stands_beside_it(command):
    # Arrange
    target = gh_command

    # Act
    result = target(command)

    # Assert
    assert result is GhCommand.WRITE


@pytest.mark.parametrize(
    ("command", "calls"),
    [
        ("A=1 sudo ls -l; (pwd)", [["ls", "-l"], ["pwd"]]),
        ("cat <<'EOF'\nfind /\nEOF", [["cat", "<<", "EOF"]]),
        ("sh -c 'ls; pwd'", [["sh", "-c", "ls; pwd"], ["ls"], ["pwd"]]),
        ("sh -c \"sh -c 'pwd'\"", [["sh", "-c", "sh -c 'pwd'"], ["sh", "-c", "pwd"]]),
        ("echo 'open", []),
    ],
)
def test_should_give_the_words_of_each_command_when_the_line_is_read(command, calls):
    # Arrange
    target = program_calls

    # Act
    result = list(target(command))

    # Assert
    assert result == calls


@pytest.mark.parametrize(
    ("end", "expected"),
    [("'; gh pr merge 1", GhCommand.WRITE), ("'; gh pr view 1", GhCommand.READ), ("", GhCommand.UNPARSEABLE)],
)
def test_should_parse_a_long_quoted_text_a_few_times_only(monkeypatch, end, expected):
    # Arrange
    calls = []
    lexer = gh_write_command._lexer
    monkeypatch.setattr(gh_write_command, "_lexer", lambda line: calls.append(line) or lexer(line))
    command = "echo 'start\n" + "one more line\n" * 500 + end

    # Act
    verdict = gh_command(command)

    # Assert
    assert verdict is expected
    assert len(calls) < 10
