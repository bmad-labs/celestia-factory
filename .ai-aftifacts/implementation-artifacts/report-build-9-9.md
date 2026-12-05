# Build report — Story 9.9: Small failures speak once

Branch `feat/9-9-small-failures-speak-once`, from `main` at `af9112dc`. One Conventional Commit.

## Result

| AC | Result |
| --- | --- |
| 9.9-1 | PASS — a Story the base plan lacks is `is_new` and writes no dependency row; an existing Story with an empty `before` writes `depends_on gained <after>` |
| 9.9-2 | PASS — a missing ProjectV2 writes one `notice` keyed `runner:board-onboarding:<number>`; a second sync writes no second item; another sync failure writes none; `board:sync` stays |
| 9.9-3 | PASS — `control.status` carries `ended` from a `stop` record's `DONE` steps; `celestia stop` prints one line per Agent before `Stopped. No Agent runs.` |
| 9.9-4 | PASS — `hold --clear-draft` reads the prompt line, sends `Escape` then `C-u`, writes one `hold.draft-cleared` with the text, keeps the hold flag, and refuses `CF302` on a non-`idle` Agent, a stop in flight, or a call with neither action |

## Red before the fix

`test_should_write_no_dependency_problem_when_a_new_story_lists_its_depends_on` failed on the row that
was being written; `test_should_write_one_dependency_row_when_an_existing_story_gains_a_depends_on`
quoted `Story 3-1 depends_on changed from none to 3-2`; the `is_new` test raised
`TypeError: DependencyChange.__init__() got an unexpected keyword argument 'is_new'`. The board, status
and hold tests failed on the missing constructor fields and the absent `ended` field.

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check` — 1151 files already formatted.
2. `uv run --no-project --with ruff==0.17.3 ruff check` — All checks passed.
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` —
   **6639 passed, 0 failed** (6 min 24 s).
4. `node --test "installer/**/test_*.mjs"` — 37 pass, 0 fail.

## Files

- `runtime/celestia/shared/domain/rules/plan_change.py`
- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py`
- `runtime/celestia/shared/domain/rules/board.py`
- `runtime/celestia/modules/publishing/commands/handlers/sync_board_handler.py`
- `runtime/celestia/modules/control/models/presenters/status_presenter.py`
- `runtime/celestia/modules/control/usecases/get_status_usecase.py`
- `runtime/celestia/shared/transports/cli/runner_commands.py`
- `runtime/celestia/modules/control/models/requests/set_hold_request.py`
- `runtime/celestia/modules/control/usecases/set_hold_usecase.py`
- `runtime/celestia/shared/domain/rules/prompt_draft.py`
- `runtime/celestia/apps/cli_app.py`, `runtime/celestia/apps/runner_app.py`
- tests: `test_plan_change.py`, `test_execute_request_usecase.py`, `test_sync_board_handler.py`,
  `test_get_status_usecase.py`, `test_runner_commands.py`, `test_set_hold_usecase.py`,
  `test_control_controller.py`, `test_cli_app.py`, `modules/control/usecases/fakes.py`
- `.ai-aftifacts/implementation-artifacts/spec-9-9-small-failures-speak-once.md`
- `tests/uat/testcases/TC-9.9-01-small-failures-speak-once.md`, `tests/uat/test-plan.md`

## UAT

`TC-9.9-01` — **NOT RUN** (drivable, unscheduled). No VM was started and no `tests/uat/run/` folder was
written. The missing-board AC is unit-proven because changing the guest's board number would alter the
court for the whole run.

## Findings

`control.status` in `designs/03-ingress-api/_api.json` is `additionalProperties: false` and has no
`ended` field, while the leader's G2 and the plan carry it. The code follows G2; that design row needs a
correction outside this Story.

## Remaining unverified

The live court's Plan merge, a real stop with a live Agent and a typed pane on `factory-lab`.

## Fix round 1

| Finding | Fix | New tests |
| --- | --- | --- |
| Destructive keys before the record; copy mode and unreadable pane fail open | Record first, then keys; refuse `CF302` on copy mode or no prompt line; a failed write sends no key; a same-second repeat keeps one record | `test_should_refuse_cf302_and_send_no_key_when_the_pane_is_in_copy_mode`, `test_should_refuse_cf302_and_send_no_key_when_no_prompt_line_is_read`, `test_should_send_no_key_when_the_record_cannot_be_written`, `test_should_write_one_record_when_the_same_clear_is_asked_twice` |
| Grey hint recorded; multi-line draft truncated | Hint spans dropped; every wrapped line kept; SGR/OSC controls stripped | five `test_prompt_draft.py` cases |
| `hold: null` read as `CF302`; no-session clear read as not idle | `"hold" in params` gives `CF101`; no session gives `CF102` | `test_should_refuse_cf101_when_hold_is_null`, `test_should_refuse_cf102_when_clear_draft_names_an_agent_with_no_session` |
| `control.status.ended` outside its contract | Clause 30 landed `{agent_id, reason, at}`; a schema test validates it; display names ride `agents` and the printed line keeps its place | `test_should_validate_the_status_data_against_the_published_schema`, five-Agent, restart-mode and printer cases |
| AC1 shortcut/coverage | Populated previous plan, real `3-2 → 3-3` message, equal-count new Story | three dependency tests |
| AC3 coverage | Five Agents, restart-mode reason, display-name lines | `test_get_status_usecase.py` and `test_runner_commands.py` |
| AC4 stop-in-flight proof | No key and no record on the refusal | `test_should_refuse_cf302_when_a_stop_is_in_flight` |
| Board 404 and acked notice | Project-scoped 404 only; notice keyed by the problem's start so a new absence writes one new item | `test_board.py` table, project-7 test, return-and-vanish test |
| Fake stores | Both raise `CF104` on a repeated id with different content | the hold and board same-field tests |
| UAT label | NOT RUN (drivable, unscheduled), Control PARTIAL; Story `9-98` named; line order compared | `TC-9.9-01`, test-plan row |

**Gates on round 1:** `ruff format --check` 1151 files already formatted; `ruff check` All checks
passed; `pytest` **6663 passed, 0 failed** (6 min 32 s); `node --test` 37 pass, 0 fail.

## Fix round 2

| Finding | Fix | New tests |
| --- | --- | --- |
| Prompt capture recorded the box rule, meter and footer | Stop at the closing rule; drop the footer; an empty prompt takes the sentinel | real-box draft and empty-box cases |
| A 300-line draft lost its head silently | The visible tail starts with one `earlier lines omitted`; the keys clear the whole draft | long-tail case |
| A retried stop erased the finished `ended` list | No live session keeps a finished record untouched | `test_should_keep_the_finished_stop_record_when_a_retry_finds_no_live_session` |
| Board 404 branch could not match the adapter's message | Match `gh project: HTTP 404` only | board table and handler 404 case |
| A held ended Agent was listed twice | One row per id; the hold row carries the Term Set name | `test_should_list_a_held_ended_agent_once_with_its_display_name` |
| AC2 passed only on a frozen clock | Second sync one minute later still writes one notice | the updated second-sync case |
| C30 approval record contradicted itself | Both proposal files say leader decision of 2026-12-05 in autonomous mode | proposal text |
| `term_at` guard and Term Set fault had no test | Both cases now answer without an error | two `test_get_status_usecase.py` cases |
| UAT label and spec count | NOT RUN (drivable, unscheduled), Control PARTIAL; 6670 | the spec, case and plan row |

**Gates on round 2:** `ruff format --check` 1151 files already formatted; `ruff check` All checks
passed; `pytest` **6670 passed, 0 failed** (6 min 28 s); `node --test` 37 pass, 0 fail.

## Fix round 3

| Finding | Fix | New tests |
| --- | --- | --- |
| Tail marker was dead on real boxes | A tall tail under a visible top rule gets one marker; a short box does not | the real-top-rule long-tail case |
| A pasted rule line cut the draft | The last rule-only line is the box edge | pasted-rule case |
| A write 404 asked to create an existing board | Only `board_read` raises the onboarding ask | write-404 handler case |
| `ProjectV2Item` matched the board phrase | Word boundary after `projectv2` | board table row |
| First no-session stop answered running | It saves the finished record and answers stopped | stop-state assertion |
| Clause 29 badge contradicted the header | `leader, autonomous 2026-12-05` | proposal |
| Held-ended test stopped short | It also asserts `ended` | held-ended case |
| Clause 31 catalog not regenerated | `tools/render_agent_commands.py` output committed | catalog test |

**Gates on round 3:** `ruff format --check` 1151 files already formatted; `ruff check` All checks
passed; `pytest` **6673 passed, 0 failed** (6 min 33 s); `node --test` 37 pass, 0 fail.
