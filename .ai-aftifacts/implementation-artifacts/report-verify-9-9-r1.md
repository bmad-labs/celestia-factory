# Verify report — Story 9.9, round 1

Story: 9.9 Small failures speak once (`epics.md:2424-2442`; CAP-9 `SPEC.md:127-133`; FR-27; D13, D14,
D15; RD-2, RD-5; G1, G2). Branch `feat/9-9-small-failures-speak-once`, head `87459f9c`, base `main` at
`af9112dc`, one commit. Verifier `verifier-9-9`, independent of the builder.

**Verdict: PASS.** All four gates match the record (`6639 passed`). Each acceptance criterion has a
test that turns red under a targeted mutation. AC1-AC4 hold with `file:line` evidence. One medium
finding: the `control.status` `ended` field diverges from `_api.json` and the gap is recorded with
no owner (F1). F2-F3 are low.

## Gates

Run from the repo root on `87459f9c`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6639 passed in 410.98s (0:06:50)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Counts match `report-build-9-9.md:24-28` and the spec's Verification table (`spec-9-9...md:98-101`).
The pytest count and the node count are identical; the duration differs (410.98 s here, 384 s in the
report), which is load, not a count.

## Mutations (own export)

Export: detached worktree
`/private/var/folders/.../T/verify-9-9` at `87459f9c`, removed after the checks. Each mutation was
reverted with `git checkout -- runtime` before the next one.

| # | AC | Mutation | Result | Red test |
| --- | --- | --- | --- | --- |
| 1 | 1 | `execute_request_usecase.py:1028` reverted to `reported = changes`, and the formatter restored to `before ... or "none"` | **2 failed, 267 deselected** | `test_should_write_no_dependency_problem_when_a_new_story_lists_its_depends_on` (row `plan:depends-on:3-1:` appeared); `test_should_write_one_dependency_row_when_an_existing_story_gains_a_depends_on` (`assert 'Story 3-1 depends_on gained 3-2' == 'Story 3-1 depends_on changed from none to 3-2'`) |
| 2 | 2 | request id in `_ask_for_the_board` made unique per call (`id(object())`), so each sync writes one item | **1 failed, 24 deselected** | `test_should_write_no_second_notice_on_the_next_sync` (two records for the same project) |
| 3a | 3 | `_ended_steps` returns `()` for a finished stop | **1 failed, 16 deselected** | `test_should_list_each_ended_agent_with_its_reason_when_the_stop_is_finished` |
| 3b | 3 | `_ended_lines` reads no `ended` field | **1 failed, 42 deselected** | `test_should_name_each_terminated_agent_and_its_reason_when_stop_finishes` |
| 4 | 4 | `set_hold_usecase.py:119` `self._records.append(...)` removed | **1 failed, 2 passed, 11 deselected** | `test_should_clear_the_draft_and_record_the_text_when_the_agent_is_idle` (`ValueError: not enough values to unpack (expected 1, got 0)`) |

Mutation 2 note: a first attempt that changed the key to `…:{now:%H%M%S}` stayed green, because the
test's clock is fixed (`lambda: NOW`) so both syncs minted the same id. The key had to become
per-call-unique, which is the pre-fix "one row per sync" shape.

## AC check

| AC | Result | Evidence |
| --- | --- | --- |
| 9.9-1 | PASS | A Story the base plan lacks is marked `is_new` (`plan_change.py:113`, field `:32`); the delivery report skips it (`execute_request_usecase.py:1028`) and the `before`-empty case writes `gained` (`:1036-1041`). The base is the PR's merge base against `staging` (`:782`, `_merge_base` `:1969-1977`), so the diff is against the previous plan revision. Tests `test_execute_request_usecase.py:1221`, `:1237`, `test_plan_change.py:258`. Mutation 1 turns both red and prints the banned row |
| 9.9-2 | PASS | `board_is_missing` matches only an absent ProjectV2 or `HTTP 404` (`board.py:33-40`); the handler raises one `notice` to `delivery-manager` with request id `runner:board-onboarding:<number>` (`sync_board_handler.py:107-108`, `:112-124`); the real store returns the first record for a repeated id whose content is equal (`jsonl_record_repository.py:64-83`, `record.py:48-54`, where time and id are minted fields). The `board:sync` health problem stays (`sync_board_handler.py:105`). Tests `test_sync_board_handler.py:463`, `:477`, `:489`. Mutation 2 turns the second-sync test red |
| 9.9-3 | PASS | `_ended_steps` answers only a `stop` mode from its `DONE` steps, as `{name, reason, final_save}` (`get_status_usecase.py:117-131`; presenter `status_presenter.py:29-37`, `:59`, `:82`); `celestia stop` prints one line per Agent before it returns the terminal answer (`runner_commands.py:259-260`, `:345-365`). Tests `test_get_status_usecase.py:221`, `test_runner_commands.py:825`. Mutations 3a and 3b turn each red |
| 9.9-4 | PASS | `SetHoldRequest` accepts `hold`, `clear_draft`, or both, and refuses neither `CF302` (`set_hold_request.py:19-39`). The use case refuses a non-`idle` Agent and a stop in flight before any key (`set_hold_usecase.py:99-107`), reads the prompt line first (`:109`), then `Escape` and `C-u` (`:110-111`), and appends one `hold.draft-cleared` with `{agent_id, session_id, text}` cut at 4000 (`:112-119`; schema `P_HOLD_DRAFT_CLEARED.schema.json`). `--clear-draft` alone sends no `hold` field (`cli_app.py:221-228`). Tests `test_set_hold_usecase.py:167`, `:191`, `:207`, `:224`, `:239`, `:256`; `test_control_controller.py:215`; `test_cli_app.py:1082`. Mutation 4 turns the record test red |

## Spot checks

| Item | Read |
| --- | --- |
| Previous-plan read | `base = self._merge_base(sha, remedy)` then `changed_dependencies(self._entries_at(base)[1], head_plan[1])` (`execute_request_usecase.py:782-783`); `merge_base` runs `git merge_base(STAGING, sha)` (`:1969-1977`). A Story outside the base plan cannot report a change against it |
| Notice key | `runner:board-onboarding:{number}` from `factory.board_project_number` (`sync_board_handler.py:117-124`); `Record.same_content` drops the minted id and time (`record.py:48-54`), so the second sync's new time still returns the first item, and a real content difference is `CF104`, not a silent second row |
| Ended source | `Shutdown` defaults to `mode=STOP`, a restart or session record is excluded (`get_status_usecase.py:119-121`), and `_ended_lines` skips an entry with no name or reason instead of raising (`runner_commands.py:355-367`) |
| `idle` refusal | `entry.status is not SessionStatus.IDLE` or `shutdown.stopping` raises `CF302` before `prompt_text`, `press_key` and `clear_line` (`set_hold_usecase.py:99-107`); the test asserts `keys_pressed == []` (`test_set_hold_usecase.py:203`) |
| Record text | Read before the keys (`set_hold_usecase.py:109`), so a race with the Agent still names what was cleared; `EMPTY_DRAFT` keeps the schema's `minLength: 1` when nothing was visible (`:27`, `:117`) |

## UAT and record

- Case: `tests/uat/testcases/TC-9.9-01-small-failures-speak-once.md`, three scenarios (dependency row,
  stop's ended lines, cleared draft + record). Every `Given`/`When`/`Then` line ends with two spaces,
  commands use `$PROJECT_ROOT`/`$RUN_DIR`, and AC2 is excluded with its reason (`:22-26`).
- Label: `NOT RUN (drivable, unscheduled)` in `tests/uat/test-plan.md:636` and the spec `:103`.
  Consistent. No `tests/uat/run/` folder was written.
- Record counts: the spec's red evidence names the three dependency tests and the quoted row
  (`spec-9-9...md:86-94`); this run reproduces that row under mutation 1. One notice per board, one
  dependency row per real change, one draft record per clear.

## Findings

**F1 — medium. The `control.status` `ended` gap has no owner.** `_api.json` gives `control.status` an
output object with `additionalProperties: false` and no `ended` property
(`designs/03-ingress-api/_api.json:4602-4721`), while the code ships `ended` (`status_presenter.py:59`,
`:71`). The spec records the divergence as "needs a correction outside this Story"
(`spec-9-9...md:72-74`) and the report repeats it (`report-build-9-9.md:57-59`), but no owner is named:
`deferred-work.md` has no 9.9 entry and no `control.status`/`ended` row (177 entries, last Epic-9 rows
are 9.2, 9.3, 9.6, 9.11, 9.14), and no `bmad-correct-course` pass is scheduled. The ACs pass because
they ask for the User's output, not the RPC shape; the contract still diverges. Add one deferred-work
entry with an owner (the design correction) before this Story closes.

**F2 — low. An empty prompt line records the grey hint as cleared text.** `prompt_line_text` keeps every
visible token and drops only SGR sequences (`prompt_draft.py:35-49`), while `prompt_has_draft` already
knows a dim/bright-black span is a hint, not a draft (`:20-33`, `:66-75`). On an `idle` Agent whose
prompt shows only Claude Code's hint, `hold --clear-draft` writes that hint as `text` and says a draft
was cleared (`set_hold_usecase.py:109-119`, `_summary`). No test covers this; the record schema's
`text` description says "the cleared prompt line", which a hint is not. Reuse the hint filter, or
record the placeholder when `prompt_has_draft` is false, with one test.

**F3 — low. `hold: null` answers `CF302`, not `CF101`.** `params.get("hold")` cannot tell an absent
field from a JSON `null`, so `{"agent_id": "po", "hold": null}` skips the boolean check and reaches
"neither action" (`set_hold_request.py:31-38`). The design lists `CF101` for input that does not match
the schema and `CF302` only for "neither given" (`designs/03-ingress-api/rpc/control.hold.md:44-49`).
The CLI never sends `null`; a scripted caller can. Check `"hold" in params` before the boolean test.
