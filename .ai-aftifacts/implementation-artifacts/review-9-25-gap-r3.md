# Story 9.25 verification-gap review, round 3

Lens: can each round-3 fix fail a test? Base `3d89ee8d`, head `c397f5cd`. Inputs:
`triage-9-25-r2.md` (W1–W4), `review-9-25-blind-r2.md` (R1, R2), `report-9-25.md#round-3`.

Method: own tree from `git archive c397f5cd` in `$TMPDIR/celestia-review-gap-9-25-r3/tree`.
Every mutant applied there, run against the named test only, then restored from `pristine/`.
Host only, no VM, no UAT, product tree untouched.

## Summary

| Round-3 claim | Mutant | Result | Test |
| --- | --- | --- | --- |
| W1 skip a non-fitting group | `break` dedented out of `if kept_flags:` | RED (102 flag line absent, `… and 101 more`) | `test_silver_review.py:522` |
| W2 quote cap in `_prefix_that_fits` | drop `CONTEXT_QUOTE_CHARS` argument | RED (`assert 0 >= 1`; body `… and 501 more`, 104 chars) | `test_silver_review.py:541` |
| W3 whole-line cut | exact pre-fix `_quote_lines` from `3d89ee8d` | **GREEN — false pass** | `test_silver_review.py:559` |
| W4a marker before the quote | swap marker and `quote_lines` in `tail` | RED (`64865 < 63351` fails) | `test_silver_review.py:186` |
| W4b non-scalar `version` skip | remove `elif not isinstance(version, str): continue` | RED (`lib {'major': 1}` flagged) | `test_risk_flags.py:674` |
| R1 exact-limit cut | `head = quote[:limit]` | RED (`assert 2002 <= 2000`) | `test_silver_review.py:575` |

Counts: 6 claims checked, 5 pinned, 1 false pass. Medium: 2. High: 0. Verdict: **FAIL**.

## Medium

### M1. W3's test cannot fail on the pre-fix code

- Site: `runtime/celestia/shared/domain/rules/silver_review.py:253-258`.
- Untested branch: the whole-line cut. The test reaches it, but the pre-fix text also passes it.
- Evidence: restored the exact `3d89ee8d` body —

  ```python
  kept = quote[:limit]
  quote = f"{kept.rsplit('\n', 1)[0]}\n{ELLIPSIS}" if "\n" in kept else f"{kept}{ELLIPSIS}"
  ```

  and ran `test_should_end_a_multi_line_quote_on_a_whole_line_when_it_is_past_the_context_limit`
  (`test_silver_review.py:559`): **1 passed**. The old branch already cuts a 30-line quote on a
  newline, so `quoted[-1] == "…"` and every kept line is whole. Only the single-line shape differs,
  and that shape is caught by R1's test (`:575`), which turns red at `2001 <= 2000`.
- The report's red-first for W3 (`+line 017 yyy…`) came from a synthetic mid-line mutant with no
  newline split, not from the code this fix replaced. The row overstates what the new test proves.
- Test that closes it: a case that fails on the pre-fix arithmetic **and** on a mid-line cut. E.g.
  one quote whose head ends inside a line and whose `over` input is `CONTEXT_QUOTE_CHARS + 1`, asserting
  both `len(block) <= CONTEXT_QUOTE_CHARS` and that `quoted[:-1]` are whole fixture lines. R1's test
  covers the first half; add the second half there, or rename this test to the single-line shape and
  keep it as the R1 boundary case.

### M2. W4's "version skip" pin covers `_toml_packages` only

- Sites: `runtime/celestia/shared/domain/rules/risk_flags.py:336` (`_package_lock` packages map) and
  `:351` (`_lock_dependencies`, `package-lock` v1 tree).
- Untested branch: a `version` that is not a string in a `package-lock.json` row. The correct code skips
  it; verified `dependency_flags` returns `()` for `{"version": 1}` and `{"version": {"major": 1}}` in
  both the v3 `packages` map and the v1 `dependencies` tree.
- Mutants: dropping `not isinstance(entry.get("version"), str)` at `:336`, and widening the `:351`
  guard to `"version" in entry`, both stay **GREEN** across all 54 `test_risk_flags.py` tests. A numeric
  or object version then reaches `found[name]` as `"1"` or `"{'major': 1}"` and raises a false
  `unplanned-dependency`.
- Round-3 added `test_should_skip_a_lock_row_when_its_version_is_not_a_scalar` (`:674`) for the toml
  row only, so the W4 pin does not cover the other two lock parsers in the same module.
- Test that closes it: one table test over the three sources (`uv.lock`, `package-lock.json` v3 and v1),
  each with `version` as an object or a number, asserting `()`. Not built in round 3.

## Marker count

Checked outside the tests, on the restored head, for every shape that prints a marker. Numbered lines
plus marker count equals the flag total in each case:

| Shape | Total | Printed | Marker | Sum |
| --- | --- | --- | --- | --- |
| W1 3-group | 102 | 2 | 100 | 102 |
| W2 500 + 1 flags, 25 000-char quote | 501 | 409 | 92 | 501 |
| W3 2 flags, multi-line quote | 2 | 2 | 0 | 2 |
| 13-flag overflow | 13 | 12 | 1 | 13 |
| 2 000-flag review comment | 2000 | 1039 | 961 | 2000 |
| 3-flag comment | 3 | 3 | 0 | 3 |

The count is pinned by `test_silver_review.py:186` (2 000-flag comment), `:191`, `:209`, `:522`, `:619`.
Mutating `_omitted(total - kept_flags)` to `_omitted(total)` turns four of them red, so the count is not
a free pass.

## Restored

`git hash-object` on `silver_review.py`, `risk_flags.py`, `test_silver_review.py`, `test_risk_flags.py`
in the review tree equals the `c397f5cd` blob for each (4/4 MATCH). The two rule files pass
`95 passed in 0.19s`. Nothing left running.

## Not covered

- R2 (stale docs) is a text fix, not a test. Read at head: spec `:53` and `:80` now match the renamed
  test and the print-order rule. No test can fail on it, so it is out of this lens.
- Pre-existing untested branches outside the round-3 diff were named (M2) but not fixed.
