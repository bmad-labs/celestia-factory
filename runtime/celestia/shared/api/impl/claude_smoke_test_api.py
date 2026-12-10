import json
import logging
import shutil
import tempfile
import time
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celestia.shared.api.impl.claude_smoke_probes import (
    DENY_PROMPT,
    FIRST_PROMPT,
    WAITING_PROMPT,
    SmokeFolders,
    environment,
    prepare,
    waiting_settings,
)
from celestia.shared.domain.apis.claude_smoke_api import ClaudeSmokeApi
from celestia.shared.domain.rules.claude_provider import ClaudeProvider
from celestia.shared.domain.rules.doorbell import line as doorbell_line
from celestia.shared.domain.rules.smoke_checks import (
    PRE_TRUST_KEY,
    cost_is_cumulative,
    failure_message,
    field_names,
    first_failure,
    pre_trust_key_name,
    redact,
    status_line_costs,
    user_turns,
)
from celestia.shared.domain.types.smoke_check import (
    AGENT_STATUSES,
    CHECKS,
    FILE_CHANGED_WAKE,
    HEADLESS_CHECKS,
    MESSAGING_SOCKET,
    PRE_TOOL_USE_DENY,
    PRE_TRUST,
    SETTINGS_HOOKS,
    STATUS_LINE_COST,
    STOP_FAILURE_INPUT,
    SmokeCheck,
    SmokeResult,
)
from celestia.shared.domain.types.smoke_launch import SmokeLaunch
from celestia.shared.domain.types.smoke_report import SmokeReport
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

type Clock = Callable[[], float]

# The cheapest model the User's provider offers: the smoke test proves behaviour, not answer quality.
SMOKE_FAMILY = "haiku"
AGENT_ID = "smoke"
WAKE_ID = "w-smoke"
STATUS_POLL_SECONDS = 0.5
IDLE_TIMEOUT_SECONDS = 180
TURN_TIMEOUT_SECONDS = 120


# The project settings a Factory worktree may carry: the `--settings` pins must still win (AD-9, R36).
class ClaudeSmokeTestApi:
    """`celestia smoke-test` and the upgrade gate of `control.start` (AD-22, R18, R61).

    One run is a scratch home and a scratch Claude config folder under the system temp folder: one
    headless session for the hook, deny and `StopFailure` proofs, one interactive session for the socket,
    the status line and the bell, and one short session for `waiting`.
    """

    def __init__(
        self,
        tools: Path,
        api: ClaudeSmokeApi,
        provider: ClaudeProvider,
        user_settings: Path,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Clock = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._tools = tools
        self._api = api
        self._provider = provider
        self._user_settings = user_settings
        self._now = now
        self._clock = clock
        self._sleep = sleep
        self._seen: set[str] = set()

    def passed(self, pin: str) -> bool:
        """The last run of `pin` passed; a version with no run has proved nothing yet."""
        for line in reversed(_lines(self._evidence_file(pin))):
            try:
                document = json.loads(line)
            except ValueError:
                continue
            return document.get("pin") == pin and document.get("passed") is True
        return False

    def run(self, pin: str) -> SmokeReport:
        install = self._tools / pin / "claude"
        if install.is_symlink() or not install.is_file():
            raise FactoryError(
                ErrorCode.CLAUDE_VERSION_MISMATCH,
                f"{install} is not the Factory's own install of {pin}; run `celestia start` to install it",
            )
        binary = str(install)
        scratch = Path(tempfile.mkdtemp(prefix="celestia-smoke-"))
        started = self._now()
        self._seen = set()
        evidence: dict[str, Any] = {
            "pre_trust_key": None,
            "hook_inputs": {},
            "hook_fields": {},
            "messaging_socket": False,
            "agent_statuses": [],
        }
        results: list[SmokeResult] = []
        try:
            folders = SmokeFolders(scratch)
            prepare(folders, self._provider, self._user_settings)
            launch = self._launch(binary, folders, "acceptEdits", FIRST_PROMPT)
            for check in HEADLESS_CHECKS:
                results.append(self._headless(check, launch, folders, evidence))
                if not results[-1].passed:
                    return self._finish(pin, results, evidence, scratch, started)
            results.extend(self._interactive(launch, folders, evidence))
            if first_failure(results) is None:
                results.append(self._stop_failure(binary, folders, evidence))
            if first_failure(results) is None:
                results.append(self._waiting(binary, folders, evidence))
        except FactoryError as error:
            running = CHECKS[min(len(results), len(CHECKS) - 1)]
            results.append(SmokeResult(running, False, error.message))
        finally:
            self._api.stop()
        return self._finish(pin, results, evidence, scratch, started)

    def _headless(
        self, check: SmokeCheck, launch: SmokeLaunch, folders: SmokeFolders, evidence: dict[str, Any]
    ) -> SmokeResult:
        """One `claude -p` turn per proof: the settings hooks, the deny, the `StopFailure` input."""
        if check is SETTINGS_HOOKS:
            self._api.print_turn(launch, {})
            inputs = _inputs(folders.hooks / "session-start.jsonl")
            if not inputs:
                return SmokeResult(check, False, "no SessionStart hook ran with the --settings file")
            _record(evidence, "SessionStart", inputs[-1])
            return SmokeResult(check, True, "the SessionStart hook of --settings ran")
        if check is PRE_TOOL_USE_DENY:
            self._api.print_turn(_new_session(launch, DENY_PROMPT), {})
            inputs = _inputs(folders.hooks / "pre-tool-use.jsonl")
            if (folders.cwd / "denied.txt").exists():
                return SmokeResult(check, False, "the denied Bash command still created its file")
            if not inputs:
                return SmokeResult(check, False, "the PreToolUse hook of --settings never ran")
            _record(evidence, "PreToolUse", inputs[-1])
            return SmokeResult(check, True, "the denied Bash command left no file")

    def _interactive(
        self, launch: SmokeLaunch, folders: SmokeFolders, evidence: dict[str, Any]
    ) -> list[SmokeResult]:
        """The proofs of the one interactive session, in the order the checks are reported.

        It gets its own session id: a headless turn already used the one the checks share, and Claude
        Code refuses a second session with that id.
        """
        session = _new_session(launch, FIRST_PROMPT)
        self._api.start(session)
        results = [self._pre_trust(session, folders, evidence)]
        if results[-1].passed:
            results.append(self._socket(session, folders, evidence))
        if results[-1].passed:
            results.append(self._status_line(session, folders))
        if results[-1].passed:
            results.append(self._bell(session, folders, evidence))
        return results

    def _pre_trust(self, launch: SmokeLaunch, folders: SmokeFolders, evidence: dict[str, Any]) -> SmokeResult:
        """The session reaches `idle` in a folder the run pre-trusted, so no trust dialog blocks it."""
        reached = self._wait_status(launch, {"idle"}, IDLE_TIMEOUT_SECONDS)
        key = pre_trust_key_name(str(folders.cwd.resolve()))
        observed = _read_trust(folders.config / ".claude.json", str(folders.cwd.resolve()))
        evidence["pre_trust_key"] = {"key": key, "observed": observed}
        if not reached:
            return SmokeResult(PRE_TRUST, False, f"the session never reached idle; pane: {self._pane()}")
        if observed is not True:
            return SmokeResult(PRE_TRUST, False, f"{key} is not true in .claude.json after the session")
        return SmokeResult(PRE_TRUST, True, f"{key} started the session with no trust dialog")

    def _socket(self, launch: SmokeLaunch, folders: SmokeFolders, evidence: dict[str, Any]) -> SmokeResult:
        """One line on the messaging socket arrives as a user turn (AD-12, R20, R61)."""
        socket_path = _messaging_socket(folders.hooks / "session-start.jsonl")
        evidence["messaging_socket"] = socket_path is not None
        if socket_path is None:
            return SmokeResult(
                MESSAGING_SOCKET, False, "SessionStart reported no CLAUDE_CODE_MESSAGING_SOCKET"
            )
        line = doorbell_line(WAKE_ID)
        body = json.dumps({"type": "user", "message": {"role": "user", "content": line}})
        token = _read_secret(folders.auth_token)
        evidence["socket_handshake"] = token is not None
        self._api.send_socket_line(socket_path, body, token)
        if not self._wait_turn(launch, folders, line, TURN_TIMEOUT_SECONDS):
            return SmokeResult(
                MESSAGING_SOCKET, False, "the socket line never reached the session as a user turn"
            )
        self._wait_status(launch, {"idle"}, IDLE_TIMEOUT_SECONDS)
        return SmokeResult(MESSAGING_SOCKET, True, "the socket line arrived as a user turn")

    def _status_line(self, launch: SmokeLaunch, folders: SmokeFolders) -> SmokeResult:
        """Two readings of one session, growing: the cost the budget guard sums (AD-13, R5)."""
        path = folders.meter / "status-lines.jsonl"
        costs = status_line_costs(_lines(path))
        deadline = self._clock() + TURN_TIMEOUT_SECONDS
        while not cost_is_cumulative(costs) and self._clock() < deadline:
            self._sleep(STATUS_POLL_SECONDS)
            costs = status_line_costs(_lines(path))
        if not cost_is_cumulative(costs):
            return SmokeResult(
                STATUS_LINE_COST, False, f"the status line wrote {len(costs)} cost readings for one session"
            )
        return SmokeResult(STATUS_LINE_COST, True, f"cost.total_cost_usd grew from {costs[0]} to {costs[-1]}")

    def _bell(self, launch: SmokeLaunch, folders: SmokeFolders, evidence: dict[str, Any]) -> SmokeResult:
        """A changed bell file wakes the idle session through `FileChanged` and `asyncRewake` (AD-12, R66).

        The wake is proved by the session leaving `idle`, not by the text of the transcript: on 2.1.308
        the stderr line arrives as a task notification, not as a user turn (measured 2026-11-01).
        """
        line = doorbell_line(f"{WAKE_ID}-bell")
        self._api.ring(folders.bell, line)
        woke = self._wait_status(launch, {"busy"}, TURN_TIMEOUT_SECONDS)
        inputs = _inputs(folders.hooks / "file-changed.jsonl")
        if inputs:
            _record(evidence, "FileChanged", inputs[-1])
        turns = user_turns(self._api.transcript(folders.config, folders.cwd, launch.session_id), line)
        evidence["bell_as_user_turn"] = turns > 0
        if not woke:
            return SmokeResult(
                FILE_CHANGED_WAKE, False, f"the bell line never woke the idle session; pane: {self._pane()}"
            )
        return SmokeResult(FILE_CHANGED_WAKE, True, "FileChanged woke the idle session with the bell line")

    def _stop_failure(self, binary: str, folders: SmokeFolders, evidence: dict[str, Any]) -> SmokeResult:
        """A turn that fails at the API fires `StopFailure` with the fields AD-13 reads (DQ-3).

        The proof needs an interactive session: `claude -p` ends a failed turn with no `StopFailure`
        (measured on 2.1.308), while the prompt costs nothing because the endpoint rejects it.
        """
        self._api.stop()
        launch = self._launch(binary, folders, "default", FIRST_PROMPT)
        self._api.start_failing(launch)
        inputs = self._wait_inputs(folders.hooks / "stop-failure.jsonl", TURN_TIMEOUT_SECONDS)
        if not inputs:
            return SmokeResult(
                STOP_FAILURE_INPUT, False, f"no StopFailure input arrived; pane: {self._pane()}"
            )
        _record(evidence, "StopFailure", inputs[-1])
        return SmokeResult(
            STOP_FAILURE_INPUT, True, f"StopFailure carried {', '.join(field_names(inputs[-1]))}"
        )

    def _waiting(self, binary: str, folders: SmokeFolders, evidence: dict[str, Any]) -> SmokeResult:
        """A tool call the permission mode makes wait shows the session as `waiting` (AD-12)."""
        self._api.stop()
        launch = self._launch(
            binary, folders, "acceptEdits", WAITING_PROMPT, settings=waiting_settings(folders.settings)
        )
        self._api.start(launch)
        self._wait_status(launch, {"waiting"}, TURN_TIMEOUT_SECONDS)
        evidence["agent_statuses"] = sorted(self._seen)
        inputs = _inputs(folders.hooks / "permission-request.jsonl")
        if inputs:
            _record(evidence, "PermissionRequest", inputs[-1])
        if not inputs:
            return SmokeResult(
                AGENT_STATUSES, False, "no PermissionRequest input arrived for the waiting Write"
            )
        if not {"idle", "busy", "waiting"} <= self._seen:
            return SmokeResult(
                AGENT_STATUSES,
                False,
                f"claude agents --json showed {sorted(self._seen) or 'nothing'}, not idle, busy and waiting",
            )
        return SmokeResult(AGENT_STATUSES, True, "claude agents --json showed idle, busy and waiting")

    def _wait_status(self, launch: SmokeLaunch, wanted: set[str], timeout_seconds: int) -> bool:
        """Poll `claude agents --json` until the run's session shows one of `wanted`."""
        deadline = self._clock() + timeout_seconds
        while self._clock() < deadline:
            try:
                entries = self._api.agents(launch)
            except FactoryError as error:
                logger.warning("smoke: claude agents --json failed: %s", error.message)
                entries = []
            seen = {entry.status for entry in entries if entry.is_live and entry.status}
            self._seen |= seen
            if seen & wanted:
                return True
            self._sleep(STATUS_POLL_SECONDS)
        return False

    def _wait_inputs(self, path: Path, timeout_seconds: int) -> list[dict[str, Any]]:
        """Poll a probe log until the event it records has fired."""
        deadline = self._clock() + timeout_seconds
        while self._clock() < deadline:
            inputs = _inputs(path)
            if inputs:
                return inputs
            self._sleep(STATUS_POLL_SECONDS)
        return []

    def _wait_turn(self, launch: SmokeLaunch, folders: SmokeFolders, text: str, timeout_seconds: int) -> bool:
        """Poll the transcript until a user turn carries `text`."""
        deadline = self._clock() + timeout_seconds
        while self._clock() < deadline:
            lines = self._api.transcript(folders.config, folders.cwd, launch.session_id)
            if user_turns(lines, text):
                return True
            self._sleep(STATUS_POLL_SECONDS)
        return False

    def _pane(self) -> str:
        try:
            return " / ".join(line for line in self._api.capture().splitlines() if line.strip())[-400:]
        except FactoryError:
            return "the pane is gone"

    def _launch(
        self,
        binary: str,
        folders: SmokeFolders,
        permission_mode: str,
        prompt: str,
        session_id: str | None = None,
        settings: Path | None = None,
    ) -> SmokeLaunch:
        return SmokeLaunch(
            binary=binary,
            session_id=session_id or str(uuid.uuid4()),
            cwd=folders.cwd,
            settings=settings or folders.settings,
            config_folder=folders.config,
            permission_mode=permission_mode,
            model=self._provider.model_for(SMOKE_FAMILY),
            first_prompt=prompt,
            environment=environment(folders),
        )

    def _finish(
        self,
        pin: str,
        results: list[SmokeResult],
        evidence: dict[str, Any],
        scratch: Path,
        started: datetime,
    ) -> SmokeReport:
        """Write the evidence line, then drop a passing run's scratch folder and keep a failing one."""
        report = SmokeReport(
            pin=pin,
            results=tuple(results),
            evidence=redact(evidence),
            log=str(self._evidence_file(pin)),
            scratch=str(scratch),
            started=started,
        )
        self._write(report)
        (scratch / "auth.token").unlink(missing_ok=True)
        if report.passed:
            shutil.rmtree(scratch, ignore_errors=True)
        return report

    def _evidence_file(self, pin: str) -> Path:
        return self._tools / pin / "smoke-test.jsonl"

    def _write(self, report: SmokeReport) -> None:
        """One line per run, so a pass is the last word for that pin and a failure keeps its evidence."""
        path = self._evidence_file(report.pin)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as log:
                log.write(json.dumps(report.to_data()) + "\n")
        except OSError as error:
            # A run that proved the version is still a pass; the next start runs it again.
            logger.warning("the smoke evidence at %s was not written: %r", path, error)


def _new_session(launch: SmokeLaunch, prompt: str) -> SmokeLaunch:
    return SmokeLaunch(
        binary=launch.binary,
        session_id=str(uuid.uuid4()),
        cwd=launch.cwd,
        settings=launch.settings,
        config_folder=launch.config_folder,
        permission_mode=launch.permission_mode,
        model=launch.model,
        first_prompt=prompt,
        environment=launch.environment,
    )


def _entries(path: Path) -> list[dict[str, Any]]:
    """The probe entries one event wrote, in order: its real input and the two env names it kept."""
    entries: list[dict[str, Any]] = []
    for line in _lines(path):
        try:
            document = json.loads(line)
        except ValueError:
            continue
        if isinstance(document, dict) and isinstance(document.get("input"), dict):
            entries.append(document)
    return entries


def _inputs(path: Path) -> list[dict[str, Any]]:
    return [entry["input"] for entry in _entries(path)]


def _messaging_socket(path: Path) -> str | None:
    """The socket the SessionStart probe saw in its environment (AD-12, R64)."""
    for entry in reversed(_entries(path)):
        environment = entry.get("env")
        value = environment.get("CLAUDE_CODE_MESSAGING_SOCKET") if isinstance(environment, dict) else None
        if isinstance(value, str) and value:
            return value
    return None


def _read_secret(path: Path) -> str | None:
    """The messaging token, read once and never written anywhere else."""
    try:
        token = path.read_text(encoding="utf-8").strip()
    except OSError, UnicodeDecodeError:
        return None
    return token or None


def _lines(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except OSError, UnicodeDecodeError:
        return []


def _read_trust(path: Path, cwd: str) -> bool | None:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    projects = document.get("projects") if isinstance(document, dict) else None
    entry = projects.get(cwd) if isinstance(projects, dict) else None
    return entry.get(PRE_TRUST_KEY) if isinstance(entry, dict) else None


def _record(evidence: dict[str, Any], event: str, document: Mapping[str, Any]) -> None:
    """Log one real input and its field names, which is what DQ-2 and DQ-3 ask for."""
    evidence["hook_inputs"][event] = dict(document)
    evidence["hook_fields"][event] = field_names(document)


def failure_of(report: SmokeReport) -> FactoryError:
    """`CF606` naming the check that failed; the runner and the CLI both answer with it."""
    failure = report.failure
    if failure is None:
        raise FactoryError(ErrorCode.OK, "the smoke test passed")
    return FactoryError(ErrorCode.SMOKE_TEST_FAILED, failure_message(report.pin, failure))
