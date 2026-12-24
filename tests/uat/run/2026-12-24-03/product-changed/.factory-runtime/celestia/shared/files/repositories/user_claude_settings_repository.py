import json
import logging
from pathlib import Path

from celestia.shared.domain.rules.claude_provider import ClaudeProvider

logger = logging.getLogger(__name__)


class UserClaudeSettingsRepository:
    """The User's own `~/.claude/settings.json`, read for the provider their Agents should inherit.

    Only the `env` block is used, and only its non-secret provider keys reach a settings file. A
    missing or broken file means no inheritance: the Agents keep the config folder's own login.
    """

    def __init__(self, path: Path) -> None:
        self._path = path

    def provider(self) -> ClaudeProvider:
        try:
            document = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return ClaudeProvider()
        except (OSError, ValueError) as error:
            logger.warning("%s did not read, the Agents keep their own login: %r", self._path, error)
            return ClaudeProvider()
        if not isinstance(document, dict):
            logger.warning("%s is not a JSON object; the Agents keep their own login", self._path)
            return ClaudeProvider()
        return ClaudeProvider.from_settings(document)

    @property
    def path(self) -> Path:
        return self._path
