import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

BYPASS_MODE = "bypassPermissions"
# Every `--settings` file pins these (AD-1, AD-9, AD-13).
PINNED = (("disableAllHooks", False), ("crossSessionInbound", "accept"), ("cleanupPeriodDays", 30))
# The one status line every Role runs, and its refresh; a file without it meters nothing (AD-13).
STATUS_LINE_COMMAND = "bin/celestia-statusline"
STATUS_LINE_REFRESH_SECONDS = 30
# The runner's secrets for the app under test, which only the App Validator sources (AD-22).
SECRETS_FOLDER = "secrets"
# The one pending login: its URL is a secret, so every Role's settings deny it (AD-25).
LOGIN_FILE = "registry/login.json"
# The worktree depths the code makes: `work/<role>`, and `work/<lab>/<story-…>` or `work/<lab>/validator`
# (AD-8). A settings file is written once, at launch, and a Lab or Story worktree appears after it, so
# each rule names a pattern and not one absolute path.
HOLDOUT_WORKTREE_DEPTHS = ("*", "*/*")
# Every hook each `--settings` file must carry; a file without one would let the Agent run unguarded
# or leave a wake lost (AD-9, AD-12).
HOOK_PINS = (
    ("SessionStart", "celestia-hook session-start", 10),
    ("CwdChanged", "celestia-hook cwd-changed", 5),
    ("PreToolUse", "celestia-hook pre-tool-use", 5),
    ("PermissionRequest", "celestia-hook permission-request", 5),
    ("PostToolUse", "celestia-hook post-tool-use", 5),
    ("FileChanged", "celestia-hook file-changed", 30),
    ("StopFailure", "celestia-hook stop-failure", 5),
    ("Stop", "celestia-hook stop", 10),
    ("PreCompact", "celestia-hook pre-compact", 5),
)


def render_settings(
    template: str, home: Path, marker: str, agent_id: str, role: str, holdouts: str
) -> dict[str, Any]:
    """Fill `{{home}}`, `{{marker}}`, `{{agent_id}}`, `{{role}}` and `{{holdouts}}` of a Role template.

    `holdouts` is the layout's holdouts folder, relative to a worktree root (AD-10).

    Raises ValueError when it is not JSON or holds a placeholder the renderer does not fill, TypeError when
    it is JSON but not an object. An unfilled placeholder would leave the Agent unguarded.
    """
    values = {"home": str(home), "marker": marker, "agent_id": agent_id, "role": role, "holdouts": holdouts}
    text = template
    for name, value in values.items():
        text = text.replace("{{" + name + "}}", _json_text(value))
    if "{{" in text:
        raise ValueError("the template holds a placeholder the renderer does not fill")
    document = json.loads(text)
    if not isinstance(document, dict):
        raise TypeError("the template is not a JSON object")
    return document


def holdout_deny_rules(home: Path, holdouts: str) -> tuple[str, ...]:
    """The `Read` deny rules that hide `holdouts`, the layout's folder, in every worktree (AD-10).

    One rule per worktree depth, because a settings file is written once and a Lab or Story worktree
    appears after it. The path needs the double slash: Claude Code silently ignores a single one.
    """
    return tuple(f"Read(/{home}/work/{depth}/{holdouts}/**)" for depth in HOLDOUT_WORKTREE_DEPTHS)


def secrets_deny_rule(home: Path) -> str:
    """The `Read` deny rule that hides `secrets/` from every Role but the App Validator (AD-22).

    The App Validator sources `secrets/app.env`; every other Role must not read the app's secrets. The
    path needs the double slash, as the holdout rules do.
    """
    return f"Read(/{home}/{SECRETS_FOLDER}/**)"


def login_deny_rule(home: Path) -> str:
    """The `Read` deny rule that hides the pending login from every session (AD-25).

    `registry/login.json` holds the authorize URL, which carries `state` and `code_challenge`. The path
    needs the double slash, as the holdout rules do.
    """
    return f"Read(/{home}/{LOGIN_FILE})"


def broken_pins(settings: Mapping[str, Any], marker: str, required_deny: Iterable[str] = ()) -> list[str]:
    """The pinned settings a rendered file does not keep; empty when it keeps them all."""
    broken = [f"{name} must be {json.dumps(value)}" for name, value in PINNED if settings.get(name) != value]
    mode = permission_mode(settings)
    if not isinstance(mode, str) or not mode or mode == BYPASS_MODE:
        broken.append(f"permissions.defaultMode must be set and never {BYPASS_MODE}")
    environment = settings.get("env")
    if not isinstance(environment, dict) or environment.get("FACTORY_SETTINGS_MARKER") != marker:
        broken.append("env.FACTORY_SETTINGS_MARKER must be {{marker}}")
    return (
        broken
        + _broken_hook_pins(settings.get("hooks"))
        + _broken_status_line(settings.get("statusLine"))
        + _broken_deny(settings.get("permissions"), required_deny)
    )


def permission_mode(settings: Mapping[str, Any]) -> Any:
    permissions = settings.get("permissions")
    return permissions.get("defaultMode") if isinstance(permissions, dict) else None


def _broken_hook_pins(hooks: Any) -> list[str]:
    return [
        f"hooks.{event} must run a command that names {command}"
        for event, command, timeout in HOOK_PINS
        if not _runs_command(hooks, event, command, timeout)
    ]


def _broken_deny(permissions: Any, required: Iterable[str]) -> list[str]:
    """Every holdout rule the file must carry; a single-slash form is not the same string (AD-10)."""
    deny = permissions.get("deny") if isinstance(permissions, dict) else None
    held = deny if isinstance(deny, list) else []
    return [f"permissions.deny must hold {rule}" for rule in required if rule not in held]


def _broken_status_line(status_line: Any) -> list[str]:
    """The cost meter of AD-13: one command, refreshed every 30 s."""
    if not isinstance(status_line, dict):
        return [f"statusLine must run {STATUS_LINE_COMMAND}"]
    broken = []
    if STATUS_LINE_COMMAND not in str(status_line.get("command", "")):
        broken.append(f"statusLine.command must name {STATUS_LINE_COMMAND}")
    if status_line.get("refreshInterval") != STATUS_LINE_REFRESH_SECONDS:
        broken.append(f"statusLine.refreshInterval must be {STATUS_LINE_REFRESH_SECONDS}")
    return broken


def _runs_command(hooks: Any, event: str, command: str, timeout: int) -> bool:
    """True when `event` holds exactly one entry, with one hook that names `command` and its timeout."""
    entries = hooks.get(event) if isinstance(hooks, dict) else None
    if not isinstance(entries, list) or len(entries) != 1:
        return False
    entry = entries[0]
    if not isinstance(entry, dict) or not isinstance(entry.get("hooks"), list):
        return False
    hook_list = entry["hooks"]
    if len(hook_list) != 1 or not isinstance(hook_list[0], dict):
        return False
    hook = hook_list[0]
    return command in str(hook.get("command", "")) and hook.get("timeout") == timeout


def _json_text(value: str) -> str:
    """`value` escaped for the inside of a JSON string."""
    return json.dumps(value)[1:-1]
