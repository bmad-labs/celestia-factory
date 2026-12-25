import pytest

from celestia.shared.domain.rules.whole_disk_search import searches_whole_disk

HOME = "/Users/u"
WORKTREE = "/Users/u/.celestia/acme-shop/work/architect"


@pytest.mark.parametrize(
    "command",
    [
        # The three searches that one product's Agents ran, in two command lines.
        "find / -type d -path '*node_modules/rp2040js' -not -path '/System/*' 2>/dev/null | head",
        "find / -name '*b1*.bin' -path '*rp2040*' -not -path '/System/*' 2>/dev/null | head",
        "ls $HOME; find / -maxdepth 7 -path '*claude*' -name '*2.1.308*' 2>/dev/null",
        "find ~ -name x",
        "find ~/ -name x",
        'find "$HOME" -name x',
        "find ${HOME}/ -name x",
        "find /Users -name x",
        "find /Users/u -name x",
        "find /users/U -name x",
        "find //Users//u/. -name x",
        "find ~/projects/.. -name x",
        "find -L -x / -name x",
        "find src / -name x",
        "find /* -name x",
        "find ~/* -name x",
        "find ~/Library -name x",
        "find ~/Library/Containers -name x",
        "find '/Users/u/Library/Group Containers' -name x",
        "find /System/Volumes/Data -name x",
        "find /System/Volumes/Data/Users/u -name x",
        "/usr/bin/find / -name x",
        "sudo find / -name x",
        "timeout 60 find / -name x",
        "nice -n 5 find / -name x",
        "command find / -name x",
        "git status && find / -name x",
        "P=$(find / -name x | head -1); echo $P",
        "bash -c 'find / -name x'",
        "cd ~ && find . -name x",
        "cd / && find -name x",
        "cd && rg needle",
        "cd ~/projects; cd ..; du -sh",
        "grep -rn needle /",
        "grep -Rl needle ~",
        "grep --recursive needle ~",
        "grep -r -e needle ~",
        "grep -r -f patterns.txt ~",
        "rg needle ~",
        "rg --files ~",
        "fd needle /",
        "ls -laR ~",
        "du -sh ~",
        "du -d 1 ~",
        "tree -L 3 ~",
        "cd ~ && rg needle 2>/dev/null",
        "cd / && grep -rn needle 2>&1 | head",
        "cd ~ && du -sh > /tmp/out.txt",
        "find 2>/dev/null / -name x",
        "find ~/Library/Containers/* -name x",
        "du -sh ~/Library/Containers/com.example.app",
        "find ~/Pictures -name x",
        "grep -rne needle ~",
        "rg -A 3 needle ~",
        "rg --glob '*.md' needle ~",
        "if find / -name x; then echo; fi",
        "(ls); find / -name x",
        "find / -name x &> out.txt",
        "caffeinate find / -name x",
        "pushd / && find . -name x",
    ],
)
def test_should_answer_true_when_the_line_searches_the_whole_mac_or_home(command):
    # Arrange
    target = searches_whole_disk

    # Act
    found = target(command, HOME, WORKTREE)

    # Assert
    assert found is True


@pytest.mark.parametrize(
    "command",
    [
        "find . -name x",
        "find -name x",
        "find src tests -not -path '/System/*' -name x",
        "find . -path '/*' -name x",
        "find ~/.celestia -maxdepth 9 -type d -name rp2040js",
        "find ~/.platformio/packages -name '*.bin'",
        "find ~/.cel* -name x",
        "find ~/Library/LaunchAgents -name '*.plist'",
        "find /opt/homebrew -name x",
        "find /tmp/* -name x",
        "find /private/tmp -name x",
        "find / -maxdepth 1",
        "find ~ -maxdepth 1 -name '.claude*'",
        "fd --max-depth=1 needle ~",
        "tree -L 1 ~",
        "ls /",
        "ls -la ~",
        "ls -la ~/Library/LaunchAgents",
        "grep needle ~/.zshrc",
        "grep -r / src",
        "grep -rn needle src",
        "rg / src",
        "rg needle",
        "cd ~ && ls",
        "cd / && cd /tmp/x && find . -name x",
        "echo 'find / -name x'",
        "git log --grep 'find /'",
        "cat <<'EOF'\nfind / -name x\nEOF",
        "mdfind -name x",
        "rg -e / src",
        "rg -e '~' src",
        "grep -rn -A 3 / src",
        "rg -t py / src",
        "fd -e py / src",
        "tree -I / src",
        "tree -L1 ~",
        "fd -d1 needle ~",
        "cd ~ && ls; cd - && rg needle",
        "find ~/Library/ContainersOld -name x",
        "timeout 60",
        "cd",
        "",
    ],
)
def test_should_answer_false_when_the_line_names_a_folder_or_does_not_search(command):
    # Arrange
    target = searches_whole_disk

    # Act
    found = target(command, HOME, WORKTREE)

    # Assert
    assert found is False
