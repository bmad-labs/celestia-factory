# Verify report round 2 — Story 9.11: The User's words reach the Agent

Object: `feat/9-11-user-words`, head `1848f05`, reviewing `1057388..1848f05` plus clauses 14/15 at
`8683f34`. Verdict: **PASS**, no product defect found; two test-coverage findings (F2 Medium, F3 Low).
The branch moved to `a42baed` after `1848f05` (later 9.3 UAT commits); this report judges `1848f05`
only. No product file, design file, record or test was edited; no VM, merge or push was started.

Gates ran on a pristine `git archive 1848f05` export at `/tmp/verify-9-11-r2`; mutations ran in a copy
at `/tmp/verify-9-11-r2-mut`.

## Gates (on `1848f05`)

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted — PASS |
| 2 | `ruff check` | All checks passed — PASS |
| 3 | `pytest` | **6130 passed, 0 failed** — PASS (6130 collected, matches the record) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail — PASS |

Design checks: `tools/check_api.py` 47 methods / 280 negative cases / 0 problems; `tools/check_gh.py`
33 commands / 17 subcommands / 0 problems (the `gh pr ready` row is accepted). PASS.

## Triage T1–T11

| Id | Verdict | Evidence |
| --- | --- | --- |
| T1 edit guard | PASS, tests partial (F2) | guard in all three helpers: `watch_github_usecase.py:335-347` (`_append_item`), `:349-358` (`_append_plan_item`), `:360-372` (`_report_silver`). Only the reply edit test actually re-reads: removing its guard fails with `CF104` (`request id runner:user-reply:1003 … different input`). Removing the Plan guard or the Silver guard leaves the named edit test **green** (F2) |
| T2 draft ready + merge order | PASS | `github_gh_api.py:239,252` reads `isDraft`; `:314-316` `ready_pr`; `execute_request_usecase.py:1447,1967` `_ensure_ready` before the merge, `:1986-1989` definition; `PublishWikiHandler` readies a draft too. Fake `merge_pr` refuses a draft (`test_execute_request_usecase.py:158-159`). Removing the ready call fails `test_should_mark_a_draft_pr_ready_before_the_merge_when_a_plan_pr_merges` (`KeyError: 'outcome'`) |
| T3 quote caps | PASS, one cap untested (F3) | `silver_review.py:24-25` `QUOTE_LINE_CHARS 200`, `QUOTE_CHARS 1500`; `:52-73` line cut and whole-quote cut. Removing both bounds fails the 300 KB line test (`assert 300001 <= 1500`). `QUOTE_CHARS = 10**9` alone still passes (F3) |
| T4 request validation | PASS | `open_pull_request_request.py:14` login regex, `:65-88` `_draft`/`_assignee`, `CF101` naming the field. Removing validation fails all four malformed cases (`DID NOT RAISE FactoryError`) |
| T5 PO skill | PASS | `skills/factory-po/SKILL.md:73` "in the draft Plan PR"; `test_po_skill_plan_approval.py:87` asserts it and the old sentence is gone |
| T6 `CF208` sentence | PASS | `error_codes.py:72-77` new sentence; design `error-codes.md:25` matches; `test_error_codes.py:19-34` fails on the old sentence |
| T7 DM skill | PASS | `skills/factory-delivery-manager/SKILL.md:264,441` reads `text`, `ref` is the link; the two skill tests assert the old "read at ref"/"excerpt" text is gone |
| T8 inline comments | PASS | `github_gh_api.py:275-296` reads the REST reviews page; `watch_github_usecase.py:197,374-391` folds `review_comments` bodies into `text`; one-inline test asserts `"Approved with one note.\n\nRename this flag."` |
| T9 cut marker | PASS | `github_watch.py:37,290-301` cuts to 3999 + `…`; removing it fails the 4001 test |
| T10 seven templates | PASS | `test_check_tool_use_usecase.py:716-740` globs `runtime/settings/*.json` (7 files) and runs the guard with each template's env: 7 passed. Removing `AskUserQuestion` from `dev.json` fails only the `[dev]` case |
| T11 two flags | PASS | `test_execute_request_usecase.py:3856-3897` grades `pyproject.toml` + `uv.lock`; asserts both flag lines, both quotes and two recommendations |

T12 and T13 are accepted in the record and triage: the UAT is `NOT RUN` (not `BLOCKED`) for the court +
real App comment reason (`TC-9.11-01…md:8-30`, `test-plan.md:631`), and T13 has its own deferred row
(`spec-9-11…md:15-16`). Deferred list keeps the accepted `guard.alert` and optional-assignee rows and
drops the now-fixed draft-merge row.

## AC re-check

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.11-1 words in `text`, link in `ref` | PASS | five builders (`github_watch.py:196,208,226,238,283`), `WORDS_LIMIT` and `CUT_MARKER` (`:35-37,290-301`), bodies typed and parsed, answer carries `text` (`inbox_presenter.py:22,46`), schema `maxLength 4000` |
| 9.11-2 `AskUserQuestion` denied `CF208` | PASS | deny before write/holdout (`check_tool_use_usecase.py:54-56`), all seven templates, per-Role rendered test (T10) |
| 9.11-3 draft Plan PR assigned to the User | PASS | `draft`/`assignee` validated and passed, `--draft`/`--assignee`, `isDraft` + `ready_pr`, ready before merge, PO skill; live leg is T13 accepted |
| 9.11-4 Silver quotes code and recommends | PASS | per-flag recommendations and quoting (`silver_review.py:32-73,82-95`), character bounds, two-flag test |

## Findings

| # | Severity | Finding |
| --- | --- | --- |
| F2 | Medium (test only) | The Plan and Silver edit tests do not exercise the T1 guard. `_watch_plans` and `_watch_silver` save the cursor at `now` (`last_seen(..., since or now)`, `watch_github_usecase.py:303,205`), while the edit fixtures are stamped `ANSWER` 08:30 and `NOW` is 09:00, so the second run reads no fresh comment. Mutations: removing `_append_plan_item`'s guard or `_report_silver`'s guard leaves `test_should_keep_one_plan_item…` / `test_should_keep_one_review_item…` green. The reply test catches its guard because the reply cursor stops at the comment time. Fix: seed the saved cursor at the comment time (or model the crash-before-save retry) in both tests. |
| F3 | Low | The whole-quote `QUOTE_CHARS = 1500` bound has no failing test: `QUOTE_CHARS = 10**9` leaves the 300 KB line test green, because `_cut_line`'s 200-char bound already caps a single line. The stated threat (one minified line) is covered, and 12 lines × 200 chars = 2400 stay under the 20 000 / 65 536 caps, so the code is safe. `report-build-9-11.md` claims that mutation fails the test; that claim is false. Add a many-long-lines case if the bound must be proven. |

Observation, not a blocker: `LOGIN` (`open_pull_request_request.py:14`) allows a trailing hyphen, which
GitHub refuses; such a login reaches `gh` instead of `CF101`. Also, switching `PullReview.id` from the
node id to the numeric REST id can re-report one already-seen review on the first watch after deploy;
one duplicate item, harmless.

## Merge

**Safe to merge.** No product defect, all four gates pass, and every AC holds. F2 and F3 are test
corrections: fix F2 before the Story is marked done, F3 if the whole-quote bound is meant to be proven.
