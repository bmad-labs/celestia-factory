import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from celestia.shared.domain.rules.transcript_path import transcript_path
from celestia.shared.files.repositories.factory_files import replace_file
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

GLOBAL_CONFIG = ".claude.json"
SKILLS = "skills"


class FileClaudeConfigRepository:
    """The Factory's Claude Code config folder (`CLAUDE_CONFIG_DIR`).

    Running sessions also rewrite `.claude.json`, so it is rewritten only when a folder is not trusted
    yet, in one write for every folder, and a read that finds it mid-write is tried once more.
    """

    def __init__(self, config_folder: Path, user_skills: Path) -> None:
        self._config_folder = config_folder
        self._user_skills = user_skills

    def trust(self, folders: Sequence[Path]) -> None:
        """Pre-trust key `projects[<folder>].hasTrustDialogAccepted` [ASSUMPTION], checked by the smoke
        test, and mark the config as past its first run.

        A fresh config folder opens Claude Code's theme picker, which blocks a headless session before
        its first prompt. The Factory config is never the User's first run, so the flag is set here.
        """
        path = self._config_folder / GLOBAL_CONFIG
        document = self._read(path)
        projects = document.setdefault("projects", {})
        untrusted = [
            str(folder)
            for folder in folders
            if projects.get(str(folder), {}).get("hasTrustDialogAccepted") is not True
        ]
        if not untrusted and document.get("hasCompletedOnboarding") is True:
            return
        document["hasCompletedOnboarding"] = True
        for folder in untrusted:
            projects.setdefault(folder, {})["hasTrustDialogAccepted"] = True
        replace_file(path, (json.dumps(document, indent=2) + "\n").encode("utf-8"))

    def link_user_skills(self) -> None:
        link = self._config_folder / SKILLS
        if link.is_symlink() or link.exists():
            return
        self._config_folder.mkdir(parents=True, exist_ok=True)
        link.symlink_to(self._user_skills, target_is_directory=True)

    def has_transcript(self, folder: Path, session_id: str) -> bool:
        return transcript_path(self._config_folder, folder, session_id).is_file()

    def _read(self, path: Path) -> dict[str, Any]:
        """The config as a JSON object; read twice before a parse error counts."""
        for _ in range(2):
            try:
                document = json.loads(path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                return {}
            except ValueError:
                continue
            if not isinstance(document, dict):
                raise FactoryError(ErrorCode.UNKNOWN, f"{path} is not a JSON object; fix or remove it")
            return document
        raise FactoryError(ErrorCode.UNKNOWN, f"{path} is not JSON; fix or remove it")
