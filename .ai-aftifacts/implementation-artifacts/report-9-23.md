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
