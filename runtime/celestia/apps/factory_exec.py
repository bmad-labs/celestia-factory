"""`factory-exec <session-id> <env-file> -- <command…>`: start the session's `claude` with its environment
and hold the session's lock for the life of that process (AD-1).

The environment comes in a private file, read and deleted first, so no value shows in `ps`. Of the window's
own environment only the names of the terminal stay, such as tmux's `TERM`, because the rest is in the file
already or `session_environment` removed it, as it does with `SSH_AUTH_SOCK`. The lock lives under the file's
`$FACTORY_HOME/registry/locks/`. The script replaces itself with the command, so the tmux pane pid is
the `claude` pid that caller binding looks for. Standard library only.
"""

import fcntl
import json
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

# Run as a script, Python puts only apps/ on sys.path; the package root is two levels up.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from celestia.shared.domain.types.factory_home import FactoryHome

SESSION_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
USAGE = "usage: factory-exec <session-id> <env-file> -- <command…>"
TERMINAL_NAMES = ("TERM", "TERM_PROGRAM", "TERM_PROGRAM_VERSION", "COLORTERM", "TMUX", "TMUX_PANE")
EXIT_INVALID = 2
EXIT_REFUSED = 3

type Execve = Callable[[str, list[str], Mapping[str, str]], object]


def main(argv: Sequence[str], own: Mapping[str, str] = os.environ, execve: Execve = os.execve) -> int:
    if len(argv) < 4 or argv[2] != "--" or not SESSION_ID.fullmatch(argv[0]):
        return _fail(USAGE, EXIT_INVALID)
    session_id, env_file, command = argv[0], Path(argv[1]), list(argv[3:])
    try:
        environment = json.loads(env_file.read_text(encoding="utf-8"))
        env_file.unlink()
    except (OSError, ValueError) as error:
        return _fail(f"factory-exec: cannot read {env_file}: {error}", EXIT_INVALID)
    if not isinstance(environment, dict) or "FACTORY_HOME" not in environment:
        return _fail(f"factory-exec: {env_file} holds no FACTORY_HOME", EXIT_INVALID)
    lock = FactoryHome(Path(environment["FACTORY_HOME"])).session_lock(session_id)
    lock.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(lock, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(descriptor)
        return _fail(f"CF602 a live process already holds session {session_id}", EXIT_REFUSED)
    # The lock belongs to the open descriptor, which the command inherits across exec.
    os.set_inheritable(descriptor, True)
    terminal = {name: own[name] for name in TERMINAL_NAMES if name in own}
    try:
        execve(command[0], command, {**terminal, **environment})
    except OSError as error:
        return _fail(f"factory-exec: cannot run {command[0]}: {error}", EXIT_INVALID)
    return 0


def _fail(message: str, exit_code: int) -> int:
    print(message, file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
