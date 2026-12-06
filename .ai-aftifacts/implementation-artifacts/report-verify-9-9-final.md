# Verify report — Story 9.9, final

Story: 9.9 Small failures speak once (`epics.md:2424-2442`; CAP-9 `SPEC.md:127-133`; FR-27; D13, D14,
D15; RD-2, RD-5; G1, G2; C30). Branch `feat/9-9-small-failures-speak-once`, head `d96d0755`, base `main`
at `af9112dc`, four 9.9 commits: `87459f9c`, `842b1910`, `a095c5ed`, `d96d0755`. Verifier
`verifier-9-9-final`, independent of the builder.

**Verdict: PASS on `d96d0755`. Safe to merge the 9.9 commits.** All four gates match the record
(`6670 passed`). The round-2 fixes are real: the record stops at the prompt box, an empty box records
the placeholder, a long draft marks one omission, a retried `stop` keeps its finished record, only the
adapter's `gh project` 404 asks for a board, the held ended Agent has one row, a `DONE` step with no
`term_at` adds nothing, a Term Set fault keeps the fixed id, AC2 holds on a moving clock, C30's dates
are consistent, and the spec/UAT labels match. Five mutations turn red. Two findings are outside the
code path the ACs judge (F1) or a narrow capture edge (F2).

**The branch tip moved during this verification.** Another session committed `cf4ff166`
(`docs(design): lab-create carries each member's pronouns`, C31, Story 9.10) on top of `d96d0755`. That
commit changes `_api.json` and does not regenerate `agent_command_catalog.py`, so the tip fails the
catalog drift test. The `d96d0755` tree passes. See F1.

At the end of this run the shared working tree also held another session's uncommitted 9.9 edits
(`stop_factory_usecase.py`, `prompt_draft.py`, `sync_board_handler.py` and their tests). They are not
part of `d96d0755` and are not judged here; the gates above ran on a clean detached checkout of
`d96d0755`.

## Gates

Run on `d96d0755` in a detached worktree (`/private/var/folders/.../T/check-cat-final`), removed after.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6670 passed in 406.93s (0:06:46)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The counts match the spec (`spec-9-9...md:99-102`) and `report-build-9-9.md` "Gates on round 2".

A first full run in the shared main tree reported `6669 passed, 1 failed`: `test_agent_command_catalog`
found the catalog stale. The cause is the tip commit `cf4ff166` that landed mid-run (F1), not `d96d0755`.
The isolated `d96d0755` run above is the gate evidence.

Design package on `d96d0755`: `python3 tools/render_api.py` left `git status` clean, and
`tools/check_api.py` printed `methods 47, negative cases 280, problems 0`.

## Mutations (own export)

Export: detached worktree `/private/var/folders/.../T/verify-9-9-final` at `d96d0755`, removed after.
Each mutation was reverted with `git checkout -- runtime` before the next one.

| # | Mutation | Result | Red test |
| --- | --- | --- | --- |
| 1 | footer captured: the box-rule cut removed (`prompt_draft.py:45-46`) | **2 failed, 18 deselected** | `test_should_stop_at_the_closing_rule_and_drop_the_footer_when_the_real_box_is_read` (footer lines kept); `test_should_answer_empty_when_the_real_box_holds_no_draft` |
| 2 | retry overwrites: the finished-record early return removed (`stop_factory_usecase.py:51-53`) | **1 failed, 7 deselected** | `test_should_keep_the_finished_stop_record_when_a_retry_finds_no_live_session` (a new `Shutdown` with no sessions is saved) |
| 3 | any 404: the regex reverted to `could not resolve to a projectv2\|http 404` (`board.py:26-29`) | **1 failed, 4 passed, 36 deselected** | `test_should_recognise_only_the_projectv2_absence_when_a_board_read_fails[gh issue: HTTP 404: Not Found-False]` |
| 4 | duplicate row: `step.agent_id not in holds` removed (`get_status_usecase.py:171`) | **1 failed, 23 deselected** | `test_should_list_a_held_ended_agent_once_with_its_display_name` (`expected 1, got 2`) |
| 5 | missing guard: `term_at is not None` removed (`get_status_usecase.py:150`) | **1 failed, 23 deselected** | `test_should_list_no_ended_agent_when_a_done_step_was_never_terminated` (`None.astimezone`) |

## Round-3 checks

| Item | Read |
| --- | --- |
| Box-rule capture and empty box | `prompt_line_text` cuts at the first line that is only `─` after the last `❯` (`prompt_draft.py:34-49`, `BOX_RULE` `:10`); the real box drops the status footer, and an empty box answers `""` so the record holds `(empty prompt line)`. Tests `test_prompt_draft.py:106`, `:117` |
| 300-line tail marker | With no rule above the marker the answer starts with one `earlier lines omitted` (`prompt_draft.py:50-55`, `:11`); the test feeds 300 lines and asserts one marker and the last line `line 299` (`test_prompt_draft.py:128`) |
| Retried stop | No live session and a finished record returns `stopped` without saving a new record (`stop_factory_usecase.py:51-53`); test `test_stop_factory_usecase.py:108` asserts `saves == []` and the `po` step survives |
| Real project 404 | The regex is `^gh project: http 404\b` or the ProjectV2 phrase (`board.py:26-29`), and the adapter builds exactly `gh {arguments[0]}: {error}` with `arguments[0] == "project"` (`github_gh_api.py:673`, board reads `:462-466`); a `gh issue` 404 stays quiet. Tests `test_board.py:409-428`, `test_sync_board_handler.py:495` |
| Held ended dedupe | `_ended_views` skips an id a hold already names (`get_status_usecase.py:171`), and the hold row takes the display name (`:194-197`); test `test_get_status_usecase.py:350` asserts one row, `Nahida`, `held` |
| `term_at` guard | A `DONE` step with no `term_at` is left out of `ended` (`get_status_usecase.py:150`), so no Agent row and no crash; test `:318` |
| Display-name fault | An unreadable Term Set is caught and answers the fixed id (`get_status_usecase.py:93-110`); test `:334` asserts `ended` keeps `po` and the row name is `po` |
| Moving-clock AC2 | The second sync now runs one minute later (`test_sync_board_handler.py:508-513`); the key uses the problem's first `since` (`sync_board_handler.py:120-127`, `json_health_problem_repository.py:38-42`), so one absence writes one item |
| C30 dates | The proposal says C30 is the leader's autonomous decision of 2026-12-05 (`sprint-change-proposal...md:1612`) and C27–C30 are leader decisions with C29 amended 2026-12-07 (`:132-135`); the `.html` carries the same comment, row and list item |
| UAT label and spec count | Spec `:101` is `6670 passed`, `:104` is `NOT RUN (drivable, unscheduled)` with Control PARTIAL; the case `:8`, `:14` and `tests/uat/test-plan.md:636` say the same |

## AC re-check

| AC | Result | Evidence |
| --- | --- | --- |
| 9.9-1 | PASS | `is_new` is base-plan membership (`plan_change.py:113`); the report skips it (`execute_request_usecase.py:1028`) and an empty `before` reads `gained` (`:1034-1041`). Tests `test_execute_request_usecase.py:1221`, `:1237`, `:1254`; `test_plan_change.py:258`, `:267` |
| 9.9-2 | PASS | One notice per absence keyed by project and start (`sync_board_handler.py:112-135`); only an absent ProjectV2 or the adapter's `gh project` 404 asks (`board.py:26-29`); the health problem stays. Tests above |
| 9.9-3 | PASS | `ended` from the stop record's finished, signalled steps (`get_status_usecase.py:138-152`), one line per Agent before `Stopped. No Agent runs.` (`runner_commands.py:345-370`), and the answer is validated against the published schema (`test_get_status_usecase.py:388`) |
| 9.9-4 | PASS | Record first, then `Escape` + `C-u` (`set_hold_usecase.py:123-143`); copy mode, unreadable line, non-idle, stop-in-flight refuse before any key; the box-aware text keeps the wrapped tail and drops the footer (`prompt_draft.py:34-55`); `hold: null` is `CF101`, no session is `CF102` |

## UAT and record

- Case: `TC-9.9-01`, three scenarios; Status `NOT RUN` with Control PARTIAL (`:8-15`); scenario 2's grep
  matches the `at <time>` line and compares its line number with the terminal sentence
  (`:104-114`); scenario 1 reads `.problems[].key` (`:77`).
- Record: the spec carries the round-1 and round-2 fix tables, the red evidence, the `6670` gate and the
  `NOT RUN` label. `report-build-9-9.md` carries the same counts. Consistent.

## Findings

**F1 — medium, branch-level, outside `d96d0755`. The current branch tip is red until the catalog is
regenerated.** `cf4ff166` (C31, Story 9.10) adds the `{name, pronouns}` shape to `_api.json`
`agent.request`, but `runtime/celestia/shared/domain/rules/agent_command_catalog.py` still holds the old
`names` schema. At the tip, `pytest` answers `1 failed, 6669 passed`, the failure being
`test_agent_command_catalog.py::test_should_match_the_api_when_the_catalog_and_the_role_skills_are_rendered_again`
with `agent_command_catalog.py is out of date; run tools/render_agent_commands.py`. Merge the branch only
after 9.10's commit runs `python3 tools/render_agent_commands.py` (it also rewrites the Role skill lists),
or merge `d96d0755` without the tip.

**F2 — low. A pasted `❯` or a pasted dash-only line silently trims the recorded draft.** `prompt_line_text`
anchors on the last `❯` (`prompt_draft.py:41`) and closes at the first line that is only `─` (`:45-46`).
A draft that contains `❯` loses its head, and one that contains a `────` separator line loses everything
after it, while `Escape`/`C-u` still clears the whole box. The record then claims the cleared text is
kept when part is missing, which is what RD-2 exists to prevent. The `earlier lines omitted` marker
covers only a missing top rule. Anchor on the first marker after the box top (or mark an omission when
a marker appears inside the draft), and treat a dash-only line as closing only when it is followed by
the box footer. One test each.

**Safe to merge?** The 9.9 commits at `d96d0755` — yes. The branch tip as it stands — no, until F1 is
fixed. F2 is a narrow capture edge that can follow.

## Final confirmation — branch tip `bb332a0c`

Re-verified at the tip `bb332a0c` (six commits from `af9112dc`: the four 9.9 commits, `cf4ff166` C31,
`bb332a0c` the round-3 fix). The head is one commit past the 9.9 code: `cf4ff166` is Story 9.10's
design clause, and `bb332a0c` regenerates the catalog it left stale. The previous section's tip
caveat (F1) is closed by `bb332a0c`.

**Verdict: PASS. Safe to merge.** All four gates match the record, the catalog test is green, and the
three round-3 mutations turn red. Two findings remain: the tail-marker threshold is an unmeasured
heuristic (F1, medium) and a stop retry in the in-flight window can still drop steps (F2, low).

### Gates

Run from the repo root on `bb332a0c`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6673 passed in 397.24s (0:06:37)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Counts match the spec (`spec-9-9...md:101`) and `report-build-9-9.md` "Gates on round 3". The catalog
drift test that failed at `cf4ff166` is green here. Design package: `render_api.py` left `git status`
clean, `check_api.py` printed `methods 47, negative cases 280, problems 0`, and
`render_agent_commands.py --check` exited 0.

### Mutations (own export)

Export: detached worktree `/private/var/folders/.../T/verify-9-9-tip` at `bb332a0c`, removed after.

| # | Mutation | Result | Red test |
| --- | --- | --- | --- |
| 1 | box-top marker off: the tail condition replaced by `if False` (`prompt_draft.py:58`) | **1 failed, 20 deselected** | `test_should_mark_the_visible_tail_once_when_a_long_draft_loses_its_head` (`line 0…` does not start with the marker) |
| 2 | pasted rule cuts: the closing rule taken as the first rule-only line (`prompt_draft.py:47-50`) | **1 failed, 20 deselected** | `test_should_keep_a_pasted_rule_line_when_the_box_edge_is_later` (`──────` and the tail line dropped) |
| 3 | write 404 matches: `isinstance(error, _BoardMissing)` reverted to `board_is_missing(error.message)` (`sync_board_handler.py:111`) | **1 failed, 28 deselected** | `test_should_write_no_board_notice_when_a_board_write_answers_a_project_404` (a notice was written) |

### Round-4 checks

| Item | Read |
| --- | --- |
| Tail marker on a real box top | The test now carries the real `──── Nahida ─` rule above the marker (`test_prompt_draft.py:128-141`); the marker fires once, and a normal box does not (`:106`, `:117`, `BOX_TAIL_MIN_LINES` `prompt_draft.py:13`) |
| Pasted `─` inside the draft | The closing rule is the last rule-only line (`prompt_draft.py:47-50`), so an earlier pasted `──────────` stays in the text (`test_prompt_draft.py:143`); mutation 2 is red |
| Read-scoped 404 | Only `_board_read` wraps the board read into `_BoardMissing` (`sync_board_handler.py:53-55`, `:176-184`); the handler asks only for that type (`:111`); a write 404 keeps its `board:sync` problem and writes no notice (`test_sync_board_handler.py:544`) |
| `ProjectV2Item` prefix | `…projectv2\b` does not match `ProjectV2Item` (`board.py:27`; `test_board.py:415`) |
| First no-session stop | A first `stop` with no session saves a finished record and answers `stopped` (`stop_factory_usecase.py:51-56`); tests `test_stop_factory_usecase.py:96`, `test_control_controller.py:161` |
| C29 badge | The list item now reads `leader, autonomous 2026-12-05` (`sprint-change-proposal...html:664`) |
| Held-ended `ended` | The held case also asserts the `ended` entry (`test_get_status_usecase.py:350-370`) |
| AC1–AC4 | Unchanged from the previous section: `plan_change.py:113`, `execute_request_usecase.py:1028-1041`, `sync_board_handler.py:112-135`, `get_status_usecase.py:138-152`, `runner_commands.py:345-370`, `set_hold_usecase.py:123-143` |

### Findings

**F1 — medium. The tail marker's trigger is an unmeasured heuristic, and its fixture is not a cut
capture.** `BOX_TAIL_MIN_LINES = 20` (`prompt_draft.py:13`) decides the marker with
`len(lines) >= BOX_TAIL_MIN_LINES` (`:58`), but nothing measures Claude Code's visible box cap. The test
at `test_prompt_draft.py:128` carries all 300 draft lines, so `line 0` is in the answer (`line 0…`) and
nothing was actually omitted: the case proves the trigger, not that a cut head is marked. If the real
capped box shows fewer than 20 lines, review H1 (a long draft's head is lost without a word) is still
open; if it shows 20 or more while the whole box is visible, the record carries a false `earlier lines
omitted`. Review H1's own smallest fix was a deeper capture (`capture-pane -S -300`) or a `CF302`
refusal. Either measure the cap and record the number, or deepen the capture; one test with a truncated
capture (no `line 0`) would separate the two cases.

**F2 — low. A stop retry while `stopping` is true and no session is registered still drops the in-flight
steps.** The early return needs `not record.stopping` (`stop_factory_usecase.py:55`); otherwise the code
falls through and saves `sessions=()` with `stopping=False` (`:57-66`), replacing the record the round-3
fix exists to keep. The window is small (a retry between the last session ending and the tick finishing
the record). Guard the fall-through on `sessions or not record.stopping`, or keep the record's steps when
none is live.

**Fixed from earlier rounds:** the catalog drift (previous F1) is gone at `bb332a0c`; the pasted-rule cut
(previous F2) is fixed by the last-rule edge. A pasted `❯` still moves the `rfind` anchor and can hide a
head; that is the same family as F1 and can follow with it.
