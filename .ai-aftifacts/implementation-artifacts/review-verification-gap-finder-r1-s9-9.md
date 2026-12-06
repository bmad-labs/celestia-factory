# Review — Verification Gap Finder, Round 1, Story 9.9

Lens: verification gaps only. Object: `git diff af9112dc..87459f9c` on
`feat/9-9-small-failures-speak-once`. Story `epics.md:2424-2442`, CAP-9. No file edited.

Counts: **1 high, 6 medium, 3 low** = 10 findings.

## AC to test

| AC | Test that claims it | Verdict |
| --- | --- | --- |
| 9.9-1 | 3 tests (`test_plan_change.py:258`, `test_execute_request_usecase.py:1221`, `:1237`) | Partial: the `before` non-empty message and the populated-plan case are unpinned (F2, F3) |
| 9.9-2 | 3 tests (`test_sync_board_handler.py:463`, `:477`, `:489`) | Partial: fixed project number, same handler object (F8) |
| 9.9-3 | 2 tests (`test_get_status_usecase.py:221`, `test_runner_commands.py:825`) | Partial: one step, default reason, no mode case (F4, F5) |
| 9.9-4 | 8 tests (`test_set_hold_usecase.py:167`–`:256`, `test_control_controller.py:215`, `test_cli_app.py:1082`) | Partial: stop-in-flight sends keys undetected, second clear unpinned (F6, F10) |

## Findings

### F1 — `control.status` ships a field its published schema forbids, with no owner

- **Severity:** high.
- **file:line:** `runtime/celestia/modules/control/usecases/get_status_usecase.py:82`
  (`ended=_ended_steps(shutdown),`) against
  `designs/03-ingress-api/_api.json:4674` —
  `"additionalProperties": false` — and `designs/03-ingress-api/rpc/control.status.schema.json:154`,
  same line. `.ai-aftifacts/implementation-artifacts/spec-9-9-small-failures-speak-once.md:112`
  says: "That row needs a design correction outside this Story."
- **Gap:** the response always carries `ended`, so every `control.status` answer violates the
  generated OpenRPC schema. The spec names no owner: no Story id, no `bmad-correct-course` proposal,
  no backlog row. `test_control_controller.py:120` now pins the violating shape
  (`"ended": []` inside the exact `to_data()` dict), so the next contract check would be "fixed" by
  editing the schema. No test in the repo validates a runtime response against `_api.json`; the
  design checks (`designs/tools/check_api.py`) validate the schema file alone.
- **Smallest closing test:** one contract test that validates `GetStatusUseCase(...).to_data()`
  against the `control.status` output schema (and its example) — it fails today. That test needs the
  design row corrected first, so the design correction needs a named owner in this Story or the next.

### F2 — no test writes a dependency row whose `before` is not empty

- **Severity:** medium.
- **file:line:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1039` —
  `if change.before` — and the only message assertion,
  `test_execute_request_usecase.py:1251` — `assert problem.message == "Story 3-1 depends_on gained 3-2"`.
  The pre-existing assertion is `:1218` — `assert "3-2" in problem.message`.
- **Gap:** both report tests use a change with an empty `before` (a gain). No test in the repo asserts
  the "changed from X to Y" text; grep for `depends_on changed` in `runtime/` returns only
  `health_digest` fixtures. An implementation that always writes
  `Story <id> depends_on gained <after>`, whatever `before` held, passes the whole suite.
- **Closing test:** a plan pair where 3-1 moves from `depends_on: [3-2]` to `[3-3]`; assert
  `message == "Story 3-1 depends_on changed from 3-2 to 3-3"`. Without it, a lost dependency reads as
  a gain and hides the removal.

### F3 — AC1's fixture base plan is empty, so a base-empty shortcut passes

- **Severity:** medium.
- **file:line:** `test_execute_request_usecase.py:1225` —
  `seed_staging=(PLAN_INDEX, EMPTY_STORIES_PLAN),` and `:1234` —
  `assert not any(key.startswith("plan:depends-on:3-1:") for key in world.health.open)`.
- **Gap:** the AC's real case is a new Story added beside existing Stories. This fixture seeds an empty
  plan, so every head Story is new. `is_new = not base_stories` (or `len(head) > len(before)`) passes
  `test_plan_change.py:258` (base `[3-1]`, head `[3-1, 3-2]`, count differs), `:1221` and `:1237`
  (same counts). A wrong rule therefore survives: all head Stories are marked new whenever the base
  plan is empty, and a dependency change inside a populated plan keeps its "from none" row.
  The pure-rule test asserts `is_new` for one id; it does not reject a count-based rule.
- **Closing test:** base plan `{3-1, 3-2}` where 3-2 has no dependency; head adds 3-3 with
  `depends_on: [3-1]` and leaves 3-2 unchanged; assert no `plan:depends-on:3-3:` key and that the
  count-based rule (`len(head) > len(before)` is true) would fail.

### F4 — AC3's "every Agent" is a single-step fixture whose reason is the default value

- **Severity:** medium.
- **file:line:** `test_get_status_usecase.py:223` —
  `step = SessionShutdown("po", ShutdownPhase.DONE, NOW, end_reason="stop")`, asserted at `:230` against
  `[{"name": "po", "reason": "stop", "final_save": False}]`; producer at
  `get_status_usecase.py:126` — `EndedStep(step.agent_id, step.end_reason, step.final_save)`.
- **Gap:** with one step, `end_reason="stop"` and `final_save_at=None`, all of these wrong
  implementations pass: return `shutdown.sessions[:1]`; return a constant
  `EndedStep(step.agent_id, "stop", False)`; read the reason from the mode instead of the step. The
  CLI test at `test_runner_commands.py:825` proves only the printer, because its two entries are typed
  into a scripted `Response`, not produced by the use case. So "names every Agent it terminated" is
  never observed for more than one Agent.
- **Closing test:** a shutdown with two `DONE` steps whose reasons differ (`"stop"` and
  `"restart-requested"`), one with `final_save_at=None`; assert the full `ended` list, order included.

### F5 — the `ended` mode filter for `restart` and `session` records is untested

- **Severity:** medium.
- **file:line:** `get_status_usecase.py:123` —
  `if shutdown is None or shutdown.mode is not ShutdownMode.STOP:` — no test constructs a
  `ShutdownMode.RESTART` or `SESSION` shutdown.
- **Gap:** an implementation that drops the mode guard passes every test. It would then report Agents
  a per-session restart relaunched as "was ended" by a stop, on `celestia status --json` (`ended` is a
  field of every status answer, not only a finished stop).
- **Closing test:** `Shutdown(stopping=False, mode=ShutdownMode.RESTART, sessions=(DONE step,))`;
  assert `to_data()["ended"] == []`. Same for `SESSION`.

### F6 — the stop-in-flight refusal does not assert that nothing was sent or recorded

- **Severity:** medium.
- **file:line:** `test_set_hold_usecase.py:207-221` — asserts only
  `raised.value.error_code is ErrorCode.STATE_MOVE_INVALID`; the guard sits at
  `set_hold_usecase.py:100-103`, before `prompt_text`/`press_key` (`:110-112`).
- **Gap:** an implementation that reads the prompt, presses `Escape` and `C-u`, and only then raises
  passes this test. In the product it would clear an Agent's draft mid-stop and write no record — the
  exact "destructive line fires unseen" hazard of AC4. The sibling busy test at `:191` does assert
  `tmux.keys_pressed == []`; the in-flight one does not.
- **Closing test:** add `assert tmux.keys_pressed == [] and records.appended == []` to `:207`, with
  `records` passed into `_target` there.

### F7 — UAT labelled "drivable, unscheduled" and not run, against the harness gate it states

- **Severity:** medium.
- **file:line:** `tests/uat/test-plan.md:636` —
  `NOT RUN (drivable, unscheduled) — the case needs one live court, a merged Plan PR and a typed Agent pane`;
  `tests/uat/testcases/TC-9.9-01-small-failures-speak-once.md:8` —
  `**Status**: **NOT RUN** — drivable on `factory-lab` once this branch is deployed` and `:17` —
  `**Harness gate**: Control PARTIAL`.
- **Gap:** AGENTS.md section 9 and 15 require the UAT to run on `factory-lab` at the end of the Story,
  and a case the harness cannot drive is marked `BLOCKED` with the missing harness. Here the label
  says both "drivable" and "Control PARTIAL", no VM was started, no `tests/uat/run/` folder exists,
  and the spec's Verification (`:110-111`) records that. Nothing in the Story is observed on the
  product: all four ACs rest on unit tests.
- **Closing step:** run `TC-9.9-01` on `factory-lab` and record the run folder, or relabel it
  `BLOCKED` and name the missing harness. The label must not claim "drivable" while Control is PARTIAL.

### F8 — the board notice tests only ever use project number 3 and one handler object

- **Severity:** low.
- **file:line:** `test_sync_board_handler.py:463-475` asserts
  `notice.request_id == "runner:board-onboarding:3"`; `:477` runs a second sync on
  `world.target`, the same instance.
- **Gap:** an implementation that hardcodes `3` instead of reading `board_project_number` passes all
  three board tests (every fixture uses 3). An in-memory "already asked" flag on the handler also
  passes `:477`, while a restarted runner writes a second item for the same board.
- **Closing test:** `FakeConfig` with `board_project_number=7`, assert
  `runner:board-onboarding:7`; and a second case that builds a fresh handler over the same record
  file after the first notice, asserting one item.

### F9 — `board_is_missing` has no test of its `HTTP 404` branch

- **Severity:** low.
- **file:line:** `runtime/celestia/shared/domain/rules/board.py:34` —
  `_MISSING_BOARD = re.compile(r"could not resolve to a projectv2|http 404", re.IGNORECASE)`.
  `test_sync_board_handler.py:489` covers only the negative (HTTP 403).
- **Gap:** no test calls `board_is_missing` directly (grep: no test references the name). An
  implementation that keeps only the `could not resolve` alternative passes all three handler tests,
  so a GitHub build that answers `HTTP 404` writes no onboarding item.
- **Closing test:** a table test in `test_board.py` style (`board_is_missing` true for
  `"gh project: HTTP 404: Not Found"` and for the ProjectV2 line, false for `HTTP 403` and
  `rate limit`).

### F10 — the same clear twice is proven only at the second granularity, and a coarser dedupe passes

- **Severity:** low.
- **file:line:** `test_set_hold_usecase.py:224-236` runs the same request with the same frozen `NOW`;
  `set_hold_usecase.py:115` —
  `f"{RUNNER}:hold:draft-cleared:{agent_id}:{now:%Y-%m-%dT%H:%M:%S}"`.
- **Gap:** an implementation that skips the write whenever the Agent already has any
  `hold.draft-cleared` record passes this test but drops a second, different draft cleared a day
  later. The timestamp hash also means two clears inside one second collapse into one record.
- **Closing test:** two clears at `NOW` and `NOW + timedelta(days=1)` with different prompt text;
  assert two records, each with its own text. Also assert `prompt_line_text` strips SGR codes — the
  only test feeds a capture with no colour code, so `return line` (marker stripped, colour kept)
  passes; `prompt_draft.py:35` has no unit test.

## Per new test: a wrong implementation that still passes

| Test | Wrong implementation that passes | Covered by |
| --- | --- | --- |
| `test_plan_change.py:258` | `is_new = len(head) > len(before)` | F3 |
| `test_execute_request_usecase.py:1221` | `if not base_stories: return` (skip report on an empty base) | F3 |
| `test_execute_request_usecase.py:1237` | always write `depends_on gained <after>`, ignore `before` | F2 |
| `test_sync_board_handler.py:463` | hardcode project `3` in the request id | F8 |
| `test_sync_board_handler.py:477` | remember "already asked" on the handler instance | F8 |
| `test_sync_board_handler.py:489` | `board_is_missing = "could not resolve to a projectv2" in message.lower()` | F9 |
| `test_get_status_usecase.py:221` | `EndedStep(step.agent_id, "stop", False)`; `sessions[:1]` | F4 |
| `test_runner_commands.py:825` | none for the AC; only the malformed-entry guard is unexercised | — |
| `test_set_hold_usecase.py:167` | clear the line, then press `Escape` (order swapped) | F10 |
| `test_set_hold_usecase.py:191` | none for the AC | — |
| `test_set_hold_usecase.py:207` | send `Escape` and `C-u`, then raise `CF302` | F6 |
| `test_set_hold_usecase.py:224` | skip the write when any draft-cleared record exists for the Agent | F10 |
| `test_set_hold_usecase.py:239` | none for the AC | — |
| `test_set_hold_usecase.py:256` | none for the AC | — |
| `test_control_controller.py:215` | none for the AC | — |
| `test_cli_app.py:1082` | never send `hold` even when `--off` is also given (combination untested) | — |

## Checks run

- `git diff af9112dc..87459f9c` read in full; every new test read.
- AC1 base revision: both report paths call `changed_dependencies` once
  (`execute_request_usecase.py:782`, `:1005`) and both route through `_reconcile_dependencies`, so the
  `is_new` filter is not bypassed at the replay path.
- AC2 key: `runner:board-onboarding:<number>`, one per project number; the real store returns the
  first record for a repeated request id (`jsonl_record_repository.py:75-82`), and raises
  `REQUEST_ID_REUSED` when the content differs, which `_ask_for_the_board` catches — still one item.
- AC3 every terminated Agent: a stop finishes only when every step is `DONE`
  (`advance_stop_usecase.py:239`), so the `DONE` filter drops nothing in a finished stop; the gaps are
  in the evidence, not in that equivalence.
- AC4 text record: `FakeTmux.clear_line` resets `prompt`, so reading after the clear would record
  `(empty prompt line)` and fail `:167`; the read-before-keys order is pinned.
- Record count: `pytest --collect-only -q` → `6639 tests collected in 1.36s`, matching the spec's
  "6639 passed". The five touched test areas run clean: `567 passed in 291.02s`. The full suite was
  not re-run.
- UAT: `tests/uat/test-plan.md:636`, `TC-9.9-01` and spec `## Verification` read together.
- Removed verification: the dropped `("hold", {"agent_id": "po"})` `CF101` row is replaced by
  `test_control_controller.py:215` (`CF302`), so the refusal stays pinned.
