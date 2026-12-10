# Blind review, Story 9.25, round 2

Base `37b5ebaf`, reviewed range `9775006e...3d89ee8d` (code commit `7b5e8741`, docs `3d89ee8d`).
Branch `story/9-25-the-silver-ask-reads-in-30-seconds`. Read at `3d89ee8d`.
Model DeepSeek V4.1 Flash, effort high, fresh context.

Own copy: `git archive 3d89ee8d` into `$TMPDIR/celestia-review-blind-9-25-r2/`; probes
`probe_r2.py` and `probe_fuzz.py` there. No product edit, no commit, no VM, no `tests/uat/`,
no planning edit. `factory-lab` stayed off.

Scope: triage `triage-9-25-r1.md` S1-S9, ACs `epics.md:2797-2809`, spec
`spec-9-25-the-silver-ask-reads-in-30-seconds.md`, `report-9-25.md` `## Round 2`,
`shared/domain/rules/silver_review.py`, `shared/domain/rules/risk_flags.py`, their two test files.

**Verdict: PASS on this lens. 0 high, 0 medium, 4 low.** Every triage row holds. The four lows are
a stale spec sentence, a dead test name in the spec and the report, one unpinned marker position, and
one unpinned cap boundary. No user-visible regression was found.

## Proofs run in the copy

| # | Input | Observed |
| --- | --- | --- |
| 1 | 2 000 flags on one `uv.lock`, 1 500-char quote | 64 987 chars (≤ 65 000); 1 ```` ```diff ```` and 1 closing fence; last line is `ACTION`; 1 039 flag lines numbered 1..1 039; `… and 961 more`; the marker sits before the fence |
| 2 | A quote exactly 2 000 chars (`CONTEXT_QUOTE_CHARS`) | no ellipsis, 2 000 chars, one closed fence; context 2 220 ≤ 20 000 |
| 3 | A quote 2 001 chars | ellipsis added, fence closed, context 2 214 ≤ 20 000 |
| 4 | A body exactly 65 000 chars (`COMMENT_CHARS`) | returned uncut, `ACTION` last. At 65 001 the cut path runs; body 160 chars, marker `… and 1 more`, `ACTION` last |
| 5 | Three groups, path `p1` repeats: `p1`, `p2`, `p1` | comment prints 1, 2, 3; escalation next steps are `**1**`, `**2**`, `**3**` on the flags they name; `pandoc -f gfm` renders the second list at `start="3"` |
| 6 | A 25 000-char first quote, then a small second path | 2 370 chars; both flags; 2 ```` ```diff ```` and 4 fence marks |
| 7 | `[[package]]` with `version = 0.1` | one flag `unplanned-dependency uv.lock: lib 0.1` |
| 8 | `source = { editable = "packages/lib" }` (workspace sibling) | one flag `lib 0.1.0` — Q2 (a) pinned |
| 9 | 44 flags, 1 500-char quote each | 63 936 chars, 41 closed quotes, flag 42 printed without its quote, `… and 2 more`, `ACTION` last |
| 10 | 60-seed invariant fuzz (1-2 000 flags, 1-6 paths, quotes 5-25 000) | 0 failures: cap, fence parity, numbering 1..n, marker count, every recommended number printed |

Gates re-run in the copy: `ruff format --check` and `ruff check` on the four files clean;
`test_silver_review.py` + `test_risk_flags.py` 90 passed; `test_execute_request_usecase.py -k
"silver or grade"` 55 passed; `test_open_escalation_usecase.py` 12 passed; `pytest --collect-only`
7 241 tests, matching the report.

## Triage rows

| Row | Result | Evidence |
| --- | --- | --- |
| S1 comment cut | Fixed | Proof 1 and 9; `_comment_within_cap` adds whole `_quote_lines` only, so no fence is split |
| S2 print-order numbering | Fixed | `_groups` assigns `number` per group in print order; proof 5; the old pin `["1","3","2"]` is now `["1","2","3"]` |
| S3 over-long first quote | Fixed | Proof 6; both paths print, fences closed |
| S4 numeric version | Fixed | Proof 7; `isinstance(version, (int, float))` stringifies, other non-strings still skip |
| S5 marker in `_fits` | Fixed | 14 paths × 1 392-char quote → 18 470 chars, `… and 2 more`; the triage's "3" was its own arithmetic slip, the measured 2 is correct |
| S7 workspace sibling | Fixed | Proof 8; `test_risk_flags.py:687` pins it |
| S9 cheap items | Fixed | `review_comment` docstring states the cut rule; `test_should_flag_a_dependency_when_the_pyproject_names_no_project` exists |

## Findings

| # | Severity | Where | One line |
| --- | --- | --- | --- |
| B2-1 | low | `spec-9-25-…md:53` | The spec still says "numbering unchanged across groups", the sentence S2 removed |
| B2-2 | low | `spec-9-25-…md:80`, `report-9-25.md:66` | Both name `test_should_number_every_flag_when_flags_are_grouped_by_path`, which no file holds after the rename |
| B2-3 | low | `test_silver_review.py:167-186` | The 2 000-flag test never pins the marker before the quote; a reordered marker passes all 90 rule tests |
| B2-4 | low | `silver_review.py:254` | The exact `CONTEXT_QUOTE_CHARS` boundary has no test, and the cut can print `limit + 1` characters |

### B2-1 (low) — the spec keeps the rule the fix removed

`.ai-aftifacts/implementation-artifacts/spec-9-25-the-silver-ask-reads-in-30-seconds.md:53`:

```text
  group each). For each group: the numbered flag lines first (`_flag_line`, `:155-158`, numbering unchanged
  across groups), then the path's fenced quote once (`_quote_lines`), then the recommendation lines.
```

**What is wrong.** `_groups` (`silver_review.py:104-127`) now numbers in print order, and triage S2
required that. A reader who implements the spec sentence reintroduces the markdown bug S2 fixed: a
list that prints `1.` and `3.` renders as `1` and `2` while the next step says `**3**`. The spec is
the Story's implementation record; it now contradicts its own tests.

**Fix.** Replace "numbering unchanged across groups" with "numbered in print order across groups, so a
Markdown list and its next steps name the same number".

### B2-2 (low) — a test named in the spec and the report does not exist

`spec-9-25-…md:80` and `report-9-25.md:66` both list
`test_should_number_every_flag_when_flags_are_grouped_by_path`. The tree holds only
`test_should_number_every_flag_in_print_order_when_flags_are_grouped_by_path`
(`test_silver_review.py:483`).

**What is wrong.** The AC 1 trace in the spec cannot be followed: the named test collects nothing.
The AC 1 row also omits the round-2 tests for S3 (`:500`) and S5 (`:207`), so the table no longer
describes the tests that guard the change.

**Fix.** Use the current name in both files; add the S3 and S5 tests to the AC 1 row.

### B2-3 (low) — the marker position is claimed but not pinned

`test_silver_review.py:183-185`:

```python
    marker = re.search(r"… and (\d+) more", body)
    assert marker is not None
    kept = len([line for line in body.splitlines() if re.match(r"^\d+\. ", line)])
```

**What is wrong.** Triage S1 requires "put the '… and N more' marker before the quote", and
`report-9-25.md` and the spec claim it. The test checks the marker's text and count, not its position.
Mutant: move the marker after `quote_lines` at `silver_review.py:176`
(`tail = [*([marker] if marker else []), *quote_lines, ""]` becomes
`tail = [*quote_lines, *([marker] if marker else []), ""]`). The whole two-file suite still passes
(90 passed, run in the copy). The User then reads the fence as if it covered only the dropped flags.

**Fix.** Add `assert body.index("… and") < body.index("```diff")` to the 2 000-flag test.

### B2-4 (low) — the cap boundary is unpinned and the cut can print `limit + 1` characters

`runtime/celestia/shared/domain/rules/silver_review.py:254`:

```python
    if limit is not None and len(quote) > limit:
```

**What is wrong.** Two small gaps at the new boundary:

- Mutant `>` → `>=` survives the whole suite (90 passed): no test feeds a quote of exactly
  `CONTEXT_QUOTE_CHARS`, so the "at most 2 000" rule that `report-9-25.md:99` states is not pinned.
  Probed real code: 2 000 in → 2 000 out, no ellipsis; 2 001 in → ellipsis.
- The cut appends the ellipsis after the slice, so the printed quote can be one character over the
  limit: a quote with a newline at index 1 999 prints 1 999 characters plus `\n…` = 2 001. Measured:
  input 2 004, output 2 001. The 20 000 context cap still holds (`_fits`), so the user sees no damage.

**Fix.** Slice to `limit - len(ELLIPSIS)` before adding the marker (or document "about 2 000"), and add
one test at exactly `CONTEXT_QUOTE_CHARS` and one over it.

## Not re-reported

- S6 (marker hides flags in the issue body) and S8 (`_package_lock` workspace keys) stay rejected and
  deferred by the leader. Both still behave as the leader decided.
- Round-1 lows the triage rejected (heading wording, pathless blank line, docstring scope, prefix
  monotonicity, PEP 758 except) are unchanged. No new evidence makes them wrong.
- `UAT: NOT RUN` is still true at `3d89ee8d` (spec `## Verification`). It is a Story gate outside this
  lens; the code and unit tests are ready for the case.
- Accepted limit: a single flag line longer than the whole comment budget is dropped with
  `… and 1 more`. A subject that long is a damaged lock, and the grade record still holds the flag.

## What this pass did not check

- The full `pytest` run (collection only: 7 241 tests) and `node --test`; both are the verifier's gate.
- GitHub's own renderer. `pandoc -f gfm` is the proxy for the ordered-list start rule.
- `tests/uat/` and any VM behaviour, per the rules.
