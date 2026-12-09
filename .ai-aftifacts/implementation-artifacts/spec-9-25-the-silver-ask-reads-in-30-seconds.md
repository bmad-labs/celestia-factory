---
id: '9.25'
title: 'The Silver ask reads in 30 seconds'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: '19d73797'
deferred: []
---

# 9.25 The Silver ask reads in 30 seconds

Source: `epics.md:2797-2809`. Requirements: FR-17, FR-20 (a point the User understands in 30 s, code quoted
inline, a recommendation, a default). Proposal: `sprint-change-proposal-2026-12-08-journey-findings.md`
section 4.7 (J7), a detail finding. No design file changes.

As the User,
I want the Silver Escalation to show each file once and skip the product's own package,
So that I can decide in 30 seconds (FR-17, FR-20; journey 2026-12-08-01, J7).

## Story

- **J7, one lock diff 20 times** (`tests/uat/run/2026-12-08-01/findings.md` J7). Escalation #138, opened
  20:50:13 for PR 137 at `71982beecf80` (`evidence/run2/escalations-final.jsonl`, request id
  `runner:grade-escalation:137:71982beecf80`). Its context holds 20 `unplanned-dependency` flags, all at
  `uv.lock`, and the same `@@ -0,0 +1,662 @@` hunk 20 times (9 260 characters). The flags, in order:
  `ast-serialize 0.13.1`, `chardet 7.7.0`, `click 8.5.1`, `colorama 0.4.6`, `coverage 7.18.0`, `grimp 3.20`,
  `iniconfig 2.3.1`, `jinja2 3.1.6`, `librt 0.17.0`, `markdown-it-py 4.3.0`, `markupsafe 3.0.4`, `mdurl 0.1.2`,
  `mypy-extensions 1.2.0`, `packaging 26.4`, `pathspec 1.1.1`, `pluggy 1.7.0`, `pygments 2.21.0`,
  `rich 15.0.0`, `todo 0.1.0`, `typing-extensions 4.16.0`. The same 20 came again at `00565bae5c9d`.
- **Cause 1, the quote repeats.** `shared/domain/rules/silver_review.py:101-112` `review_comment` and
  `:115-136` `escalation_context` call `_quote_lines(flag, quotes)` (`:139-142`) once per flag, and that
  prints the whole quote of `flag.path`. `quoted_paths` (`:91-98`) de-duplicates the map's keys, not the
  printing.
- **Cause 2, the product flags itself.** `todo 0.1.0` is the product (`[project] name = "todo"`).
  `shared/domain/rules/risk_flags.py:358-370` `_toml_packages` returns every `[[package]]` of `uv.lock`,
  including the project's own entry, and `dependency_flags` (`:91-121`) flags every name the plan does not
  list. `package-lock.json` already skips its root: `_package_lock` (`:327-344`) keeps only `node_modules/`
  keys.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | 20 flags on one path | the ask prints one code block for that path and one line per flag under it | `epics.md:2805-2806` |
| 2 | a manifest that declares the product's own package | no `unplanned-dependency` flag names it | `epics.md:2808-2809` |

## Implementation Notes

### AC 1 — group the flags by path

- In `silver_review.py`, group the flags by `flag.path` in first-seen order (flags with no path keep their own
  group each). For each group: the numbered flag lines first (`_flag_line`, `:155-158`, numbered in print
  order across groups), then the path's fenced quote once (`_quote_lines`), then the recommendation lines.
- `review_comment` (`:101-112`): one block per group; the `COMMENT_CHARS` cap stays.
- `escalation_context` (`:115-136`): a "block" becomes one group, so the `CONTEXT_CHARS` cap (`:27`) and the
  "… and N more" marker (`_omitted`, `:145-147`) count flags left out, as today. Each flag keeps its own
  `recommendation(flag)` line (`:50`), under the quote; identical recommendations of one group print once,
  followed by the flag numbers they cover.
- The PR comment and the Escalation still read the same `quotes` map, so the User reads one fact in both
  places (J24, the docstring at `:116-120`).

### AC 2 — skip the project's own package

- `_toml_packages` (`risk_flags.py:358-370`) skips a `[[package]]` whose `source` is `{ editable = "." }` or
  `{ virtual = "." }`: that is how `uv.lock` marks the project itself. `poetry.lock` has no root entry, so it
  is unchanged.
- `_pyproject` (`:266-280`) lists dependencies only, never `[project].name`, so it needs no change.

### Design decisions

None open. Out of scope, noted for the retro: `uv.lock` lists transitive packages (`markupsafe`, `mdurl`, …)
that no plan names, so every new lock still flags them. This Story makes that list readable; it does not
change which packages are flagged.

## AC to test

| AC | Test |
| --- | --- |
| 1 | `shared/domain/rules/test_silver_review.py` — **first, from the run:** `test_should_print_the_uv_lock_quote_once_when_issue_138_has_20_flags_on_it`, then `test_should_number_every_flag_in_print_order_when_flags_are_grouped_by_path`, `test_should_print_each_path_quote_once_when_two_paths_hold_flags`, `test_should_count_the_flags_left_out_when_the_context_cap_cuts_a_group` |
| 2 | `shared/domain/rules/test_risk_flags.py` — **first, from the run:** `test_should_not_flag_todo_0_1_0_when_uv_lock_marks_it_editable`, then `test_should_not_flag_a_virtual_root_when_uv_lock_marks_it_virtual`, `test_should_still_flag_a_new_registry_package_when_uv_lock_adds_one` |

## UAT

`tests/uat/testcases/TC-9.25-01-the-silver-ask-reads-in-30-seconds.md`. NOT RUN until the build.

## Verification

Story commit `8d687c95`, round-2 fix `7b5e8741`, round-3 fix `e84a8d84`, round-4 tests `a5af023e`,
baseline `37b5ebaf`. Gates at `a5af023e`, in `AGENTS.md` section 9 order:

1. `ruff format --check` — `1182 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7248 passed, 6 warnings in 927.38s (0:15:27)`. The warnings are pytest's own temp-dir
   cleanup in an unrelated test.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

AC 1: `test_silver_review.py` 41 passed. The issue #138 input (20 flags on `uv.lock`) builds a
4 554-character context with one fenced quote (was 9 260 with 20). The cap test keeps 83 flag lines and
prints `… and 117 more`. A 2 000-flag comment stays at 64 987 characters, one closed fence, the marker
before the quote and `ACTION` last. A 500-flag path whose quote is 25 000 characters keeps one fence and
409 flag lines. A quote of exactly 2 000 characters is kept whole; one character more is cut to 2 000.
A multi-line quote of 2 001 characters ends on a whole line plus `…`.
`test_execute_request_usecase.py -k "silver or grade"` 55 passed;
`test_open_escalation_usecase.py` 12 passed.

AC 2: `test_risk_flags.py` 56 passed; 19 flags, none names `todo`, a registry package added beside the
root still flags, a numeric lock version is stringified, a non-scalar version is skipped in `uv.lock`
and in both `package-lock.json` forms, and a workspace sibling stays flagged (Q2 (a)).

UAT: **NOT RUN.** `TC-9.25-01-the-silver-ask-reads-in-30-seconds.md` needs `factory-lab`; this build ran
no VM. The case needs no edit: it expects one fence, fewer than 9 260 characters and 19 flags, which
the unit tests measure.

Reported, not edited: `shared-domain.md:49` no longer describes the silent root case. It joins the
epic-close correct-course batch.

UAT: the standalone case was not run in the batched pass; the RETRO-9-05 journey (`tests/uat/run/2026-12-10-01/`, verdict PASS) exercises this Story's shapes. The journey's Silver showcases (PR #198, #204) each read as one block.
