import posixpath
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.holdout_path import is_holdout, strip_exclude_pathspecs
from celestia.shared.domain.rules.record_files import lab_of
from celestia.shared.domain.rules.render_settings import LOGIN_FILE
from celestia.shared.domain.rules.whole_disk_search import is_whole_disk, searches_whole_disk
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# The tools that write a file; `Bash` is checked for `gh` writes instead (05 hooks.md).
WRITE_TOOLS = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})
# The tools that name a path or a pattern to read; `Bash` is matched on its `command` instead (AD-10).
READ_TOOLS = frozenset({"Read", "Grep", "Glob"})
# A scan with no path, or a path above the folder, reads the holdouts too: fail closed (AD-10).
SCAN_TOOLS = frozenset({"Grep", "Glob"})
PATH_FIELDS = ("file_path", "path", "notebook_path")
READ_FIELDS = (*PATH_FIELDS, "pattern")


@dataclass(frozen=True)
class CheckToolUseRequest:
    """One `PreToolUse` input with the Agent identity its launch put in the environment."""

    tool_name: str
    tool_input: dict[str, Any]
    session_id: str
    agent_id: str
    role: Role
    worktree: Path
    project_root: Path
    worktree_root: Path | None
    home: str

    @classmethod
    def from_hook_input(cls, hook_input: dict[str, Any], environment: dict[str, str]) -> CheckToolUseRequest:
        tool_name = hook_input.get("tool_name")
        tool_input = hook_input.get("tool_input", {})
        session_id = hook_input.get("session_id")
        cwd = hook_input.get("cwd")
        if not isinstance(tool_name, str) or not tool_name:
            raise FactoryError(ErrorCode.INPUT_INVALID, "PreToolUse input has no tool_name")
        if not isinstance(tool_input, dict):
            raise FactoryError(ErrorCode.INPUT_INVALID, "PreToolUse tool_input is not an object")
        if not isinstance(session_id, str) or not session_id:
            raise FactoryError(ErrorCode.INPUT_INVALID, "PreToolUse input has no session_id")
        if not isinstance(cwd, str) or not cwd:
            raise FactoryError(ErrorCode.INPUT_INVALID, "PreToolUse input has no cwd")
        return cls(
            tool_name,
            tool_input,
            session_id,
            _environment_value(environment, "FACTORY_AGENT_ID"),
            _role(environment),
            Path(cwd),
            _factory_home(environment),
            _worktree_root(environment),
            environment.get("HOME") or str(_factory_home(environment).parent.parent),
        )

    @property
    def is_write(self) -> bool:
        return self.tool_name in WRITE_TOOLS

    @property
    def command(self) -> str:
        command = self.tool_input.get("command")
        return command if isinstance(command, str) else ""

    def paths(self) -> list[str]:
        """Every path a write tool names; a write tool that names none is a refusal, not a pass."""
        found = [
            value
            for name in PATH_FIELDS
            if isinstance(value := self.tool_input.get(name), str) and value.strip()
        ]
        if not found:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, f"PreToolUse {self.tool_name} input names no file path"
            )
        return found

    def names_login_file(self) -> bool:
        """True when the call names the Factory's `registry/login.json`, the pending sign-in URL that only
        the User reads.

        A file tool is matched on its paths and `pattern`; `Bash` on its `command`, never its `description`.
        Each word of the text is made lexical (case and slash folded, `..` resolved) and must start at the
        Factory home (its path, `$FACTORY_HOME` or `~/.celestia/`): a product file of the same relative name
        is the Agent's own, and its worktree sits in the home under `work/`. The match is literal, so a
        scan of the `registry` folder, a glob or a `cd` then `cat login.json` pass; the `Read` deny rule of
        the settings and the post-MVP sandbox are the rest of the cover (AD-25).
        """
        home = str(self.project_root).replace("\\", "/").casefold()
        starts = (f"{home}/registry/", "$factory_home/registry/", "${factory_home}/registry/", "~/.celestia/")
        for name in (*READ_FIELDS, "command"):
            value = self.tool_input.get(name)
            if not isinstance(value, str):
                continue
            for word in re.split(r"[\s'\"<>=();,]+", value.replace("\\", "/").casefold()):
                clean = posixpath.normpath(word) if word else word
                if clean.endswith(LOGIN_FILE) and clean.startswith(starts):
                    return True
        return False

    def searches_whole_disk(self) -> bool:
        """True when the call searches the whole Mac, the whole home folder, photos or other apps' data."""
        folder = str(self.worktree)
        if self.tool_name == "Bash":
            return searches_whole_disk(self.command, self.home, folder)
        if self.tool_name not in SCAN_TOOLS:
            return False
        path = self.tool_input.get("path")
        targets = [path if isinstance(path, str) and path.strip() else "."]
        pattern = self.tool_input.get("pattern")
        if self.tool_name == "Glob" and isinstance(pattern, str) and "**" in pattern:
            # `/Users/u/**/x` scans `/Users/u`, whatever `path` says.
            targets.append(re.split(r"[^/]*[*?\[{]", pattern, maxsplit=1)[0] or ".")
        return any(is_whole_disk(target, self.home, folder) for target in targets)

    def holdout_target(self, holdouts: str) -> str | None:
        """What an alert reports when this call names a holdout, and None when it names none.

        `holdouts` is the layout's folder as a worktree holds it.

        A file tool is matched on its paths and its `pattern`. `Bash` is matched on its `command` only,
        never its `description`, and the target is that command's first word, so the alert carries no
        holdout text (AD-10). An exclude pathspec (`:!`, `:(exclude)`) names a path the command skips,
        so the pathspec words are dropped before the match. A `Grep` or `Glob` whose scan path reaches
        the holdout folder or the worktree root reads them too, so it is refused; its target is `.`
        when it named no folder.
        """
        if self.tool_name == "Bash":
            readable = strip_exclude_pathspecs(self.command)
            return self.command.split()[0] if is_holdout(readable, holdouts) else None
        if self.tool_name not in READ_TOOLS:
            return None
        named = [self.tool_input[name] for name in READ_FIELDS if isinstance(self.tool_input.get(name), str)]
        found = next((text for text in named if is_holdout(text, holdouts)), None)
        if found is not None or self.tool_name not in SCAN_TOOLS:
            return found
        return self._scan_target(holdouts)

    def _scan_target(self, holdouts: str) -> str | None:
        """The scan path when it can reach the holdouts, and None when it names a folder outside them.

        A scan that names no path scans the hook's `cwd`, so its target is `.` and it is judged from there.
        """
        named = self.tool_input.get("path")
        target = named if isinstance(named, str) and named.strip() else "."
        path = Path(target)
        try:
            root = self._worktree_root().resolve()
            scanned = (path if path.is_absolute() else self.worktree / path).resolve()
            folder = (root / holdouts).resolve()
            above = folder.is_relative_to(scanned) or root.is_relative_to(scanned)
        except OSError, RuntimeError:
            return target
        return target if above else None

    def _worktree_root(self) -> Path:
        """The worktree root the launch named, else the one that holds the hook's `cwd` (AD-8).

        The launch puts `FACTORY_WORKTREE` in the session env. A holdout scan uses it when it is an
        absolute path; without one it falls back to the layout: `work/<role>`, or
        `work/<lab>/<story-…>` and `work/<lab>/validator`. A `cwd` outside that layout answers itself,
        and the scan stays fail-closed.
        """
        if self.worktree_root is not None and self.worktree_root.is_absolute():
            return self.worktree_root
        work = self.project_root / "work"
        try:
            relative = self.worktree.relative_to(work)
        except ValueError:
            return self.worktree
        parts = relative.parts
        if not parts:
            return self.worktree
        depth = 2 if lab_of(self.agent_id) is not None else 1
        return work.joinpath(*parts[:depth])


def _environment_value(environment: dict[str, str], name: str) -> str:
    value = environment.get(name)
    if not value:
        raise FactoryError(ErrorCode.SESSION_NOT_FACTORY, f"{name} is not set for this hook")
    return value


def _factory_home(environment: dict[str, str]) -> Path:
    """`~/.celestia/<repo>`, so its second parent is the User's home."""
    return Path(_environment_value(environment, "FACTORY_HOME"))


def _worktree_root(environment: dict[str, str]) -> Path | None:
    """The worktree the launch put in the session env; None when it is missing or empty."""
    value = environment.get("FACTORY_WORKTREE")
    return Path(value) if value else None


def _role(environment: dict[str, str]) -> Role:
    value = _environment_value(environment, "FACTORY_ROLE")
    try:
        return Role(value)
    except ValueError:
        raise FactoryError(
            ErrorCode.SESSION_NOT_FACTORY, f"FACTORY_ROLE {value} is not a Factory Role"
        ) from None
