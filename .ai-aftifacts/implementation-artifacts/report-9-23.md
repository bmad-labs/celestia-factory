# Build report: Story 9.23 — One blocked or deaf session, one restart, one question

Branch: `story/9-23-one-blocked-or-deaf-session-one-restart-one-question`, cut from the 9.21 Story head
`16bde80f`. Build commit: `c74a1d1bf1a937f48e848a6008ad50b2094034bd`.

## What changed

- AC 1: `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1` in the `env` block of all seven
  `runtime/settings/*.json` files and in `session_environment.py`, so the process the Agent runs in
  carries it and not only the `--settings` file (probe 2 measured that Claude Code does not export it).
- AC 2: `TimeoutSettings` gains `deaf_wake_min`, `blocked_session_restart_min` and
  `session_restart_cap` (defaults 10, 10, 2). `WakeAgentHandler` writes one `deaf-session:<agent>`
  health problem when an idle session's wake stays unproven for `deaf_wake_min`, names the last wake
  it proved, clears it on a proven wake or a changed item set, and logs "reached no rung" once per
  wake id. `recorded_problems` reports the key as the `deaf-session` check.
- AC 3: `restart_limits.stuck_cause` / `stuck_due` decide the cause; `RestartOnSignalUseCase` adds a
  `signal-restart` step for a blocked, waiting or deaf session after
  `blocked_session_restart_min`, inside the `hold`, the pause and `session_restart_cap`, and writes
  one `session-restart-limit:<agent>` problem at the cap. `Relaunch` is unchanged, so `--resume` keeps
  the session id.
- AC 4: the sweep keys one Escalation per owner
  (`runner:obligation:owner:<owner>:<episode>:escalation`), names every overdue row and the cause
  (`deaf-session`, `blocked-session`, `claude-login`), and reads `escalations.jsonl` so one open
  question per owner holds. A restart-limit marker with no overdue row opens the same owner question.
  `reply_target` routes the answer to that owner as a `user-reply` item, and the watch writes it to the
  owner's inbox.

## Red, then green

| AC | First red, as run | Green |
| --- | --- | --- |
| 1 | `KeyError: 'CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY'` in `test_should_put_the_feedback_survey_off_in_the_agent_environment_when_a_role_session_starts`; 7 render failures, `AssertionError: None == '1'` | 123 passed (`test_render_settings.py`, `test_session_environment.py`, `test_prompt_draft.py`) |
| 2 | `TypeError: WakeAgentHandler.__init__() got multiple values for argument 'now'` in `test_should_write_one_deaf_session_problem_when_the_dm_bell_stays_unproven_for_deaf_wake_min`; the whole handler file was 43 failed | 43 passed (`test_wake_agent_handler.py`), 49 (`test_health_digest.py`) |
| 3 | `TypeError: RestartOnSignalUseCase.__init__() got multiple values for argument 'now'` in `test_should_restart_the_od_when_it_waited_on_a_prompt_for_blocked_session_restart_min`; `TypeError: TimeoutSettings.__init__() got an unexpected keyword argument 'deaf_wake_min'` | 32 passed (`test_restart_on_signal_usecase.py`), 23 (`test_restart_limits.py`), 113 (config tests) |
| 4 | `ValueError: too many values to unpack (expected 1, got 2)` in `test_should_open_one_escalation_naming_three_rows_when_asmoday_owns_three_overdue_items`; 5 sweep tests failed | 40 passed (`test_sweep_obligations_usecase.py`), 152 (watch and escalation tests) |

## Gates

| Command | Result |
| --- | --- |
| `ruff format --check` | 1182 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7311 passed in 503.16 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

## Deviations from the plan

1. `RestartOnSignalUseCase` also takes `config: ConfigRepository`, after `snapshots`. The plan's
   constructor line named only `snapshots`, but the use case needs `blocked_session_restart_min` and
   `session_restart_cap` and had no config source. `runner_app.py` passes `config_repository`.
2. The owner episode is the first 12 characters of the first grouped row key plus the row's
   `opened_at` (`YYYYmmddHH`), not the key prefix alone. With the prefix alone, a closed question whose
   rows are still overdue computes the same request id, and the record guard blocks the new question
   Q1 requires. `test_should_open_a_new_owner_escalation_when_the_first_is_closed` pins it.
3. The restart-limit recommendation is the marker's own message, not a count built in the sweep: the
   restart counter and last-restart time live in `RestartOnSignalUseCase`; the marker already names
   both. The cause-without-limit recommendation drops the plan's "restart k of cap" for the same
   reason.
4. The question is now `<display> has N overdue row(s): <keys>. The runner knows the cause: <cause>. How
   should the Factory go on?`, as the plan asks, so five existing sweep tests changed from the old
   `<story> has waited N min ...` wording to the new contract.
5. A healthy `BUSY` session also drops its stale restart-limit marker (`_recover`). The plan named only
   `IDLE`; a working session is not stuck, and the marker's own risk section asks for its removal.
6. The full suite ran on the Story branch, which holds 9.21 but not 9.27 (`eaf52f60`), as the task's
   worktree states. The merge into `feat/epic-9-reliability` is the run that adds 9.27.

## Not run

`TC-9.23-01` on `factory-lab` — NOT RUN: this session ran without the VM. Pre-build probes 1–2 were not
rerun; the approved plan and the probe report decide their outcome. No design, record kind, RPC method,
error code or config schema changed.

## UAT

NOT RUN.

## Round 2

Build commit: `52bf46e09f0e4135c89a76699db7ae9c899c853f`, on top of round 1 (`f7381f68`). Closes
`triage-9-23-r1.md` rows N1–N12. Red-first tests were added, run red, then made green.

| Row | Fix | Test |
| --- | --- | --- |
| N1 | `deaf-session:<agent>` clears on a proven wake, on an ack (no unacked item), on a session end (no entry or dead process), and on any non-idle status. `_recover` clears it, and the restart tick drops orphan keys. | `test_should_clear_the_deaf_problem_when_the_agent_acked_every_item`, `test_should_clear_the_deaf_problem_of_a_session_that_has_no_registry_entry`, `test_should_not_restart_a_session_whose_process_is_gone`, `test_should_clear_the_deaf_session_problem_when_the_session_is_no_longer_idle`, `test_should_clear_the_deaf_session_problem_when_the_session_ended` |
| N2 | The deaf clock starts at the first attempt for an item set, not at a landed rung; the no-rung warning logs once per Agent and item set. | `test_should_write_one_deaf_session_problem_when_no_rung_ever_lands` |
| N3 | `_ask_limits` wraps each owner in the row loop's `try`, so one refused write never stops the sweep. | `test_should_go_on_with_the_next_marker_when_one_owner_open_fails` |
| N4 | The owner question groups every overdue row (`overdue_rows`), not only the rows due to escalate. | `test_should_name_every_overdue_row_when_one_is_not_due_to_escalate` |
| N5 | A `session-restart-limit` marker from a previous Factory start is cleared on the first tick. | `test_should_clear_a_stale_restart_limit_marker_when_the_runner_starts` |
| N6 | `restart_reason` runs before the cap; a deploy or Profile restart is allowed at the cap and is not counted. | `test_should_take_the_deploy_restart_at_the_cap_when_the_session_runs_an_older_sha` |
| N7 | A registry entry whose process is not live is skipped, as `blocked_sessions` does (`is_live`, locks and pid command). | `test_should_not_restart_a_session_whose_process_is_gone` |
| N8 | `_cause` calls `stuck_cause` over the owner's session, so the question names the cause the restart uses. | `test_should_name_blocked_session_as_the_cause_when_a_waiting_session_has_a_deaf_key` |
| N10 | At the cap the first option is `Restart the Factory with celestia stop and celestia start`; the recommendation is re-rendered with the display name. | `test_should_offer_a_hand_restart_and_name_the_display_when_the_limit_is_reached` |
| N11 | The gap-lens tests from round 1 are committed with this build. | `test_should_clear_the_deaf_clock_when_other_items_wait`, `test_should_clear_the_deaf_report_when_other_items_wait`, `test_should_clear_the_deaf_session_problem_when_nothing_waits`, `test_should_name_the_last_proven_wake_when_a_later_wake_goes_deaf`, `test_should_name_blocked_session_as_the_cause_when_the_owner_waits_on_a_prompt`, `test_should_open_one_owner_escalation_when_a_limit_marker_and_rows_share_the_owner`, the cap dedupe and marker-time assertions |
| N12 | The new-episode test seeds an old owner-key episode, not a row key, and asserts the exact new episode id. | `test_should_open_a_new_owner_escalation_when_the_first_is_closed` |

Deviations and notes:

- `RestartOnSignalUseCase` also takes `locks: SessionLockApi` after `process`, for `is_live`. One
  further constructor deviation; `runner_app.py` passes `sessions.locks`.
- `_sessions` answers `None` on a registry read fault, so a failed read never clears deaf keys.
- `_deaf_health` in the restart tests seeds an overdue key; a deaf restart now also needs an unacked
  item, so the trigger test seeds one. That is the N1 contract, not a weakened assertion.
- A `deaf-session` key with no live registry entry is dropped on the next tick, which also answers
  E2's digest side without a digest change.
- Not changed: E7 (an item-set change drops the row as well as the clock; plan-accepted) and E8 (a hold
  set mid-shutdown is not read at relaunch; pre-existing for deploy restarts).

Gates, from the worktree root: `ruff format --check` 1182 files already formatted; `ruff check` All
checks passed; `pytest` 7329 passed in 454.60 s; `node --test "installer/**/test_*.mjs"` 37 pass, 0
fail.

## Round 3

Build commit: `b85442b2bc4172c271af94ec0df8a8fd3b21c0ea`, on top of round 2 (`a831ee26`). Closes edge-r2
F1-F5, gap-r2 M1-M2 and blind-r2 rows 1-2. Every fix ran red on its mutant, then green at the head.

| Row | Fix | Test / red on mutant |
| --- | --- | --- |
| F1 | A new item set re-arms `_reported`, so the key a restart cleared is rebuilt. | `test_should_report_again_when_a_new_item_set_replaces_a_cleared_deaf_cycle`: `['deaf-session:po'] == [..., ...]` |
| F2 | `_recover` resets `_stuck_restarts`, so a recovered session gets a second episode. | `test_should_give_a_recovered_session_a_second_restart_episode`: `NoneType.sessions` |
| F3 | `_ask_limits` names the owner's overdue rows; `_ask` returns whether it asked, and a row records its escalation only then. | `test_should_name_the_overdue_rows_when_the_restart_limit_opens_the_question`; `test_should_not_record_the_escalation_when_an_owner_question_is_already_open` |
| F4 | A marker whose Agent is not in the registry is cleared on the tick. | `test_should_clear_the_restart_limit_marker_of_a_session_that_ended_mid_run` |
| F5 | `_markers_cleared` is set after the read, so one fault does not disable the start clear. | `test_should_clear_the_restart_markers_after_a_health_read_fault` |
| M1 | The liveness guard is pinned with one unacked item. | `test_should_not_restart_a_dead_session_that_still_has_an_unacked_item`: a `signal-restart` step when the guard is removed |
| M2 | The `_clear_deaf` in `_recover` is pinned with a busy session and an unacked item. | `test_should_clear_the_deaf_key_when_a_busy_session_is_working_again` |
| blind 1 | A closed owner question reopens: `overdue_actions` takes a `reopen` set, and the episode carries the close time. | `test_should_open_a_new_owner_question_when_the_first_is_closed_and_the_rows_stay_overdue`: no second command; `test_should_offer_the_escalation_again_when_the_owner_question_closed` |
| blind 2 | Only a known non-idle status clears the deaf key; an unknown `claude agents` status keeps it. | `test_should_keep_the_deaf_session_problem_when_the_agent_status_is_unknown` |

Gates, from the worktree root: `ruff format --check` 1182 files already formatted; `ruff check` All
checks passed; `pytest` 7339 passed in 443.94 s; `node --test "installer/**/test_*.mjs"` 37 pass, 0 fail.

## Round 4

Build commit: `b33df5f01b9a1a14680b7a5a59e241aa6e2dab4f`, on top of round 3 (`254bc6a6`). Closes
blind-r3 and gap-r3, plus the two pins.

| Row | Fix | Test / red on mutant |
| --- | --- | --- |
| High | `_settle` resets `_stuck_restarts` only after `blocked_session_restart_min` healthy, or when the deaf key disappears (proven wake or ack); a `STARTING` tick is not a recovery. | `test_should_hit_the_cap_when_a_starting_tick_sits_between_two_stuck_episodes`: with an immediate reset the third episode restarts and no marker opens. |
| Medium | `_report_deaf` rebuilds when the key is absent while the same items still wait. | `test_should_rebuild_the_deaf_problem_when_the_key_is_cleared_for_the_same_items`: `['deaf-session:po']`. |
| Low | `_closed_at` skips an opening line whose `opened_at` did not parse. | `test_should_ignore_a_damaged_escalation_line_when_the_owner_episode_is_read`: `TypeError: '>' not supported ... NoneType`. |
| Pin 1 | The dead-session test asserts the liveness branch cleared the deaf key. | `assert health.problems() == []` red when `_clear_deaf` leaves the branch. |
| Pin 2 | Two closes: the third question differs from both, so the newest close is the one used. | `test_should_use_the_newest_close_when_a_second_episode_ends`: with `min` the third id equals the second. |

The round-2 second-episode test now waits `blocked_session_restart_min` while healthy before the next
episode, which is the new recovery rule.

Gates, from the worktree root: `ruff format --check` 1182 files already formatted; `ruff check` All
checks passed; `pytest` 7343 passed in 493.18 s; `node --test "installer/**/test_*.mjs"` 37 pass, 0 fail.

## Round 5

Build commit: `86bcc5b28fa26d9268e03fe54fc71ba2142f3d6f`, on top of the round-4 head (`f22cd4ea`). Closes
blind-r4 plus the three gap-r4 pins. Every test ran red on its mutant, then green at the head.

| Row | Fix | Test / red on mutant |
| --- | --- | --- |
| High | A `STARTING` tick neither clears the deaf key (`_recover`) nor counts as healthy time (`_settle`), so the deaf restart count survives a relaunch and the cap binds. | `test_should_hit_the_cap_on_the_second_deaf_episode_when_boot_tick_keeps_the_key`: with the boot tick clear restored, no `session-restart-limit` marker and no question. |
| Medium | A closed line whose `opened_at` does not parse still contributes its record id as the episode segment, so `reopen` keeps the owner and the overdue rows ask again. | `test_should_reopen_the_owner_question_when_the_closed_line_holds_no_time`: no command when the unparsed close is dropped. |
| Low | `_problem_open` catches `ValueError` too, so a damaged health read keeps the one-report guard. | `test_should_not_write_a_second_problem_when_the_health_read_raises_a_value_error`: `ValueError` escaped the wake command. |
| Pin 1 | The proven-wake reset (`_deaf_seen` diff) is pinned. | `test_should_reset_the_restart_count_when_a_proven_wake_clears_the_deaf_key`: the second episode hits the cap and no step exists. |
| Pin 2 | The ack reset is pinned; the test acks every waiting item, including the restart notice. | `test_should_reset_the_restart_count_when_the_agent_acks_its_work`. |
| Pin 3 | The fault guard's `True` is pinned. | `test_should_not_write_a_second_problem_when_the_health_read_faults`: with `False`, a second problem is written. |

Gates, from the worktree root: `ruff format --check` 1182 files already formatted; `ruff check` All
checks passed; `pytest` 7349 passed in 580.54 s; `node --test "installer/**/test_*.mjs"` 37 pass, 0 fail.

## Round 6

Build commit: `7d1a776dde9af4498ce32842b9562a227906e7c7`, on top of `f42ac561`. Closes blind-r5 plus the
STARTING pin from gap r5. Every fix ran red on its mutant, then green at the head.

| Row | Fix | Test / red on mutant |
| --- | --- | --- |
| High | A blocked, waiting or booting status is the stuck condition: the wake handler keeps the deaf key, and `_health_problems` answers `None` on a fault so the tick changes no key, clock or count. | `test_should_keep_the_deaf_session_problem_when_the_session_waits_on_a_prompt`; `test_should_not_count_a_health_read_fault_as_a_recovery` (fault restarts again and writes no marker). |
| High | The owner episode uses the last closed question in log order, parsed or not; a damaged newer close contributes its record id. | `test_should_use_the_damaged_close_when_it_is_the_newest`: with the older parsed close winning, the id ends with the wrong segment and the test fails. |
| Medium | `_recover` keeps `_stuck_since` across a `STARTING` tick, so the next deaf attempt waits `blocked_session_restart_min` from the restart. | `test_should_keep_the_stuck_clock_across_a_boot_tick`: the idle tick two minutes later restarts again. |
| Pin | The `_settle` `STARTING` early return is pinned. | `test_should_not_count_a_lingering_boot_as_healthy_time`: `{} == {'po': 1}` with the early return removed. |

The round-5 deaf-cap test now advances `blocked_session_restart_min` after the idle tick, because the clock
survives the boot.

Gates, from the worktree root: `ruff format --check` 1182 files already formatted; `ruff check` All
checks passed; `pytest` 7353 passed in 522.10 s; `node --test "installer/**/test_*.mjs"` 37 pass, 0 fail.

## Round 7

Build commit: `d8189842d0ad00f29998c59e90f7321b2318489e`. Pins the keep-key rule for a `blocked` status
(`test_should_keep_the_deaf_key_when_the_session_is_blocked`): the key stays and the restart count is not
reset; red with the blocked-branch `_forget` restored. Gates: `ruff format --check` 1182 files;
`ruff check` clean; `pytest` 7354 passed in 490.99 s; `node --test` 37 pass.

## Round 8

Build commit: `741127fc0f46f824edf1af5d8afe5637706e959f`, on top of `b298d4a1`. Closes blind-r6.

| Row | Fix | Test / red on mutant |
| --- | --- | --- |
| High | The `_deaf_seen` difference is deleted; the restart count resets on a `BUSY` status, an ack, or `blocked_session_restart_min` of healthy time, so a new item that clears the key re-arms nothing. | `test_should_not_restart_again_when_a_new_item_clears_the_deaf_key`: with the difference restored, a second `signal-restart` step appears. |
| Medium | The restart notice id carries `entry.started_at`, so two restarts of one session write two notices. | `test_should_write_a_notice_for_each_restart_of_one_session`: `1 == 2` notices with the session id alone. |

The proven-wake reset test now uses a `BUSY` tick, which is the reset the row keeps.

Gates, from the worktree root: `ruff format --check` 1182 files already formatted; `ruff check` All
checks passed; `pytest` 7356 passed in 535.18 s; `node --test "installer/**/test_*.mjs"` 37 pass, 0 fail.

## Round 9

Build commit: `550c653f01fac8e8a3a38ab04c27e926b1b1ed1c`. A session that ends (no registry entry, or a dead process) clears its
restart count and clock with its deaf key, so the next session of the same Agent starts a fresh episode;
`test_should_reset_the_restart_count_when_a_session_ends` is red at the old head (cap 1 leaves the marker
and no step) and green after. Gates: `ruff format --check` 1182 files; `ruff check` clean; `pytest` 7357
passed in 541.23 s; `node --test` 37 pass.
