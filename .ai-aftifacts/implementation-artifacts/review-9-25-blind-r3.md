# Blind review, Story 9.25, round 3 — final

Base `37b5ebaf`, reviewed range `3d89ee8d...c397f5cd` (code commit `e84a8d84`, docs `c397f5cd`).
Branch `story/9-25-the-silver-ask-reads-in-30-seconds`. Read at `c397f5cd`.
Model DeepSeek V4.1 Flash, effort high, fresh context.

Own copy: `git archive c397f5cd` into `$TMPDIR/celestia-review-blind-9-25-r3/`, local git index. Probes
`_proof.py`, `_proof2.py`, `_fuzz.py`, `_mut.py`, `_mut2.py`, `_mut3.py` there. No product edit, no
commit, no VM, no `tests/uat/`, no planning edit; `tart-box status` said `factory-lab is off` at the
start and the end. Environment: host, `uv run --no-project` on Python 3.14
(`current-situation-epic-9-reliability.md#environment`).

Scope: the round-3 diff `3d89ee8d...c397f5cd`, triage `triage-9-25-r2.md` (W1-W4), ACs
`epics.md:2797-2809`, spec `spec-9-25-the-silver-ask-reads-in-30-seconds.md`, `report-9-25.md`
`## Round 3`, `shared/domain/rules/silver_review.py`, its two test files.

**Verdict: PASS on this lens. 0 high, 0 medium, 2 low.** The skip and the quote cap are correct. Both
new behaviours fail a test when reverted. The two lows are claims that the code does not fully meet:
one docstring line, one long-first-line shape that stays a half line.

## Proofs run in the copy

| # | Input | Observed |
| --- | --- | --- |
| 1 | 3 groups: `src/a.py` 1 flag, `uv.lock` 100 flags, `tests/test_x.py` 1 flag | 355 chars; `src/a.py` and `102. weakened-test at tests/test_x.py` print; `uv.lock` absent; 2 fences, all 4 marks; `… and 100 more`; numbered lines 2 + marker 100 = 102 flags |
| 2 | 500 flags on `src/first.py`, quote 25 000 chars, one flag on `src/second.py` | 19 979 chars (≤ 20 000); 1 ```` ```diff ```` and 1 closing fence; 409 numbered lines; `… and 92 more`; 409 + 92 = 501 |
| 3 | 30-line quote, each line 111 chars, two paths | quoted block ends on `…` alone; every other quoted line is a whole fixture line; 2 closed fences |
| 4 | quote of exactly 2 000 (`CONTEXT_QUOTE_CHARS`) and 2 001 | 2 000 is kept whole, the block equals the input; 2 001 gives a 2 000-char block that ends `…` |
| 5 | marker arithmetic, 120-case fuzz (1-800 flags, 1-7 paths, quotes 5-25 000, single-line, multi-line, CRLF-free) | 0 failures: context ≤ 20 000; fence parity; numbers unique and increasing, inside 1..total; numbered lines + marker = total; the count of missing numbers equals the marker; comment ≤ 65 000 with fence parity |
| 6 | 1 + 90 + 2 flags on 4 paths, one middle group skipped | 4 closed fences; numbers 1..93 print except the skipped 2..91; marker absent because the rest fit; no gap is double counted |

Proof 5 covers the "marker counts every skipped flag once" rule in the general case. A skipped group
after a truncation cannot occur: the first group's prefix cut ends the loop (`silver_review.py:205-209`),
so a skip never follows a truncation. The invariant that could hide a double count (numbered lines +
marker = total) held through the fuzz.

Numbering with a gap: a middle skip leaves numbers `1` and `102`. Pandoc GFM renders the second group as
`<ol start="102">`, because the fence at column 0 ends the first list. The S2 rule (printed number =
rendered number = next-step number) therefore still holds with a gap.

## Triage rows

| Row | Result | Evidence |
| --- | --- | --- |
| W1 skip a later group | Closed | `test_silver_review.py:522` `test_should_read_the_later_path_when_a_middle_group_is_larger_than_the_context`; proof 1; mutant M1 (unconditional `break`) red on it |
| W2 prefix fit honours the quote cap | Closed | `test_silver_review.py:541`; proof 2; 19 979 chars, 1 fence, 409 lines, `… and 92 more` |
| W3 whole-line truncation | Closed for the tested shape | `test_silver_review.py:559`; proof 3; mutant M5 (always mid-line) red on it; low L1 covers a first line longer than the head |
| W4 marker and version pins | Closed | `test_silver_review.py:186` `assert body.index("… and") < body.index("```diff")`; `test_risk_flags.py:674` non-scalar version skipped; mutant M2 red |
| R1 exact quote limit | Closed | `test_silver_review.py:575`; proof 4; mutants M3 (round-2 slice) and M4 (`limit - 2`) red |
| R2 stale docs | Closed | Spec `:53` says print order; spec `:80` and report `:66` name the current test |

## Mutants (each edit alone, then restore)

| Mutant | edit | Result |
| --- | --- | --- |
| M1 | `break` unconditional, as at `3d89ee8d` | 1 failed: the new 3-group test |
| M2 | a skipped group adds to `kept_flags` | 3 failed, the 3-group test among them (`… and 100 more` absent) |
| M3 | round-2 cut `kept = quote[:limit]` | 1 failed: the exact-limit test (2 001) |
| M4 | `head = quote[: limit - len(ELLIPSIS)]` | 1 failed: the exact-limit test |
| M5 | drop the whole-line `rsplit` | 1 failed: the multi-line test |
| M6 | `head = quote[: limit - len(ELLIPSIS) - 2]` | **95 passed**; see Accepted |

All product edits were restored; `open(SRC).read() == original` after each. Rule files: **95 passed**.
Consumers: `test_execute_request_usecase.py -k "silver or grade"` **55 passed**;
`test_open_escalation_usecase.py` **12 passed**. `ruff format --check` and `ruff check` on the three
changed files: clean.

## Findings

| # | Severity | Where | One line |
| --- | --- | --- | --- |
| B3-1 | low | `silver_review.py:248` | The docstring says the cut keeps whole lines; a multi-line quote whose first line is longer than the head still prints a half line |
| B3-2 | low | `silver_review.py:189` | The docstring says "one block per path"; after the round-3 skip a path can have no block between two printed paths |

### B3-1 (low) — a long first line is still cut mid-line

`silver_review.py:248-249`:

```python
    A quote past `limit` keeps whole lines up to it and ends with `ELLIPSIS`, so the quote never passes
    `limit` and one oversized hunk cannot fill the context on its own.
```

`silver_review.py:255-258`:

```python
        head = quote[: limit - len(ELLIPSIS) - 1]
        if "\n" in head:
            head = head.rsplit("\n", 1)[0]
        quote = f"{head}\n{ELLIPSIS}"
```

**What is wrong.** The whole-line cut runs only when the 1 998-character head holds a newline. A
multi-line quote whose **first** line is longer than 1 998 characters has none, so the block keeps a
partial first line. Measured, quote `"+" + "q" * 3000 + "\n+tail1\n+tail2"`: the quoted block starts with
1 998 characters of the 3 001-character line, then `…`. The block ends on a complete marker line, but the
kept code line is half a line, and `report-9-25.md` `## Round 3` W3 says "every kept line is a whole
line".

**Reachability.** The runner builds `quotes` from `quoted()` (`execute_request_usecase.py:505-508`),
which cuts a line at 200 characters (`silver_review.py:24`) and a quote at 1 500 (`:25`). The 2 000 cap
is therefore defensive today, so no User sees this without a new caller or a larger `QUOTE_CHARS`.

**Fix.** Choose one:

```python
        if "\n" in head:
            head = head.rsplit("\n", 1)[0]
        elif "\n" in quote[len(head) :]:
            head = ""  # no whole line fits; the fence shows the marker alone
        quote = f"{head}\n{ELLIPSIS}"
```

or widen the docstring to say that a first line longer than the cap is cut at the cap. Add one case to
`test_should_end_a_multi_line_quote_on_a_whole_line_when_it_is_past_the_context_limit` with a 3 001-char
first line, asserting `quoted[0] == "…"` for the guard variant.

### B3-2 (low) — the context docstring still claims one block per path

`silver_review.py:189`:

```python
    """The Escalation's context: one block per path, one next step per distinct recommendation (FR-33, J24).
```

**What is wrong.** Round 3 makes the loop skip a group that does not fit (`:199-209`). The context can
now print blocks for path 1 and path 3 and none for path 2; the skipped path's flags and next steps
appear only as a count in the closing marker. The docstring and the next sentence ("The recommendation
sits after the code") describe a context that no longer exists under the cap. `_prefix_that_fits`
truncates the first group for the same reason, so "one next step per distinct recommendation" is also
unconditional only when every group fits.

**Fix.** One sentence: "A group that does not fit is skipped and its flags join the closing marker; only
the first group is cut to a flag prefix, so its later flags join the marker too."

## Accepted, with reason

- **B3/M6.** `report-9-25.md` R1 and the spec say the 2 001-character quote is cut to **exactly**
  2 000. The test asserts `len(block) <= CONTEXT_QUOTE_CHARS`; a mutant that cuts to 1 999 passes. The
  requirement that matters (never pass the cap, keep whole lines) is pinned, and one lost character has
  no user effect. Not filed as a finding.
- **First-group prefix.** It still ends the loop (`:205-209`), so a later small group is dropped when the
  first group is huge. Triage W1 chose this trade-off, and the prefix fills the cap, so a skipped-later
  group would have no room. Not a second finding.
- **Numbering gap.** `1` then `102` with `… and 100 more` looks odd in source, but GFM starts the second
  list at 102, and the next-step lines name 1 and 102. Verified with `pandoc -f gfm`.
- **Marker position.** It stays last, after the final recommendation, so it can read as belonging to that
  group. That is the S1 shape the leader kept; the count is right.

## Not re-reported

- S1-S9 (round 1) and B2-1 to B2-4 (blind round 2) hold; the round-3 diff fixes B2-3 (test `:184`) and
  B2-4 (quote cut and the exact-limit test). B2-1 and B2-2 are fixed in the spec and the report.
- Gap r2 F1 and F2 are closed by tests that go red under M5, M3 and M4.
- `review_comment` still ends at the first group that does not fit (`silver_review.py:179`). Unlike the
  escalation case in W1 it does not waste room: the prefix loop fills the 65 000 budget. Unreachable at
  the real quote size (≤ 1 500) without ~1 000 flags on one middle path. Pre-existing, no effect.
- S6 (marker hides flags in the issue body) and S8 (`_package_lock` workspace keys) stay rejected and
  deferred by the leader.

## What this pass did not check

- The full `pytest` run and `node --test`; the verifier's table owns them. Targeted suites in the copy
  are green (95 + 55 + 12).
- GitHub's own renderer; `pandoc -f gfm` is the proxy for the ordered-list start rule.
- `tests/uat/`, the UAT case and any VM behaviour, per the run rules. `TC-9.25-01` stays NOT RUN in the
  spec, outside this lens.
- The real `quotes` map from a live diff; the 2 000 cap is defensive at the current `quoted()` bounds.
