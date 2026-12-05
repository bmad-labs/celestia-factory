# Plan — Story 9.9: Small failures speak once

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** A health row, a stuck draft and a stop that ended a step each cost the User one clear sentence
(CAP-9, `SPEC.md:127-133`; `epics.md:2424-2442`; D13, D14, D15; FR-27; RD-2, RD-5).

**Done.** Each of the four criteria has a test that fails before the change; the four gates pass; G1 and G2
are confirmed before their code.

## Current state

- A dependency row is written for every changed Story, and a Story new to the plan reads "from none":
  `_reconcile_dependencies` (`execute_request_usecase.py:1027-1040`) formats `before ... or "none"`, and
  `changed_dependencies(base, head)` (`plan_change.py:96-108`) already diffs the merge-base plan
  (`execute_request_usecase.py:782`). A first Plan PR for a unit therefore prints `depends_on changed from
  none to …` (D13).
- A missing board is a health problem `board:sync` written by the sync handler (`sync_board_handler.py:101`)
  and by the merge path (`execute_request_usecase.py:1804,1819`). The digest turns it into a `health-problem`
  row, and only `new_problems` stops a duplicate. No "onboarding item" exists: the word appears nowhere in
  the code, the design or the DM skill (D13's second half).
- `stop` answers `Stopped. No Agent runs.` and nothing else (`status_summary.py:22-27`); the per-Agent "no
  final save within 180 s" fact is only a log line (`advance_stop_usecase.py:107-115`), and
  `StatusPresenter` carries no ended step (D15).
- `control.hold` takes `agent_id` and `hold` only (`set_hold_request.py`), the CLI has `--off` and no
  `--clear-draft` (`cli_app.py:157-165`), and `SetHoldUseCase` writes no `hold.draft-cleared` (D14). The
  catalog entry and both design rows already exist (`_catalog.json:497`, `user-control.md:14`,
  `modules.md:45`).

## Gaps (flag, do not invent)

**G1 — "one onboarding item" has no carrier.** No record kind, inbox `item` value or skill section is an
onboarding ask; the only fact is the `board:sync` health problem. Recommendation: one `notice` item to the
Delivery Manager, keyed `runner:board-onboarding:<project number>`, written once while the board is absent
and never for a sync failure that is not "the board does not exist"; the health problem stays for
`celestia status`, and the next successful sync removes it. No new record kind. Confirm with the leader;
tier detail for `health.digest.md`/the DM skill.

**G2 — the stop's ended Agents have no data path.** `StatusPresenter` lists the live registry only, and the
ended steps live in the stop record. Recommendation: `control.status` data gains `ended: [{name, reason,
final_save}]` read from the shutdown record, and the CLI prints one line per Agent before the terminal
sentence — the sentence itself stays `Stopped. No Agent runs.` (9.8 AC1). Tier detail: `user-control.md`'s
`stop` row names the field.

**G3 — no contract gap for D13.** The "from none" text is the code's own choice; the AC's "previous plan
revision" is the merge-base plan already read at `:782`.

**G4 — no contract gap for D14/RD-2.** The flag, the record kind and the `idle` refusal are designed; only
the code is missing.

## Files

| File | Change |
| --- | --- |
| `modules/delivery/usecases/execute_request_usecase.py` | `_reconcile_dependencies:1027-1040`: skip a `DependencyChange` whose `before` is empty (a Story new to the plan lists its first `depends_on` without a row); keep a real `a → b` row. |
| `modules/publishing/commands/handlers/sync_board_handler.py` | On "board not found", write the G1 item once; keep the `board:sync` problem; a later success removes both. |
| `modules/control/usecases/get_status_usecase.py` + `shared/domain/rules/status_summary.py` | `ended` entries from the stop record; the CLI's summary names each terminated Agent and its reason. |
| `shared/transports/cli/runner_commands.py` | Print one line per terminated Agent before the terminal answer (`stop`). |
| `modules/control/models/requests/set_hold_request.py` | `clear_draft: bool = False`, accepted only with no `hold` change. |
| `modules/control/usecases/set_hold_usecase.py` | With `--clear-draft`: read the Agent's session, refuse `CF302` unless its status is `idle` (and no stop in flight), `press_key Escape` then `clear_line`, read `prompt_text` before clearing, and append one `hold.draft-cleared` with `{agent_id, session_id, text, at}`. |
| `apps/cli_app.py` | `hold --clear-draft`; a refused clear keeps exit 3 and prints the code. |
| Tests | `test_execute_request_usecase.py`, `test_sync_board_handler.py`, `test_get_status_usecase.py`, `test_status_summary.py`, `test_runner_commands.py`, `test_set_hold_usecase.py`, `test_cli_app.py`. |

No new dependency; no new record kind.

## First failing test

`runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py`:

`test_should_write_no_dependency_problem_when_a_new_story_lists_its_depends_on`

Arrange: a Plan PR whose base plan lacks the Story and whose head plan lists it with `depends_on:
[todo-cli.1]`. Act: merge the Plan PR. Assert: no `plan:depends-on:` health problem, and the digest writes
no `dependency-changed` row. A second case keeps a real change (`[] → [todo-cli.1]` on a Story that exists
in the base) and asserts one row. It fails today at `execute_request_usecase.py:1034-1040`.

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 no `depends_on changed from none` row; diff against the previous plan revision | the first test; `test_health_digest.py` for the row shape of a real change |
| 2 a missing board is one onboarding item, not one row per sync | `test_should_write_one_board_notice_when_the_board_does_not_exist` and `test_should_write_no_second_notice_on_the_next_sync` in `test_sync_board_handler.py` (G1) |
| 3 `stop` names every Agent it terminated and why | `test_should_name_each_terminated_agent_and_its_reason_when_stop_finishes` in `test_runner_commands.py` with a status response carrying `ended` (G2); the no-final-save case in `test_advance_stop_usecase.py` |
| 4 `hold --clear-draft` clears, records the text, refuses a non-idle Agent | `test_should_clear_the_draft_and_record_the_text_when_the_agent_is_idle`, `test_should_refuse_cf302_when_the_agent_is_not_idle`, and a repeat call that writes one record |

## Behaviour

- **Dependencies.** A Story whose `before` list is empty is new; its `depends_on` is a plan fact, not a
  change. A Story with `before` non-empty and a different `after` keeps its one row naming both lists.
- **Board.** "The board does not exist" is one ask, keyed by the project number; any other sync failure
  keeps its `board:sync` problem and writes no onboarding item.
- **Stop.** Each Agent ended without a final save is named with its end reason in the stop's own output,
  before the terminal sentence. The record already holds `final_save` per step (`advance_stop_usecase.py:215`).
- **Clear draft.** Only an `idle` Agent: `Escape` then `C-u`, the text read before the keys, one
  `hold.draft-cleared` record with the text, and `CF302` for any other state (RD-2).

## Risks

- **The previous-plan read.** The base plan must be the merge base of the PR, not `staging`'s tip after
  another merge; a replay must not re-derive a different `before`. Test a replay with `remove=False`.
- **The board onboarding key.** One key per board number; a board that appears later must clear the item,
  and a renamed board must not resurrect it. Test both.
- **The prompt-line interrupt.** `Escape` cancels a running turn on some 2.1.308 builds; the `idle` refusal
  is the guard, and a race between the status read and the keys must end with the record naming what was
  cleared, not with a half-cleared line.
- **The stop data.** `ended` must survive the stop's record being the last thing written; a reader that
  cannot read it prints the terminal sentence alone, never an error.

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

UAT: on `factory-lab`, a Plan PR that adds a Story prints no `depends_on changed from none` row, a `stop`
names the Agent it ended mid-step, and `hold <agent> --clear-draft` clears a typed line into a record.
BLOCKED until a court exists; the product's report is never the observation.
