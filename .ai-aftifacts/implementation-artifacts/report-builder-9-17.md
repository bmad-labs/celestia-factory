# Builder report — Story 9.17

Branch `feat/epic-9-reliability`, base `0c336f02`. Plan `plan-9-17.md`; spec
`spec-9-17-every-user-answer-is-heard-and-each-question-is-asked-once.md`; approved detail corrections
`sprint-change-proposal-2026-12-07-9-17-board-escalation-docs.md` C1–C3.

## Tasks

| Task | Change | Test |
| --- | --- | --- |
| T1 | `Escalation.is_watched` beside `is_open`; the clock keeps `is_open` | `test_escalation.py`: answered, default-used, closed |
| T2 | `watch_github_usecase.py:147` reads `is_watched`; the cursor still moves on every watched read | first red `test_should_write_a_user_reply_when_the_user_comments_again_on_an_answered_escalation`, closed, replay, runner-opened Silver |
| T3 | No code change: a second Decision Record keys its own `escalation.answered` | `test_should_record_a_second_answer_when_the_escalation_was_answered_once` |
| T4 | `open_silver_escalations(records, pr)`; `OpenEscalationCommand`/`Request` gain `issue`, `from_params` does not read it; the named issue takes one `comment_once` | `test_should_open_no_new_issue_when_the_command_names_an_issue`, `test_should_comment_the_question_once_when_the_same_command_is_retried`, the two rule tests |
| T5 | `_escalate_silver` closes every earlier record of the PR `superseded by <sha12>`, then opens on the newest issue | `test_should_comment_on_the_open_silver_escalation_when_the_pr_is_graded_at_a_new_sha`, `test_should_close_the_earlier_escalation_as_superseded_when_a_new_sha_is_graded` |
| T6 | `_close_silver_escalations` after the merge; the watch's `_close_merged_silver` backstop for a merged or closed PR | `test_should_close_every_silver_escalation_of_the_pr_when_it_merges`, `…_when_its_pr_is_closed`, `…_merged`, `…_when_the_pr_read_fails` |
| T7 | `RiskFlag.subject`/`licence`; one flag per new package; `_licence` reads `package-lock.json` only | package+version, three packages, licence, no licence |
| T8 | The flag line appends the subject; the recommendation names the package and the licence | four `test_silver_review.py` tests |
| T9 | PO skill: `dependencies` row, the one optional Story field, the rule | UAT scenario 3 reads the installed copy |
| T10 | `board_owner` in `FactorySettings` and `factory.toml`; `board_owner_of` at every cache site (sync handler, sync use case, `open_pr`, `_board_merged`, `_board_status`) | absent-key default, org load, rule pair, handler read |
| T11 | `SyncBoardUseCase` answers `board-off` at `0` and clears `board:sync`; the handler writes nothing; onboarding text names all three ways out | use-case zero test, handler zero test |
| T12 | `_board_status` answers done `no board is set` at `0`, before any cache read | `test_should_answer_done_with_no_gh_call_when_board_status_runs_with_no_board` |
| T13 | The PR-state sentence in all three `## Ask the User` sections | UAT scenario 4 |
| T14 | Not touched: the leader owns `TC-9.17-01` | — |

## Gates

1. `ruff format --check`: `1180 files already formatted`.
2. `ruff check`: `All checks passed!`.
3. `pytest`: `7048 passed` (425 s).
4. `node --test "installer/**/test_*.mjs"`: `37` pass.

Design, from `designs/`: `render_records.py` rendered 44; `check_gh.py` commands 34, subcommands 18,
problems 0; `check_records_negative.py` cases 492, wrongly accepted 0. The runtime schema copy under
`shared/files/repositories/schemas/02-factory-records/` is updated with the same file, which
`test_schemas.py` requires.

## Mutants (exported copy, each red, copy removed)

| Mutant | Test | Observed |
| --- | --- | --- |
| `is_watched` → `is_open` | `test_should_write_a_user_reply_when_the_user_comments_again_on_an_answered_escalation` | red: `[]` items |
| Drop `issue=latest.issue` | `test_should_comment_on_the_open_silver_escalation_when_the_pr_is_graded_at_a_new_sha` | red: two `("issue", …)` events |
| Drop the `board_project_number == 0` return in `_board_status` | `test_should_answer_done_with_no_gh_call_when_board_status_runs_with_no_board` | red: `Story 1-2 is In review on the board` |

## Deviations and limits

- **T5's "one comment on that issue" in `test_should_open_one_silver_review_escalation_when_the_grade_is_silver`
  cannot hold at the first grade.** The first question is the issue body (`_open_issue`); the comment
  path starts when the command names an existing issue (T4). The test asserts one `("issue", …)` event
  and no comment on issue 77 at the first grade; the second-grade test proves the comment.
- **`grade.pr.risk_flags` rows are deduplicated by `(flag, path)`.** `RiskFlag` now carries the subject,
  so one manifest with three packages gives three flags; the record schema (`additionalProperties:
  false`, `{flag, path}`) cannot tell two packages on one path apart, so `_flag_records` writes one row
  per pair rather than the same row twice. The Silver text names every package.
- **The manifest version text is read whole.** `_PEP508_VERSION` and `_GO_REQUIRE` captured only the
  first number (`ruff` → `0`); the subject needs `0.17.3`, so both capture the version text and
  `_first_number` keeps the major-upgrade comparison unchanged.
- **`board_owner = ""` normalizes to `None`** in `_factory_settings` (`_stack_setting`), as RD-7's
  "empty = `user_github_login`" says. An old `factory.toml` without the key loads with the default.
- **Licence limit:** only `package-lock.json` names one. A `pyproject.toml`, `uv.lock`, `go.mod` or
  `poetry.lock` flag says `licence: not in the lock file`. No registry call.
- **AC 3 recommendation:** the spec's sentence, one per flag block (J24): `Approve if ruff 0.17.3 is
  the dev tool you agreed (licence: not in the lock file); otherwise send it back and say which to
  drop.` With two packages the context names both, each after its own quote.
- **T13 pre-flight not run:** `gh pr view` from an Agent-like session on `factory-lab` needs the VM, and
  this build ran no VM. `gh_write_command.READ_SUBCOMMANDS["pr"]` holds `view`, so the guard allows it.
  The UAT's merged-PR scenario is the observation; if the App token cannot read there, the fallback is
  `git ls-remote origin` + `git log origin/main`, substituted once, not both.
- **UAT `TC-9.17-01` and its index row are not touched** (leader owns them); status stays `NOT RUN`.
- `deferred-work.md` is not edited; the plan's §7 closures are recorded here.
