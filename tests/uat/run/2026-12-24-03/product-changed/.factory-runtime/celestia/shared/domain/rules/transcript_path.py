import re
from pathlib import Path

_NOT_ALPHANUMERIC = re.compile(r"[^A-Za-z0-9]")


def transcript_path(claude_config: Path, cwd: Path, session_id: str) -> Path:
    """Where Claude Code writes the session's transcript: `projects/<cwd slug>/<session id>.jsonl`.

    The slug is the working folder with every character that is not a letter or digit made `-`.
    """
    return claude_config / "projects" / _NOT_ALPHANUMERIC.sub("-", str(cwd)) / f"{session_id}.jsonl"
