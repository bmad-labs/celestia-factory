from dataclasses import dataclass
from pathlib import Path

from celestia.shared.domain.constants.branches import STATE_WORKTREE

# macOS `sockaddr_un.sun_path` holds 104 bytes, the last one the closing NUL.
MAX_SOCKET_PATH_BYTES = 103


@dataclass(frozen=True)
class FactoryHome:
    """`~/.celestia/<repo>/`: every runner-owned path, named once so the CLI, the runner and the stores agree."""

    root: Path

    @property
    def registry(self) -> Path:
        return self.root / "registry"

    @property
    def socket(self) -> Path:
        return self.registry / "runner.sock"

    @property
    def socket_path_fits(self) -> bool:
        """False when the socket path is too long for a Unix socket; nothing can listen or connect there."""
        return len(str(self.socket).encode("utf-8")) <= MAX_SOCKET_PATH_BYTES

    @property
    def runner_lock(self) -> Path:
        """Held with `flock` by the one live runner of this home."""
        return self.registry / "runner.lock"

    @property
    def sessions_file(self) -> Path:
        return self.registry / "sessions.json"

    @property
    def health_file(self) -> Path:
        return self.registry / "health.json"

    @property
    def write_journal(self) -> Path:
        return self.registry / "write-journal.txt"

    @property
    def app_identity_file(self) -> Path:
        return self.registry / "app-identity.json"

    @property
    def app_token_file(self) -> Path:
        return self.root / "secrets" / "app-token"

    @property
    def logs(self) -> Path:
        return self.root / "logs"

    @property
    def gate(self) -> Path:
        return self.root / "gate"

    @property
    def state_worktree(self) -> Path:
        return self.gate / STATE_WORKTREE

    @property
    def factory_root(self) -> Path:
        """`.factory/` inside the state worktree: the stores write here, the journal names paths below it."""
        return self.state_worktree / ".factory"

    @property
    def work(self) -> Path:
        """The Agents' clone: `staging/`, one folder per Role, and later the Lab worktrees (AD-8)."""
        return self.root / "work"

    @property
    def claude_tools(self) -> Path:
        """`~/.celestia/tools/claude/`: one Factory-owned Claude Code install per version, shared by every repo."""
        return self.root.parent / "tools" / "claude"
