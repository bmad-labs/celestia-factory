import json
from collections.abc import Callable, Mapping
from pathlib import Path

from celestia.shared.files.repositories.factory_files import replace_file


class FileSessionEnvRepository:
    """`registry/env/<session-id>.env`: a JSON object, mode `0600`, so no value shows in `ps`.
    `factory-exec` deletes it once read."""

    def __init__(self, env_file: Callable[[str], Path]) -> None:
        self._env_file = env_file

    def write(self, session_id: str, environment: Mapping[str, str]) -> Path:
        path = self._env_file(session_id)
        replace_file(path, json.dumps(dict(environment)).encode("utf-8"))
        return path
