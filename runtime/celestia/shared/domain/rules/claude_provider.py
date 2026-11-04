"""The User's own Claude Code provider settings, inherited by every Agent.

A User who signs in to Claude Code with an account needs nothing here: the sessions use the config
folder's own login. A User who points Claude Code at another endpoint (a local proxy, for example)
keeps that endpoint in `~/.claude/settings.json`. The Agents get the same endpoint and model names,
and the key is fetched at request time instead of being copied into a Factory file (AD-15). A User who
signs in with an `apiKeyHelper` keeps it too: the Agents run the same command.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

BASE_URL = "ANTHROPIC_BASE_URL"
# First one found wins; Claude Code sends either as the key.
KEY_NAMES = ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY")
# Family name in a Profile's model, and the User setting that names the model behind it.
FAMILIES = (
    ("opus", "ANTHROPIC_DEFAULT_OPUS_MODEL"),
    ("sonnet", "ANTHROPIC_DEFAULT_SONNET_MODEL"),
    ("haiku", "ANTHROPIC_DEFAULT_HAIKU_MODEL"),
)


@dataclass(frozen=True)
class ClaudeProvider:
    """What the Agents inherit from the User's Claude Code settings."""

    base_url: str | None = None
    key_name: str | None = None
    key_helper: str | None = None
    models: Mapping[str, str] = field(default_factory=dict)

    @classmethod
    def from_settings(cls, document: Mapping[str, Any] | None) -> ClaudeProvider:
        """The provider block of one `settings.json`; anything missing leaves the Agents on the login."""
        settings = document or {}
        environment = settings.get("env")
        if not isinstance(environment, Mapping):
            environment = {}
        base_url = environment.get(BASE_URL)
        key_name = next((name for name in KEY_NAMES if _text(environment.get(name))), None)
        models = {
            family: value
            for family, name in FAMILIES
            if isinstance(value := environment.get(name), str) and value
        }
        helper = settings.get("apiKeyHelper")
        return cls(
            base_url=base_url if isinstance(base_url, str) and base_url else None,
            key_name=key_name,
            key_helper=helper if _text(helper) else None,
            models=models,
        )

    @property
    def inherited(self) -> bool:
        return self.base_url is not None or self.key_name is not None or self.key_helper is not None

    def environment(self) -> dict[str, str]:
        """The non-secret variables a rendered settings file carries."""
        return {BASE_URL: self.base_url} if self.base_url is not None else {}

    def model_for(self, model: str) -> str:
        """The User's model behind a Profile's family, or the Profile's own id when it names none."""
        family = canonical_model(model)
        for name, mapped in self.models.items():
            if name == family:
                return mapped
        return model


def canonical_model(model: str) -> str:
    """The family a Profile's model names, else the model id as the provider's matching reads it.

    Both the launch path and config load read a model through this one answer, so `sonnet`,
    `claude-sonnet-5-5` and ` Claude-Sonnet-5-5 ` name the same model.
    """
    lowered = model.strip().lower()
    return next((family for family, _ in FAMILIES if family in lowered), lowered)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def key_helper_script(key_name: str, settings_path: Path) -> str:
    """The script Claude Code runs for the inherited key: it reads the User's file and holds no secret.

    `apiKeyHelper` runs on every request, so the key is fetched when it is needed and never copied into a
    Factory file (AD-15).
    """
    return (
        "#!/bin/sh\n"
        "exec python3 -c 'import json,sys; "
        f'print(json.load(open({json.dumps(str(settings_path))}))["env"]["{key_name}"])\'\n'
    )
