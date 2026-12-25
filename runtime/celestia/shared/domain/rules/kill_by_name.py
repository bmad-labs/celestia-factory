"""A stop by name reaches every process of the Mac that matches, not only the session's own."""

from celestia.shared.domain.rules.gh_write_command import program_calls

# On macOS, `pkill -f "<pattern>" -u "$USER"` reads `-u` and the user name as two more patterns, and the
# user name is in the path of every Factory process: one such line ended the runner and six sessions.
KILL_BY_NAME = frozenset({"pkill", "killall"})


def kills_by_name(command: str) -> bool:
    """True when any command of the line runs `pkill` or `killall`; `kill <pid>` stays free.

    The parser is slow on a long quoted text, so a line that holds neither word is never parsed.
    """
    if not any(name in command for name in KILL_BY_NAME):
        return False
    return any(call[0].rsplit("/", 1)[-1] in KILL_BY_NAME for call in program_calls(command))
