import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

BYPASS_MODE = "bypassPermissions"
# Every `--settings` file pins these (AD-1, AD-9, AD-13).
PINNED = (("disableAllHooks", False), ("crossSessionInbound", "accept"), ("cleanupPeriodDays", 30))
# The one status line every Role runs, and its refresh; a file without it meters nothing (AD-13).
STATUS_LINE_COMMAND = "bin/celestia-statusline"
STATUS_LINE_REFRESH_SECONDS = 30
# Every hook each `--settings` file must carry; a file without one would let the Agent run unguarded
# or leave a wake lost (AD-9, AD-12).
HOOK_PINS = (
    ("SessionStart", "celestia-hook session-start"),
    ("CwdChanged", "celestia-hook cwd-changed"),
    ("PreToolUse", "celestia-hook pre-tool-use"),
    ("PostToolUse", "celestia-hook post-tool-use"),
    ("FileChanged", "celestia-hook file-changed"),
    ("StopFailure", "celestia-hook stop-failure"),
    ("Stop", "celestia-hook stop"),
    ("PreCompact", "celestia-hook pre-compact"),
)


def render_settings(template: str, home: Path, marker: str, agent_id: str, role: str) -> dict[str, Any]:
    """Fill `{{home}}`, `{{marker}}`, `{{agent_id}}` and `{{role}}` of a Role template.

    Raises ValueError when it is not JSON or holds a placeholder the renderer does not fill, TypeError when
    it is JSON but not an object. An unfilled placeholder would leave the Agent unguarded.
    """
    values = {"home": str(home), "marker": marker, "agent_id": agent_id, "role": role}
    text = template
    for name, value in values.items():
        text = text.replace("{{" + name + "}}", _json_text(value))
    if "{{" in text:
        raise ValueError("the template holds a placeholder the renderer does not fill")
    document = json.loads(text)
    if not isinstance(document, dict):
        raise TypeError("the template is not a JSON object")
    return document


def broken_pins(settings: Mapping[str, Any], marker: str) -> list[str]:
    """The pinned settings a rendered file does not keep; empty when it keeps them all."""
    broken = [f"{name} must be {json.dumps(value)}" for name, value in PINNED if settings.get(name) != value]
    mode = permission_mode(settings)
    if not isinstance(mode, str) or not mode or mode == BYPASS_MODE:
        broken.append(f"permissions.defaultMode must be set and never {BYPASS_MODE}")
    environment = settings.get("env")
    if not isinstance(environment, dict) or environment.get("FACTORY_SETTINGS_MARKER") != marker:
        broken.append("env.FACTORY_SETTINGS_MARKER must be {{marker}}")
    return broken + _broken_hook_pins(settings.get("hooks")) + _broken_status_line(settings.get("statusLine"))


def permission_mode(settings: Mapping[str, Any]) -> Any:
    permissions = settings.get("permissions")
    return permissions.get("defaultMode") if isinstance(permissions, dict) else None


def _broken_hook_pins(hooks: Any) -> list[str]:
    return [
        f"hooks.{event} must run a command that names {command}"
        for event, command in HOOK_PINS
        if not _runs_command(hooks, event, command)
    ]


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


def _runs_command(hooks: Any, event: str, command: str) -> bool:
    entries = hooks.get(event) if isinstance(hooks, dict) else None
    if not isinstance(entries, list):
        return False
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("hooks"), list):
            continue
        if any(isinstance(hook, dict) and command in str(hook.get("command", "")) for hook in entry["hooks"]):
            return True
    return False


def _json_text(value: str) -> str:
    """`value` escaped for the inside of a JSON string."""
    return json.dumps(value)[1:-1]
