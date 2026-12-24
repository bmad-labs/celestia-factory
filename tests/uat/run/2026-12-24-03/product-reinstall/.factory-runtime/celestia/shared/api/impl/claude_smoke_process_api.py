import json
import os
import subprocess
import threading
from collections.abc import Callable, Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from celestia.shared.api.impl.unix_socket_messaging_api import UnixSocketMessagingApi
from celestia.shared.domain.constants.timings import (
    CLAUDE_AGENTS_TIMEOUT,
    MESSAGING_SOCKET_TIMEOUT,
)
from celestia.shared.domain.rules.transcript_path import transcript_path
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.smoke_launch import SmokeLaunch
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

type Run = Callable[..., subprocess.CompletedProcess[str]]

# One headless turn is a single model call plus one tool round; the pinned version answers in seconds.
PRINT_TURN_TIMEOUT_SECONDS = 300
# The private server is the run's own; the Factory's `celestia` server is never touched.
SMOKE_SESSION = "smoke"
TMUX_TIMEOUT_SECONDS = 10


class ClaudeSmokeProcessApi:
    """The real outside calls of a smoke run: `claude -p`, a private tmux server, the inbox socket.

    Every call names the run's own binary, config folder and server, so no call can reach the User's
    `claude`, the User's `~/.claude` or a live Factory session (AD-22).
    """

    def __init__(
        self,
        server: str,
        run: Run = subprocess.run,
        messaging: UnixSocketMessagingApi | None = None,
        own_environment: Mapping[str, str] = os.environ,
    ) -> None:
        self._server = server
        self._run = run
        self._messaging = messaging or UnixSocketMessagingApi(MESSAGING_SOCKET_TIMEOUT)
        self._own_environment = own_environment
        self._stub: ThreadingHTTPServer | None = None

    def print_turn(self, launch: SmokeLaunch, environment: Mapping[str, str]) -> int:
        """One headless turn: the same flags a launch uses, plus `-p` and the prompt."""
        completed = self._run(
            [*launch.argv(), "-p", launch.first_prompt],
            cwd=launch.cwd,
            env={**self._own_environment, **launch.environment, **environment},
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=PRINT_TURN_TIMEOUT_SECONDS,
            check=False,
        )
        return completed.returncode

    def start(self, launch: SmokeLaunch) -> None:
        """One interactive session in the run's private server, with its first prompt as the launch does."""
        self._start(launch, launch.settings)

    def start_failing(self, launch: SmokeLaunch) -> None:
        """One interactive session whose first turn fails at the API, so a `StopFailure` input arrives.

        A failed turn in `-p` mode fires no `StopFailure` (measured on 2.1.308), and the stub endpoint
        answers `400` before any model call, so this session costs nothing.
        """
        settings = _with_dead_endpoint(launch.settings, self._start_stub())
        self._start(launch, settings)

    def stop(self) -> None:
        """Kill the run's server and the stub endpoint; a server that never started is already stopped."""
        self._stop_stub()
        try:
            self._tmux(["kill-server"])
        except FactoryError:
            return

    def _start(self, launch: SmokeLaunch, settings: Path) -> None:
        argv = [*launch.with_settings(settings).argv(), launch.first_prompt]
        command = [
            "new-session",
            "-d",
            "-s",
            SMOKE_SESSION,
            "-c",
            str(launch.cwd),
        ]
        for name, value in launch.environment.items():
            command.extend(["-e", f"{name}={value}"])
        self._tmux([*command, "--", *argv])

    def _start_stub(self) -> int:
        """A local endpoint that rejects every request at once, and the port it listens on."""
        server = ThreadingHTTPServer(("127.0.0.1", 0), _RejectingHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self._stub = server
        return int(server.server_address[1])

    def _stop_stub(self) -> None:
        stub, self._stub = self._stub, None
        if stub is not None:
            stub.shutdown()
            stub.server_close()

    def agents(self, launch: SmokeLaunch) -> list[AgentStatus]:
        completed = self._run(
            [launch.binary, "agents", "--json"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=CLAUDE_AGENTS_TIMEOUT.total_seconds(),
            check=False,
            env={**self._own_environment, "CLAUDE_CONFIG_DIR": str(launch.config_folder)},
        )
        if completed.returncode != 0:
            raise FactoryError(
                ErrorCode.UNKNOWN,
                f"claude agents --json failed: {completed.stderr.strip() or completed.returncode}",
            )
        return _agent_statuses(completed.stdout)

    def send_socket_line(self, socket_path: str, line: str, token: str | None) -> None:
        self._messaging.send_line(socket_path, line, token)

    def ring(self, bell: Path, line: str) -> None:
        with bell.open("a", encoding="utf-8") as doorbell:
            doorbell.write(line + "\n")

    def transcript(self, config_folder: Path, cwd: Path, session_id: str) -> list[str]:
        # Claude Code slugs the folder as the OS resolved it, so `/var` and `/private/var` differ.
        path = transcript_path(config_folder, cwd.resolve(), session_id)
        try:
            return path.read_text(encoding="utf-8").splitlines()
        except OSError, UnicodeDecodeError:
            return []

    def capture(self) -> str:
        completed = self._tmux(["capture-pane", "-p", "-t", SMOKE_SESSION])
        return completed.stdout

    def window(self) -> str | None:
        try:
            completed = self._tmux(["list-windows", "-t", SMOKE_SESSION, "-F", "#{window_id}"])
        except FactoryError:
            return None
        return completed.stdout.strip() or None

    def _tmux(self, arguments: list[str]) -> subprocess.CompletedProcess[str]:
        completed = self._run(
            ["tmux", "-L", self._server, *arguments],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=TMUX_TIMEOUT_SECONDS,
            check=False,
        )
        if completed.returncode != 0:
            raise FactoryError(
                ErrorCode.UNKNOWN,
                f"tmux -L {self._server} {' '.join(arguments)} failed: "
                f"{completed.stderr.strip() or completed.returncode}",
            )
        return completed


def _agent_statuses(text: str) -> list[AgentStatus]:
    try:
        entries = json.loads(text)
    except ValueError:
        raise FactoryError(ErrorCode.UNKNOWN, "claude agents --json printed no JSON") from None
    if not isinstance(entries, list):
        raise FactoryError(ErrorCode.UNKNOWN, "claude agents --json printed no list")
    return [
        AgentStatus(
            session_id=_text(entry.get("sessionId")),
            name=_text(entry.get("name")),
            pid=entry.get("pid") if isinstance(entry.get("pid"), int) else None,
            status=_text(entry.get("status")),
        )
        for entry in entries
        if isinstance(entry, dict)
    ]


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None


class _RejectingHandler(BaseHTTPRequestHandler):
    """Answers every request with `400`, so the turn fails before a model call: no tokens, no retry."""

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps(
            {"type": "error", "error": {"type": "invalid_request_error", "message": "smoke test"}}
        ).encode("utf-8")
        self.send_response(400)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        """A probe endpoint has nothing worth printing."""


def _with_dead_endpoint(settings: Path, port: int) -> Path:
    """A copy of the run's settings that names the stub endpoint, so one turn fails on purpose."""
    document = json.loads(settings.read_text(encoding="utf-8"))
    environment = document.get("env")
    if not isinstance(environment, dict):
        environment = {}
        document["env"] = environment
    environment["ANTHROPIC_BASE_URL"] = f"http://127.0.0.1:{port}"
    path = settings.with_name("failing.settings.json")
    path.write_text(json.dumps(document, indent=2), encoding="utf-8")
    return path
