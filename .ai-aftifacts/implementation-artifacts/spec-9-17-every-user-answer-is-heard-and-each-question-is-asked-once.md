---
id: '9.17'
title: 'Every User answer is heard, and each question is asked once'
status: 'in-progress'
epic: '9'
review_loop_iteration: 0
baseline_commit: '8f6a00d2'
deferred: []
---

# 9.17 Every User answer is heard, and each question is asked once

Source: `epics.md:2597-2622`. Requirements: FR-6, FR-17, FR-20, FR-33. Capability: CAP-17
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:204-211`). Findings R18, R22, R16, R14b, R1, R13
(`tests/uat/run/2026-12-06-03/findings.md`). Decisions RD-7, RD-8, RD-13
(`reliability-decisions.md:74`, `:79`, `:107`). Spine AD-14 Progress Board line
(`ARCHITECTURE-SPINE.md:408`).

As the User,
I want each of my answers to reach an Agent and each question to come once,
So that I never answer twice or into a void (FR-6, FR-17, FR-20, FR-33, RD-7, RD-8, RD-13).

## Story

The 2026-12-06 journey re-run (`tests/uat/run/2026-12-06-03/`) showed five ways a User answer or question
goes wrong.

- **R18 — a second answer is lost.** The User answered Escalation #86 at 03:05:43. The Operations
  Director recorded it, then found the answer did not work and asked a follow-up on the same issue. The
  User replied `2` at 03:14:46 (comment `7450537903`). No inbox holds that comment:
  `evidence/final/github-watch.json` reads `"escalations": []` from 03:07:19. The runner watches an
  Escalation only while `is_open`, and an answered one is not open.
- **R22 — one question per SHA.** PR #81 was graded Silver at three SHAs, so the runner opened #84, #89 and
  #90 with the same question. Each answer let the merge go on, and the earlier issues stayed open after
  the merge. The runner opened them, so no Agent may close them (`close_escalation_usecase.py:63`).
- **R16 — the Silver Escalation names no package.** #84 (`evidence/2.3-escalation-84.txt`) shows the
  first lines of `pyproject.toml` and `uv.lock` and says "Confirm the package and its licence: the plan
  does not name it." It never names `ruff`, `mypy` or the other dev tools. Its recommendation is generic.
  The PO had named those tools in Plan PR #78's gaps, but the plan held no `dependencies`, because the PO
  skill forbids any optional Story field.
- **R14b — a question about work already done.** Escalation #83 asked the User to merge #80 and #82, which
  the User had merged 10 and 20 minutes before.
- **R1, R13 — the board.** The scratch repo belongs to the org `bmad-labs`. The board sync asks for the
  User's board: `the board sync failed: gh project: GraphQL: Could not resolve to a ProjectV2 with the
  number 1. (user.projectV2)` (`evidence/final/runner-log-tail.txt`). `board_owner` (RD-7) exists in the
  design and the spine, but no code reads it. After the User answered "Run without a board for now"
  (#79), the sync and its `board:sync` health problem went on every loop, because no setting says "no
  board".

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | an Escalation the User answered once, on which an Agent then asks a follow-up, and the User comments again | the runner writes a `user-reply` item for that comment; it watches the issue until the Escalation is closed | `epics.md:2604-2606` |
| 2 | a Silver PR graded again at a new SHA | the runner comments on the PR's open Silver Escalation instead of opening another, and closes that issue when the PR merges or closes | `epics.md:2608-2610` |
| 3 | an `unplanned-dependency` flag | the Silver Escalation names each new package and its licence and gives a real recommendation, and the PO skill lists each Story's planned packages in `factory-plan.yaml` `dependencies` | `epics.md:2612-2614` |
| 4 | an Agent about to open an Escalation about a PR | its skill reads the PR's state first, and it does not ask the User to act on a merged PR | `epics.md:2616-2617` |
| 5 | `board_owner` set to an org; or `board_project_number = 0` | the board sync reads the org's Projects v2 board; with `0`, no board sync runs and no board health problem is raised | `epics.md:2619-2621` |

## Implementation Notes

Layers follow D18: decisions in `shared/domain/rules/`, outside calls through `shared/domain/apis/`, writes
in the module use cases. Every new write is keyed by a request id, so a replayed loop writes nothing twice.

### AC 1 — watch an Escalation until it is closed

- Today `watch_github_usecase.py:147` skips every Escalation that is not open:

  ```python
  if not escalation.is_open:
      continue
  ```

  and `is_open` (`shared/domain/entities/escalation.py:79-81`) is `self.status is EscalationStatus.OPEN`,
  so `ANSWERED` and `DEFAULT_USED` drop out.
- Change: watch while `escalation.status is not EscalationStatus.CLOSED`. Keep `is_open` as it is: the
  deadline clock still reads it. Add a named property on the entity (for example `is_watched`), not an
  inline comparison, so the watch and its test read one rule.
- The cursor keeps working: `moved[escalation.issue]` is written for each watched issue
  (`watch_github_usecase.py:168`), and `new_comments` (`shared/domain/rules/github_watch.py:136`) already
  dedupes by time and request id.
- The reader is unchanged: `answered_by(escalation.opener)` sends a runner-opened Escalation's reply to
  the Delivery Manager.
- A second answer must be recordable. `record_decision_usecase.py:98-102` (`_answer`) writes `escalation.answered`
  once per decision; confirm a second Decision Record on an answered Escalation is accepted and adds a
  second `escalation.answered` row (a new decision id), and add the test if it is not.

### AC 2 — one Silver Escalation per PR, closed on merge

- Today `_escalate_silver` (`execute_request_usecase.py:602-624`) keys the ask by SHA:
  `request_id=f"runner:grade-escalation:{request.pr}:{request.sha[:GRADE_SHORT_SHA]}"` (`:610`), and
  `open_escalation_usecase.py:67` opens a new issue for each new key.
- Change:
  1. Before it opens, `_escalate_silver` looks for a `silver-review` Escalation for the same `pr` whose
     status is not `CLOSED` (`escalations_from` over `ESCALATION_LOG`).
  2. When one exists at another SHA, the runner writes `escalation.closed` for it with outcome
     `superseded by <sha12>`, then opens the new Escalation record **on the same issue**: it posts the
     new context as one comment (`comment_once`, keyed by PR and SHA) instead of `gh issue create`.
     `OpenEscalationCommand` (`modules/help/commands/open_escalation_command.py:8-29`) gains an optional
     `issue: int | None`; `OpenEscalationUseCase` uses it in place of `find_issue(key) or _open_issue(...)`
     (`open_escalation_usecase.py:67`).
  3. After a Story merge (`_merge_story`, `execute_request_usecase.py:1086`; message at `:1136`) and when
     the watch sees a closed PR, the runner writes `escalation.closed` (outcome `PR <n> merged at
     <sha12>` or `PR <n> closed`) for every not-closed `silver-review` Escalation of that PR, and closes
     the issue with `GitHubApi.close_issue` (`shared/domain/apis/github_api.py:56`). The runner closes
     its own Escalation, so `close_escalation_usecase.py:63` (opener check) is not in this path.
- The Decision Record still names the SHA: AD-16's "Silver with a Decision Record at that SHA"
  (`designs/README.md:174`, `:178`) does not change. The User answers on the same issue; the record for
  the newest SHA holds that answer.
- **Design gap:** `escalation.opened` (`designs/02-factory-records/P_ESCALATION_OPENED.schema.json`) does
  not say whether two `escalation.opened` records may share one `issue`. Add the sentence to the record's
  description (source file, then `tools/render_records.py`) in this Story.

### AC 3 — name the packages; the PO lists planned ones

- Today `RiskFlag` (`shared/domain/rules/risk_flags.py:62-66`) carries only `flag` and `path`, and
  `dependency_flags` appends `RiskFlag(UNPLANNED_DEPENDENCY, path)` (`:102`), so the package name is lost.
  The Escalation shows `quoted(...)` diff lines and `RECOMMENDATIONS[UNPLANNED_DEPENDENCY]`
  (`shared/domain/rules/silver_review.py:41`): "Confirm the package and its licence: the plan does not
  name it."
- Change:
  - `RiskFlag` gains `subject: str = ""`; `dependency_flags` sets it to the package name and version, and
    one manifest with three new packages gives three flags.
  - `escalation_context` (`silver_review.py:104`) and `review_comment` (`:90`) print the subject in the
    flag line: `unplanned-dependency at pyproject.toml: ruff 0.17.3`.
  - The recommendation names the packages and asks for one action:
    "Approve if these are the dev tools you agreed (ruff, mypy, …); otherwise send it back and say which to
    drop."
- **Licence — limit accepted in the AC.** The runner never runs product code and makes no outside call for a licence.
  Name the licence only when the head manifest or lock file holds it (npm `package-lock.json`
  `"license"`); otherwise write `licence: not in the lock file`. Record this limit in the Story's
  Verification. A registry lookup is out of scope.
- PO skill: `skills/factory-po/SKILL.md:155` says "A Story entry has no optional field, and no other field
  is allowed." The plan schema allows `dependencies`
  (`designs/06-data-modeling/factory-plan.schema.json:122-130`). Add a `dependencies` row to the field
  table (`SKILL.md:145-153`) as optional, change line 155 to name it, and add one rule: "List every
  package the Story adds, runtime and dev, as its manifest names it. A tool you name in the Plan PR's gaps
  belongs here."

### AC 4 — read the PR before asking about it

- Skill text only, in the `## Ask the User` sections of `skills/factory-operations-director/SKILL.md:116`,
  `skills/factory-delivery-manager/SKILL.md:532` and `skills/factory-review-lead/SKILL.md:179`:
  "Before an Escalation about a PR, read its state: `gh pr view <n> --json state,mergedAt`. Do not ask
  the User to act on a PR that is merged or closed."
- `gh pr view` is a read (`shared/domain/rules/gh_write_command.py:10`). **Check on the court** that an
  Agent session's `gh` can read the scratch repo; if it cannot, use `git ls-remote origin` and
  `git log origin/main` instead and say so in the skill.

### AC 5 — `board_owner` and no board

- Config:
  - `shared/domain/entities/config.py:40-57` `FactorySettings` gains `board_owner: str | None = None`;
    `None` means `user_github_login`.
  - `shared/config/schemas/factory-config.schema.json:52-55` changes `board_project_number` to `"minimum":
    0` and adds `board_owner` (string, optional, `""` = default), to match the design copy
    `designs/06-data-modeling/factory-config.schema.json` (already changed in the correct-course).
  - `load_config.py` `_check_required_keys_filled` (`:92-102`) treats only `""` as empty, so `0` passes.
  - `runtime/config/factory.toml:11` gets the `0` meaning in its comment and a `board_owner = ""` line.
    The installer keeps a User's existing `factory.toml` (D28), so an old file without `board_owner` must
    load with the default.
- Board sync: `sync_board_handler.py:142` reads `owner, number = settings.user_github_login,
  settings.board_project_number`. Read `settings.board_owner or settings.user_github_login`.
  `gh project view <n> --owner <owner>` then reads `organization.projectV2` for an org.
- No board: `SyncBoardUseCase.execute` (`modules/publishing/usecases/sync_board_usecase.py:40-49`)
  returns `PublishResponse("board-off")` when `board_project_number == 0` and removes `BOARD_PROBLEM`
  from health. `ExecuteRequestUseCase._board_status` (`execute_request_usecase.py:1794`) answers done
  with "no board is set" and makes no `gh` call.
- Onboarding text: `sync_board_handler.py:133` says "Project {number} does not exist; create it so every
  Story can show on the board." Add: "or set `board_owner` to the board's owner, or set
  `board_project_number = 0` to run without a board."
- Design docs in this Story: `designs/04-egress-api/github.md:42-44` change `--owner <login>` to
  `--owner <board_owner>`; `designs/01-project-structure/modules.md:224` names the `0` skip;
  `configuration.md:22-23` already holds both rows.

## AC to test

| AC | Test |
| --- | --- |
| 1 | `modules/observing/usecases/test_watch_github_usecase.py` — **first failing test:** `test_should_write_a_user_reply_when_the_user_comments_again_on_an_answered_escalation`; `test_should_stop_reading_an_escalation_when_it_is_closed`; `test_should_write_one_item_when_the_same_second_comment_is_read_twice`. `shared/domain/entities/test_escalation.py` — `test_should_be_watched_when_the_escalation_is_answered`, `test_should_not_be_watched_when_the_escalation_is_closed`. `modules/help/usecases/test_record_decision_usecase.py` — `test_should_record_a_second_answer_when_the_escalation_was_answered_once` |
| 2 | `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_comment_on_the_open_silver_escalation_when_the_pr_is_graded_at_a_new_sha`, `test_should_close_the_earlier_escalation_as_superseded_when_a_new_sha_is_graded`, `test_should_close_every_silver_issue_of_the_pr_when_it_merges`. `modules/help/usecases/test_open_escalation_usecase.py` — `test_should_open_no_new_issue_when_the_command_names_an_issue`. `modules/observing/usecases/test_watch_github_usecase.py` — `test_should_close_the_silver_escalation_when_its_pr_is_closed` |
| 3 | `shared/domain/rules/test_risk_flags.py` — `test_should_name_the_package_and_version_when_a_dependency_is_unplanned`, `test_should_raise_one_flag_per_package_when_a_manifest_adds_three`. `shared/domain/rules/test_silver_review.py` — `test_should_print_the_package_in_the_flag_line_when_the_flag_has_a_subject`, `test_should_name_the_packages_in_the_recommendation_when_dependencies_are_unplanned`, `test_should_say_the_licence_is_not_in_the_lock_file_when_the_lock_has_none` |
| 4 | Skill text; checked by the UAT (TC-9.17-01 scenario 4) |
| 5 | `shared/config/test_load_config.py` — `test_should_load_board_project_number_zero_when_no_board_is_set`, `test_should_leave_board_owner_unset_when_the_key_is_absent`. `modules/publishing/commands/handlers/test_sync_board_handler.py` — `test_should_read_the_board_of_board_owner_when_it_is_set`. `modules/publishing/usecases/test_sync_board_usecase.py` — `test_should_run_no_sync_and_clear_the_problem_when_board_project_number_is_zero`. `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_answer_done_with_no_gh_call_when_board_status_runs_with_no_board` |

## UAT

`tests/uat/testcases/TC-9.17-01-every-user-answer-is-heard-once.md`. Run it on `factory-lab` after the
four commands pass.

## Verification

Built on `feat/epic-9-reliability`. Gates after the round-2 fix (`triage-9-17-r2.md`), in order:

- `ruff format --check`: `1181 files already formatted`.
- `ruff check`: `All checks passed!`.
- `pytest`: `7133 passed`.
- `node --test "installer/**/test_*.mjs"`: `37` pass.

Design: the detail corrections C1–C3
(`sprint-change-proposal-2026-12-07-9-17-board-escalation-docs.md`) are applied; the proposal reads
`Applied`, and its final-review row stays open for the leader's approval record. `tools/render_records.py` rendered 44; `check_gh.py` reports 34 commands, 18 subcommands,
0 problems; `check_records_negative.py` reports 492 cases, 0 wrongly accepted. The runtime schema copy
under `shared/files/repositories/schemas/02-factory-records/` carries the same `escalation.opened` file.

Mutants in an exported copy, each red, then the copy removed:

- `is_watched` → `is_open` → the second-answer test records 0 items.
- Drop `issue=latest.issue` → the new-SHA grade test records two `("issue", …)` events.
- Drop the `board_project_number == 0` return in `_board_status` → the no-board test answers
  `Story 1-2 is In review on the board`.
- Close the earlier Silver record before the ask → the refused-and-retried ask records a close it must
  not write.
- Skip a superseded Silver record in the merge close → the legacy #84 issue stays open.
- `_package_name` without the version strip → a plan entry `ruff==0.17.3` raises Silver.
- Drop `_reopen_silver` from a replayed Silver grade → a superseded SHA gets no record.
- Read the issue state before the comments → an answer posted then closed is dropped.
- Fall back to the last Silver record's closed issue → a new-SHA grade comments on the closed issue.
- Drop the close retry on the same-SHA early return → the earlier record stays open forever.

Round-2 fixes, all through `triage-9-17-r2.md`: the watch reads the comments before the issue state, so
an answer posted then closed reaches the inbox; a User-closed issue is not reused and a new-SHA grade
opens a new issue; the same-SHA early return retries the supersede close; `_reopen_silver` runs only for
a superseded record and opens a new issue when the old one was closed; `GitHubGhApi.issue_state` has a
real argv/parse test; the reopen test asserts its ask; the spec map name is fixed and the dead
`open_silver_escalations` is deleted.

Round-1 fixes, all through `triage-9-17-r1.md`: the ask lands before the record close; a refused ask
retries on one issue; the merge and the watch close every Silver issue of the PR, an Agent's record
excepted; the watch ends when the issue is closed by anyone; a planned package matches with a version;
a re-grade at a superseded SHA opens a new record on the same issue; the five unpinned contracts have
tests; the recommendation and the PO skill match the code.

Limits, as AC 3 accepts: only `package-lock.json` names a licence, nested packages included. A
`pyproject.toml`, `uv.lock`, `go.mod` or `poetry.lock` flag says `licence: the lock file names no
licence`. No registry call is made.

Accepted, recorded in `report-builder-9-17-fix1.md`: two manifests that add one package still name it
twice in the text; an edited User comment is not re-read; `grade.pr` keeps one `risk_flags` row per
`(flag, path)`. Design drift: `GitHubApi.issue_state` reads `gh issue view --json state`; the
`04-egress-api/github.md:48` row names `--json comments` only.

UAT: `TC-9.17-01` is **NOT RUN**; the leader runs it on `factory-lab`. The T13 `gh pr view` pre-flight
on the court is part of that run; `gh_write_command.READ_SUBCOMMANDS["pr"]` already allows `view`.
Details: `report-builder-9-17.md`, `report-builder-9-17-fix1.md`, `report-builder-9-17-fix2.md`.

Verifier: **PASS** at `7e470e15` on a pristine archive. Four gates pass (ruff format 1181; ruff check;
pytest `7133 passed`; node `37 pass`); the state-before-comments, `mine[-1]` fallback and no-close-retry
mutants are red. The `issue_state` design rows are applied (`github.md:49`, `shared-domain.md:132`;
`check_gh.py` 35/18/0). The proposal is `Applied`.

UAT `TC-9.17-01`: **PASS via the final journey** (`2026-12-08-01`): the Silver Escalation #138 was
answered and the one-open-issue path held; the package text named the new tools; the PR-state skill
held; `board_project_number = 0` and `board_owner` are unit-proven (no org board on the scratch repo).
J7 (the lock diff printed 20 times) is a separate follow-up. The `gh pr view`
pre-flight needs the guest. Scenario 3's licence sentence is `licence: not in the lock file`, matching
the shipped text.
