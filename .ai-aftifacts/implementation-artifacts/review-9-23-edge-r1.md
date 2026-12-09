# Review 9.23, edge-case hunter, round 1

Scope: `16bde80f...f7381f68`, product files only (`git diff 16bde80f f7381f68 -- runtime/`). Lens:
forgotten corner cases. Skill: `bmad-code-review`, `review-prompts/edge-case-hunter.md`.

Read at `f7381f68` in an own copy at `$TMPDIR/celestia-review-edge-9-23/`. No VM, no UAT, no planning
artifact touched, no process left running. The Story's touched tests run green in the copy:
`147 passed` (sessions wake/restart, restart rules, digest) and `192 passed` (sweep, watch, escalation
rules and entity). Six probe tests written in the copy prove E1, E2 and E3 below.

Context read: `epics.md:2758-2780`, `spec-9-23-…md`, `plan-9-23.md`, `report-9-23.md`,
`obligations.md:76-99`, `P_HEALTH.schema.json`, `configuration.md:111-113,157`, AD-1, AD-26, D31.

Verdict: **FAIL**. One high finding. A `deaf-session` health key outlives the idle state that justified
it, and the restart use case trusts the key alone. A healthy session, a replaced session or a session
that only just started waiting is restarted from a stale row.

| Severity | Count |
| --- | --- |
| high | 1 |
| medium | 4 |
| low | 4 |

## Findings

### E1 (high) — a stale `deaf-session` key restarts a session that is not deaf

`runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:192`:

```python
onset = self._stuck_since.setdefault(agent, deaf_since.get(agent, now))
```

`deaf_since` comes from `_deaf_since` (`:249-260`), which trusts every `deaf-session:<agent>` key in
`registry/health.json` and never checks the key against the current session. `_recover` (`:231-240`)
removes a stale `session-restart-limit` marker but not a stale `deaf-session` key:

```python
self._health.remove(f"{RESTART_LIMIT_KEY}{agent}")
```

Two proven inputs:

1. A `deaf-session:po` key 30 minutes old; `po` is `busy` (the wake proved itself, but `rewake_inboxes`
   only rings `idle` sessions, so the handler never ran `_done`). The next tick that sees `po` idle
   creates a `signal-restart` step. Probe:
   `test_probe_stale_deaf_key_restarts_a_recovered_session_that_got_busy_without_a_wake_call`.
2. A `deaf-session:po` key 40 minutes old; `po` is `waiting`. `stuck_cause` answers `blocked-session`,
   but `onset` is seeded from the deaf key's `since`, so the restart is due on the first tick, not after
   `blocked_session_restart_min`. Probe
   `test_probe_a_stale_deaf_key_makes_a_newly_waiting_session_due_at_once`.

Consequence: a healthy session is killed, up to `session_restart_cap` times, then the owner question
opens with a false cause. A `deaf-session` key left by a session that ended (factory stop, failed
relaunch) does the same to the next session that holds the same agent id. Test: none. The only deaf
restart test (`test_should_restart_a_deaf_idle_session_when_its_problem_lasts_blocked_session_restart_min`)
plants the key and proves the trigger, not the key's lifetime.

Fix: tie the key to the session. Keep `deaf-session:<agent>:<session_id>` and ignore a key whose
session id is not the live entry's. Cheaper: remove `deaf-session:<agent>` in `_recover` and in the
wake handler's no-entry and non-idle branches (E2), and re-arm `_reported` when the session id changes,
so a resumed session reports again instead of trusting a key from before the restart.

### E2 (medium) — the deaf key is not cleared when the session ends or leaves `idle`

`runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py:106-108` (no entry):

```python
if entry is None:
    self._states.pop(command.agent_id, None)
    logger.info("%s: no session to wake", command.agent_id)
```

`:129-131` (`status != IDLE`):

```python
if status != SessionStatus.IDLE:
    logger.debug("%s: status %s, no wake", entry.agent_id, status)
    return WakePresenter(entry.agent_id, state.wake_id if state is not None else None)
```

Neither branch calls `_forget` (`:207-214`), so `health.json` keeps `deaf-session:<agent>`.

Proven input 1: a deaf key was written while idle; the session shows a pane prompt (`waiting`); one
wake call returns at `:129-131` and the key stays. Probe
`test_probe_deaf_problem_survives_a_session_that_turns_waiting`. The digest then reports the
`deaf-session` check for a session that is `blocked-session`, and E1 seeds the blocked clock from it.

Proven input 2: the agent has no registry entry (ended session or failed relaunch) and the key is 2 hours
old. `RestartOnSignalUseCase` has no entry to `_recover`, so the key stays and
`recorded_problems` still yields `Problem("deaf-session", "po", …)`. Probe
`test_probe_deaf_key_of_an_ended_session_stays_and_reports_forever`. Only
`ArchiveStaleHealthUseCase` removes it, after `HEALTH_PROBLEM_TTL_HOURS = 24`.

Fix: call `_forget(command.agent_id)` in the no-entry branch and `_forget(entry.agent_id)` in the
non-idle branch. On the digest side, drop a `deaf-session:<agent>` key with no live registry entry.

### E3 (medium) — a second overdue row is recorded as escalated but never named

`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:245-267`: `_escalate` groups only
the rows in `state.escalating` this pass, calls `_ask`, then unconditionally writes the row's own record:

```python
self._write_overdue(row, action, now)
```

Input: owner `delivery-manager` has row A (deadline `NOW-30`) and row B (deadline `NOW-25`), both past
`rering_cap` and with their health record. Loop 1 opens the owner question for A. Loop 2, after 10
minutes, B is escalation-due; `_owner_question_open` is true, so `_ask` opens nothing, but
`_write_overdue(B, escalation)` appends `obligation.overdue` with `action: escalation`. B is named in no
question, and `overdue_actions` (`obligations.py:127-133`) will never raise it again because its own
escalation record exists. Probe
`test_probe_second_row_of_one_owner_is_marked_escalated_without_being_named`.

Consequence: the row's only escalation is silent. AC4 says the one question names every overdue row.
The plan's Q2 accepted "no comment in the MVP", but it also said the later row "rides its own rering and
health rows"; this row has already spent both.

Fix: write the escalation record only when `_ask` actually opened a question that names the row, or
have `_ask` add the newly due row to the open question. A deferred record also works: keep the row
escalatable for the next episode.

### E4 (medium) — at the cap the question promises a restart the runner will not make

`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:305-309`:

```python
options=(
    ("Keep waiting for the runner's restart", "Park the Story")
    if cause is not None
    else ("Ring the owner again and keep waiting", "Park the Story")
),
```

`restart_on_signal_usecase.py:198-200` never restarts again once `_stuck_restarts` reaches the cap:

```python
if self._stuck_restarts.get(agent, 0) >= settings.session_restart_cap:
    self._write_limit(entry, cause, settings.session_restart_cap, now)
    return record
```

Input: `session-restart-limit:delivery-manager` exists, the DM session is `blocked`, and a row is
due. The question offers "Keep waiting for the runner's restart" and "Park the Story". Probe
`test_probe_at_the_cap_the_question_still_offers_a_runner_restart` records the first option. Neither
option can be acted on while the owner is still stuck, and the reply (`reply_target`) lands in that
stuck owner's inbox. Only `celestia stop`/`start` recovers the session.

Fix: choose the options on `marker is not None` and name the recovery the runner will not do itself
(for example "Restart the owner's session by hand with `celestia stop` and `celestia start`"). Or let
one restart past the cap happen when the User answers.

### E5 (medium) — the question names `deaf-session` when the restart used `blocked-session`

`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:359-366`:

```python
if owner in state.deaf:
    return DEAF_SESSION
if owner in state.blocked:
    return BLOCKED_SESSION
```

`stuck_cause` (`restart_limits.py:10-20`) answers `deaf-session` only for an `idle` entry; a
`waiting`/`blocked` entry is `blocked-session` even when a stale `deaf-session` key exists. Input: probe
`test_probe_deaf_problem_survives_a_session_that_turns_waiting` plus a `waiting` registry entry. The
owner question says "The runner knows the cause: deaf-session" and the recommendation says "restarts …
when a session is deaf-session", while the runner restarted it once for `blocked-session` and will not
restart it for deaf.

Consequence: the User reads the wrong cause; the question and the restart disagree. This is the same
stale-key root as E1/E2, at the display layer. Test: none.

Fix: derive the cause with `stuck_cause` over the live session, not from the raw key sets; keep the
recorded key as the deaf input only for an `idle` entry.

### E6 (low) — `_forget` clears the one-log marker for every Agent

`runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py:211`:

```python
self._no_rung_logged.clear()
```

Input: Agent A's wake reached no rung (logged once); Agent B proves its wake, so `_forget("b")` runs.
A's next wake reaches no rung again and logs a second time. Test
`test_should_log_reached_no_rung_once_per_wake_when_the_keys_rung_stays_shut` covers one Agent only.

Consequence: the "once per wake" promise holds only while no other Agent clears. Log noise, no state
damage.

Fix: `self._no_rung_logged.discard(agent_id)`.

### E7 (low) — an item-set change removes the deaf problem, not only the clock

`wake_agent_handler.py:139-143` calls `_forget` when `state.item_ids != item_ids`, and `_forget`
(`:207-214`) removes the `deaf-session:<agent>` row. The plan says "a different item set starts a new
clock"; removing the open problem is a stronger step.

Input: a deaf key exists for a session; one new notice or digest item lands; the key is removed and the
row ends. Under item churn (digest items every 15 minutes, re-rings, notices) the session never reports
deaf and never restarts. The spec accepted the clock reset; the row loss is the part the plan did not
name.

Fix: on an item-set change, clear `_started` and let the clock restart, but keep the problem until a
proven wake or the session leaving `idle`.

### E8 (low) — a hold set mid-shutdown does not stop the relaunch

`runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:290-308` relaunches every
`DONE` step without reading `control.json`; only `_stuck_step:194-196` reads the hold. Input: the User
restarts or holds the session after the step is saved but before `AdvanceStop` ends it. The runner
relaunches it anyway.

Consequence: a hold taken while the stop runs is not honoured for that step. This is pre-existing for
deploy restarts; the new stuck path creates more steps, so more chances to see it. Test: none.

Fix: check `ControlState` in `_relaunch_done` too, and drop or park the step when the Agent is held.

### E9 (low, plan-accepted) — the limit marker outlives the counter across a runner restart

`restart_on_signal_usecase.py:213-229` writes `session-restart-limit:<agent>` once (`_limit_written`).
The counter `_stuck_restarts` is memory. After a runner restart the counter is zero but the marker stays,
so `_ask_limits` (`sweep_obligations_usecase.py:269-275`) opens the owner question with "the restart
limit is reached" while the runner is starting its first restarts again.

Input: write the marker, restart the runner, keep the session stuck. The first sweep loop reads the
marker before `_recover` (which needs a healthy session) can remove it. `plan-9-23.md:514-517` names
this risk and says report it, no migration. Test: none.

Fix for a later Story: read the marker's `since` against the runner's start time, or clear restart-limit
markers on runner start.

## Checked, no finding

| Corner case | Result |
| --- | --- |
| A wake proven just before the deadline | handled: the `busy` and item-acked branches run before `_report_deaf` (`wake_agent_handler.py:113-125`, `:146`). Test `test_should_clear_the_deaf_session_problem_when_a_wake_is_proven`; the exact 9:59 boundary has no test |
| Two wakes in flight | handled: one runner worker, one `_states` entry per Agent; `_send_carried` bypasses the state; an item-set change resets by design (`:139-143`). E7 is the row consequence. Tests `test_should_keep_the_deaf_clock_when_the_last_rung_starts_the_wake_again`, `test_should_clear_the_deaf_clock_when_other_items_wait` |
| A session `waiting` and `blocked` at once | structurally impossible: `SessionStatus` holds one value (`session_status.py:5-13`). Two problems for one Agent can coexist; E5 is the wrong cause. Tests `test_restart_limits.py:108` parametrizes both statuses |
| A restart while the User holds | handled before the step: `restart_on_signal_usecase.py:194-196`; tests `test_should_not_restart_a_stuck_session_when_the_factory_holds`, `…_when_the_factory_is_paused`. A hold set after the step is E8 |
| A restart that fails to launch | handled: `_relaunch_failed:311-322`, three attempts then one `restart` health problem; test `test_should_drop_the_step_and_open_the_restart_problem_when_three_relaunches_are_refused`. The deaf key left behind is E2 |
| The cap at exactly the limit | handled: `>= session_restart_cap`, so `cap=2` allows restart 1 and 2, then one marker; test `test_should_write_one_restart_limit_problem_when_the_cap_is_reached`. The question at the cap is E4 |
| A restart of the DM itself (owner of the obligation) | handled by composition: no special case in `stuck_cause` or `_stuck_step`; the notice, restart, marker and owner key all use the same Agent id. No DM-specific test. At the cap the answer waits with the stuck DM (E4) |
| Two overdue rows of one owner with different deadlines | failure: E3 |
| A reply to a closed issue | handled: comments are read before the issue state (`watch_github_usecase.py:167-181`, then `:190-202`); tests `test_should_write_the_answer_then_close_when_the_user_comments_and_closes_the_issue`, `test_should_stop_watching_when_the_user_closes_the_issue`; the owner route is `test_should_write_the_owner_item_when_the_user_answers_an_obligation_escalation` |
| A health problem for a session that ended | failure: E1 and E2 |
| A Factory stop mid-restart | handled: `restart_on_signal_usecase.py:101-103` returns for a non-`RESTART` record, and `StopFactoryUseCase._joined_step` keeps the in-flight step without relaunch (`stop_factory_usecase.py:82-97`). No test for the combination |
| Deletion check | no product code removed; no orphan or newly dead symbol found |
| Claims (report, plan) | not run: the launch message named no claims file |

## Probe files and command

Files added in the copy only, never the repo:

- `$TMPDIR/celestia-review-edge-9-23/runtime/celestia/modules/sessions/usecases/test_probe_edge_9_23_r1.py`
  — four tests, `4 passed`.
- `$TMPDIR/celestia-review-edge-9-23/runtime/celestia/modules/clocks/usecases/test_probe_edge_two_deadlines.py`
  — two tests, `2 passed`.

Command used for every run:

```bash
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q <files>
```

## AC trace (edge lens)

| AC | Trace | Result |
| --- | --- | --- |
| 1 | settings `env` and `session_environment` carry the survey key; no corner found in the diff | PASS |
| 2 | one `deaf-session` key while idle, one log per wake, clear on proof; the key's lifetime is E1/E2/E7 | FAIL at the lifetime |
| 3 | restart at `blocked_session_restart_min` inside hold and cap; the stale onset is E1, the mid-shutdown hold is E8 | FAIL at the stale clock |
| 4 | one owner question, every row, cause and reply route; E3 (silent second row), E4 (cap options), E5 (cause) | FAIL |
