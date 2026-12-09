# Review 9.25 — verification gap, round 2

Lens: can each round-2 fix fail a test? Head read: `3d89ee8d`. Range: `9775006e...3d89ee8d`.
Scope: `shared/domain/rules/silver_review.py`, `shared/domain/rules/risk_flags.py`, and their two test
files. Triage: `triage-9-25-r1.md` (S1–S9). ACs: `epics.md:2797-2809`. No `tests/uat/`, no VM, no
planning edit, no product edit.

Own copy: `$TMPDIR/celestia-review-gap-9-25-r2/base` (`git archive 3d89ee8d`), mutants in
`.../work`. After every mutant both product files were restored from `base`; `git hash-object` equals
`git rev-parse 3d89ee8d:<path>` for all four files. Suite after restore: **90 passed**.

## Verdict: **FAIL** — 2 medium

| Class | Count |
| --- | --- |
| Changed behaviours audited | 18 |
| Covered by a test that fails when the line is wrong | 12 |
| No killing test | 5 (2 medium, 3 cosmetic or no demonstrated regression) |
| Non-behavioural (docstring) | 1 |
| Mutants run | 13 |
| Mutants killed | 9 |
| Mutants that survive the whole two-file suite | 4 |

## Branch map — which test fails when the line is wrong

| # | Symbol, branch | `file:line` | Test that fails | Verdict |
| --- | --- | --- | --- | --- |
| 1 | `review_comment` early return when the body fits | `silver_review.py:142-143` | every exact-text test, e.g. `test_silver_review.py:429` | covered |
| 2 | `review_comment` cut on a whole line, `ACTION` last | `silver_review.py:144` | `test_silver_review.py:167-186`, M1 | covered |
| 3 | `_comment_within_cap` marker before the quote | `silver_review.py:176` | **none** — M12 survives | cosmetic, Other finding |
| 4 | `_comment_within_cap` partial group, quote kept | `silver_review.py:165-179` | `test_silver_review.py:167-186` (1 fence) | covered |
| 5 | `_comment_within_cap` partial group, quote left out | `silver_review.py:166-167` | `test_silver_review.py:151-164` (marker missing), M13 | covered |
| 6 | `_groups` numbers in print order | `silver_review.py:118-126` | `test_silver_review.py:483-497`, M2 | covered |
| 7 | `_groups` numbers drive the next-step lines | `silver_review.py:220-222` | `test_silver_review.py:465-480`, M2 | covered |
| 8 | `_groups` three distinct groups | `silver_review.py:118-126` | none; no surviving mutant found | no finding |
| 9 | `escalation_context` group block uses `CONTEXT_QUOTE_CHARS` | `silver_review.py:200` | `test_silver_review.py:500-517`, M4 | covered |
| 10 | `_prefix_that_fits` uses `CONTEXT_QUOTE_CHARS` | `silver_review.py:238` | **none** — M5 survives | **medium 1** |
| 11 | `_quote_lines` truncation, no newline in the kept text | `silver_review.py:256` (else) | `test_silver_review.py:500-517` | covered |
| 12 | `_quote_lines` truncation, whole-line `rsplit` | `silver_review.py:256` (if) | **none** — M6 survives | **medium 2** |
| 13 | `_toml_packages` stringify an int/float version | `risk_flags.py:371-372` | `test_risk_flags.py:663-671`, M7 | covered |
| 14 | `_toml_packages` skip another non-string version | `risk_flags.py:373-374` | **none** — M8 survives | cosmetic, Other finding |
| 15 | `_is_project_root` exact `"."` only | `risk_flags.py:381` | `test_risk_flags.py:623-633`, M10 | covered |
| 16 | S7 pin: workspace sibling still flags | `risk_flags.py:381` | `test_risk_flags.py:687-696`, M10 | covered |
| 17 | S9 pin: `pyproject.toml` with no `[project].name` | `risk_flags.py:266-280` | `test_risk_flags.py:699-708`, M11 | covered |
| 18 | S9 docstring wording | `silver_review.py:132-133` | non-behavioural; no test can observe text | out of lens |

## Mutants — which test kills each

Harness: `$TMPDIR/celestia-review-gap-9-25-r2/mutate.py`, `mutate2.py`, `mutate3.py`. One exact string
replacement, then both rule test files, then restore.

| Mutant | Mutation | Result | Killing test |
| --- | --- | --- | --- |
| M1 | S1 revert: `review_comment` ends `body[:65_000-len(ELLIPSIS)] + ELLIPSIS` | killed, 2 failed | `test_should_cap_the_pr_comment_when_forty_four_flags_quote_full_diffs`, `..._two_thousand_flags_fill_the_comment` |
| M2 | S2 revert: number by input position (`enumerate(flags, 1)`) | killed, 2 failed | `test_should_number_the_next_step_...`, `test_should_number_every_flag_in_print_order_...` (`['1','3','2'] == ['1','2','3']`) |
| M3 | S3 revert: drop the limit at both call sites (`:200`, `:238`) | killed, 1 failed | `test_should_read_the_later_path_when_the_first_quote_is_larger_than_the_context` |
| M4 | S3 partial: drop the limit at `:200` only | killed, 1 failed | same test (prefix fallback keeps only the first path; 2nd fence missing) |
| M5 | S3 partial: drop the limit at `:238` only | **survives**, 90 passed | none |
| M6 | `_quote_lines` always cuts mid-line (`kept + ELLIPSIS`) | **survives**, 90 passed | none |
| M7 | S4 revert: drop a non-string version (round-1 guard) | killed, 1 failed | `test_should_flag_a_package_when_the_lock_row_holds_a_numeric_version` |
| M8 | `_toml_packages` stringifies every non-string version | **survives**, 90 passed | none |
| M9 | S5: `_fits` ignores `_omitted(omitted)` | killed, 1 failed | `test_should_keep_the_marker_inside_the_cap_when_the_last_block_just_fits` (`assert 20003 <= 20000`) |
| M10 | S7: any `source` with `editable` is the root | killed, 1 failed | `test_should_flag_a_workspace_sibling_when_the_uv_lock_marks_it_editable_at_a_sub_path` |
| M11 | S9: read `pyproject.toml` only when `[project].name` exists | killed, 6 failed | `test_should_flag_a_dependency_when_the_pyproject_names_no_project` |
| M12 | `_comment_within_cap` puts the marker after the quote | **survives**, 90 passed | none |
| M13 | `_comment_within_cap` never drops the quote (`:167` → `pass`) | killed, 1 failed | `test_should_cap_the_pr_comment_when_forty_four_flags_quote_full_diffs` (`:164` marker missing) |

## Finding 1 — medium: the S3 fallback keeps a quote past the cap and can lose every path

- **Changed surface:** `silver_review.py:238`
  `        candidate = _group_block(group[:size], quotes, CONTEXT_QUOTE_CHARS)`
  The same `limit` that `:200` now passes to the normal block is also needed when the first group is too
  big for the whole block.
- **Impacted consumer:** `modules/delivery/usecases/execute_request_usecase.py:644`
  `context=escalation_context(request.pr, request.sha, grade.risk_flags, quotes),`
  reaching the Escalation record and its 20 000-character `text` bound.
- **Existing test evidence:** `test_should_read_the_later_path_when_the_first_quote_is_larger_than_the_context`
  (`test_silver_review.py:500-517`) has a first group of **one** flag, so the whole-group check at `:201`
  succeeds once `:200` truncates the quote, and `_prefix_that_fits` never runs. M5 (limit removed at
  `:238` only) ran the whole two-file suite: **90 passed**.
- **Missing verification:** a first group with more flags than fit even with the capped quote, which is the
  only state that reaches `_prefix_that_fits` (`silver_review.py:205-208`).
- **Demonstration:** 500 flags on `src/first.py`, quote `"+" + "x" * 25_000`, plus one flag on
  `src/second.py`. Real code: 19 980 characters, 409 numbered lines, 1 closed fence, `… and 92 more`.
  M5: 104 characters, 0 numbered lines, 0 fences, `… and 501 more` — every path and every code line is
  gone, the same failure S3 removed. Probe: `probe.py`, `PROBE1`.
- **Consequence:** with a quote past `CONTEXT_QUOTE_CHARS` the context collapses to the marker. The
  current producer `quoted()` caps a quote at `QUOTE_CHARS` 1 500 (`silver_review.py:25`), so this is the
  function's defensive contract, not a path the runner reaches today. It becomes live if a caller passes
  a larger quote or `QUOTE_CHARS` grows.
- **Disposition:** `patch` — add one test beside `:500`: 500 flags on one path, 25 000-character quote,
  one flag on a second path; assert `len(context) <= 20_000`, `context.count("```diff") == 1`,
  `"1. \`always-review\` at \`src/first.py\`" in context`, and `re.search(r"… and \d+ more", context)`.

## Finding 2 — medium: the whole-line branch of the S3 truncation has no test

- **Changed surface:** `silver_review.py:254-256`
  `        if limit is not None and len(quote) > limit:`
  `            kept = quote[:limit]`
  `            quote = f"{kept.rsplit('\n', 1)[0]}\n{ELLIPSIS}" if "\n" in kept else f"{kept}{ELLIPSIS}"`
- **Impacted consumer:** same Escalation context at `execute_request_usecase.py:644`.
- **Existing test evidence:** the S3 quote at `test_silver_review.py:507` is one 25 000-character line,
  so `"\n" in kept` is false and the test exercises only the `else` branch. M6 replaces the whole
  assignment with `quote = f"{kept}{ELLIPSIS}"`; **90 passed**.
- **Missing verification:** a multi-line quote longer than `CONTEXT_QUOTE_CHARS`, which is the branch that
  implements "drop trailing lines" (triage S3).
- **Demonstration:** a 30-line quote (`"+line %03d " + "y"*100`) of about 3 300 characters, plus a second
  path. Real code ends the quoted block on a line that is only `…`; M6 ends it on `+l…`, a half line.
  Length moves 2 364 → 2 366 and no assertion notices. Probe: `probe.py`, `PROBE2`.
- **Consequence:** a multi-line oversized quote ends with a partial diff line, the mid-line cut the Story
  removes in the comment cut. Today `quoted()` stays under 1 500 characters, so the branch is defensive,
  as in Finding 1.
- **Disposition:** `patch` — extend the test at `:500` (or add one) with the 30-line quote: assert the
  quoted block's last line is `…` alone, and every other quoted line starts with `+` and is a whole line
  from the fixture.

## Leader checks

| Check | Result |
| --- | --- |
| 2000-flag test asserts the marker and the last line, not only the length | **Yes.** `test_silver_review.py:180` asserts the last line is `**Approve** …`; `:183-186` asserts the marker exists and `kept + marker == 2000`; `:181-182` assert one fence pair. M1 is red on it. |
| The numbering test covers a three-group case | **No.** `test_silver_review.py:483-497` holds three flags in **two** groups (`login.py`, `routes.py`); `:465-480` also has two groups. The faithful pre-fix numbering is red (`['1','3','2'] == ['1','2','3']`), so the S2 rule is pinned. I built no mutant that survives both tests and breaks a three-group input, so no finding is filed. A three-group variant is cheap margin, not a demonstrated false pass. |
| The quote-truncation test asserts the second path still appears | **Yes.** `test_silver_review.py:515` asserts `2. \`always-review\` at \`src/second.py\``; `:514` keeps the first path and `:516-517` assert two closed fences. M3 and M4 are red on it. |
| The `_fits` marker test dies when the marker is dropped | **Yes.** M9 fails at `test_silver_review.py:217` with `assert 20003 <= 20000`; `:218` also pins `… and 2 more`. |

## S-row closure — revert, red, restore

| Row | Revert or mutant | Red on | Restored |
| --- | --- | --- | --- |
| S1 | plain slice at `silver_review.py:144` | `:151`, `:167` | hash ok |
| S2 | input-position numbering in `_groups` | `:465`, `:483` | hash ok |
| S3 | no limit at `:200` and `:238` | `:500` | hash ok |
| S4 | old `not isinstance(version, str)` guard | `test_risk_flags.py:663` | hash ok |
| S5 | `_fits` without `_omitted` | `test_silver_review.py:207` | hash ok |
| S7 | any `editable` row treated as root | `test_risk_flags.py:687` | hash ok |
| S9 | `[project].name` required before reading deps | `test_risk_flags.py:699` (6 red) | hash ok |
| S9 docstring | non-behavioural; no test can observe it | — | — |

## Other findings

- `silver_review.py:176` `        tail = [*([marker] if marker else []), *quote_lines, ""]` — the triage
  required the marker **before** the quote. No test pins the order: M12 (marker after the closed fence)
  passed all 90. The reader still sees a closed fence and `ACTION` last, so the effect is cosmetic. If it
  is to be pinned, one line in the 2000-flag test is enough: `assert body.index("… and") < body.index("```diff")`.
- `risk_flags.py:373-374` `        elif not isinstance(version, str): / continue` — no test covers a
  non-scalar version. M8 (`version = str(version)` for every non-string) passed 90 and would print
  `lib {'major': 1}` as the subject of a malformed lock row. Old behaviour, malformed input only.
- `_comment_within_cap:177-179` `        if _room(lines, tail, room):` false branch: I could not construct
  an input where the per-line check at `:170` passes and the tail check fails. Treated as unreachable,
  not filed.
- S6 and S8 stay rejected or deferred by the triage; not reopened.
- Report claim "the marker sits before the quote" is true in the code but not pinned by a test (see
  Other finding 1). Report claim "A quote keeps at most `CONTEXT_QUOTE_CHARS` (2 000); 25 000-char first
  quote plus a second path gives 2 370 characters and 2 closed fences" holds only while the first group
  fits whole; the fallback path is the gap in Finding 1.
