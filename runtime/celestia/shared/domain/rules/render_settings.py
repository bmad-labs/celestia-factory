import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

BYPASS_MODE = "bypassPermissions"
# Every `--settings` file pins these (AD-1, AD-9, AD-13).
PINNED = (("disableAllHooks", False), ("crossSessionInbound", "accept"), ("cleanupPeriodDays", 30))


def render_settings(template: str, home: Path, marker: str, agent_id: str, role: str) -> dict[str, Any]:
    """Fill `{{home}}`, `{{marker}}`, `{{agent_id}}` and `{{role}}` of a Role template.

    Raises ValueError when it is not JSON, TypeError when it is JSON but not an object.
    """
    values = {"home": str(home), "marker": marker, "agent_id": agent_id, "role": role}
    text = template
    for name, value in values.items():
        text = text.replace("{{" + name + "}}", _json_text(value))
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
    return broken


def permission_mode(settings: Mapping[str, Any]) -> Any:
    permissions = settings.get("permissions")
    return permissions.get("defaultMode") if isinstance(permissions, dict) else None


def _json_text(value: str) -> str:
    """`value` escaped for the inside of a JSON string."""
    return json.dumps(value)[1:-1]
