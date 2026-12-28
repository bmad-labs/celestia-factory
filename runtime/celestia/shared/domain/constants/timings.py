from datetime import timedelta

from celestia.shared.domain.enums.role import SHARED_ROLES

HELP_STEP_TIME_LIMIT = timedelta(minutes=5)
ESCALATION_DEFAULT_DEADLINE = timedelta(hours=24)
DISAGREEMENT_EXCHANGE_CAP = 10
# An Agent may do the work first and ack its inbox item last. Measured: a push came 57 s before the ack, and
# the User was asked about finished work. Two minutes cover that case twice; a longer window would also
# settle an item with older work that has nothing to do with it.
OUTCOME_BEFORE_ACK_WINDOW = timedelta(minutes=2)
# An Agent at work reads its inbox when its turn ends, and the User is not asked before. Measured: a message
# waited 75 minutes behind a helper that ran long tests. After two hours past the deadline the User is asked
# also about an Agent that seems to work.
CATCH_UP_LIMIT = timedelta(hours=2)
REVIEW_CYCLE_CAP = 5
# After the loop cap a Story gets one replan, then a rescue.
LAB_LOOP_CAP = 3
LAB_REPLAN_CAP = 1
HEALTH_DIGEST_INTERVAL = timedelta(minutes=15)
# A recorded health problem the Delivery Manager already read rings again after this much awake time.
HEALTH_REMINDER_INTERVAL = timedelta(hours=2)
# A Lab or a claim is stuck after this long with no new record. The window is two digest periods: one long
# Dev turn (a build plus an App Validator run) easily crosses 15 minutes and must clear, and 45 minutes
# would let a stuck Lab burn three periods. The design package gives no value; the measurement is the
# digest period itself (`HEALTH_DIGEST_INTERVAL`).
HEALTH_STALL_WINDOW = timedelta(minutes=30)
# After a merge to `staging`, CI runs and the App Validator sweeps the Holdout Scenarios. The readiness
# grade waits for both, from the PR's `merged_at`, so an early read never reports a false drop. The value
# is the health digest's window: a Quality Contract run and a Holdout sweep each fit inside one digest
# period, and two periods cover a queue behind another run without hiding a silent CI for a whole hour.
READINESS_SETTLE_WINDOW = timedelta(minutes=30)
PARKED_STORIES_PER_LAB = 2
# Every deploy restarts every Agent, and one product merged 22 Proposals in one day: one hour between two
# deploys gives one restart for all merges in between (AD-9).
RUNTIME_DEPLOY_INTERVAL = timedelta(minutes=60)
# launchd starts an ended runner again after about 10 s, so three starts tell a broken tree from one bad
# moment within a minute (AD-1).
RUNTIME_START_LIMIT = 3
# A new runtime that cannot read `main` could never receive its repair. The deploy itself needs GitHub, so ten
# loops, about ten minutes, without one read is rarely the network (AD-1).
RUNTIME_PROOF_LOOPS = 10
# The start check takes a few seconds; the first run of a changed dependency downloads it (AD-9).
START_CHECK_TIMEOUT = timedelta(seconds=120)
# Lab n serves its app on ports from LAB_PORT_BASE + LAB_PORT_STEP * n.
LAB_PORT_BASE = 4000
LAB_PORT_STEP = 100
# A wall clock ahead of the monotonic clock by more than this means the Mac slept.
SLEEP_GAP = timedelta(seconds=60)
SHUTDOWN_GRACE = timedelta(seconds=10)
SEND_KEYS_QUIET_TIME = timedelta(minutes=5)
# Keeps the meter fresh during long subagent runs and idle time.
STATUS_LINE_REFRESH_INTERVAL = timedelta(seconds=30)
# Installation tokens live 1 h; renewing at 55 min leaves 5 min of margin.
APP_TOKEN_RENEWAL_INTERVAL = timedelta(minutes=55)
# A hung git or GitHub call is killed after this and counts as GitHub not answering (CF501).
GIT_COMMAND_TIMEOUT = timedelta(seconds=120)
GITHUB_CALL_TIMEOUT = timedelta(seconds=30)
# `ssh -G` reads ~/.ssh/config only, but a `Match exec` line runs a command; every CLI call reads origin.
SSH_CONFIG_TIMEOUT = timedelta(seconds=10)
# GitHub writes go one at a time at most this often, to stay under the secondary rate limit (github.md).
GITHUB_WRITE_INTERVAL = timedelta(seconds=1)
# A rate-limited write waits at most this long inside one call, then the Agent retries with the same id.
GITHUB_RATE_LIMIT_WAIT = timedelta(seconds=60)
TRANSCRIPT_KEEP = timedelta(days=30)
# `claude agents --json` takes about 0.19 s; a 5 s tick keeps a wake well inside the
# 5-minute help clock.
RUNNER_TICK_INTERVAL = timedelta(seconds=5)
# Clocks run in minutes; a 60 s loop caps `factory/state` at one commit and push a minute.
RUNNER_LOOP_INTERVAL = timedelta(seconds=60)
# A diary, memory and Wiki Proposal save is a few tool calls.
FINAL_SAVE_TIMEOUT = timedelta(seconds=180)
# An unacked inbox item older than one tick, on an idle session, means its wake was lost.
INBOX_REWAKE_AGE = RUNNER_TICK_INTERVAL
# One rung lands per call, and the next `tick` proves it or escalates after this window: it covers the
# socket hop and the turn start, and leaves `celestia inbox` free in between (AD-12).
WAKE_PROOF_WINDOW = timedelta(seconds=10)
# A typed `/compact` line has this long before the health problem. The step moves on only when the
# compaction is done, and 24 of them took 19 to 57 s on 2026-12-23 and 2026-12-24.
COMPACT_REPORT_WAIT = timedelta(minutes=3)
# `compaction.md`: a typed `/compact` line still in the prompt this long is submitted again, at most
# COMPACT_SUBMIT_RETRIES times, before the health problem above.
COMPACT_SUBMIT_CHECK = timedelta(seconds=2)
COMPACT_SUBMIT_RETRIES = 2
# One Ctrl-U removes one wrapped row of the prompt. The focus note has about 230 characters, so it fills seven
# rows in the narrowest window that shows its end.
COMPACT_CLEAR_ROWS = 20
# `compaction.md`: the restore message waits this long for the checkpoint read before it is sent again.
RESTORE_READ_WAIT = timedelta(minutes=5)
# The inbox socket is local: a connect that takes longer means the session is gone.
MESSAGING_SOCKET_TIMEOUT = timedelta(seconds=1)
# About 1 + Escalations + 2 x Silver PRs calls a minute, far under GitHub's 5,000 an hour.
GITHUB_WATCH_INTERVAL = RUNNER_LOOP_INTERVAL
# An append holds the record file lock for milliseconds; 1 s keeps a write inside the runner's
# 2 s answer to a hook.
RECORD_LOCK_WAIT = timedelta(seconds=1)
# The CLI connects to the runner socket in 1 s and waits 30 s for the answer; every method answers
# within that time.
RUNNER_CONNECT_TIMEOUT = timedelta(seconds=1)
RUNNER_ANSWER_TIMEOUT = timedelta(seconds=30)
# A hook answers Claude Code within its own 5 s, so its runner call waits 2 s and then decides locally.
HOOK_ANSWER_TIMEOUT = timedelta(seconds=2)
# How long `celestia start` waits for a freshly bootstrapped runner to open its socket.
RUNNER_START_WAIT = timedelta(seconds=10)
# A stop waits per session for its final save, then for the SIGTERM grace, then for up to three ticks to
# record the end: the 180 s timeout and the grace each end at most one tick late, and `celestia stop`
# polls `control.status` this long before it boots the launchd job out.
STOP_WAIT = FINAL_SAVE_TIMEOUT + SHUTDOWN_GRACE + 3 * RUNNER_TICK_INTERVAL
# The stop poll asks `control.status` this often; each answer reads two small files.
STOP_POLL_SECONDS = 1.0
# NFR-7: no command leaves the User without a progress line for more than 5 s. The stop wait easily runs
# past a minute, so it prints a line at this interval. The line prints after the next poll has answered, so
# the wait budgets a whole poll plus the worst-case answer below, not the cost it last measured: with the
# 1 s poll the printed gap is about 2 s, and a poll that stalls for the whole bound cannot push it past 5 s.
STOP_PROGRESS_SECONDS = 5.0
# The stop wait answers its own `control.status` in this window: the runner's 30 s default would leave the
# User with no line for 30 s, and the cadence above budgets this whole bound, so a stalled answer cannot
# break the 5 s promise. It is the same 2 s a hook gives the runner.
STOP_POLL_ANSWER_TIMEOUT = HOOK_ANSWER_TIMEOUT
# A GitHub hiccup fails one run and the next succeeds; 3 failed runs in a row (3 minutes of `loop`)
# is a lasting problem worth a health problem. [ASSUMPTION], to tune with real runs.
TIMER_FAILURES_BEFORE_HEALTH_PROBLEM = 3
# `claude --version` answers in well under a second; the first run after an install can wait for
# the macOS Gatekeeper scan of the new binary. [ASSUMPTION], to tune with a real install.
CLAUDE_VERSION_TIMEOUT = timedelta(seconds=10)
# `claude agents --json` answers in about 0.19 s.
CLAUDE_AGENTS_TIMEOUT = timedelta(seconds=2)
# `claude auth status --json` reads the local credential store and may wait for the keychain.
# [ASSUMPTION], to tune with a real macOS keychain prompt.
CLAUDE_AUTH_STATUS_TIMEOUT = timedelta(seconds=10)
# A `claude` that ends this soon after its launch failed to start rather than finished a turn: one retry,
# then a health problem (AD-1). [ASSUMPTION], to tune with real crashes.
LAUNCH_CRASH_WINDOW = timedelta(seconds=10)
# `claude agents --json` can miss one call with no consequence; two in a row is a lasting problem (AD-1).
AGENTS_FAILURES_BEFORE_PROBLEM = 2
# `pbpaste` answers in milliseconds; this only guards against a hung pasteboard. [ASSUMPTION]
CLIPBOARD_READ_TIMEOUT = timedelta(seconds=2)
# The login helper reads the clipboard this often, and asks `control.login status` every 5 ticks.
LOGIN_CLIPBOARD_POLL = timedelta(seconds=1)
LOGIN_STATUS_POLL = timedelta(seconds=5)
# A login shell that runs the User's profile scripts; a hung one must not stop a launch.
LOGIN_ENV_TIMEOUT = timedelta(seconds=10)
# `claude auth login` prints its authorize URL before it waits for the code; a slow first start can take
# a few seconds longer. [ASSUMPTION], to tune with a real login on the VM.
LOGIN_URL_TIMEOUT = timedelta(seconds=20)
# A stopped `claude auth login` ends on SIGTERM at once; this only keeps a cancel from waiting on it.
LOGIN_STOP_TIMEOUT = timedelta(seconds=5)
# After the code, `claude auth login` makes one HTTPS token exchange and then saves the credential and
# ends. The coordinator waits on that end before it reads `auth status`, so this wait plus the status
# read must fit the CLI's RUNNER_ANSWER_TIMEOUT or the caller loses the answer to a socket timeout.
LOGIN_CODE_TIMEOUT = RUNNER_ANSWER_TIMEOUT - CLAUDE_AUTH_STATUS_TIMEOUT
# tmux answers in milliseconds; this only guards against a hung server. [ASSUMPTION]
TMUX_COMMAND_TIMEOUT = timedelta(seconds=10)
# `pmset -g batt` answers in milliseconds; this only guards against a hung call. [ASSUMPTION]
PMSET_TIMEOUT = timedelta(seconds=5)
# `caffeinate` ends on SIGTERM at once; this only keeps a pause from waiting on a child that does not.
CAFFEINATE_STOP_TIMEOUT = timedelta(seconds=5)
# `control.start` runs git on the runner before it answers: at most six network calls (gate clone,
# gate fetch, `staging` push, one fetch and push again after a rejected push, work fetch), each
# ended by GIT_COMMAND_TIMEOUT; its local git commands take seconds. Then it launches the shared
# Agents: the login env once, its own `claude agents` call, and per Agent one `claude agents` call and
# at most three tmux calls (has-session, new-session, new-window), each ended by its timeout.
RUNNER_START_ANSWER_TIMEOUT = (
    6 * GIT_COMMAND_TIMEOUT
    + LOGIN_ENV_TIMEOUT
    + CLAUDE_AGENTS_TIMEOUT
    + len(SHARED_ROLES) * (CLAUDE_AGENTS_TIMEOUT + 3 * TMUX_COMMAND_TIMEOUT)
)
# `celestia start` returns once the runner made the tmux session; `celestia open` may come first.
ITERM_VIEW_SESSION_WAIT = timedelta(seconds=10)
# The view waits for that session by asking tmux again this often; tmux answers in milliseconds.
ITERM_VIEW_POLL_INTERVAL = timedelta(seconds=0.25)
# The window probe only reads System Events; a TCC prompt nobody answers must not stall `open` twice.
ITERM_PROBE_TIMEOUT = timedelta(seconds=2)
# The first `osascript` call waits until the User answers the macOS automation prompt.
# [ASSUMPTION], to tune with a real first run.
OSASCRIPT_TIMEOUT = timedelta(seconds=60)
