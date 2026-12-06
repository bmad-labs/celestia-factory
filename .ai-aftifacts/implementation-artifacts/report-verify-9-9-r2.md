# Verify report — Story 9.9, round 2

Story: 9.9 Small failures speak once (`epics.md:2424-2442`; CAP-9 `SPEC.md:127-133`; FR-27; D13, D14,
D15; RD-2, RD-5; G1, G2; C30). Branch `feat/9-9-small-failures-speak-once`, head `a095c5ed`, base `main`
at `af9112dc`, three commits: `87459f9c` the Story, `842b1910` clause 30, `a095c5ed` the round-1 fix.
Verifier `verifier-9-9-r2`, independent of the builder.

**Verdict: PASS. Safe to merge.** All four gates match the record (`6663 passed`). The round-1 fix is
real: the record lands before any key, copy mode and an unreadable prompt line refuse, the hint and
multi-line cases are handled, `hold: null` is `CF101`, `ended` is now in the published schema, and the
board key re-issues after a recovery. Five targeted mutations turn red. One medium finding is in the
UAT case, not the code: scenario 2's grep still expects `);` while the printed line says `) at …Z.`
(F1). F2-F3 are low.

## Gates

Run from the repo root on `a095c5ed`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6663 passed in 410.09s (0:06:50)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The counts match `report-build-9-9.md` "Gates on round 1" (`6663 passed`). The spec's own Gate list is
stale (F2).

Design package, run from `designs/`: `python3 tools/render_api.py` printed `rendered 47 methods` and
left `git status` clean, so the rendered `.md`, `.schema.json` and `openrpc.json` match `_api.json`;
`tools/check_api.py` printed `methods 47, negative cases 280, problems 0`.

## Mutations (own export)

Export: detached worktree
`/private/var/folders/.../T/verify-9-9-r2` at `a095c5ed`, removed after the checks. Each mutation was
reverted with `git checkout -- runtime` before the next one.

| # | Mutation | Result | Red test |
| --- | --- | --- | --- |
| 1 | keys before the record: `press_key`/`clear_line` moved above `_records.append` (`set_hold_usecase.py:135-143`) | **1 failed, 18 deselected** | `test_should_send_no_key_when_the_record_cannot_be_written` (`assert tmux.keys_pressed == []`, `:276`) |
| 2 | copy mode allowed: the `pane_in_mode` refusal removed (`:112-116`) | **1 failed, 18 deselected** | `test_should_refuse_cf302_and_send_no_key_when_the_pane_is_in_copy_mode` (`DID NOT RAISE FactoryError`) |
| 3 | `ended` off schema: `final_save: False` added to `EndedStep.to_data` | **1 failed, 20 deselected** | `test_should_validate_the_status_data_against_the_published_schema` (`Additional properties are not allowed ('final_save' was unexpected)`) |
| 4 | count-based `is_new`: `story.id not in before` replaced by `len(head) > len(before)` (`plan_change.py:113`) | **1 failed, 1 passed, 21 deselected** | `test_should_mark_a_new_story_when_the_plan_count_does_not_change` (`is_new=False != True`) |
| 5 | any 404: the regex reverted to `could not resolve to a projectv2\|http 404` (`board.py:26-29`) | **1 failed, 4 passed, 36 deselected** | `test_should_recognise_only_the_projectv2_absence_when_a_board_read_fails[gh project: HTTP 404: Not Found-False]` (`assert True is False`) |

## Round-2 checks

| Item | Read |
| --- | --- |
| Copy mode, unreadable, failed write, repeat | `pane_in_mode` refuses `CF302` before any key (`set_hold_usecase.py:112-116`); a `None` prompt line refuses (`:117-121`); the append precedes `Escape`/`C-u` (`:135-143`) and a non-`CF104` error propagates; a first-record return presses no key (`:140-141`). Tests `test_set_hold_usecase.py:230`, `:247`, `:264`, `:280` |
| Hint, multi-line, controls | `prompt_line_text` answers `None` without a marker, drops dim/grey hint spans, keeps every visible line and strips SGR, OSC and control bytes (`prompt_draft.py:32-75`); the record cuts at 4000 (`set_hold_usecase.py:130`). Five tests `test_prompt_draft.py:50-104` |
| `hold: null` | `"hold" in params` gives `CF101` (`set_hold_request.py:31-33`); test `test_set_hold_usecase.py:327` |
| No session | `--clear-draft` on an unknown Agent is `CF102` before any key (`set_hold_usecase.py:101-105`); test `:340` |
| `ended` schema | C30 added `ended` to `_api.json:4686-4710` and the rendered `rpc/control.status.md:34`, `control.status.schema.json`, `openrpc.json`; the presenter emits `{agent_id, reason, at}` (`status_presenter.py:29-37`), `at` is `common:date` ISO-8601 (`get_status_usecase.py:150-151`); the schema test validates the whole answer. Mutation 3 is red |
| AC1 previous list and empty plan | `is_new` is the base-plan membership (`plan_change.py:113`); the report skips it (`execute_request_usecase.py:1028`) and an empty `before` reads `gained` (`:1034-1041`). `test_should_write_the_previous_list_when_an_existing_story_moves_a_dependency` asserts `3-2 → 3-3`; the new-Story test seeds a populated base and adds `3-4`; the equal-count test catches a count rule (mutation 4) |
| AC3 five Agents, restart, names | Five `DONE` steps keep their own reason (`test_get_status_usecase.py:261`); a `RESTART`/`SESSION` record answers no `ended` (`:307`); `_ended_views` adds a `down` row so the CLI resolves the display name (`get_status_usecase.py:151-166`), and `_ended_lines` prints it once before the terminal answer (`runner_commands.py:345-370`); printer test `test_runner_commands.py:825` |
| AC4 no key | The stop-in-flight test asserts `tmux.keys_pressed == []` and `records.appended == []` (`test_set_hold_usecase.py:207-223`) |
| Board 404 and reissue | `board_is_missing` needs the ProjectV2 phrase or a project-scoped 404 (`board.py:26-45`); the notice key ends with the problem's `since` (`sync_board_handler.py:120-127`), and `JsonHealthProblemRepository.add` keeps the first `since` for a key (`json_health_problem_repository.py:38-42`), so a repeat sync reuses the item and a new absence writes one new item. Tests `test_board.py:409-428`, `test_sync_board_handler.py:477`, `:490`, `:520` |
| Fakes | `FakeRecords` (control) raises `CF104` on a repeated id with different content (`fakes.py:305-318`); the publishing fake does the same (`test_sync_board_handler.py:223-238`) |

## AC re-check

| AC | Result | Evidence |
| --- | --- | --- |
| 9.9-1 | PASS | No row for a Story the base lacks (`plan_change.py:113`, `execute_request_usecase.py:1028`); an existing Story's empty `before` reads `gained` and a real move names both lists (`:1034-1041`). Tests `test_execute_request_usecase.py:1221`, `:1237`, `:1254`; `test_plan_change.py:258`, `:267` |
| 9.9-2 | PASS | One notice per absence, keyed by number and start (`sync_board_handler.py:112-135`); only an absent ProjectV2 or a project 404 asks (`board.py:26-45`); the `board:sync` problem stays. Tests above |
| 9.9-3 | PASS | `ended` from the stop record's `DONE` steps that carry `term_at` (`get_status_usecase.py:135-148`), one line per Agent with its reason and time before `Stopped. No Agent runs.` (`runner_commands.py:345-370`); schema test and five-Agent test |
| 9.9-4 | PASS | Record first, then `Escape` + `C-u` (`set_hold_usecase.py:123-143`); copy mode, unreadable line, non-idle and stop-in-flight refuse before any key; `hold: null` is `CF101`, no session is `CF102`; `--clear-draft` alone sends no `hold` (`cli_app.py:224-228`) |

## UAT and record

- Case: `tests/uat/testcases/TC-9.9-01-small-failures-speak-once.md`, three scenarios; Status `BLOCKED`
  with Control NONE for the court legs (`:8-18`), matching `tests/uat/test-plan.md:636`.
- Record: the spec carries the round-1 fix table and the red evidence; the report carries the round-1
  gate line. The spec's Gate block is stale (F2).

## Findings

**F1 — medium. UAT scenario 2 cannot pass as written.** The pass condition greps
`'was ended \([a-z-]+\);'` (`TC-9.9-01...md:110`), but the printed line is
`"{name} was ended ({reason}) at {at}."` (`runner_commands.py:369`) with no semicolon. The grep writes
an empty file, so `test -s` at `:111` fails though the behaviour is correct. Change the pattern to
`'was ended \([a-z-]+\) at '` (or make the `at` part optional).

**F2 — low. The spec's Gate block is stale.** It still reads `pytest — 6639 passed` (`spec-9-9...md:97-102`)
while the head runs `6663` and the report's round-1 section says `6663`. Artifacts record the latest
state; update the three counts in the spec.

**F3 — low. A held Agent that the stop ended appears twice in `control.status.agents`.** `_agent_views`
adds a `down`/held row for a hold with no live session (`get_status_usecase.py:183-186`), and
`_ended_views` adds a `down` row for the same Agent (`:151-166`). The printed lines are unaffected
(they read `ended`, and the name map is a dict), but the JSON array names one Agent twice. Skip an
ended id already present in the hold rows, with one test pairing a hold and an ended step.

**Note.** `_display_names()` reads the config and the whole `labs.jsonl` on every `control.status` even
when `ended` is empty (`get_status_usecase.py:93-107`). It is correct but unnecessary work during the
stop poll. Not a defect; skip the read when `ended == ()` if the poll cost ever matters.

**Safe to merge?** Yes. The code meets AC1-AC4 with tests that fail under the five mutations, and the
design package validates. Fix F1 before the UAT case runs; F2 and F3 can follow.
