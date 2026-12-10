# Verification Gap Review — Story 9.17 (round 1)

Story: `spec-9-17-every-user-answer-is-heard-and-each-question-is-asked-once.md`
Range: `0c336f02..13325e9e` on `feat/epic-9-reliability`. Read at `13325e9e`.
Inputs read: spec, `plan-9-17.md`, `report-builder-9-17.md`, the diff, the new tests, `TC-9.17-01`.
Lens: `review-prompts/verification-gap.md`.

## Mutant spot-check (in `/tmp`, copy removed)

Two of the builder's three mutants were reproduced on an exported copy:

| Mutant | Test | Observed |
| --- | --- | --- |
| `is_watched` → `is_open` (`escalation.py`) | `test_should_write_a_user_reply_when_the_user_comments_again_on_an_answered_escalation` | red: `assert [] == ['user-reply']` |
| Drop `issue=latest.issue` (`execute_request_usecase.py`) | `test_should_comment_on_the_open_silver_escalation_when_the_pr_is_graded_at_a_new_sha` | red: `assert 2 == 1` issue events |

Both match the report. `/tmp/s917mut` removed. The first red test does fail on the pre-Story code: base `watch_github_usecase.py:147` reads `if not escalation.is_open:`.

## Findings

### AC 3's package aggregation is tested below the seam that dedupes it

- **Severity:** medium (a false pass: AC 3 can break while every test stays green).
- **Changed surface:** `risk_flags()` dedupe key `(flag, path, subject)` — `risk_flags.py:203-210` (`unique = {(flag.flag, flag.path, flag.subject): flag ...}`). This is the step that keeps three packages on one manifest as three flags.
- **Impacted consumer or site:** the grade path that builds the Silver question — `execute_request_usecase.py:484-489` wraps `dependency_flags(...)` in `risk_flags(...)`, and `_escalate_silver` feeds the result to `escalation_context`.
- **Existing test evidence:**
  - `test_risk_flags.py:269 test_should_sort_and_dedupe_every_group_when_the_paths_are_shuffled` uses distinct paths only (`src/a.py`, `src/b.py`, `src/c.py`), so a `(flag, path)` key still passes it.
  - `test_risk_flags.py:476 test_should_raise_one_flag_per_package_when_a_manifest_adds_three` calls `dependency_flags` alone, never `risk_flags`.
  - No delivery test adds two packages in one manifest: `grep -n "mypy\|ruff==\|pytest==" runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py` returns nothing. `test_should_quote_two_flags_codes_and_two_recommendations...` uses two different paths, so it survives a `(flag, path)` key.
- **Missing verification:** a test that runs two `RiskFlag`s with the same `flag` and `path` but different `subject` through `risk_flags()`, or a grade of one manifest that adds two packages asserting both appear in the escalation.
- **Demonstration:** revert `risk_flags.py:209` to `(flag.flag, flag.path)`. `dependency_flags` still returns three flags, `pr_grade` still returns Silver, and the escalation names one package. Every test I read passes. R16 returns.
- **Consequence:** a PR that adds `ruff`, `mypy` and `pytest` gets a question that names one of them, which is the defect AC 3 closes.
- **Disposition:** `patch` — one table case in `test_risk_flags.py` with two flags sharing `(flag, path)` and different subjects, asserting both survive, is enough.

### `open_silver_escalations` kind scope is never seen by a non-Silver record

- **Severity:** medium (a false pass: the test name promises the scope and does not check it).
- **Changed surface:** `escalation.py:115-124`, the `escalation.escalation_kind == EscalationKind.SILVER_REVIEW` condition in `open_silver_escalations`.
- **Impacted consumer or site:** `_escalate_silver` (`execute_request_usecase.py:612-628`, supersede + comment) and `_close_silver_escalations` (`execute_request_usecase.py:1423-1444`), plus the watch backstop `_close_merged_silver` (`watch_github_usecase.py:185-224`).
- **Existing test evidence:**
  - `test_escalation.py:362 test_should_answer_only_the_open_silver_escalations_of_the_pr` seeds two records, both from `_silver(...)` (`test_escalation.py:325`); it separates them by PR, not by kind.
  - `test_escalation.py:389 test_should_ignore_a_closed_silver_escalation_of_the_pr` is also silver.
  - Delivery and watch tests seed only `escalation_kind: "silver-review"` (`test_execute_request_usecase.py:4344`, `test_watch_github_usecase.py:_seed_silver`).
  - No test I read seeds a `rescue` (or any other kind) Escalation on the same PR.
- **Missing verification:** one non-`silver-review` Escalation on the same PR in `test_should_answer_only_the_open_silver_escalations_of_the_pr`, asserted absent.
- **Demonstration:** delete the kind condition at `escalation.py:120`. A `rescue` Escalation on PR 51 is returned by the rule, closed `superseded by <sha12>` at the next Silver grade, and closed `PR 51 merged at …` at merge. Every test I read passes, including the rule test whose name says "silver".
- **Consequence:** AC 2's "its open Silver Escalation" silently widens to every Escalation kind; an unanswered rescue question on the same PR is closed and its issue is closed with it.
- **Disposition:** `patch` — add a non-silver record of the same PR to the existing rule test.

### The spec's named-issue tests do not exist, and the PR-state write dedupe is unpinned

- **Severity:** low (coverage of the `issue` branch exists at the delivery boundary; one write contract is untested).
- **Changed surface:** `OpenEscalationUseCase._comment_issue` and the `request.issue is not None` branch — `open_escalation_usecase.py:68-72`, `:101-119`.
- **Impacted consumer or site:** `_escalate_silver` (`execute_request_usecase.py:648`) → `OpenEscalationHandler` → the use case; the real use case is wired in the delivery test world at `test_execute_request_usecase.py:477`.
- **Existing test evidence:**
  - Repo-wide search for `test_should_open_no_new_issue_when_the_command_names_an_issue` and `test_should_comment_the_question_once_when_the_same_command_is_retried` finds them only in `spec-9-17` (`:181`), `plan-9-17.md` (`:205-206`, `:511`) and `report-builder-9-17.md` (`:14`). Neither exists in `runtime/`. `test_open_escalation_usecase.py` is not in the Story diff.
  - The branch is exercised once, by `test_should_comment_on_the_open_silver_escalation_when_the_pr_is_graded_at_a_new_sha` (`:4298`) at a new request id.
  - A replay of the same request id never reaches `_comment_issue`: `open_escalation_usecase.py:59-61` returns `_answer_again` from the existing record.
- **Missing verification:** a non-silver escalation on the same PR, and a test that runs `_comment_issue` twice with one request id (or the rule's `comment_once` key) and sees one comment.
- **Demonstration:** replace `comment_once(...)` with `self._github.comment(request.issue, ask.body())` at `open_escalation_usecase.py:109-118`. All tests pass. A crash after the comment and before the `escalation.opened` append then posts the question twice on the retry.
- **Consequence:** the docstring's replay promise ("`comment_once` finds the first comment of a retry") has no test; the report's T4 test names are not real.
- **Disposition:** `patch` — add the two named tests to `test_open_escalation_usecase.py`, or strike them from the spec and report.

### `from_params` ignoring `issue` is an unverified input rule

- **Severity:** low.
- **Changed surface:** `open_escalation_request.py:27` adds `issue`, and `from_params` (`:33-51`) does not read it.
- **Impacted consumer or site:** an Agent call through `agent.escalation.open` (`from_params` is the transport entry).
- **Existing test evidence:** no test calls `from_params` with an `issue` key. `grep -n "issue" runtime/celestia/modules/help/usecases/test_open_escalation_usecase.py` shows only assertions about the opened issue.
- **Missing verification:** one assertion that `from_params({**PARAMS, "issue": 1}, DM).issue is None`.
- **Demonstration:** add `issue=params.get("issue")` to `from_params`; every test passes, and an Agent can post its question into any issue number it names.
- **Consequence:** the "same issue" guarantee of AC 2 rests on an omission no test protects.
- **Disposition:** `patch` — one line in the existing use-case test file.

## AC coverage

| AC | Test that fails if the behavior breaks | UAT-only part |
| --- | --- | --- |
| 1 | red-before reply test, closed, replay, second answer; entity `is_watched` | none |
| 2 | second-grade comment, supersede, merge close, watch close/merged | none (gap 2 above) |
| 3 | package/version, one flag per package, licence both ways, context text | PO skill `dependencies` rule — scenario 3 only |
| 4 | none | the whole AC — skill text, scenario 4 |
| 5 | loader zero/owner, handler org/zero, use-case zero, board-status zero | scenario 6 org board (BLOCKED today) |

**AC only the UAT proves:** AC 4. Also the PO-skill half of AC 3.
The board-0 test does see no `gh` call: `_board_status` (`execute_request_usecase.py:1886-1927`) has one GitHub write at its end, and the test asserts no `board_set_single_select` event plus the `no board is set` outcome. The one-Silver test does see the same issue and the close: comment post on 77 and one `escalation.closed` with `superseded by <sha12>`.

## Other findings

- `test_load_config.py:228 test_should_default_board_owner_to_the_user_login_when_the_key_is_absent` asserts `board_owner is None`, not the login its name promises. The login fallback is `board_owner_of` and is covered elsewhere; the name is wrong.
- `test_watch_github_usecase.py:357 test_should_leave_the_silver_escalation_open_when_the_pr_read_fails` asserts only an empty close list. It still passes if `_close_merged_silver` is removed, so it does not prove the PR read was attempted.
- `_escalate_silver` writes `escalation.closed` for the earlier record before the new question lands (`execute_request_usecase.py:617-628`). If `comment_once` raises, the PR has no watched Silver Escalation and the retry opens a new issue, which is the one-issue-per-PR rule lost on a partial failure. No test covers that order.
