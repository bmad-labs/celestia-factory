---
id: '9.23'
title: 'One blocked or deaf session, one restart, one question'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: '19d73797'
deferred: []
---

# 9.23 One blocked or deaf session, one restart, one question

Source: `epics.md:2758-2780`. Requirements: FR-17, FR-27. Spine: AD-1 session exceptions
(`ARCHITECTURE-SPINE.md:128`, the runner restarts a session blocked on a pane prompt or deaf to its wakes),
AD-26 sweep (one Escalation per owner, naming the cause). Design: `designs/09-story-pipeline/obligations.md`
"The sweep" step 3 and "A session that cannot act" (`:76-90`), `P_HEALTH.schema.json` checks `deaf-session`
and `blocked-session`, `configuration.md` (`deaf_wake_min` 10, `blocked_session_restart_min` 10, env
`CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY`), `modules.md` rows `RestartOnSignalUseCase` (`:98`) and
`WakeAgentCommand` (`:108`), `designs/README.md` D31. Proposal sections 4.5 and 10.2 (N2, N5); decision D4
(the runner restarts). Findings J6 (`tests/uat/run/2026-12-08-01/findings.md`), N2 and N5
(`tests/uat/run/2026-12-08-02/findings.md`).

As the User,
I want a session stuck on a pane prompt or deaf to its wakes to be restarted by the runner, and asked about once,
So that one stuck Agent never freezes the court and my answers lead to an action (FR-17, FR-27, AD-1, AD-26;
journeys 2026-12-08, J6, N2, N5).

## Story

- **J6 (2026-12-08-01).** The OD sat at a permission prompt from about 21:05 to the stop. The sweep opened three
  Escalations (#147-#149), one per overdue `item:` row, each recommending "Restart the owner's session". No Role
  can restart one session. The User answered all three at 22:01; the replies went to the DM, which read them as
  the digest.
- **N2 (2026-12-08-02).** At 03:41:14 the DM's wake turn w-4 failed (`authentication_failed`). Its transcript
  holds `factory-wake` w-1..w-4 only; the bell file holds w-1..w-13. The runner logged
  "delivery-manager: wake w-N reached no rung" 734 times (`evidence/final/no-rung-count.txt`). The keys rung stayed
  shut because the pane showed Claude Code's survey "How is Claude doing this session? (optional)"
  (`evidence/final/panes/DomainKeeper.txt`): `prompt_has_draft` (`shared/domain/rules/prompt_draft.py:24-33`)
  reads any prompt-line text as a draft. The DM stayed deaf after the login came back at 04:35; it worked once
  more only because the OD sent it a `SendMessage`.
- **N5.** Runner Escalations #161 and #162 recommended "Restart the owner's session"; the User chose it at
  04:47:25; the answers went to the deaf DM and stayed unread.
- **Where the code stands.** `wake_agent_handler.py:131-145`: after a `BELL` rung lands and stays unproven, the
  next call starts at `KEYS`; a refused `KEYS` logs "reached no rung" and keeps the old state, so the same
  warning repeats every tick and nothing else happens. `RestartOnSignalUseCase._add_due`
  (`modules/sessions/usecases/restart_on_signal_usecase.py:124-140`) restarts only `IDLE` sessions, for a deploy
  or a Profile limit (`shared/domain/rules/restart_limits.py:10`). `health_digest.py:135-139` raises
  `blocked-session` for a `blocked` or `waiting` session, and nothing acts on it.
  `sweep_obligations_usecase.py:153-186` (`_escalate`) keys one Escalation per row
  (`request_key(row.key, "escalation")`).

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | every Role's settings | the session env sets `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1`, so no survey line shuts the keys rung | `epics.md:2767-2768` |
| 2 | a wake that stays unproven while its session is `idle` for `deaf_wake_min` | the runner writes one `deaf-session` health problem that names the session and its last proven wake | `epics.md:2770-2771` |
| 3 | a session in `blocked-session` or `deaf-session` for `blocked_session_restart_min` | the runner restarts it inside the Profile restart limits and the `hold` flag, and the restarted Agent reads its inbox and decides its next step | `epics.md:2773-2775` |
| 4 | an owner with several overdue rows, or a restart limit reached | one Escalation opens for that owner, names every overdue row and the cause the runner knows, and the User's answer reaches the owner as a `user-reply` item that names the issue | `epics.md:2777-2779` |

## Implementation Notes

### AC 1 — the survey is off

Every `runtime/settings/*.json` `env` block (for example `operations-director.json:30-40`) gains
`"CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY": "1"`, beside `CLAUDE_CODE_RETRY_WATCHDOG`. The design settings
(`designs/05-claude-code-integration/settings/dev.settings.json`) already hold it.
`shared/domain/rules/test_render_settings.py` checks it for every Role.

### AC 2 — `deaf-session`

- `TimeoutSettings` (`shared/domain/entities/config.py:33-47`) gains `deaf_wake_min: int = 10` and
  `blocked_session_restart_min: int = 10`.
- `WakeState` (`wake_agent_handler.py:40-46`) gains `first_sent_at`, kept across the "start again" cycle for the
  same items (`:124-127` resets it only when other items wait). When the session is `idle` and
  `now - first_sent_at >= deaf_wake_min`, the handler adds one health problem `deaf-session` with the session
  name and the last proven wake id, through `HealthProblemRepository` (the restart use case already writes one
  this way, `restart_on_signal_usecase.py:121`). A proven wake clears it.
- The "reached no rung" warning (`:145`) logs once per wake id, not every tick.
- `shared/domain/rules/health_digest.py:36` gains `DEAF_SESSION = "deaf-session"` beside `BLOCKED_SESSION`.

### AC 3 — the runner restarts a stuck session

- `RestartOnSignalUseCase._add_due` (`restart_on_signal_usecase.py:124-140`) gains one more cause: a session whose
  `blocked-session` (status `blocked` or `waiting`) or `deaf-session` problem has lasted
  `blocked_session_restart_min`. The `IDLE` filter (`:130`) applies to the existing causes only.
- The step uses the existing shutdown order (notice, final save, SIGTERM, SIGKILL; `AdvanceStopUseCase`) with
  `end_reason: signal-restart` (AD-1). A stuck session cannot save; the order already ends it after its save
  wait (the 2026-12-08-02 stop force-ended the DM and the OD after 192 s). The relaunch is the existing one
  (`--resume <session id>`), so the Agent keeps its context, reads its inbox at boot and decides (AD-26).
- A Factory `hold` or a pause (`shared/domain/entities/control.py:35-50`, `holds`) stops the restart, as it stops
  every other restart.

### AC 4 — one Escalation per owner, the cause, and the reply

- `_escalate` (`sweep_obligations_usecase.py:153-186`) keys by owner, not by row:
  `request_key(f"owner:{row.owner}", "escalation")` plus the open-issue check, so a later overdue row of the
  same owner adds no second issue while the first is open (`obligations.md`, "The sweep" step 3). The question
  lists every overdue row of that owner.
- The question names the cause the runner knows: `blocked-session`, `deaf-session` (from AC 2), or
  `claude-login` (Story 9.28, when built). With a cause, the recommendation is what the runner already did
  ("the runner restarted <name> at <time>; the restart limit is reached") instead of "Restart the owner's
  session".
- The reply: `reply_item` (`shared/domain/rules/github_watch.py:186-200`) sends a runner-opened question to the DM
  (`answered_by`). For an obligation Escalation it goes to the owner named in its key. `REPLY_HINT` (`:32`)
  already names the issue number.

### Layers

- Pure rules (`health_digest.py`, `restart_limits.py`, the owner key) stay in `shared/domain/rules/` (D18).
- The wake state stays in the handler's memory; a runner restart starts the clock again, which delays a
  `deaf-session` by at most `deaf_wake_min`.

### Design decisions settled

1. **The restart limit** (User, 2026-12-08). A new setting `session_restart_cap` (default 2) counts runner
   restarts of one stuck session per Factory start; the next stuck state opens the owner's Escalation
   (`obligations.md`, `configuration.md`, `factory-config.schema.json`, spine AD-1). `TimeoutSettings` gains
   `session_restart_cap: int = 2`.

## AC to test

| AC | Test |
| --- | --- |
| 1 | `shared/domain/rules/test_render_settings.py` — `test_should_disable_the_feedback_survey_when_any_role_settings_render` |
| 2 | `modules/sessions/commands/handlers/test_wake_agent_handler.py` — **first, from the run:** `test_should_write_one_deaf_session_problem_when_the_dm_bell_stays_unproven_for_deaf_wake_min`, then `test_should_clear_the_deaf_session_problem_when_a_wake_is_proven`, `test_should_log_reached_no_rung_once_per_wake_when_the_keys_rung_stays_shut`; `shared/domain/rules/test_prompt_draft.py` — `test_should_read_the_survey_line_as_a_draft_when_it_shows` (pins why AC 1 is needed) |
| 3 | `modules/sessions/usecases/test_restart_on_signal_usecase.py` — **first, from the run:** `test_should_restart_the_od_when_it_waited_on_a_prompt_for_blocked_session_restart_min`, then `test_should_restart_a_deaf_idle_session_when_its_problem_lasts_blocked_session_restart_min`, `test_should_not_restart_a_stuck_session_when_the_factory_holds`, `test_should_resume_the_same_session_id_when_a_stuck_session_restarts` |
| 4 | `modules/clocks/usecases/test_sweep_obligations_usecase.py` — **first, from the run:** `test_should_open_one_escalation_naming_three_rows_when_asmoday_owns_three_overdue_items` (#147-#149), then `test_should_name_deaf_session_as_the_cause_when_the_owner_is_deaf`, `test_should_open_the_owner_escalation_when_the_restart_limit_is_reached`; `shared/domain/rules/test_github_watch.py` — `test_should_send_the_reply_to_the_row_owner_when_the_escalation_is_an_obligation_escalation` |

## Pre-build probes

Run on `factory-lab` before the build, with one throwaway session on the pinned Claude Code 2.1.308 and a scratch
settings file. The docs describe 2.1.337. A different result changes this spec before any code.

1. **The survey stays off after a failed turn** (proposal 10.5 probe 2). Start the session with
   `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1` in the settings `env`, force one failed turn (point
   `ANTHROPIC_BASE_URL` at a closed port for one turn, then restore it), and capture the pane:
   ```bash
   tmux -L probe capture-pane -p -t s | grep -c "How is Claude doing"
   ```
   Pass: `0`. Record the result in `## Verification`.
2. **The doorbell after a failed turn** (proposal 10.5 probe 3). With the Factory's `FileChanged` `asyncRewake`
   doorbell hook, force one failed turn, then append two lines to the bell file:
   ```bash
   echo "[probe-wake id=p-1] New work" >> "$BELL"; sleep 20; echo "[probe-wake id=p-2] New work" >> "$BELL"
   ```
   Pass when the transcript shows both lines as user turns. If it does not, N2's cause is Claude Code's, the
   restart in AC 3 is the only cure, and this spec says so in `## Verification` before the build.

The proposal's probe 1 (`PermissionRequest`) belongs to Story 9.27.

## UAT

`tests/uat/testcases/TC-9.23-01-one-blocked-or-deaf-session-one-restart-one-question.md`. NOT RUN until the build.

## Verification

Built on the branch `story/9-23-one-blocked-or-deaf-session-one-restart-one-question`, commit
`c74a1d1bf1a937f48e848a6008ad50b2094034bd` (code and tests), cut from the 9.21 Story head `16bde80f`.

Tests, one red run per AC before its implementation:

| AC | First red | Green |
| --- | --- | --- |
| 1 | `test_should_put_the_feedback_survey_off_in_the_agent_environment_when_a_role_session_starts`: `KeyError: 'CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY'` | 123 passed in the three rule files |
| 2 | `test_should_write_one_deaf_session_problem_when_the_dm_bell_stays_unproven_for_deaf_wake_min`: `TypeError: WakeAgentHandler.__init__() got multiple values for argument 'now'` | 43 passed in `test_wake_agent_handler.py`; 49 in `test_health_digest.py` |
| 3 | `test_should_restart_the_od_when_it_waited_on_a_prompt_for_blocked_session_restart_min`: `TypeError: RestartOnSignalUseCase.__init__() got multiple values for argument 'now'`; `TimeoutSettings(**{"deaf_wake_min": 4})`: `TypeError: unexpected keyword argument 'deaf_wake_min'` | 32 passed in the restart use case, 23 in `test_restart_limits.py`, 113 in the config tests |
| 4 | `test_should_open_one_escalation_naming_three_rows_when_asmoday_owns_three_overdue_items`: `ValueError: too many values to unpack (expected 1, got 2)` | 40 passed in the sweep, 152 in the watch and escalation tests |

Gate commands (AGENTS.md 9), from the worktree root:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1182 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7311 passed in 503.16 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

The full suite ran on the Story branch, which holds 9.21 but not 9.27 (`eaf52f60`); the branch merge
into `feat/epic-9-reliability` re-runs it with 9.27.

`TC-9.23-01` — NOT RUN. The build session ran without the VM. Pre-build probes 1-2 — NOT RUN on
`factory-lab`; the probe report (`probe-report-2026-12-08-epic-9-followup.md`, probes 2-3) supplies the
survey control (`feedbackSurveyRate: 1`) and the doorbell timing the build is based on.

### Round 2

Build commit `52bf46e09f0e4135c89a76699db7ae9c899c853f` closes `triage-9-23-r1.md` N1-N12. Key
lifetime: the `deaf-session` key clears on a proven wake, an ack, a session end and any non-idle status.
The deaf clock starts at the first attempt. The owner question names every overdue row and the cause
`stuck_cause` answers. Tests: 49 wake, 38 restart, 46 sweep, 309 in the touched modules. Gates:
`ruff format --check` 1182 files; `ruff check` clean; `pytest` 7329 passed in 454.60 s; `node --test`
37 pass. `TC-9.23-01` — NOT RUN.

### Round 3

Build commit `b85442b2bc4172c271af94ec0df8a8fd3b21c0ea`. A closed owner question reopens while its rows
are still overdue, with a new episode key; the marker question names the rows; a new item set re-arms the
one-report guard; an unknown `claude agents` status keeps the deaf key; recovery resets the restart
count, clears an ended session's marker, and retries the start clear after a health fault. Gates:
`ruff format --check` 1182 files; `ruff check` clean; `pytest` 7339 passed in 443.94 s; `node --test`
37 pass. `TC-9.23-01` — NOT RUN.

### Round 4

Build commit `b33df5f01b9a1a14680b7a5a59e241aa6e2dab4f`. The restart count resets only on a real
recovery (a proven wake, an ack, or `blocked_session_restart_min` healthy), so the cap binds across
`STARTING` ticks; the wake handler rebuilds a deaf key cleared for the same items; a damaged opening
line is ignored. Gates: `ruff format --check` 1182 files; `ruff check` clean; `pytest` 7343 passed in
493.18 s; `node --test` 37 pass. `TC-9.23-01` — NOT RUN.

### Round 5

Build commit `86bcc5b28fa26d9268e03fe54fc71ba2142f3d6f`. A `STARTING` tick keeps the deaf key and does
not count as healthy time, so the deaf restart cap binds; an unparsed closed escalation still reopens its
owner with the record id as the episode; a `ValueError` from the health read keeps the one-report guard.
Gates: `ruff format --check` 1182 files; `ruff check` clean; `pytest` 7349 passed in 580.54 s;
`node --test` 37 pass. `TC-9.23-01` — NOT RUN.

### Round 6

Build commit `7d1a776dde9af4498ce32842b9562a227906e7c7`. A blocked, waiting or booting status keeps the
deaf key, clock and count; a failed health read changes nothing; the owner episode uses the newest close
by log order, parsed or damaged. Gates: `ruff format --check` 1182 files; `ruff check` clean; `pytest`
7353 passed in 522.10 s; `node --test` 37 pass. `TC-9.23-01` — NOT RUN.

### Round 8

Build commit `741127fc0f46f824edf1af5d8afe5637706e959f`. The restart count resets on a `BUSY` status, an
ack, or confirmed healthy time only, so a new item that clears the deaf key no longer re-arms the cap;
a restart notice id carries the session's run start. Gates: `ruff format --check` 1182 files;
`ruff check` clean; `pytest` 7356 passed in 535.18 s; `node --test` 37 pass. `TC-9.23-01` — NOT RUN.

### Round 9

The ended-session reset (gap r7): an ended session clears its restart count and stuck clock, so the next
session does not inherit them. `ruff format --check` 1182 files; `ruff check` clean; `pytest` 7357 passed in
519.98 s; `node --test` 37 pass, 0 fail. `TC-9.23-01` — NOT RUN (batched pass).

UAT: the standalone case was not run in the batched pass; the RETRO-9-05 journey (`tests/uat/run/2026-12-10-01/`, verdict PASS) exercises this Story's shapes. The journey logged 0 `reached no rung` and no pane prompt.
