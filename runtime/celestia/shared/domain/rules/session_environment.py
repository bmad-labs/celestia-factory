import re
from collections.abc import Mapping
from pathlib import Path

from celestia.shared.domain.enums.role import Role

# A name that looks like a secret never leaves the User's login shell for an Agent (AD-15).
SECRET_NAME = re.compile(
    r"TOKEN|SECRET|PASSW|PASSPHRASE|CREDENTIAL|PRIVATE|API_?KEY|ACCESS_?KEY|AUTH", re.IGNORECASE
)
# Shell, terminal and tmux state of the capturing shell; the Agent window sets its own.
SHELL_STATE_NAMES = frozenset(
    {
        "PWD",
        "OLDPWD",
        "SHLVL",
        "_",
        "TMUX",
        "TMUX_PANE",
        "TERM",
        "TERM_PROGRAM",
        "TERM_PROGRAM_VERSION",
        "COLORTERM",
    }
)


def session_environment(login: Mapping[str, str], home: Path, agent_id: str, role: Role) -> dict[str, str]:
    """The env of an Agent window: the User's login env without secret-looking names, then the Factory's
    own variables, the same on start and resume (configuration.md, Environment variables)."""
    kept = {
        name: value
        for name, value in login.items()
        if name not in SHELL_STATE_NAMES and not SECRET_NAME.search(name)
    }
    login_path = kept.get("PATH", "")
    return {
        **kept,
        "CLAUDE_CONFIG_DIR": str(home / "claude"),
        "CLAUDE_CODE_RETRY_WATCHDOG": "1",
        "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "0",
        "DISABLE_UPDATES": "1",
        "DISABLE_AUTOUPDATER": "1",
        "FACTORY_AGENT_ID": agent_id,
        "FACTORY_ROLE": str(role),
        "FACTORY_HOME": str(home),
        "GH_CONFIG_DIR": str(home / "gh"),
        "PATH": f"{home / 'bin'}:{login_path}" if login_path else str(home / "bin"),
    }
