from dataclasses import dataclass


@dataclass(frozen=True)
class SmokeCheck:
    """One behaviour the Factory needs from the pinned Claude Code (AD-22, R18, R61)."""

    id: str
    title: str


@dataclass(frozen=True)
class SmokeResult:
    """What one check saw; `detail` is the one line the User reads when it fails."""

    check: SmokeCheck
    passed: bool
    detail: str


SETTINGS_HOOKS = SmokeCheck(
    "settings-hooks", "the --settings hooks run while the project sets disableAllHooks: true"
)
PRE_TOOL_USE_DENY = SmokeCheck("pre-tool-use-deny", "a PreToolUse deny cancels the tool call")
STOP_FAILURE_INPUT = SmokeCheck("stop-failure-input", "a real StopFailure input arrives")
MESSAGING_SOCKET = SmokeCheck("messaging-socket", "a line on the messaging socket arrives as a user turn")
FILE_CHANGED_WAKE = SmokeCheck("file-changed-wake", "FileChanged with asyncRewake wakes an idle session")
AGENT_STATUSES = SmokeCheck("agent-statuses", "claude agents --json shows idle, busy and waiting")
STATUS_LINE_COST = SmokeCheck("status-line-cost", "the status line carries a cumulative cost.total_cost_usd")
PRE_TRUST = SmokeCheck("pre-trust", "the pre-trust key starts the session with no trust dialog")

# In the order the smoke test runs them: two headless turns, then the one interactive session, then one
# short session each for the failing turn and for the waiting permission prompt.
HEADLESS_CHECKS: tuple[SmokeCheck, ...] = (SETTINGS_HOOKS, PRE_TOOL_USE_DENY)
INTERACTIVE_CHECKS: tuple[SmokeCheck, ...] = (
    PRE_TRUST,
    MESSAGING_SOCKET,
    STATUS_LINE_COST,
    FILE_CHANGED_WAKE,
)
FAILING_CHECKS: tuple[SmokeCheck, ...] = (STOP_FAILURE_INPUT,)
WAITING_CHECKS: tuple[SmokeCheck, ...] = (AGENT_STATUSES,)
CHECKS: tuple[SmokeCheck, ...] = (
    *HEADLESS_CHECKS,
    *INTERACTIVE_CHECKS,
    *FAILING_CHECKS,
    *WAITING_CHECKS,
)
