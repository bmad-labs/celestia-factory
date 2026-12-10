# Plan 9.17 — Every User answer is heard, and each question is asked once

Story: `spec-9-17-every-user-answer-is-heard-and-each-question-is-asked-once.md` (status `ready-for-dev`).
Baseline `8f6a00d2`; branch `feat/epic-9-reliability` (head `12774a06` when this plan was written; Story
9.16's fix is in the tree).
Plan only: no product code, no commit, no edit to intent, PRD, spine or `designs/`.

Requirements FR-6, FR-17, FR-20, FR-33. Decisions RD-7, RD-8, RD-13
(`reliability-decisions.md:74,79,107`). Spine AD-14 Progress Board line (`ARCHITECTURE-SPINE.md:408`).
Evidence `tests/uat/run/2026-12-06-03` (R18, R22, R16, R14b, R1, R13).
ACs `epics.md:2592-2617`.

## 0. Decisions this plan takes

1. **The runner closes its own Silver Escalation.** `_escalate_silver` writes `escalation.closed` for an
   earlier Silver Escalation (`superseded by <sha12>`) and opens the new record on the same `issue`. On
   merge or PR close it closes every not-closed Silver Escalation of that PR. `close_escalation_usecase.py:63`
   is not in this path, because the runner opened those records.
2. **One comment carries the new question.** `OpenEscalationUseCase` gains an optional `issue`; with it,
   it posts the ask through `comment_once` instead of `gh issue create`. The issue body keeps the first
   question; the newest comment is the current one.
3. **Licence is read from the head manifest only.** `package-lock.json` `license` is used. Every other
   manifest writes `licence: not in the lock file`. No registry call.
4. **A plan package is a flag subject, not a record field.** `RiskFlag` gains `subject` and `licence` in
   memory. `grade.pr.risk_flags` keeps `{flag, path}`: that schema is `additionalProperties: false`
   (`P_GRADE_PR.schema.json:40-67`), and no AC needs the subject on disk.
5. **`board_owner` is read at every board-cache site**, not the handler alone. A cache written under the
   org must be readable by `board.status`, `open_pr` and `_board_merged`, or the next write answers
   `CF411`.
6. **No design edit is applied here.** §6 drafts the clauses for `bmad-correct-course`. This is a boundary
   conflict with the spec's "Design docs in this Story"; see §8.

## 1. Contract check

| Check | Answer |
| --- | --- |
| New record kind? | **No.** Uses `escalation.answered` (a second one) and `escalation.closed` (supersede, merge, PR close). |
| New schema field? | **No.** `escalation.closed.outcome` is `text`; `superseded by 3f9a1c2b7d4e` fits. `escalation.opened` already allows any `issue` value, and two records may name one number; only the description needs the clause (§6A). |
| `grade.pr` shape? | **Unchanged.** `risk_flags[]` stays `{flag, path}`; `subject`/`licence` live in `RiskFlag` only. |
| New `GitHubApi` method? | **No.** `read_pr` (`github_api.py:68`) and `close_issue` (`:56`) exist and are in `github.md`. The watch calls both. |
| New config key? | `board_owner` is already in the design (`06-data-modeling/factory-config.schema.json:52-58`) and already in the runtime schema (`shared/config/schemas/factory-config.schema.json:52-58`). Code adds the entity field; no schema edit. |
| `board_project_number = 0`? | The runtime schema already sets `"minimum": 0` and the description names RD-13. `_check_required_keys_filled` (`load_config.py:92-101`) tests only `isinstance(value, str)`, so `0` already passes. The work is the skip and the health clear. |
| New RPC or command field? | `OpenEscalationCommand.issue` and `OpenEscalationRequest.issue` are runner-internal. `from_params` does not accept `issue`, so an Agent cannot choose an issue. |
| Who may close? | The runner writes `escalation.closed` for a runner-opened Silver Escalation. `CloseEscalationUseCase` still refuses a non-opener and a status outside `{answered, default-used}`; this Story does not widen it. |
| New health key? | **No.** `BOARD_PROBLEM = "board:sync"` is removed when the board is `0`. |
| Routing? | **None.** The new inbox item is `user-reply`; the existing `answered_by` sends it to the opener, or to the DM when the runner asked. |
| Cache identity? | `belongs_to_board` compares `owner` and `project_number` (`board.py:74-93`). Every writer and reader must pass the same owner, or the cache looks foreign. |

## 2. Order and the first failing test

Order: **T1 entity rule** → **T2 watch read** → **T3 second answer** → **T4 issue reuse** → **T5
supersede** → **T6 close** → **T7 dependency subject** → **T8 Silver text** → **T9 PO skill** → **T10
config and owner** → **T11 board off** → **T12 board-status off** → **T13 skill PR state** → **T14 UAT**.

T1 before T2: the watch reads one named rule, not an inline comparison.
T2 holds the Story's first red test, from run `2026-12-06-03`.
T4 before T5: the same-issue path must exist before `_escalate_silver` can use it.
T6 after T5: the close path reads the records T5 writes.
T7 before T8: the text prints the flag field T7 adds.
T10 before T11/T12: both read the resolved owner and the `0` value.
T13 and T14 come last; T14 runs only after the four gates.

### First red test — the lost #86 reply

`test_should_write_a_user_reply_when_the_user_comments_again_on_an_answered_escalation` in
`runtime/celestia/modules/observing/usecases/test_watch_github_usecase.py`.

Run facts (`tests/uat/run/2026-12-06-03/`):
- `evidence/final/escalations.jsonl:10`: Escalation `01a24950-…` opened 03:05:09 on issue 86, kind
  `rescue`, opener `operations-director`.
- `log.md:38-40`: the User answered at 03:05:45; the Operations Director asked `1 or 2` on the same issue
  at 03:06:17; the User answered `2` at 03:14:48 (comment `7450537903`).
- `evidence/final/github-watch.json`: `"escalations": []` at 03:07:19, after the first answer.
- `log.md:53`: the `2` reached nobody until the User typed it into the OD pane.

Arrange: records hold one `escalation.opened` for issue 86 (opener `operations-director`, `opened_at`
03:05:09) and one `escalation.answered` at 03:05:45; `FakeGitHub.comments[86]` holds the runner's
follow-up comment (author `celestia-factory[bot]`) and the User's comment at 03:14:48 (`author` =
`FakeConfig.login`, body `2`). Act: `target.execute(WatchGitHubRequest())`. Assert: one `inbox.item` of
kind `user-reply` in `inbox_log("operations-director")`, its `ref` is the 03:14:48 comment URL, and one
`WakeAgentCommand("operations-director", "user-reply")`.

Today `watch_github_usecase.py:147` answers no:

```python
if not escalation.is_open:
    continue
```

`is_open` (`escalation.py:79-81`) is `self.status is EscalationStatus.OPEN`, so the answered issue is
never read.

## 3. Tasks

### T1 — AC 1: one named rule for "still watched"

**Files:** `runtime/celestia/shared/domain/entities/escalation.py` (+ `test_escalation.py`).

**Change**
1. Add a property beside `is_open` (`:79-81`):
   ```python
   @property
   def is_watched(self) -> bool:
       """True while the watch reads the issue: every Escalation the User can still answer."""
       return self.status is not EscalationStatus.CLOSED
   ```
2. Keep `is_open` unchanged. The deadline clock and `deadline_expired` still read the open state.

**Tests**
- `test_should_be_watched_when_the_escalation_is_answered`
- `test_should_not_be_watched_when_the_escalation_is_closed`
- Add `test_should_be_watched_when_the_default_was_used` (the default-used state is also still readable).

**Proof**
- Return `self.is_open` → the answered test fails.
- Return `self.status is not EscalationStatus.ANSWERED` → the default-used test fails.
- Return `True` → the closed test fails.

### T2 — AC 1: read an answered Escalation until it is closed

**Files:** `runtime/celestia/modules/observing/usecases/watch_github_usecase.py` (+ its test, `fakes.py`).

**Change**
1. `:147` becomes `if not escalation.is_watched: continue`.
2. Keep the cursor writes at `:155` and `:168`: `moved[escalation.issue] = last_seen(...)`.
   `new_comments` (`github_watch.py:136`) already dedupes by time and the item's request id.
3. Keep `answered_by(escalation.opener)` (`:161`): a runner-opened Silver answer still reaches the DM.
4. Delete `test_should_report_nothing_when_the_escalation_was_answered`
   (`test_watch_github_usecase.py:211-226`). It pins the behaviour AC 1 reverses. Its replacement is the
   first red test above plus the closed test.

**Tests**
- `test_should_write_a_user_reply_when_the_user_comments_again_on_an_answered_escalation` (first red)
- `test_should_stop_reading_an_escalation_when_it_is_closed`: seed opened + closed, `FakeGitHub` holds a
  comment; assert `github.asked == []`, no item, and the issue leaves `github-watch.json` `escalations`.
- `test_should_write_one_item_when_the_same_second_comment_is_read_twice`: two loops with the same
  comment; assert one item and one wake.
- `test_should_send_the_second_answer_to_the_dm_when_the_runner_opened_the_silver_escalation`: seed a
  `silver-review` opened by `runner`, answer it, comment again; assert the item lands in the DM log.
- Update `test_should_raise_the_github_error_when_no_issue_read` if it seeds an answered issue: the read
  now happens instead of being skipped.

**Fakes:** `FakeGitHub` (`observing/usecases/fakes.py:120`) needs `read_pr` and `close_issue` for T6;
T2 itself needs no new fake method.

**Proof**
- Restore `if not escalation.is_open` → the first red test records 0.
- Write no cursor for an answered issue → the replay test writes a second item (the cursor stays behind).
- Watch a closed issue again → the closed test reads it and records an item.
- Change `answered_by` to the opener → the runner-opened test writes to `inbox_log("runner")`, which no
  Agent reads.

### T3 — AC 1: a second answer is recordable

**Files:** `runtime/celestia/modules/help/usecases/test_record_decision_usecase.py`. Production code
likely needs no change: `_answer` (`:98-102`) appends one record per decision id, and `answered_record`
keys the request id `f"{agent_id}:escalation-answer:{decision_id}"` (`escalation.py:164-171`).

**Change**
1. Add the test. If it fails, change `RecordDecisionUseCase._answer` so it does not treat an existing
   `escalation.answer` as final; the Decision Record id, not the Escalation id, keys the record.
2. Do not add a "once" guard: a second Decision Record on the same Escalation is the point.

**Test**
- `test_should_record_a_second_answer_when_the_escalation_was_answered_once`: execute two
  `RecordDecisionRequest`s with different request ids on the same `escalation_id`; assert two
  `escalation.answered` rows with different `decision_id`, the Escalation still `answered`, and no
  `CF104`.

**Proof**
- Add `if escalation.answer is not None: return` to `_answer` → the test finds one row.
- Reuse the first decision id for the second call → the test raises `CF104` (`:87-93`).

### T4 — AC 2: open the new question on an issue the command names

**Files:** `runtime/celestia/shared/domain/rules/escalation.py` (+ `test_escalation.py`);
`runtime/celestia/modules/help/commands/open_escalation_command.py`;
`models/requests/open_escalation_request.py`; `commands/handlers/open_escalation_handler.py`;
`usecases/open_escalation_usecase.py` (+ `test_open_escalation_usecase.py`).

**Change**
1. Rule: add
   ```python
   def open_silver_escalations(records: Sequence[Record], pr: int) -> tuple[Escalation, ...]:
       """The `silver-review` Escalations of this PR that no close record ended, oldest first."""
   ```
   Filter `escalation_kind == EscalationKind.SILVER_REVIEW`, `pr == pr`, `is_watched`.
2. `OpenEscalationCommand` and `OpenEscalationRequest` gain `issue: int | None = None`. The handler passes
   it through. `from_params` does **not** read `issue`.
3. `OpenEscalationUseCase.execute`:
   ```python
   issue = (
       Issue(request.issue, issue_url(self._repo, request.issue))
       if request.issue is not None
       else self._github.find_issue(key) or self._open_issue(request, ask, key)
   )
   ```
   When `request.issue` is set, post the question as one comment first:
   `comment_once(self._github, request.issue, "issue", ask.body(), display_name, request.role,
   request.agent_id, request.request_id)`. The record follows the comment, as it follows the issue today.
4. `same_ask` keeps ignoring `issue`; a retry with the same request id is answered by
   `find_by_request_id` before this path.

**Tests**
- `test_should_open_no_new_issue_when_the_command_names_an_issue`
- `test_should_comment_the_question_once_when_the_same_command_is_retried` (add)
- `shared/domain/rules/test_escalation.py`:
  `test_should_answer_only_the_open_silver_escalations_of_the_pr`,
  `test_should_ignore_a_closed_silver_escalation_of_the_pr`.

**Proof**
- Ignore `request.issue` → the no-new-issue test sees `github.opened == [NewIssue(...)]`.
- Use the issue body only, no comment → the test finds no comment on 57.
- Key the comment by a fresh id per call → the retry test posts twice.
- Drop `pr` from the rule → the rule test returns another PR's Escalation.

### T5 — AC 2: one Silver question per PR, at the newest SHA

**Files:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` (+ its test).

**Change**
1. `_escalate_silver` (`:603-625`) reads `open_silver_escalations(self._records.records(ESCALATION_LOG), request.pr)`
   before it sends the command.
2. For every found Escalation whose `sha` differs from `request.sha`, write
   `closed_record(earlier, RUNNER, f"superseded by {request.sha[:12]}",
   f"runner:escalation-superseded:{earlier.id}:{request.sha[:12]}", now)`.
   `_escalate_silver` gains `now`; its caller `_grade` passes the `now` it already holds. The request id
   makes a retry write one record.
3. Pass `issue=latest.issue` on the `OpenEscalationCommand`, where `latest` is the newest found
   Escalation. When none is found, pass no `issue`, so the use case opens one.
4. Keep the request id `runner:grade-escalation:{pr}:{sha12}` (`:611`). It keys the comment and the record.
5. Import `ESCALATION_LOG`, `closed_record`, `escalations_from`/`open_silver_escalations` from
   `shared/domain/rules/escalation.py`.

**Tests**
- `test_should_comment_on_the_open_silver_escalation_when_the_pr_is_graded_at_a_new_sha`
- `test_should_close_the_earlier_escalation_as_superseded_when_a_new_sha_is_graded`
- Extend `test_should_open_one_silver_review_escalation_when_the_grade_is_silver` to assert one
  `("issue", …)` event and one comment on that issue.

**Proof**
- Drop the `issue=` argument → the new-SHA test records a second `("issue", …)` event.
- Keep the earlier record open → the superseded test finds no closed row.
- Close with a minted id per call → the replay of `_escalate_silver` appends a second closed row.
- Reuse the newest issue only for the record, not the comment → the comment lands on a new issue or none.

### T6 — AC 2: close the Silver Escalation when the PR merges or closes

**Files:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py`;
`runtime/celestia/modules/observing/usecases/watch_github_usecase.py`;
`observing/usecases/fakes.py` (+ both test files).

**Change**
1. Delivery: `_close_silver_escalations(pr, outcome, token, now)` reads `open_silver_escalations`,
   calls `self._github.close_issue(escalation.issue)` then appends
   `closed_record(escalation, RUNNER, outcome, f"runner:silver-closed:{escalation.id}:{token}", now)`.
   `token` is the merged `sha[:12]` or `closed`. Closing twice is harmless (`github_api.py:56-57`).
2. Call it in `_merge_story` after `_merged` succeeds (`:1128-1131`), with
   `f"PR {pr} merged at {sha[:12]}"` and token `sha[:12]`.
3. Watch: `_close_merged_silver(now)` runs at the start of `execute`, before `_watch_escalations`. It
   walks every `escalation_kind == silver-review` Escalation that `is_watched` and names a `pr`. For each,
   read `self._github.read_pr(escalation.pr)`; when `merged_at is not None`, outcome
   `f"PR {pr} merged at {state.head_sha[:12]}"` with token `state.head_sha[:12]`; when
   `state == "CLOSED"`, `f"PR {pr} closed"` with token `closed`. Then close the issue and append the
   record. A `FactoryError` on the read logs and leaves the record open. A re-read of a merged PR is the
   backstop for a crash between merge and close.
4. `FakeGitHub` (observing) gains `read_pr`, `close_issue`, and lists for both.

**Tests**
- `test_should_close_every_silver_escalation_of_the_pr_when_it_merges`: seed two open Silver records for
  the PR (the legacy #84/#89 shape), merge a Gold PR; assert two closed rows and `github.closed == [77, 77]`.
- `test_should_close_the_silver_escalation_when_its_pr_is_closed`: `read_pr` answers `state="CLOSED"`,
  `merged_at=None`; assert one closed row, one `close_issue`, no item.
- Add `test_should_leave_the_silver_escalation_open_when_the_pr_read_fails` (a `FactoryError` keeps it).

**Proof**
- Remove the `_merge_story` call → the merge test finds two open records.
- Remove the watch pass → the closed-PR test leaves the record open.
- Close the issue but skip the record → the next loop reads the same Escalation and closes it again.
- Raise on the read instead of logging → the whole watch fails, and every other item is lost.

### T7 — AC 3: name each new package and its version

**Files:** `runtime/celestia/shared/domain/rules/risk_flags.py` (+ `test_risk_flags.py`).

**Change**
1. `RiskFlag` (`:62-66`) gains `subject: str = ""` and `licence: str | None = None`.
2. In `dependency_flags` (`:84-106`), the unplanned branch (`:102`) becomes
   `RiskFlag(UNPLANNED_DEPENDENCY, path, f"{name} {version}".strip(), _licence(path, head_text, name))`.
   One manifest with three new packages gives three flags, one per package.
3. Add `_licence(path, text, name)`: `package-lock.json` v1 (`dependencies[name].license`) and v2/v3
   (`packages["node_modules/<name>"].license`); every other manifest and a missing field answer `None`.
   Parse errors answer `None` (the existing `_package_lock` already ignores a bad document).
4. Update the two equality assertions that seed an unplanned dependency
   (`test_risk_flags.py:86`, `:167`) to carry the subject; they pin the old shape.

**Tests**
- `test_should_name_the_package_and_version_when_a_dependency_is_unplanned`
- `test_should_raise_one_flag_per_package_when_a_manifest_adds_three`
- Add `test_should_name_the_licence_when_the_lock_file_holds_one` (npm `license: "MIT"`).

**Proof**
- Keep one flag per manifest → the three-package test finds one.
- Drop the version from `subject` → the name test asserts `ruff`, not `ruff 0.17.3`.
- Set `licence` for every manifest → the npm test fails on `pyproject.toml` (no licence there).
- Return `""` instead of `None` for a missing licence → the Silver test cannot tell "missing" from empty.

### T8 — AC 3: the flag line and the recommendation say the package

**Files:** `runtime/celestia/shared/domain/rules/silver_review.py` (+ `test_silver_review.py`).

**Change**
1. `_flag_line` (`:145-147`) appends the subject:
   `unplanned-dependency at pyproject.toml: ruff 0.17.3`; a flag with no subject keeps today's line.
   `review_comment` (`:90-102`) and `escalation_context` (`:104-124`) use it, so the PR comment and the
   Escalation carry the same line.
2. `recommendation` (`:51-53`) for `UNPLANNED_DEPENDENCY` with a subject:
   ```
   Approve if ruff 0.17.3 is the dev tool you agreed (licence: not in the lock file); otherwise send
   it back and say which to drop.
   ```
   When `flag.licence` is set, use it in place of `not in the lock file`. Every other flag keeps its
   `RECOMMENDATIONS` sentence. One recommendation still follows each flag block (J24).
3. The 20 000-character context cap and the 65 000-character comment cap stay; the block builder already
   counts each block.

**Tests**
- `test_should_print_the_package_in_the_flag_line_when_the_flag_has_a_subject`
- `test_should_name_the_packages_in_the_recommendation_when_dependencies_are_unplanned`: two flags
  (`ruff 0.17.3`, `mypy 1.19.0`), assert the context names both after their quotes.
- `test_should_say_the_licence_is_not_in_the_lock_file_when_the_lock_has_none`
- Add `test_should_name_the_licence_in_the_recommendation_when_the_flag_has_one`.

**Proof**
- Ignore `subject` in `_flag_line` → the flag-line test fails.
- Keep `RECOMMENDATIONS[UNPLANNED_DEPENDENCY]` → the package test finds no package.
- Omit the licence clause → the "not in the lock file" test fails.
- Print the licence on every flag → the always-review test changes its text.

### T9 — AC 3: the PO lists each Story's planned packages

**Files:** `skills/factory-po/SKILL.md`.

**Change**
1. Add a row to the Story field table (`:145-153`), after `touches`:
   `| dependencies | no | packages the Story adds, runtime and dev, as each manifest names them |`
2. Change `:155` from "A Story entry has no optional field, and no other field is allowed." to name
   `dependencies` as the one optional Story field. `approved_by` stays the one optional work-unit field.
3. Add one rule under the table:
   "List every package the Story adds, runtime and dev, as its manifest names it. A tool you name in the
   Plan PR's gaps belongs here."
4. Do not change the plan schema: `06-data-modeling/factory-plan.schema.json:122-130` and the runtime copy
   already carry `dependencies`, and `Story.dependencies` + `_planned` already read it
   (`execute_request_usecase.py:691-701`).

**Proof**
- Remove the row → TC-9.17-01 scenario 3 cannot find the field the PO was told to write.
- Leave `:155` unchanged → the skill still forbids the field the rule asks for.

### T10 — AC 5: `board_owner`, and every board-cache reader uses it

**Files:** `runtime/celestia/shared/domain/entities/config.py`;
`runtime/celestia/shared/domain/rules/board.py` (+ `test_board.py`);
`runtime/celestia/modules/publishing/commands/handlers/sync_board_handler.py`;
`runtime/celestia/modules/publishing/usecases/sync_board_usecase.py`;
`runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py` (+ its fakes);
`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py`;
`runtime/config/factory.toml`; every `FakeConfig` a touched path reads.

**Change**
1. `FactorySettings` (`config.py:51-69`) gains `board_owner: str | None = None` in the defaults block.
2. Rule in `board.py`:
   ```python
   def board_owner_of(owner: str | None, login: str) -> str:
       """The board's owner: `board_owner` when it names one, else the User's login (RD-7)."""
       return owner or login
   ```
3. Replace `settings.user_github_login` with
   `board_owner_of(settings.board_owner, settings.user_github_login)` at every board-cache site:
   `sync_board_handler._sync` (`:142`), `sync_board_usecase.execute` (`:42-44`),
   `open_pr_usecase._issue` (`:231`), `execute_request_usecase._board_merged` (`:1394`) and
   `_board_status` (`:1836`).
4. `runtime/config/factory.toml`: add `board_owner = ""` with the comment `# the board's owner; "" =
   user_github_login (RD-7)`, and change the `board_project_number` comment to `0 = no board`.
5. Update `FakeConfig`s that supply a `SimpleNamespace` to carry `board_owner=None` (delivery, publishing
   handler, publishing use case, github_writes).

**Tests**
- `test_should_default_board_owner_to_the_user_login_when_the_key_is_absent` (`shared/config/test_load_config.py`)
- `shared/domain/rules/test_board.py`:
  `test_should_answer_the_login_when_board_owner_is_none`,
  `test_should_answer_the_org_when_board_owner_is_set`.
- `test_should_read_the_board_of_board_owner_when_it_is_set`
  (`publishing/commands/handlers/test_sync_board_handler.py`): assert the owner passed to `board_read`.

**Proof**
- Read `user_github_login` directly → the org test reads `tannt`.
- Make `board_owner` required → the absent-key test raises `CF604`.
- Change only the handler → the `board.status` test with an org cache answers `CF411`.
- Treat `""` as a real owner → `gh project view --owner ""` fails; the `or` avoids it.

### T11 — AC 5: `0` means no board sync and no health problem

**Files:** `runtime/celestia/modules/publishing/usecases/sync_board_usecase.py` (+ its test);
`runtime/celestia/modules/publishing/commands/handlers/sync_board_handler.py` (+ its test);
`runtime/celestia/apps/runner_app.py`.

**Change**
1. `SyncBoardUseCase.__init__` gains `health: HealthProblemRepository` (after `config`, before `bus`).
   `execute` (`:40-49`) starts:
   ```python
   if settings.board_project_number == 0:
       self._health.remove(BOARD_PROBLEM)
       return PublishResponse("board-off")
   ```
   before `cache_synced_at` and any command.
2. `SyncBoardHandler.execute` / `_sync` (`:140-143`) also answers early when the number is `0`, removes
   `BOARD_PROBLEM`, and writes nothing. This covers a command queued before the config changed.
3. `sync_board_handler.py:133` onboarding text becomes: "Project {number} does not exist; create it so
   every Story can show on the board, or set `board_owner` to the board's owner, or set
   `board_project_number = 0` to run without a board."
4. `runner_app._publishing_controller` gains a `health` parameter and passes it to `SyncBoardUseCase`
   (`runner_app.py:515-528`, `:1218-1240`).

**Tests**
- `test_should_run_no_sync_and_clear_the_problem_when_board_project_number_is_zero`: seed an open
  `board:sync` problem and a stale cache; assert no `SyncBoardCommand`, `result == "board-off"`, and the
  problem gone.
- Update `_target` in `test_sync_board_usecase.py` with a `FakeHealth`.
- Add `test_should_skip_every_write_when_the_number_is_zero` in the handler test.

**Proof**
- Remove the early return → the use-case test sends a command.
- Remove `health.remove` → the problem stays open.
- Guard only the use case → the handler test with a direct `SyncBoardCommand` still writes.
- Keep the old onboarding text → the UAT reads no "set 0" advice.

### T12 — AC 5: `board.status` answers done with no `gh` call

**Files:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` (+ its test).

**Change**
1. In `_board_status` (`:1818-1862`), after the `column is None` check and before `_cached_board`:
   ```python
   if settings.board_project_number == 0:
       return self._done(request, submitted, now, "no board is set",
                         f"board-status:{request.story_id}:off")
   ```
2. No health write and no `_plan.story` read on this path.

**Test**
- `test_should_answer_done_with_no_gh_call_when_board_status_runs_with_no_board`: `FakeConfig` project
  `0`; assert `world.github.events` holds no board call, `health.problems() == []`, and the done record's
  outcome is `no board is set`.

**Proof**
- Remove the early return → `_cached_board` adds `board:sync` and raises `CF411`.
- Put the check after `_cached_board` → the same failure.
- Return accepted instead of done → the record test finds no `request.done`.

### T13 — AC 4: each Agent reads the PR before it asks about it

**Files:** `skills/factory-operations-director/SKILL.md:116`; `skills/factory-delivery-manager/SKILL.md:536`;
`skills/factory-review-lead/SKILL.md:179`.

**Change**
1. In each `## Ask the User` section, after the first paragraph, add:
   "Before an Escalation about a PR, read its state: `gh pr view <n> --json state,mergedAt`. Do not ask
   the User to act on a PR that is merged or closed."
2. Pre-flight before writing: run that command from an Agent-like session on `factory-lab` against the
   scratch repo. `gh pr view` is a read (`gh_write_command.py:10-18`), so the guard allows it. If the
   App token cannot read, replace the sentence with `git ls-remote origin` and `git log origin/main` and
   say why. Do not write both forms.

**Proof**
- Delete the sentence from one file → TC-9.17-01 scenario 4 fails on that skill.
- Leave the fallback untested → the UAT's merged-PR read is the only check; run it in the same case.

### T14 — UAT case and index row

**Files:** `tests/uat/testcases/TC-9.17-01-every-user-answer-is-heard-once.md`;
`tests/uat/test-plan.md` (row after `TC-9.20-01`).

**Change**
1. Write the case with five scenarios, one per AC. Given/When/Then; two trailing spaces on each
   `**Given**`/`**When**`/`**Then**`/`**And**` line; priority Critical; design refs as the spec lists.
2. Scenarios:
   1. Answered Escalation, follow-up on the same issue, User comments again; read the Agent transcript and
      the DM inbox log for the `user-reply`; close the Escalation and prove the cursor drops.
   2. Silver PR graded at two SHAs; prove one issue, a comment at the new SHA, `escalation.closed`
      `superseded by <sha12>`, and a closed issue after merge.
   3. An `unplanned-dependency` flag; prove the flag line and recommendation name the package and the
      licence, and the PO skill's `dependencies` row is in the installed copy.
   4. Each of the three skills holds the PR-state sentence; one live Agent asks about a merged PR only
      after reading its state.
   5. `board_owner` = org reads the org's Project; `board_project_number = 0` runs no sync and leaves no
      `board:sync` problem.
3. Mark status `NOT RUN`; the build sets PASS/FAIL/BLOCKED. Use `$PROJECT_ROOT` and `$RUN_DIR`, never a
   machine path.
4. Add the index row: AC summary, `Critical`, `NOT RUN`, file name.

**Proof**
- A case that reads only the product's own log cannot fail on the old code; scenario 1 reads the DM
  inbox log and the Agent transcript, so the old watch writes nothing and the case fails.

## 4. AC → test map

| AC | Tests |
| --- | --- |
| 1 | `test_should_write_a_user_reply_when_the_user_comments_again_on_an_answered_escalation`; `test_should_stop_reading_an_escalation_when_it_is_closed`; `test_should_write_one_item_when_the_same_second_comment_is_read_twice`; `test_should_be_watched_when_the_escalation_is_answered`; `test_should_not_be_watched_when_the_escalation_is_closed`; `test_should_record_a_second_answer_when_the_escalation_was_answered_once` |
| 2 | `test_should_comment_on_the_open_silver_escalation_when_the_pr_is_graded_at_a_new_sha`; `test_should_close_the_earlier_escalation_as_superseded_when_a_new_sha_is_graded`; `test_should_close_every_silver_escalation_of_the_pr_when_it_merges`; `test_should_open_no_new_issue_when_the_command_names_an_issue`; `test_should_close_the_silver_escalation_when_its_pr_is_closed` |
| 3 | `test_should_name_the_package_and_version_when_a_dependency_is_unplanned`; `test_should_raise_one_flag_per_package_when_a_manifest_adds_three`; `test_should_print_the_package_in_the_flag_line_when_the_flag_has_a_subject`; `test_should_name_the_packages_in_the_recommendation_when_dependencies_are_unplanned`; `test_should_say_the_licence_is_not_in_the_lock_file_when_the_lock_has_none` |
| 4 | Skill text; TC-9.17-01 scenario 4 |
| 5 | `test_should_load_board_project_number_zero_when_no_board_is_set`; `test_should_default_board_owner_to_the_user_login_when_the_key_is_absent`; `test_should_read_the_board_of_board_owner_when_it_is_set`; `test_should_run_no_sync_and_clear_the_problem_when_board_project_number_is_zero`; `test_should_answer_done_with_no_gh_call_when_board_status_runs_with_no_board` |

## 5. Required texts

### 5.1 Watch-until-closed

- Read while `escalation.is_watched` — answered, default-used and open; stop at closed.
- `moved[issue] = last_seen(fresh, since or opened_at)` on every watched read, so a lost loop re-reads
  from the same second.
- `reply_item` request id `runner:user-reply:<comment id>` (`github_watch.py:200`) makes a second read
  of the same comment write nothing.
- A runner-opened Silver answer still goes to the DM through `answered_by` (`escalation.py:67-73`).

### 5.2 One Silver Escalation per PR, on one issue

- Before opening: find `open_silver_escalations(pr)`. Close each at another SHA:
  `escalation.closed` outcome `superseded by <sha12>`.
- Open the new record on the newest found `issue`; post the new context as one comment keyed by
  `runner:grade-escalation:<pr>:<sha12>`.
- After a Story merge: close every open Silver Escalation of that PR with outcome
  `PR <n> merged at <sha12>`, and close its issue. The watch repeats this for a merged or closed PR, so
  a crash between merge and close heals.
- The DM's Decision Record still names the SHA (`designs/README.md:174,178`); the record is the approval,
  the issue is the place the User wrote.

### 5.3 Package and licence text

- Flag line: `1. unplanned-dependency at pyproject.toml: ruff 0.17.3`.
- Recommendation: `Approve if ruff 0.17.3 is the dev tool you agreed (licence: not in the lock file);
  otherwise send it back and say which to drop.`
- With an npm licence: `(licence: MIT)` in the same place.
- One flag per package; one recommendation per flag block.
- Limit, recorded in the Story's `## Verification`: only `package-lock.json` can name a licence. A
  `pyproject.toml`, `uv.lock`, `go.mod` or `poetry.lock` project reads `not in the lock file`.

### 5.4 PR-state skill text

`Before an Escalation about a PR, read its state: gh pr view <n> --json state,mergedAt. Do not ask the
User to act on a PR that is merged or closed.`

Insert in all three `## Ask the User` sections. If the court cannot read, substitute the two git
commands and say so in the skill; do not ship both forms.

### 5.5 `board_owner` and `0`

- `board_owner = ""` (or absent) → `user_github_login`. An org value → `gh project … --owner <org>` and
  the cache's `owner` field is the org.
- `board_project_number = 0` → `SyncBoardUseCase` answers `board-off`, removes `board:sync`, sends no
  command; the handler writes nothing; `board.status` answers done "no board is set" with no `gh` call.
- Onboarding text names all three ways out: create the project, set `board_owner`, set `0`.

## 6. Correct-course clauses (drafted, not applied)

The parent boundary forbids edits to `designs/` in this Story. These are the clauses to add through
`bmad-correct-course`; the build must not apply them.

**A. `02-factory-records/P_ESCALATION_OPENED.schema.json` `description` (source), then
`tools/render_records.py`:**
> Two `escalation.opened` records may name one `issue`. When a Silver PR is graded again at a new SHA,
> the runner closes the earlier record with `escalation.closed` outcome `superseded by <sha12>` and opens
> the newer record on the same issue, so one PR asks one question. The issue stays open until the PR
> merges or closes.

**B. `04-egress-api/github.md:42-44` (the board read/field/create/add rows):**
> Replace `--owner <login>` with `--owner <board_owner>`. `board_owner` is the setting, default
> `user_github_login` (RD-7). `board_project_number = 0` means no board: no board call runs (RD-13).

**C. `01-project-structure/modules.md:224` (the `SyncBoardCommand` row):**
> A sync runs only when `board_project_number` is not `0`. `0` means the product has no Progress Board:
> `SyncBoardUseCase` answers `board-off`, clears `board:sync` and sends no command.

**D. Same row, writer column (optional, same clause):** name the `0` skip in the `publishing` use-case
row so a reader of the use-case table sees it.

## 7. Deferred-work check

`grep` of `.ai-aftifacts/implementation-artifacts/deferred-work.md` for the board, one-issue, package and
user-reply items:

| Item | Entry | This Story |
| --- | --- | --- |
| The DM cannot close the runner-opened `silver-review` Escalation; the issue stays open after the merge | `:443-446` | **Closes the defect.** The runner closes it on merge, PR close or supersede. The DM still cannot close it directly; that is not needed once the runner owns the close. |
| No record holds the Blueprint dependency list, so every added package is Silver | `:408-410` | **Closes.** The plan's `dependencies` is the record; the PO skill now asks for it; `_planned` already reads it. The schema half is already in `factory-plan.schema.json:122-130`. |
| Board sync costs four writes per Story, repeats every loop, and holds the RPC executor | `:85-87` | Not closed. Cost and backoff, not correctness. |
| `SyncBoardUseCase` reads `requests.jsonl` whole every loop | `:88-90` | Not closed. |
| `request.done` carries no `work_unit`/`story_id`, so a Story merge triggers a board sync | `:91-93` | Not closed. |
| `find_issue` reads the newest 50 issues | `:94-96` | Not closed. |
| A claim reads the plan from a stale `gate/merge` | `:126-127` | Not closed. |
| Nothing creates the Status options on a new board | `:129-130` | Not closed. |
| Review-thread replies reach no DM item | `:381-382`, `:465-466` | Not closed. AC 1 is an issue comment, not a review-thread reply. |
| Escalation `pr` description says "Silver review" only | `:399-400` | Not closed. Different design clause. |
| `pull_reviews`/`silver_review` missing from interface tables; two reads for one PR | `:437-449` | Not closed. |
| `board_owner` never built; `0` not built | Not in `deferred-work.md`; issue-map R1 (`issue-map.md:94`) and R13 (`:106`) | **Closes** both. |

## 8. Risks and open questions

1. **Boundary conflict — design edits.** The spec's "Design docs in this Story" asks for
   `github.md:42-44` and `modules.md:224` edits, and its Implementation Notes ask for the
   `P_ESCALATION_OPENED` sentence. This plan applies none; §6 drafts all of them. The leader must decide
   whether the build waits for a correct-course or lands without the design text agreeing.
2. **Stale spec instruction — config schema.** `shared/config/schemas/factory-config.schema.json` already
   has `"minimum": 0` and `board_owner`, and `load_config` already lets `0` through. T10 verifies only.
   No code change is owed for that half.
3. **Citation drift.** The spec cites `execute_request_usecase.py:1794` for `_board_status`; it is
   `:1818`. The DM `## Ask the User` heading is `:536`, not `:532`. `silver_review.recommendation` is
   `:51`, not `:41`.
4. **The DM may attach an answer to the older Escalation id.** With two `escalation.opened` records on
   one issue, a DM that names the first id writes `escalation.answered` on a closed record. The Decision
   Record (`subject: silver-pr`, `pr`, `sha`) is the approval, so the merge is not lost; the newest
   Escalation stays open until the runner closes it on merge. Accepted; the design clause (A) makes the
   sharing explicit.
5. **Watch cost.** Every open Silver Escalation costs one `read_pr` per loop. A PR that merges and a
   close record that fails keep costing one call until the next loop; the record closes it.
6. **Answered Escalations are read forever** until the opener closes them. On a court with old answered
   Escalations, each loop reads those issues. The item request id prevents duplicate items, not the
   reads. Accepted for the MVP; the DM/OD skills already say to close after acting.
7. **`grade.pr` keeps `{flag, path}`.** A reader of the record cannot see the package. The Escalation and
   PR comment carry it; widening the record schema is out of scope.
8. **Dirty tree.** Story 9.16's fix is in the working tree (`sync_staging_handler.py`,
   `execute_request_usecase.py` and tests). T5/T6 touch the same file. The build must read the current
   file, not the baseline, and must not revert 9.16's edits.
9. **`gh pr view` on the court.** Not proved for an Agent session with the App token. T13 is the first
   check; the fallback is `git ls-remote origin` + `git log origin/main`.
10. **UAT cost.** Scenario 5 needs a real org-owned board or a stand-in that answers `organization.projectV2`.
    The case may seed a stand-in. A case that only greps the config is not enough.

Open questions for the leader:
1. Apply §6 through `bmad-correct-course` before implementation, or build now and let the design text
   follow? (This plan assumes "build now, clause follows".)
2. AC 3 recommendation: one per-flag sentence (chosen) or one combined sentence for all packages? The AC
   text shows a plural example; per-flag keeps J24's structure and still names every package across the
   context.
3. Supersede: should the runner close the old issue and open a new one instead? The AC says "comments on
   the open Silver Escalation", so this plan reuses the issue.

## 9. Verification

Four gates, in order, after every change:

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

Then TC-9.17-01 on `factory-lab`:

1. `tart-box start` → run the five scenarios → `tart-box stop` → `tart-box status` shows
   `factory-lab is off`.
2. Copy every run folder to the host **before** any `rsync --delete`; exclude `tests/uat/run/`.
3. Record each scenario PASS/FAIL/BLOCKED in the Story's `## Verification` with the run folder.
4. Restore any config a scenario changed (`board_project_number`, `board_owner`) before the stop.
