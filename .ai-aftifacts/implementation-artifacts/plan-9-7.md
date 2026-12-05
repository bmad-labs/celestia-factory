# Plan — Story 9.7: The Labs tab and the budget tell the truth

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** The Labs tab shows the run, the budget counts each reading once, and each status line names the
Role, the model and the subagent count (CAP-7, `SPEC.md:102-118`; `epics.md:2374-2401`; D7, D8, D9, D19;
FR-45, NFR-3; AD-13).

**Done.** Each of the six criteria has a test that fails before the change; the four gates pass; the Q2
measurement is recorded before the status-line code; G3 is confirmed before the pane code.

## Current state

- The placeholder id lives in the CLI instance: `self._placeholders` (`tmux_cli_api.py:40`), written at
  `:130`, dropped by `_drop_placeholder:132-135`. The runner's `LaunchSessionApi.new_window` never sees it,
  so `%5` kept printing the placeholder while `%6` was the Dev Agent (D7).
- Every stop closes the pane: `advance_stop_usecase._close_window:135-147` kills the window for every
  reason, and `refresh_session_status_usecase.py:144` kills a crash window. Nothing sets
  `remain-on-exit`, and nothing writes an end line (D8).
- The meter's first sighting of a session starts at `$0` regardless of when the reading was written:
  `sum_meters_usecase.py:158-164`; the Role comes from the registry only (`_role:178-183`), never from
  `sessions.jsonl` (D9, RD-3).
- The status line prints four fields: `StatusLinePresenter.of` (`status_line_presenter.py:15-31`) —
  `<name> · $cost · ctx · 5h`. The Role is in the registry (`Session.role`, `Session.profile`); the model,
  effort, display name and transcript path are in the `session.started` line
  (`launch_session_handler.py:236-254`).
- `TranscriptApi.subagents` answers `SubagentUsage(prompt, input_tokens)` (`transcript_api.py:8-14`): what
  ran, not what runs now.

## Gaps (flag, do not invent)

**G1 — the status-line input is unmeasured on 2.1.308 (Q2).** `status_line.md:11-13` fixes the printed line
but not where each field comes from, and `SPEC.md:234-240` says the input may lack the subagent count and
the effort. The Story starts with one captured input from `factory-lab`, recorded in its
`## Implementation Notes`; no code until that capture exists. This is a measurement step, not a guess.

**G2 — no "running now" subagent read.** `TranscriptApi` answers usage, not starts without ends
(`transcript_api.py:9-14`; `SPEC.md:237`). Recommendation when the input lacks the count: a pure rule over
the transcript's `.jsonl` lines (`Task` starts without a matching result), beside `subagents`, and one row
in `shared-domain.md` if the API grows. Tier detail.

**G3 — "keeps its pane" has no mechanism in the design.** `tmux.md`'s keep-pane row says the pane keeps its
scrollback, but a tmux pane closes when its command exits, and no code sets `remain-on-exit`. Recommendation:
`set-option -w remain-on-exit on` for the factory session and `respawn-pane -k -- sh -c "printf '%s\n'
'<line>'; exec sleep 86400"` after the process ends, so the pane stays with the line under the same id.
Confirm with the leader and prove it on `factory-lab`; tier detail, one sentence in `tmux.md`.

**G4 — RD-5's reasons vs one close rule.** RD-5 keeps a pane for `story-end`, `stop`, `crash`,
`window-closed`, `runtime-update` and closes it for `lab-destroyed`. Today every reason closes. Code only;
the reason is `step.end_reason` (`advance_stop_usecase.py:135`).

**G5 — the meter's Role source.** RD-3 says a session no longer in the registry takes its Role from the
`sessions.jsonl` line; `_role` reads the registry only. Code only.

## Files

| File | Change |
| --- | --- |
| `shared/api/impl/tmux_cli_api.py` + `shared/domain/apis/tmux_api.py` | `open_placeholder` sets `-p @celestia-placeholder 1` on its pane; `placeholders()` lists panes by that option and kills them; `print_pane_end(pane_id, line)` respawns per G3. |
| `modules/sessions/commands/handlers/launch_session_handler.py` | Before the first Lab Agent window of a Lab, kill every pane carrying the option; keep `new_window` unchanged. |
| `shared/domain/rules/pane_end_line.py` | New pure rule: `session ended <reason> at <time>` from `end_reason` and the record time. |
| `modules/sessions/usecases/advance_stop_usecase.py` | Keep the pane and print the line for every reason but `lab-destroyed`; close for that one (G4). |
| `modules/sessions/usecases/refresh_session_status_usecase.py` | A crash keeps its window and gets the line, instead of `kill_window:144`. |
| `modules/metering/usecases/sum_meters_usecase.py` | `_baseline:158-164` starts at the reading when its day is before today; `_role:178-183` falls back to the `sessions.jsonl` line (G5). |
| `modules/metering/models/presenters/status_line_presenter.py` | The six-field line, `0 sub` included. |
| `modules/metering/usecases/write_meter_reading_usecase.py` + `shared/domain/rules/status_line.py` | Read Role and Profile from the registry, model/effort/subagents from the input or the `session.started` line and the transcript (G1, G2). |
| `apps/statusline_app.py` | Pass the sessions log and the transcript reader; a missing transcript prints `0 sub`, never `—`. |
| Tests | `test_sum_meters_usecase.py`, `test_tmux_cli_api.py`, `test_advance_stop_usecase.py`, `test_statusline_app.py`, `test_write_meter_reading_usecase.py`, `test_launch_session_handler.py`. |

No new dependency; no meter-schema change.

## First failing test

`runtime/celestia/modules/metering/usecases/test_sum_meters_usecase.py`:

`test_should_add_zero_to_today_when_a_first_seen_session_has_a_reading_from_an_earlier_day`

Arrange: one reading file written yesterday with `cost_usd = 104.83`, no baseline state, and one new session
today with `cost_usd = 0.76`. Act: `target.execute(...)`. Assert: today's total is `0.76`, the old session's
Role comes from its `sessions.jsonl` line, and a second pass adds nothing. It fails today at
`sum_meters_usecase.py:158-164` (baseline `0.0`).

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 placeholder found by its pane option and killed by the runner; one pane per Agent | `test_should_kill_the_placeholder_pane_opened_by_another_instance_when_the_first_lab_agent_opens` in `test_tmux_cli_api.py` (two instances) + a `test_launch_session_handler.py` case |
| 2 an ended session keeps its pane with `session ended <reason> at <time>` | `test_should_keep_the_pane_and_print_the_end_line_when_a_session_ends` in `test_advance_stop_usecase.py`; `test_pane_end_line.py` for each reason |
| 3 a destroyed Lab closes its panes | `test_should_close_the_panes_when_the_lab_is_destroyed` |
| 4 an old first-seen reading adds $0; its Role comes from `sessions.jsonl` | the first test |
| 5 a new session today counts its whole cost | `test_should_count_the_whole_cost_when_a_new_session_starts_today` |
| 6 the exact status line with `0 sub` | `test_should_print_role_model_effort_and_zero_sub_when_the_line_renders` in `test_write_meter_reading_usecase.py`; the app case proves the same string end to end in `test_statusline_app.py` |

## Behaviour

- **Pane.** `open_placeholder` sets the user option; the runner's first Lab launch lists panes with it,
  kills them, then opens the Agent pane. A tab therefore ends with one pane per Agent.
- **End line.** The line is `session ended <end_reason> at <ISO-8601 UTC>`; the pane keeps the record's own
  time, and `lab-destroyed` closes the pane instead.
- **Meter.** A first-seen reading whose day is before today starts its baseline at that reading (adds $0);
  a reading of today starts at $0 (counts whole). A session absent from the registry takes its Role from
  its `sessions.jsonl` line; no read is deleted or reset.
- **Status line.** `<display name> · <Role> · <model> <effort> · <n> sub · $<cost> · ctx <%> · 5h <%>`,
  `0 sub` printed, `—` only for a value Claude Code never sent.

## Risks

- **The pane option on macOS tmux.** User options (`@`) need tmux 3.x; the private server is the only one
  used. Prove `set-option -p`/`show-options -p` on `factory-lab`, and keep the in-memory map as a fallback
  for the opener's own process.
- **The meter archive.** `_baseline` rewrites the baseline snapshot (`_save_state:185-192`); a rebaseline
  must not touch the reading files or the day total of other sessions. Test a second pass and a runner
  restart.
- **The transcript read.** The status line runs every 30 s; read the transcript's tail, not the whole file,
  and treat a missing or unreadable file as `0 sub` with no exception.
- **A dead pane cannot take keys.** G3's `respawn-pane -k` is the only way to print into it; a design that
  keeps the pane without respawning shows "Pane is dead" and nothing else.

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

UAT: on `factory-lab`, one Lab's tab shows one pane per Agent, a stopped session's pane keeps its end line,
and `status` totals match the meter files. BLOCKED until a court exists; the product's report is never the
observation.
