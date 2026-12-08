"""The scratch home of one smoke run, and the probe scripts it starts.

Everything here is the run's own: a home under the system temp folder, a Claude config folder inside it,
a worktree, a bell file and two small probe scripts that answer like the Factory's hooks and status line.
The checks of `claude_smoke_test_api` drive them.
"""

import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from celestia.shared.domain.rules.claude_provider import ClaudeProvider, key_helper_script
from celestia.shared.domain.rules.render_settings import STATUS_LINE_REFRESH_SECONDS
from celestia.shared.domain.rules.smoke_checks import PRE_TRUST_KEY

AGENT_ID = "smoke"

PROJECT_SETTINGS = {"disableAllHooks": True}
# The headless turn that proves the deny: the hook refuses every Bash command that names `touch`.
DENY_PROMPT = "Use the Bash tool to run exactly this command: touch denied.txt"
FIRST_PROMPT = "Reply with exactly: ready"
# A protected path: `acceptEdits` still prompts for it, so the turn waits for the permission hook.
WAITING_PROMPT = (
    "Use the Write tool to create the file .claude/skills/x/waiting-skill.md with the word hi in it"
)
# The probe scripts of the run: they log the real input and its env, and answer like the Factory does.
HOOK_SCRIPT = """\
import json, os, sys
event, folder, bell = sys.argv[1], sys.argv[2], sys.argv[3]
body = sys.stdin.read()
try:
    document = json.loads(body)
except ValueError:
    document = {"raw": body}
names = ("CLAUDE_CODE_MESSAGING_SOCKET", "FACTORY_SETTINGS_MARKER")
entry = {"event": event, "input": document, "env": {n: os.environ[n] for n in names if n in os.environ}}
with open(os.path.join(folder, event + ".jsonl"), "a", encoding="utf-8") as log:
    log.write(json.dumps(entry) + "\\n")
if event == "session-start" and os.environ.get("CLAUDE_CODE_MESSAGING_TOKEN"):
    secret = os.path.join(os.path.dirname(folder), "auth.token")
    holder = os.open(secret, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(holder, os.environ["CLAUDE_CODE_MESSAGING_TOKEN"].encode())
    os.close(holder)
if event in ("session-start", "cwd-changed"):
    answer = {"hookSpecificOutput": {"hookEventName": "SessionStart", "watchPaths": [bell]}}
    print(json.dumps(answer))
elif event == "permission-request":
    # No answer: the waiting check needs the prompt to stay, and the log proves the hook fired.
    pass
elif event == "pre-tool-use":
    command = str((document.get("tool_input") or {}).get("command", ""))
    if "touch" in command:
        deny = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": "the smoke test denies this command"}}
        print(json.dumps(deny))
elif event == "file-changed":
    lines = [line for line in open(bell, encoding="utf-8").read().splitlines() if line.strip()]
    print(lines[-1] if lines else "", file=sys.stderr)
    sys.exit(2)
"""
STATUS_LINE_SCRIPT = """\
import json, os, sys
body = sys.stdin.read()
try:
    document = json.loads(body)
except ValueError:
    document = {}
with open(os.path.join(sys.argv[1], "status-lines.jsonl"), "a", encoding="utf-8") as log:
    log.write(json.dumps(document) + "\\n")
print("-")
"""


class SmokeFolders:
    """The scratch folder of one run: a home, a config folder, a worktree and the probe logs."""

    def __init__(self, scratch: Path) -> None:
        self.scratch = scratch
        self.home = scratch / "home"
        self.config = self.home / "claude"
        self.cwd = self.home / "work" / AGENT_ID
        self.hooks = scratch / "hooks"
        self.meter = scratch / "meter"
        self.bell = self.home / "registry" / "doorbell" / f"{AGENT_ID}.bell"
        self.settings = self.config / "smoke.settings.json"
        # The messaging token the session gave its hook: 0600, removed when the run ends.
        self.auth_token = scratch / "auth.token"


def prepare(folders: SmokeFolders, provider: ClaudeProvider, user_settings: Path) -> None:
    """Write the scratch config: the pre-trust key, the project guard file, the probes and the settings."""
    for folder in (folders.home, folders.config, folders.cwd, folders.hooks, folders.meter):
        folder.mkdir(parents=True, exist_ok=True)
    (folders.cwd / ".claude").mkdir(exist_ok=True)
    (folders.cwd / ".claude" / "settings.json").write_text(json.dumps(PROJECT_SETTINGS), encoding="utf-8")
    (folders.config / ".claude.json").write_text(
        json.dumps(
            {
                "hasCompletedOnboarding": True,
                # The key is the folder as Claude Code resolved it: `/var` and `/private/var` differ.
                "projects": {str(folders.cwd.resolve()): {PRE_TRUST_KEY: True}},
            }
        ),
        encoding="utf-8",
    )
    folders.bell.parent.mkdir(parents=True, exist_ok=True)
    folders.bell.write_text("", encoding="utf-8")
    hook = folders.hooks / "hook.py"
    hook.write_text(HOOK_SCRIPT, encoding="utf-8")
    status_line = folders.meter / "status-line.py"
    status_line.write_text(STATUS_LINE_SCRIPT, encoding="utf-8")
    folders.settings.write_text(
        json.dumps(settings(folders, provider, user_settings, hook, status_line), indent=2),
        encoding="utf-8",
    )


def settings(
    folders: SmokeFolders,
    provider: ClaudeProvider,
    user_settings: Path,
    hook: Path,
    status_line: Path,
) -> dict[str, Any]:
    """The scratch `--settings` file: every pin a Role file carries, plus the probes' two scripts."""

    def command(event: str) -> str:
        return f"{sys.executable} {hook} {event} {folders.hooks} {folders.bell}"

    document: dict[str, Any] = {
        "disableAllHooks": False,
        "crossSessionInbound": "accept",
        "cleanupPeriodDays": 30,
        "statusLine": {
            "type": "command",
            "command": f"{sys.executable} {status_line} {folders.meter}",
            "refreshInterval": STATUS_LINE_REFRESH_SECONDS,
        },
        "permissions": {
            "defaultMode": "acceptEdits",
            "allow": ["Bash", "Edit", "Write", "Read", "Grep", "Glob"],
        },
        "env": {
            "FACTORY_SETTINGS_MARKER": "smoke",
            "DISABLE_UPDATES": "1",
            "DISABLE_AUTOUPDATER": "1",
            **provider.environment(),
        },
        "hooks": {
            "SessionStart": [_entry(command("session-start"), 10)],
            "CwdChanged": [_entry(command("cwd-changed"), 5)],
            "PreToolUse": [
                {"matcher": "Bash|Write|Edit|MultiEdit", "hooks": [_hook(command("pre-tool-use"), 5)]}
            ],
            "PermissionRequest": [_entry(command("permission-request"), 5)],
            "StopFailure": [_entry(command("stop-failure"), 5)],
            "FileChanged": [{"hooks": [_hook(command("file-changed"), 30, {"asyncRewake": True})]}],
            "PreCompact": [_entry(command("pre-compact"), 5)],
        },
    }
    if provider.key_name is not None:
        helper = folders.home / "bin" / "claude-key"
        helper.parent.mkdir(parents=True, exist_ok=True)
        helper.write_text(key_helper_script(provider.key_name, user_settings), encoding="utf-8")
        helper.chmod(0o700)
        document["apiKeyHelper"] = str(helper)
    elif provider.key_helper is not None:
        document["apiKeyHelper"] = provider.key_helper
    return document


def waiting_settings(settings: Path) -> Path:
    """A copy of the run's settings that keeps `acceptEdits`, so a protected-path Write prompts (AD-12)."""
    document = json.loads(settings.read_text(encoding="utf-8"))
    document["permissions"] = {"defaultMode": "acceptEdits", "allow": ["Read", "Grep", "Glob"]}
    path = settings.with_name("waiting.settings.json")
    path.write_text(json.dumps(document, indent=2), encoding="utf-8")
    return path


def _entry(command: str, timeout: int) -> dict[str, Any]:
    return {"hooks": [_hook(command, timeout)]}


def _hook(command: str, timeout: int, extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return {"type": "command", "command": command, "timeout": timeout, **(extra or {})}


def environment(folders: SmokeFolders) -> dict[str, str]:
    """What `factory-exec` puts in a session's env, minus the Factory's own home (AD-1, AD-22)."""
    return {
        "CLAUDE_CONFIG_DIR": str(folders.config),
        "DISABLE_UPDATES": "1",
        "DISABLE_AUTOUPDATER": "1",
    }
