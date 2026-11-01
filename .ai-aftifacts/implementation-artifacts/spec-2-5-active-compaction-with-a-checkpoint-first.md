---
title: 'Story 2.5: Active compaction with a checkpoint first'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/compaction.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/compaction-state.schema.json'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/wake.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/hooks.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/tmux.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
deferred:
  - summary: >-
      A session whose checkpoint never arrived stays in phase `checkpoint-requested` for the rest of the
      session: the runner records one health problem and never compacts it, as the acceptance criterion
      says. The next compaction (usually Claude Code's backstop) resets the step through `SessionStart`
      with source `compact`.
    evidence: >-
      `epics.md` Story 2.5 "Given no checkpoint arrives Then the runner rings once more, then records a
      health problem and does not compact"; the state schema has four phases and no "gave up" one.
    location: runtime/celestia/modules/sessions/usecases/compact_session_usecase.py
    severity: low
  - summary: >-
      `written_at` in `meter/<session_id>.state.json` is the moment the current step, or in phase `normal`
      the current idle clock, began; the file is rewritten only when a field changes. The schema describes
      the file as written each tick, which would reset that clock every 5 s.
    evidence: >-
      `05-claude-code-integration/compaction-state.schema.json` `written_at` (a plain date) and the file's
      `description`; the idle trigger needs `active_compact_idle_min` minutes from the last work.
    location: runtime/celestia/shared/domain/entities/compaction_state.py
    severity: low
  - summary: >-
      The 5-minute restore window counts the restore messages this runner process sent; a restart before
      the checkpoint read re-sends the message once, then records the health problem. The design gives no
      durable counter and the state file has no field for one.
    evidence: >-
      `compaction.md` "not seen within 5 min → one more restore message; then a health.digest problem";
      `compaction-state.schema.json` keeps `additionalProperties: false`.
    location: runtime/celestia/modules/sessions/usecases/compact_session_usecase.py
    severity: low
  - summary: >-
      The runner sees the checkpoint read only through the runner socket: `celestia records show` moves the
      phase to `normal`, while a read of the file that bypasses the CLI (for example `cat`) is not seen and
      takes the 5-minute retry path.
    evidence: >-
      `compaction.md` "the runner sees the Agent's `celestia records show` of that checkpoint"; the CLI is a
      thin client of the runner socket (D20), and no hook reports a read.
    location: runtime/celestia/modules/reading/usecases/show_record_usecase.py
    severity: low
---

<intent-contract>

## Intent

**Problem:** Claude Code compacts a session on its own schedule, and a session compacted without a saved
checkpoint loses the decisions and open threads of its current task. The runner decides nothing about
compaction today: the `PreCompact` report is only counted, and `meter/<session_id>.state.json` is written
by nobody.

**Approach:** a `CompactSessionUseCase` on every `tick` that keeps one session's compaction step in
`meter/<session_id>.state.json`: it rings a checkpoint doorbell through the wake path, waits in awake time,
sends `/compact <focus note>` through the socket and then gated `send-keys`, and sends the restore message
after `SessionStart` with source `compact`. The `PostToolUse` hook reads the same state file and adds the
"checkpoint due" note while the session is busy past `late_checkpoint_at`.

## Boundaries & Constraints

**Always:** the checkpoint record is a `handover.written` with `scope: checkpoint` of the same Agent; the
doorbell, the focus note and the restore message carry the exact text of `compaction.md`; the `/compact`
line goes through the messaging socket first and the same gates as a wake for `send-keys`; every wait is
awake time (`AwakeDuration`), so a Mac sleep never expires it; the step state survives a runner restart;
`compactions_unplanned` in the registry is the one unplanned count.

**Never:** a second compaction without a checkpoint; a blocking wait in the one worker thread; a state
file field the design schema does not name; a hook that writes `.factory/`; edits to `epics.md`,
`sprint-status.yaml`, `designs/`, `_bmad/`, `.claude/skills/`, `.agents/skills/` or `_input/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Context trigger | `context_tokens` ≥ `active_compact_at` × window, idle, no checkpoint | one checkpoint doorbell, phase `checkpoint-requested` | — |
| Idle trigger | idle ≥ `active_compact_idle_min`, ≥ `active_compact_idle_min_tokens`, cost above baseline or no baseline | the same doorbell | — |
| Idle, too few tokens | idle 60 min, 90 K tokens | nothing | — |
| Idle, quiet session | cost equal to `quiet_baseline_cost_usd` | nothing, even after 40 min | — |
| Restore finished | phase back to `normal`, first idle tick | `quiet_baseline_cost_usd` saved once | — |
| No checkpoint | two waits of `checkpoint_wait_min` | one more doorbell, then a health problem, no compaction | — |
| Checkpoint, idle | phase `checkpoint-requested`, record seen | `/compact <focus note>` on the socket, phase `compact-sent` | — |
| No `PreCompact` in 30 s | phase `compact-sent` | the focus note typed through the gates once | gates shut: retried next tick |
| Still no `PreCompact` | 30 s after the keys | a health problem, no more keys | — |
| `SessionStart` `compact` | report arrives | phase `restore-sent`, restore message through the wake path | message not sent: retried next tick |
| No checkpoint read in 5 min | phase `restore-sent` | one more restore message, then a health problem | — |
| Checkpoint read | `records show --record handover --id <id>` | phase `normal`, `checkpoint_due` false | — |
| Busy past `late_checkpoint_at` | no checkpoint | `checkpoint_due: true`; the hook note after each tool call | — |
| Checkpoint saved while busy | `handover.written` scope checkpoint | `checkpoint_due: false`, note stops | — |
| `PreCompact` `auto`, or `manual` with no checkpoint | report | `compactions_unplanned` + 1; restore still sent, naming the latest checkpoint | — |
| A state file that does not read | a half-written file | treated as no state, the step starts again | logged as a warning |
| A meter reading that does not read | no reading for the session | no trigger, no state rewrite | logged by the meter store |

</intent-contract>

## Code Map

**New — domain**
- `shared/domain/enums/compaction_phase.py` — `NORMAL`, `CHECKPOINT_REQUESTED`, `COMPACT_SENT`, `RESTORE_SENT`.
- `shared/domain/entities/compaction_state.py` — `CompactionState` for
  `05-claude-code-integration/compaction-state.schema.json`; `to_document`, `from_document`,
  `same_content` (ignores `written_at`, so an unchanged state is not rewritten).
- `shared/domain/repositories/compaction_state_repository.py` — `read(session_id)`, `save(state)`.
- `shared/domain/rules/compaction.py` — `CONTEXT`, `idle_due`, `context_due`, `checkpoint_is_due`,
  `focus_note`, `checkpoint_note`, `context_pct`.
- `shared/domain/rules/send_keys_gate.py` — `may_type_keys`, the four gates the wake path already uses.
- `shared/domain/rules/session_message.py` — `user_turn_line`, the one JSON line an inbox socket takes.

**New — `sessions`**
- `models/requests/compact_session_request.py`, `usecases/compact_session_usecase.py`.

**New — `guarding`**
- `usecases/note_checkpoint_due_usecase.py` — the `PostToolUse` note.

**New — files**
- `shared/files/repositories/json_compaction_state_repository.py` — one `meter/<session_id>.state.json`,
  replaced whole through `replace_file`.

**Changed**
- `shared/domain/rules/doorbell.py:12` — `checkpoint_message`, `restore_message`, `carried_line`, beside
  `line`; the restored text is `compaction.md`'s exact text.
- `shared/domain/entities/meter.py:118` — `MeterState` stays the cost baseline file; the compaction state is
  the new entity, so no name collision.
- `modules/sessions/commands/wake_agent_command.py:12` — `message`, the line body a caller carries.
- `modules/sessions/commands/handlers/wake_agent_handler.py:87` — a message wake sends the carried line
  through the three rungs; `_type_keys` uses `send_keys_gate.may_type_keys`.
- `modules/sessions/usecases/register_session_start_usecase.py:26` — source `compact` sets
  `phase: restore-sent` and the latest checkpoint id.
- `modules/sessions/usecases/count_compaction_usecase.py:22` — a manual report with no checkpoint in
  `compact-sent` counts unplanned.
- `modules/sessions/sessions_controller.py:36`, `sessions_module.py:28` — the tick entry
  `sessions.compact-sessions` after `sessions.refresh-status`.
- `modules/guarding/guarding_controller.py:69`, `guarding_module.py:23` — `post_tool_use` reports the
  message and then answers the note.
- `modules/guarding/models/responses/hook_decision_response.py:20` — `context(text)`.
- `modules/reading/usecases/show_record_usecase.py:31` — a served checkpoint of the caller's session moves
  its phase to `normal`; `reading_controller.py:35` passes the caller.
- `apps/runner_app.py:404`, `:495` — the stores and the use cases of the tick, the register report, the
  compaction counter and the read. `apps/hook_app.py` keeps its call: the hook process builds the state
  store inside `guarding_module.controller`.
- `runtime/settings/*.json` (5) — `PostToolUse` matcher `*`, keeping the `SendMessage` report.

**Read-only evidence**
- `modules/sessions/commands/handlers/wake_agent_handler.py:147` — the rung order and the proof window a
  message wake must not reuse.
- `modules/sessions/usecases/restart_on_signal_usecase.py:176` — the notice, then
  `bus.execute(WakeAgentCommand(...))`, the order this Story follows.
- `shared/api/impl/system_clock_api.py:25` — `awake_since`, the sleep-skipping clock.
- `shared/files/repositories/file_meter_repository.py:11` — `STATE_SUFFIX`, already skipped by the reader.

## Tasks & Acceptance

**Execution:**
- `shared/domain/enums/compaction_phase.py`, `entities/compaction_state.py`,
  `repositories/compaction_state_repository.py`,
  `shared/files/repositories/json_compaction_state_repository.py` -- the state and its one file.
- `shared/domain/rules/compaction.py`, `rules/doorbell.py`, `rules/send_keys_gate.py`,
  `rules/session_message.py` -- the texts, the triggers and the one gate.
- `modules/sessions/…` -- the request, the use case, the controller and module entries, the wake command
  and handler, the register and count use cases.
- `modules/guarding/…` -- the note use case, the controller and module, the answer shape.
- `modules/reading/…` -- the checkpoint read that ends the restore.
- `apps/runner_app.py`, `runtime/settings/*.json` -- the wiring and the matcher.
- Tests beside each subject; the UAT cases and the run in `tests/uat/run/2026-11-01-18`.

**Acceptance Criteria:**
- Given a session whose `context_tokens` reach `active_compact_at` × `autocompact_window`, or that is idle
  `active_compact_idle_min` minutes with at least `active_compact_idle_min_tokens` tokens and a meter cost
  above `quiet_baseline_cost_usd` (or no baseline), when it is idle and has no checkpoint since its last
  compaction, then the runner rings the checkpoint doorbell and waits up to `checkpoint_wait_min` for a
  `handover.written` with `scope: checkpoint`.
- Given no checkpoint arrives, then the runner rings once more, records a health problem, and does not
  compact.
- Given the checkpoint exists and the session is idle, then the runner sends `/compact <focus note>` through
  the messaging socket, and with no `PreCompact` report (`trigger: manual`) in 30 s uses gated `send-keys`.
- Given the `SessionStart` report with source `compact`, then the runner sends the restore message, and with
  no `celestia records show` of that checkpoint in 5 minutes sends it once more, then records a health
  problem.
- Given a session that finished its restore and stays idle with no new turn, then the runner saves
  `quiet_baseline_cost_usd` at its first idle tick, and the idle trigger does not fire again until the meter
  cost rises above it.
- Given an idle session below `active_compact_idle_min_tokens` tokens, then the idle trigger does not fire.
- Given a busy session past `late_checkpoint_at` with no checkpoint, then `checkpoint_due: true` is written
  and the `PostToolUse` hook adds the checkpoint note after each tool call until the checkpoint is saved.
- Given a `PreCompact` report with `trigger: auto`, or a compaction with no checkpoint before it, then it is
  counted as unplanned in the registry, and the restore message still names the latest checkpoint if any.
- Given the doorbell and the restore message, then their texts are exactly `compaction.md`'s.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **Where the step lives.** `meter/<session_id>.state.json` holds the four phases, `checkpoint_due`, the
   checkpoint id and the quiet baseline. It is rewritten only when a field changes, so `written_at` is the
   moment the current step — or, in phase `normal`, the current idle clock — began. That is what makes the
   idle trigger survive a restart and what stops the idle clock from resetting every 5 s. Recorded as a
   deferred reading of the schema's "written each tick".
2. **How the runner sees the checkpoint read.** `celestia records show` reaches the runner over its socket,
   so `ShowRecordUseCase` writes `phase: normal` through `CompactionStateRepository` when the record it
   serves is the session's checkpoint in `restore-sent`. No hook reports a read, and no new record kind is
   needed.
3. **The doorbell and the restore message ride the wake path.** `WakeAgentCommand` carries an optional
   `message`; its handler sends that line through the inbox socket, the bell and the gated keys, in the same
   order and with the same gates, and the caller owns the pacing. The inbox state of an ordinary wake is not
   touched, because a compaction wake carries no inbox item.
4. **The give-up state.** After the second wait with no checkpoint the phase stays `checkpoint-requested`;
   the trigger is not evaluated outside `normal`, so the session is never compacted again in that session.
   Claude Code's backstop compacts it, `SessionStart` resets the step, and the next episode starts clean.
5. **The checkpoint that counts.** The newest `handover.written` with `scope: checkpoint` at or after the
   session's `started_at`; when that newest note is `last_checkpoint_id`, the last compaction already
   consumed it and nothing older counts. That keeps a note from a previous session out, and a note the last
   compaction already consumed out.
6. **Unplanned, once.** `CountCompactionUseCase` keeps the one counter: `auto` is unplanned, and so is
   `manual` unless the state says `compact-sent` with a checkpoint id.
7. **The restore without a checkpoint.** The message names the latest checkpoint of this session when there
   is one, else the Diary and the Handover Note: `compaction.md`'s "the restore message still names the
   latest checkpoint if any".
8. **The note's share.** `context_pct` is stored as a share of `autocompact_window` in percent; the hook
   note prints its whole part, which is the design's `91 %` for `91.4`.
9. **The second `send-keys` window.** `compaction.md` names 30 s for the socket line; a typed line that
   starts no compaction gets the same 30 s, then the health problem, so no session is typed into forever.
10. **The second restore window.** The restore message that follows the first 5 minutes gets its own 5
    minutes before the health problem, so the problem is not raised one tick after the re-send. After that
    problem the step returns to `normal`, so the session keeps being managed; only the checkpoint step stays
    put after its own problem, because a compaction there would break the "never without a checkpoint" rule.
11. **The message body, not the line.** `WakeAgentCommand.message` carries the text after
    `[factory-wake id=<id>]`; the handler puts the id in front. A caller that had to write the id itself
    could not know it, and `doorbell.is_line` still refuses anything that is not a wake line.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**UAT:** `tests/uat/testcases/TC-2.5-*.md`, run folder `tests/uat/run/2026-11-01-18`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 766 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed!
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 2288 passed in 11.68s
- `node --test "installer/**/test_*.mjs"`: 36 tests, 36 pass, 0 fail

**UAT (2026-11-01, `tests/uat/run/2026-11-01-18`):**
- TC-2.5-01 PASS: one bell line, the exact checkpoint doorbell; state `phase: checkpoint-requested`,
  `context_pct: 85.0`, no checkpoint id, no health problem.
- TC-2.5-02 PASS: one more doorbell after the first wait, no third; one `compaction:po` problem,
  `po wrote no state checkpoint within 2 minutes; the runner did not compact it`; the phase stayed
  `checkpoint-requested`.
- TC-2.5-03 PASS: one user turn on the session's messaging socket with the exact focus note and the record
  id twice; state `compact-sent`; nothing typed.
- TC-2.5-04 PASS: nothing typed at 12 s, the exact focus note in the pane at 45 s; state `compact-sent`;
  no problem yet.
- TC-2.5-05 PASS: the exact restore message in the bell; the real `records show` of that checkpoint moved the
  state to `normal`; the next idle tick saved `quiet_baseline_cost_usd: 4.21`.
- TC-2.5-06 PASS: `checkpoint_due: true` while `busy` at 92 %; the real `PostToolUse` hook printed the exact
  note with `92 %`; the real checkpoint cleared the flag and the hook then printed nothing.
- TC-2.5-07 PASS: no doorbell at 90,000 tokens and 45 idle minutes, and none at the quiet baseline with 90
  idle minutes; both states kept their phase and `written_at`.
- TC-2.5-08 PASS: `(1, 1)` after a manual report at `normal`, `(2, 1)` after one at `compact-sent`; the real
  `SessionStart` `compact` report from `normal` named the latest checkpoint and the restore message carried it.
- TC-2.5-09 PASS: two identical restore messages five minutes apart, then one `compaction:po` problem and
  `phase: normal`.
- TC-2.5-10 BLOCKED: a live Claude Code compaction and restore needs a Factory-launched session, the User's
  GitHub App, keychain, product repo and provider budget; the User runs it.

## Spec Change Log

## Review Triage Log

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the
leader reviews the diff and commits.

Summary: the runner's `tick` now keeps one session's compaction step in `meter/<session_id>.state.json`. It
rings the checkpoint doorbell through the wake path and waits in awake time; with no checkpoint it rings once
more and opens one health problem. With a checkpoint it sends `/compact <focus note>` on the messaging socket
and falls back to the gated `send-keys` after 30 s. The `SessionStart` report with source `compact` moves the
step to the restore message, and the Agent's `celestia records show` of that checkpoint ends it and saves the
quiet baseline. A busy session past `late_checkpoint_at` gets `checkpoint_due: true`, and the widened
`PostToolUse` hook adds the design's note after each tool call until the checkpoint is saved. `PreCompact`
counts an `auto` report, or a `manual` one with no checkpoint step, as unplanned.

Files changed:
- `runtime/celestia/shared/domain/enums/compaction_phase.py`, `entities/compaction_state.py`,
  `repositories/compaction_state_repository.py` — the step and its four phases.
- `runtime/celestia/shared/domain/rules/compaction.py`, `send_keys_gate.py`, `session_message.py`, `doorbell.py`
  — the triggers, the two texts, the one gate, the two carrier helpers.
- `runtime/celestia/shared/domain/constants/timings.py` — `COMPACT_REPORT_WAIT`, `RESTORE_READ_WAIT`.
- `runtime/celestia/shared/files/repositories/json_compaction_state_repository.py` — the one state file.
- `runtime/celestia/modules/sessions/…` — the request, `CompactSessionUseCase`, the controller and module
  entries, `WakeAgentCommand.message` and its handler, the register and count use cases.
- `runtime/celestia/modules/guarding/…` — `NoteCheckpointDueUseCase`, the controller, the module, the answer.
- `runtime/celestia/modules/reading/usecases/show_record_usecase.py` — the read that ends a restore.
- `runtime/celestia/apps/runner_app.py`, `runtime/settings/*.json` (5) — the wiring and the `*` matcher.
- `runtime/celestia/**/test_*.py` — 101 new cases (11 `CompactionState`, 23 `compaction` rules, 7 gate, 7
  repository, 24 `CompactSessionUseCase`, 5 note, 6 wake handler, 4 register, 4 show, 3 hook app, plus the
  parametrized count cases and the renamed expectations); the suite grew from 2187 to 2288.
- `tests/uat/` — ten cases, the plan's harness row, index rows and notes, the run in `2026-11-01-18`.

Decisions the design did not settle:
1. The step lives in `meter/<session_id>.state.json`; `written_at` is the moment the step, or in `normal` the
   idle clock, began, so the file is rewritten only when a field changes. That is what makes the idle trigger
   and the waits survive a restart; the schema describes the file as written each tick, recorded as deferred.
2. The runner sees the checkpoint read through its own socket: `ShowRecordUseCase` writes `phase: normal`
   when it serves the session's checkpoint during `restore-sent`. A read that bypasses the CLI is not seen.
3. The doorbell and the restore message ride `WakeAgentCommand` with a `message` body; the handler keeps the
   rungs and the gates and adds the wake id. The caller owns the pacing.
4. A session whose checkpoint never arrives stays in `checkpoint-requested` after its one health problem: no
   further compaction happens in that session until the backstop compacts it. The restore step, by contrast,
   returns to `normal` after its problem.
5. The second restore send gets its own five minutes before the health problem.
6. The second `send-keys` window is 30 s, the same number `compaction.md` gives the socket line.
7. The checkpoint that counts is the newest one of this session, and again only when it is not the one the
   last compaction consumed.
8. The `compaction:<agent>` health key names the session, so one stuck session does not hide another.

Review findings: no review subagent is available in this harness, so the pass is a self-review; the smells
read on the diff are in the Review Triage Log.

Residual risks: the give-up state of the checkpoint step has no retry until a compaction (deferred, low); the
restore pacing is runner memory, so a restart during the five minutes repeats one send (deferred, low); a
checkpoint read that bypasses the runner socket is not seen (deferred, low); `written_at` carries two
meanings that the schema's description does not name (deferred, low); a live compaction and restore is not
proven on a real Claude Code session (TC-2.5-10 BLOCKED).

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 7 findings — high 0, medium 0, low 2, false 0, maybe-false 1, accepted 4
- findings:
  - `[accepted]` **Large Class:** `CompactSessionUseCase` is the one use case `modules.md` names for the whole
    step, and its four `_await_*` methods are one per phase. Splitting it would put one phase's clock in
    another object while the state file stays the one source of truth.
  - `[accepted]` **Long Parameter List:** ten constructor arguments. Every other use case in the module takes
    its stores and ports the same way (constructor injection, no DI framework, D18), and a parameter object
    would only rename the design's stores.
  - `[accepted]` **Duplicated Code:** `CompactSessionUseCase._control`/`_type_keys` reads `control.json` and
    the pane the way `WakeAgentHandler` does. The rule is shared (`may_type_keys`), the difference is which
    object sends; a sender abstraction for two callers is the speculative generality the guidelines forbid.
  - `[accepted]` **Shotgun Surgery:** the step touches `sessions`, `guarding`, `reading`, the settings and the
    runner. That is the design's shape: one use case, one hook note and one read that ends the step, with the
    state file as the only coupling between them.
  - `[maybe-false]` **Primitive Obsession:** `context_pct` and the two cost numbers stay floats, like every
    other meter value; the design's JSON schema is the closed set and the document test validates against it.
  - `[fixed]` **Dead Code:** `CompactionState.same_content` existed only for a test; the tick compares states
    with the dataclass equality it already has, so the method and its two tests are gone.
  - `[fixed]` **Duplicated Code:** `_send_compact` logged its own warning for a socket that refused, while
    `_send_socket` logs the same line; the second message is gone and `_send_socket` returns nothing.
