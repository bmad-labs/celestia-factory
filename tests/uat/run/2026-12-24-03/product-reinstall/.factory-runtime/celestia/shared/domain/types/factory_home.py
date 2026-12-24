from dataclasses import dataclass
from pathlib import Path

from celestia.shared.domain.constants.branches import STATE_WORKTREE
from celestia.shared.domain.rules.app_environment import APP_ENV_NAME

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
    def stop_file(self) -> Path:
        """`registry/stop.json`: the stop sequence the ticks advance (AD-1)."""
        return self.registry / "stop.json"

    @property
    def health_file(self) -> Path:
        return self.registry / "health.json"

    @property
    def login_file(self) -> Path:
        """`registry/login.json`: the one pending Claude Code login, deny-read to every session (AD-25)."""
        return self.registry / "login.json"

    @property
    def epic_restart_file(self) -> Path:
        """`registry/epic-restart.json`: the Epic restarts a refusal held back (FR-35)."""
        return self.registry / "epic-restart.json"

    @property
    def wiki_lint_file(self) -> Path:
        """`registry/wiki-lint.json`: the local day the Wikis were last linted (FR-22)."""
        return self.registry / "wiki-lint.json"

    @property
    def wiki_publish_file(self) -> Path:
        """`registry/wiki-publish.json`: the Factory Wiki digest last published (D17)."""
        return self.registry / "wiki-publish.json"

    @property
    def meter_state_file(self) -> Path:
        """`registry/meter.json`: the runner's per-session cost baselines (AD-13)."""
        return self.registry / "meter.json"

    @property
    def runtime(self) -> Path:
        """`runtime/`: one read-only deploy of `.factory-runtime/` per `main` SHA (AD-9)."""
        return self.root / "runtime"

    @property
    def runtime_record(self) -> Path:
        """`registry/runtime.json`: the SHA of the deploy sessions run from, and its content digest."""
        return self.registry / "runtime.json"

    @property
    def reload_file(self) -> Path:
        """`registry/reload.json`: the deploy SHA whose launchd reload failed, so the next loop can say so."""
        return self.registry / "reload.json"

    @property
    def meter(self) -> Path:
        """`meter/`: one reading file per session, written by the status line (AD-13)."""
        return self.root / "meter"

    @property
    def slices(self) -> Path:
        """`slices/`: the transcript slices the Operations Director reads (AD-5).

        Outside `gate/state` and outside every worktree, so a slice of the App Validator's transcript
        never reaches a commit (AD-10).
        """
        return self.root / "slices"

    @property
    def doorbells(self) -> Path:
        """`registry/doorbell/`: one bell file per Agent, watched by its `FileChanged` hook (AD-12)."""
        return self.registry / "doorbell"

    def doorbell(self, agent_id: str) -> Path:
        """The bell file of one Agent: the wake path when its inbox socket does not answer."""
        return self.doorbells / f"{agent_id}.bell"

    @property
    def write_journal(self) -> Path:
        return self.registry / "write-journal.txt"

    @property
    def app_identity_file(self) -> Path:
        return self.registry / "app-identity.json"

    @property
    def secrets(self) -> Path:
        """`secrets/`: the runner's secrets for the app under test, deny-read to every Role but the App
        Validator, which sources `app.env` (AD-22)."""
        return self.root / "secrets"

    @property
    def app_token_file(self) -> Path:
        return self.secrets / "app-token"

    @property
    def app_env_file(self) -> Path:
        """`secrets/app.env`: the `app_env_keys` values, which the App Validator sources (D6)."""
        return self.secrets / APP_ENV_NAME

    @property
    def logs(self) -> Path:
        return self.root / "logs"

    @property
    def spool(self) -> Path:
        """`spool/hooks.jsonl`: hook reports the runner could not record while it was down (D13)."""
        return self.root / "spool" / "hooks.jsonl"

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
    def claude_config(self) -> Path:
        """`CLAUDE_CONFIG_DIR` of every Agent session: one Factory config, apart from the User's
        `~/.claude`."""
        return self.root / "claude"

    @property
    def settings(self) -> Path:
        """Rendered `--settings` files, one per Agent; each holds its session's launch marker."""
        return self.root / "settings"

    @property
    def bin(self) -> Path:
        return self.root / "bin"

    @property
    def gh_config(self) -> Path:
        """`GH_CONFIG_DIR` of the Factory's and the Agents' `gh`, never the User's login (D22)."""
        return self.root / "gh"

    def session_env(self, session_id: str) -> Path:
        """The launch environment `factory-exec` reads and deletes before it starts `claude`."""
        return self.registry / "env" / f"{session_id}.env"

    def session_lock(self, session_id: str) -> Path:
        """Held with `flock` by `factory-exec` for the life of the session's `claude` process."""
        return self.registry / "locks" / f"{session_id}.lock"

    @property
    def claude_tools(self) -> Path:
        """`~/.celestia/tools/claude/`: one Factory-owned Claude Code install per version, shared by every repo."""
        return claude_tools(self.root.parent)


def claude_tools(celestia_root: Path) -> Path:
    """The Factory-owned Claude Code installs, `~/.celestia/tools/claude/` (AD-22).

    One folder per version, shared by every repo on this Mac, so `install-check` finds them without a
    Factory home.
    """
    return celestia_root / "tools" / "claude"
