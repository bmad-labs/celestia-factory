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
