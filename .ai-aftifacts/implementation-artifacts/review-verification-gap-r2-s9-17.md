# Verification Gap Review — Story 9.17 (round 2)

Story: `spec-9-17-every-user-answer-is-heard-and-each-question-is-asked-once.md`
Scope: the round-1 fix commit `af45f4e0`; read at `af45f4e0`. The asked range `13325e9e...af45f4e0`
also carries the 9.15 and 9.18 commits (`7edbe47f`, `5487a776`, `c7da63bd`); they are out of scope, so
only `af45f4e0` was screened.
Inputs read: `review-verification-gap-r1-s9-17.md`, `triage-9-17-r1.md`, `report-builder-9-17-fix1.md`,
the fix diff, the changed tests, `TC-9.17-01`.
Lens: `review-prompts/verification-gap.md`.

## Mutant spot-check (in `/tmp/s917mut2`, exported with `git archive`, copy removed)

| Mutant | Test | Observed |
| --- | --- | --- |
| R1-17-1: `_close_superseded` runs before the ask | `test_should_keep_one_issue_when_the_silver_ask_is_refused_and_retried` | red: `assert [Record(... outcome='superseded by 015d8dee06e7')] == []` |
| R1-17-2: skip a non-watched Silver record in `_close_silver_escalations` | `test_should_close_every_silver_issue_of_the_pr_when_it_merges` | red: `assert [89] == [84, 89]` |

Both match `report-builder-9-17-fix1.md`. `/tmp/s917mut2` removed.

## Per-row verification

| Row | Test that pins it | Mutant red? |
| --- | --- | --- |
| R1-17-1 | `test_should_keep_one_issue_when_the_silver_ask_is_refused_and_retried` | yes — spot-checked |
| R1-17-2 | `test_should_close_every_silver_issue_of_the_pr_when_it_merges`; `test_should_close_every_silver_issue_when_the_pr_merged_including_a_superseded_one` | yes — spot-checked (delivery); watch test seeds the same shape |
| R1-17-3 | `test_should_leave_an_agents_silver_escalation_open_when_the_pr_merges`; `test_should_leave_an_agents_silver_escalation_to_its_opener` | yes by inspection — without `opener == RUNNER` the merge closes issue 88 and the rule test returns it |
| R1-17-4 | `test_should_stop_watching_when_the_user_closes_the_issue` | yes by inspection — without the state branch no `escalation.closed` is written; impl untested (finding 1) |
| R1-17-5 | `test_should_silence_a_planned_package_when_the_plan_names_its_version`; `…_a_space_and_a_version` | yes — the manifest name parses as `ruff`, the plan as `ruff==0.17.3`; npm/extra branches untested (finding 2) |
| R1-17-6 | `test_should_open_a_new_record_on_the_same_issue_when_a_superseded_sha_is_graded_again` | yes — dropping `_reopen_silver` leaves 2 opened, the test wants 3 |
| R1-17-7 | the five named tests all exist (grep `def <name>` finds each once) | each pins its own mutant (`risk_flags` key, Silver kind filter, `from_params`, `comment_once`, named issue) |
| R1-17-8 | `test_should_name_the_packages_in_the_recommendation_when_dependencies_are_unplanned`; the two-flag delivery test | yes on wording; the PO-skill half is UAT-only (scenario 3) |
| R1-17-9 | nested-licence test, default-recommendation assertion, board-status health clear | mostly yes; `_board_merged` board-0 early return untested (finding 3) |

The five named tests are real: `test_should_open_no_new_issue_when_the_command_names_an_issue`,
`test_should_comment_the_question_once_when_the_same_command_is_retried`,
`test_should_keep_both_subjects_when_one_manifest_adds_two_packages`,
`test_should_answer_only_the_open_silver_escalations_of_the_pr`,
`test_should_ignore_an_issue_an_agent_names_when_the_request_is_read`.

## Findings

### The real `issue_state` implementation is pinned only by the fake, not by the `gh` call

- **Severity:** medium (a false pass: R1-17-4 is green while the real read can be dead).
- **Changed surface:** `github_gh_api.py:194-196` — `_json(["issue", "view", str(number), "--json", "state"])`
  then `_text(answer, "state").upper()`.
- **Impacted consumer or site:** `watch_github_usecase.py:165` — the `state.upper() == "CLOSED"` branch that
  writes `escalation.closed` as `issue closed on GitHub` and ends the watch (R1-17-4).
- **Existing test evidence:** `test_github_gh_api.py` tests each sibling Protocol method through `mock_run` —
  `close_issue` (`:328`), `issue_comments` (`:349`), `user_issues` (`:717`). A repo-wide search for
  `issue_state` in `runtime/**/test_*.py` finds it only at `test_watch_github_usecase.py:361`, which builds
  `FakeGitHub(issue_states={ISSUE: "CLOSED"})`.
- **Missing verification:** one test that `issue_state(60)` runs
  `["gh", "issue", "view", "60", "--json", "state"]` and uppercases the `state` field.
- **Demonstration:** change the impl to read `"status"`, or drop `.upper()`. `FakeGitHub` still answers
  `"CLOSED"`, so the watch test passes; the real `gh` answer is never observed as CLOSED and the watch never
  ends on a hand-closed issue.
- **Consequence:** the User-close behavior of the Story ships unverified against the actual API.
- **Disposition:** `patch` — one test in `test_github_gh_api.py` mirroring
  `test_should_read_each_comment_with_its_author_time_and_url_when_the_issue_is_watched`.

### The npm `@version` and pip `[extra]` branches of `_package_name` have no test

- **Severity:** low (the PO skill now says name alone, so the branches are defensive).
- **Changed surface:** `risk_flags.py:167-174` — `split("[", 1)[0]`, the `startswith("@")` scope split, and
  `split("@", 1)[0]`.
- **Impacted consumer or site:** `dependency_flags` (`risk_flags.py:101`, `:108`), the AC 3 unplanned-dependency
  check.
- **Existing test evidence:** the planned-version tests pass only `ruff==0.17.3` and `ruff 0.17.3`
  (`test_risk_flags.py:459`, `:475`). No test passes a planned `left-pad@^1.2.0`, `@scope/pkg@1.2.3` or
  `requests[socks]`; a grep for `@` and `[` in `test_risk_flags.py` planned arguments finds none.
- **Missing verification:** table cases for an npm `@version`, a scoped npm version, and a pip extra.
- **Demonstration:** delete the `if bare.startswith("@")` block. `dependency_flags` flags `left-pad` for a plan
  entry `left-pad@^1.2.0`; every test I read still passes.
- **Consequence:** a plan that names an npm version raises false Silver, which is the defect AC 3 closes.
- **Disposition:** `patch` — one table case, beside the two version tests.

### The `_board_merged` board-0 early return has no test

- **Severity:** low (log-only: a warning returns, the merge still succeeds).
- **Changed surface:** `execute_request_usecase.py:1509-1511` — `if settings.board_project_number == 0: return`.
- **Impacted consumer or site:** the merge path `_board_merged`, called after a merge.
- **Existing test evidence:**
  `test_should_answer_done_with_no_gh_call_when_board_status_runs_with_no_board` (`:3370`) exercises
  `_board_status` for the `board-status` action and its `_health.remove`, not `_board_merged`. No merge test
  seeds `board_project=0` (grep `board_project=0` finds only that one line).
- **Missing verification:** a merge on a board-0 product asserting no `board.json` read and no
  `the board cache holds no item` warning.
- **Demonstration:** remove the early return. `_board_merged` logs the warning and the merge still lands; no
  assertion fails.
- **Consequence:** the "no false no-cache warning at 0" half of R1-17-9 is not pinned.
- **Disposition:** `defer` — the observable is a log line on a path with no board; a merge fixture is not worth
  this round.

## AC coverage

| AC | Automated test | UAT-only part |
| --- | --- | --- |
| 1 | reply, closed, replay, second answer; entity `is_watched` | none |
| 2 | second-grade comment, supersede, refused ask, merge close (legacy + Agent), watch close, reopen | none |
| 3 | package/version, pip `==` and space, one-subject key, licence both ways, context text | PO skill `dependencies` rule — scenario 3 only; npm/extra branches untested (finding 2) |
| 4 | none | the whole AC — scenario 4 |
| 5 | loader zero/owner, handler org/zero, use-case zero, board-status zero | scenario 6 org board (BLOCKED today) |

**AC only the UAT proves:** AC 4 (scenario 4) and the PO-skill half of AC 3 (scenario 3). `TC-9.17-01` is
`NOT RUN`, so both are currently unverified; that is the Story's known state, not a new gap.

## Other findings

- The spec's AC-to-test map (`spec-9-17…:181`) still names
  `test_should_close_every_silver_escalation_of_the_pr_when_it_merges`; the test was renamed to
  `test_should_close_every_silver_issue_of_the_pr_when_it_merges`. The map points at a name that no longer exists.
- `TC-9.17-01` scenario 3 "Then" still says the licence line reads `licence: not in the lock file`; the code
  now writes `the lock file names no licence`. The "Pass when" only checks `holds licence`, so the case still
  passes, but the expected text is stale.
