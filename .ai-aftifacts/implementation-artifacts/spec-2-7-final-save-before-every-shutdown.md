---
title: 'Story 2.7: Final save before every shutdown'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
baseline_revision: 'e8f4f1fa45253d9110c211a011ef756034f0f237'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.final-save.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/session.ended.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
deferred:
  - summary: >-
      A pause sends no final-save request: its notice still says "finish your current step, then wait",
      because a pause stops no process and the design's pause notice names no save.
    evidence: >-
      `designs/01-project-structure/modules.md` line 43 gives `PauseFactoryUseCase` a `notice` item only;
      `pause_factory_usecase.py:20` holds the design wording; PRD FR-36 names pause among the four ends,
      so a `bmad-correct-course` pass must say which of the two wins before a pause asks for a save.
    location: runtime/celestia/modules/control/usecases/pause_factory_usecase.py
    severity: medium
  - summary: >-
      `epic-restart`, `story-end` and `daily-run` have a notice text but no sender yet: the `StopSessionCommand`
      and `EpicRestartCommand` that `modules.md` gives them are not built.
    evidence: >-
      `epics.md` Stories 3.x, 4.x and 7.3 own the Epic restart, the Story end and the daily run; the
      rule and its table test carry their texts, so the path that starts a step sends the same line
      with no second notice when it lands.
    location: runtime/celestia/shared/domain/rules/shutdown_notice.py
    severity: medium
  - summary: >-
      The notice names the three shared-Agent writes; a Lab Agent's own list (Diary and Lab Wiki) is in
      its Role skill only, because no Lab session exists before Epic 4.
    evidence: >-
      `02-factory-records` D25 and `modules.md` give the Lab folders to Epic 4; the notice is one line
      for every Role and the Role skill says which files that Role keeps.
    location: runtime/celestia/shared/domain/rules/shutdown_notice.py
    severity: low
---

<intent-contract>

## Intent

**Problem:** The stop order of Story 1.14 waits for `celestia final-save`, but the notice only says "save
your work", so an Agent does not know which writes the runner expects. Two other ends of the design give
the same wait, and the stop line is the only text any path sends. The missed-save log does not name the
reason, so a reader cannot tell a stop from a restart.

**Approach:** one rule, `shutdown_notice(cause)`, holds the one line an Agent reads before its session
ends: why it ends, then the three writes and `celestia final-save`. The stop and the restart call it; the
Role skills list the writes per Role; the missed-save log names the Agent and the reason.

## Boundaries & Constraints

**Always:** one notice per end, never two; the text names the reason and the three writes; the Role skill
holds the per-Role list and ends with `celestia final-save`; a missed save logs the Agent and the reason,
and `session.ended` carries `final_save: false`; the generated command block stays renderer-only.

**Never:** rebuild the 180 s wait, the signals or `session.ended`; edit `epics.md`, `sprint-status.yaml`,
`designs/`, `_bmad/`, `.claude/skills/`, `.agents/skills/` or `_input/`; hand-edit the command block; ask
for a save on a pause.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Factory stop | `control.stop` with two sessions | two notices, one per session, each `shutdown_notice("stop")` | — |
| Runtime update | session on an older SHA | one notice with the runtime line | — |
| Profile limit | session at a compaction limit | one notice with the signal-restart line | — |
| Agent saves | `celestia final-save` inside the 180 s | the next tick sends SIGTERM; `final_save: true` | — |
| Agent saves twice | second call | acknowledged; no second write to the step | — |
| No save | 180 s pass | SIGTERM, a warning naming Agent and reason, `final_save: false` | — |
| Pause | `control.pause` | the pause notice, with no save request | — |

</intent-contract>

## Code Map

**New — domain**
- `shared/domain/rules/shutdown_notice.py` — `ShutdownCause` (stop, epic-restart, story-end, daily-run,
  runtime-update, signal-restart), `CAUSES`, `SAVE`, `shutdown_notice`; the one place a notice is worded.

**Changed**
- `modules/control/usecases/stop_factory_usecase.py:16` — `NOTICE = shutdown_notice("stop")`.
- `modules/sessions/usecases/restart_on_signal_usecase.py:180` — the notice takes the step's own reason,
  so a `signal-restart` no longer reads the runtime line.
- `modules/sessions/usecases/advance_stop_usecase.py:96` — the missed-save warning names the Agent and
  `step.end_reason`; the 180 s wait, the SIGTERM/SIGKILL order and `_record_end` are unchanged.
- `skills/factory-*/SKILL.md` (7) — one `## Final save` section before `## Commit trailers`.
- `tests/uat/testcases/TC-1.14-03-*.md:43` — the expected stop summary follows the new line.

**Read-only evidence**
- `modules/sessions/usecases/confirm_final_save_usecase.py:27` — the call that ends the wait.
- `modules/control/usecases/pause_factory_usecase.py:20` — the pause notice that asks no save.
- `shared/domain/types/session_verdict.py:7` — `EndReason`; it holds no `daily-run`.
- `shared/domain/rules/inbox.py:11` — the 200-character `summary` bound.

## Tasks & Acceptance

**Execution:**
- `shared/domain/rules/shutdown_notice.py` -- the cause table and the one notice line.
- `shared/domain/rules/test_shutdown_notice.py` -- a table over every cause and the two design wordings.
- `modules/control/usecases/stop_factory_usecase.py`,
  `modules/sessions/usecases/restart_on_signal_usecase.py` -- both senders call the rule.
- `modules/sessions/usecases/advance_stop_usecase.py` -- the missed-save warning names reason and Agent.
- `modules/*/usecases/test_*.py` -- the stop, restart and missed-save tests assert the line.
- `skills/factory-*/SKILL.md` -- the per-Role save list and `celestia final-save`.

**Acceptance Criteria:**
- Given a session and any of the six shutdown causes, then one notice names the cause and the three
  writes, and no cause gets a second notice.
- Given a stop, then every session reads the stop line; given a restart, then each reads the line of
  its own reason.
- Given `celestia final-save` inside 180 s, then the next tick sends SIGTERM at once.
- Given no call within 180 s, then the log line names the Agent and the reason and `session.ended`
  holds `final_save: false`.
- Given the seven Role skills, then each holds its Role's save list and the renderer reports no drift.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **The words for a reason the design names no text for.** `stop_factory_usecase.py` and
   `restart_on_signal_usecase.py` held the only two texts. The rule keeps both first sentences and
   appends one save sentence: "Write your Diary, Agent Memory and a Wiki Proposal, then run
   `celestia final-save`." The Epic restart, the Story end and the daily run get one line each that
   names the cause and the same three writes.
2. **A pause asks for no save.** The design's pause notice is "The Factory is pausing: finish your
   current step, then wait."; a pause ends no process, so the session keeps its state. PRD FR-36 names
   pause among the four ends; the design's own text and `modules.md` line 43 give it no save. The
   design wins here and the gap is `deferred` (medium).
3. **`daily-run` is a cause, not an `EndReason`.** `session_verdict.py` has no `daily-run` value; the
   acceptance criterion names the end of a daily run, so the cause list carries it and no record writes
   it. The daily review of Story 7.3 ends no session today.
4. **One notice per end.** The stop sends one item per session from `control.stop`; the restart sends one
   when it creates the step. `AdvanceStopUseCase` sends none, so a tick can never send a second.
5. **The missed save is a log line plus the record.** `session.ended` already held `final_save`; the
   warning now reads `<agent>: no final save within 180 s before <reason>` so the log names both.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)
- verdicts: 5 findings — high 0, medium 1, low 3, false 0, maybe-false 1
- findings:
  - `[medium]` `[patch]` **The UAT harness reused one session id and marker, so a second end of the same
    Agent was refused `CF104` and the stop never finished** — `write-session.py` now makes a new session
    id and marker per registration, as the launch handler does; the run then recorded `final_save: true`
    and `final_save: false` for the same Agent.
  - `[maybe-false]` `[defer]` **A `session.ended` append the store refuses leaves the step in `term`
    forever** — the runner only warns each tick and the stop never finishes. Reaching it needs two ends
    of one launch with different fields, which the per-launch marker prevents today; recorded as a
    residual risk, and what would settle it is a resume path that keeps the marker.
  - `[low]` `[defer]` **`shutdown_notice` is typed `ShutdownCause` while the restart passes an
    `EndReason`** — only `runtime-update` and `signal-restart` can reach it, and the docstring says so;
    a stricter type would move `ShutdownCause` into `types/session_verdict.py` for one caller.
  - `[low]` `[defer]` **The notice names Agent Memory and a Wiki Proposal for every Role** — a Lab Agent
    keeps a Diary and a Lab Wiki; no Lab session exists before Epic 4, and its Role skill lists its own
    files. Already in `deferred`.
  - `[low]` `[reject]` **The pause notice keeps its old text** — that is the design's wording
    (`pause_factory_usecase.py:20`) and the pause stops no process; PRD FR-36 names pause, so the
    question is a design decision recorded in `deferred`, not a defect of this diff.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass
- `uv run --no-project tools/render_agent_commands.py --check` — expected: no drift

**UAT:** `tests/uat/testcases/TC-2.7-*.md`, run folder `tests/uat/run/2026-11-01-20`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 805 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed!
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 2412 passed in 12.44s
- `node --test "installer/**/test_*.mjs"`: 36 tests, 36 pass, 0 fail
- `uv run --no-project tools/render_agent_commands.py --check`: no drift, exit 0

**UAT (2026-11-01, `tests/uat/run/2026-11-01-20`):**
- TC-2.7-01 PASS: the rule test passed for all six causes; the stop wrote exactly one notice for `po`
  with the three writes and `celestia final-save`; the step went `notice` → `term` one second after the
  save → `done`.
- TC-2.7-02 PASS: `celestia final-save` answered `acknowledged: true`; `term` came four seconds after
  the save and twelve after the notice, so the 180 s wait never ran.
- TC-2.7-03 PASS: both sessions were `term` at 183 s and `done` ten seconds later; both pids were gone;
  the runner log named each Agent and `stop`; `session.ended` held `final_save: false`; a new `po`
  session read the Diary and Memory of the earlier save.
- TC-2.7-04 PASS: seven `celestia final-save` lines, five Wiki Proposals, three Lab Wiki lines, and the
  renderer reported no drift.

**Not verified here:** a live Claude Code session that reads the notice and runs the writes itself. The
notice, the timeout, the signals and the records are the product's and are proven; the Agent's choice to
obey the Role skill is the User's check on a real run.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the
leader reviews the diff and commits.

Summary: one rule, `shared/domain/rules/shutdown_notice.py`, holds the single line an Agent reads before
its session ends, keyed by cause: stop, epic-restart, story-end, daily-run, runtime-update and
signal-restart. The stop and the restart call it, so each end sends one notice that names the reason and
the three writes; a restart now sends the line of its own reason instead of the runtime line for both.
The 180 s wait, the SIGTERM/SIGKILL order and `session.ended` stay as Story 1.14 built them, and the
missed-save warning now names the Agent and the reason. The seven Role skills gained a `## Final save`
section with the Role's own files and `celestia final-save` last; the generated command block is
untouched.

Files changed:
- `runtime/celestia/shared/domain/rules/shutdown_notice.py` — the cause table and `shutdown_notice`.
- `runtime/celestia/modules/control/usecases/stop_factory_usecase.py` — the stop line from the rule.
- `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py` — the line of the step's own
  reason.
- `runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py` — the missed-save warning names
  the Agent and the reason.
- `runtime/celestia/**/test_*.py` — 11 new cases: 5 `shutdown_notice`, 1 pause, and new assertions in
  the stop, restart and missed-save tests.
- `skills/factory-*/SKILL.md` (7) — the per-Role save list.
- `tests/uat/` — four cases, the plan's harness and index rows and run note, the run in
  `2026-11-01-20`, and TC-1.14-03's expected stop summary.
- `.ai-aftifacts/implementation-artifacts/deferred-work.md` — the pause decision and the missing
  senders.

Review findings: no review subagent is available in this harness, so the pass is a self-review; the
findings are in the Review Triage Log — one patch applied (the UAT harness reused a launch), one
maybe-false deferred, three low (two deferred, one rejected).

Smells read on the diff, accepted with their reason: **Duplicated Code** — the `## Final save` section
repeats in seven skills, because each Role skill stands alone and the installer copies them without a
shared include; **Long Parameter List** — `_notify` gained a fifth parameter, all of them the step's own
facts, and a value object for one private call would be the abstraction the guide forbids; **Divergent
Change** — the notice text now lives away from both senders, which is the one place the "no second
notice" rule is checkable.

Residual risks: a pause asks for no save (deferred, medium, design decision); the Epic restart, Story
end and daily run have no sender yet (deferred, medium); a store that refuses a `session.ended` append
would leave the stop's step in `term` (maybe-false); the notice names the shared-Agent writes even for a
Lab Agent (low); a live Claude Code session's final save is not proven here.

