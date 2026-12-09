# Edge-case review r2 — Story 9.25, the Silver ask reads in 30 seconds

Lens: forgotten corner cases in the round-2 diff. Round 2. Reviewer: Edge Cases Hunter subagent (fresh context).

| Item | Value |
| --- | --- |
| Read at | `3d89ee8d` (the range's `to` commit) |
| Range reviewed | `9775006e...3d89ee8d`; code commit `7b5e8741` |
| Files under the lens | `runtime/celestia/shared/domain/rules/silver_review.py`, `.../risk_flags.py` |
| ACs | `epics.md:2797-2809` (AC1 `:2805-2806`, AC2 `:2808-2809`) |
| Spec | `spec-9-25-the-silver-ask-reads-in-30-seconds.md` |
| Triage | `triage-9-25-r1.md` (S1–S9) |
| Report under review | `report-9-25.md`, `## Round 2` |
| Environment | Host only, `uv run --no-project` on Python 3.14 (`current-situation-epic-9-reliability.md#environment`). `factory-lab` stayed off. No VM, no UAT, no network |
| Own copy | `git archive 3d89ee8d runtime` into `$TMPDIR/celestia-review-edge-9-25-r2/at`; a detached worktree was used for the first run and removed |
| Probes | `$TMPDIR/celestia-review-edge-9-25-r2/probe_edge_9_25_r2.py` (14 probes), `probe_100.py`, `probe_block.py`, `probe_sizes.py` |
| Test run | Probes: **13 pass, 1 fail**. Story's own rule files at `3d89ee8d`: **90 passed** (`test_silver_review.py`, `test_risk_flags.py`) |

**Verdict: FAIL for this lens. 0 high, 1 medium, 0 low.** Both ACs pass. Round 2 closes S1–S5 and
codes the first-path starvation. One corner of the same rule remains: a huge **middle** group still
ends the loop, so a later path that fits is dropped while the context has room.

## Finding

| # | Severity | Location | One line |
| --- | --- | --- | --- |
| G1 | medium | `silver_review.py:209` | A group that does not fit ends the loop, so a later path that fits is left out of the context, though 19 762 characters stay free |

### G1 (medium) — a huge middle group still drops a later path that fits

`silver_review.py:199-209`:

```python
    for index, group in enumerate(_groups(flags)):
        block = _group_block(group, quotes, CONTEXT_QUOTE_CHARS)
        if _fits(lines, kept, block, len(flags) - kept_flags - len(group)):
            kept.append(block)
            kept_flags += len(group)
            continue
        if index == 0:
            block, kept_flags = _prefix_that_fits(lines, group, quotes, len(flags))
            if kept_flags:
                kept.append(block)
        break
```

`break` at `:209` runs for every group, not only the first. The S3 fix truncates one quote, so a big
**quote** no longer starves the list. A big **group** still does: when a middle group holds many flags,
its block does not fit, the loop ends, and every later group is dropped even when its block is short.

Input, the order `risk_flags` emits (`risk_flags.py:224` sorts `(flag, path, subject)`;
`unplanned-dependency` sorts before `weakened-test`):

```python
middle = tuple(RiskFlag("unplanned-dependency", "uv.lock", f"pkg-{i:04d} 1.0.0") for i in range(100))
flags = (RiskFlag("always-review", "src/a.py"), *middle, RiskFlag("weakened-test", "tests/test_x.py"))
quotes = {"src/a.py": "+a", "uv.lock": "+" + "z" * 1400, "tests/test_x.py": "+c"}

escalation_context(52, SHA, flags, quotes)
```

Observed: `238` characters, one block for `src/a.py`, then `… and 101 more`. `uv.lock` and
`tests/test_x.py` are absent. The `tests/test_x.py` block is `115` characters and would fit; the
`uv.lock` block alone is `23 097`.

Reachability: each unplanned flag also prints its own recommendation (`recommendation`, `:61-66`), about
150 characters, so ~85 flags on one path overflow `CONTEXT_CHARS`. Measured block sizes for
`uv.lock` with a 1 400-char quote: 80 flags → `18 755`, 100 flags → `23 097`. A lock that adds ~85
packages is a normal lock regeneration, and a `weakened-test` flag after it makes the big group the
middle one. The context then names the last path nowhere while 19.7 KB are unused.

The comment is not hit by this input: its 65 000-char budget holds the middle block, and
`tests/test_x.py` prints (`7 262` characters).

Fix: end the loop only after the first group; skip a group that does not fit:

```python
        if index == 0:
            block, kept_flags = _prefix_that_fits(lines, group, quotes, len(flags))
            if kept_flags:
                kept.append(block)
            break
        continue
```

The closing marker needs no change: `:210` counts `len(flags) - kept_flags`, so a skipped group's
flags stay in `… and N more`. After the fix the input prints both paths and ends `… and 100 more`
(~`353` characters).

Test: none. `test_should_read_the_later_path_when_the_first_quote_is_larger_than_the_context`
(`test_silver_review.py:500`) covers only `index == 0`. Probe:
`test_later_path_is_kept_when_the_middle_group_is_huge` — fails.

## The hunt, case by case

| # | Hunt case | Result | Input / observed | Test |
| --- | --- | --- | --- | --- |
| 1 | A quote exactly `CONTEXT_QUOTE_CHARS` | Handled | 2 000-char quote kept whole, no marker, one closed fence | none; probe `test_quote_exactly_at_cap_is_kept_whole` |
| 2 | A quote of one line longer than that | Handled | 3 000-char line → 2 000 chars + `…` (2 001); fence closed; `_fits` measures the actual block, so the context cap holds | none; probe `test_one_line_over_cap_is_truncated_and_the_fence_closes` |
| 3 | A path with an empty quote but flags | Handled | Flag line and next step print, no fence, `quotes` key never read as content | `test_should_leave_the_fence_out_when_the_escalation_has_no_code_for_a_flag` |
| 4 | Three paths, the middle one huge | **G1** | 100 flags on `uv.lock` → `… and 101 more`, later 115-char block lost | none; probe fails |
| 5 | A comment cut inside a flag line | Handled | 3 000 flags: `64 987` chars, 1 039 whole flag lines, `… and 1961 more`, fence closed, `ACTION` last | nearest `test_should_close_the_fence_and_keep_the_answer_last_when_two_thousand_flags_fill_the_comment` (counts lines, not wholeness); probe `test_comment_cut_never_splits_a_flag_line` |
| 6 | A comment cut inside a recommendation line | Handled | The comment prints no recommendation; the escalation adds whole blocks only (`_group_block`), so no line is cut | `test_should_cut_the_context_at_a_flag_boundary_when_thirteen_flags_overflow`; probe `test_escalation_cut_never_splits_a_recommendation_line` |
| 7 | The marker text when zero flags are hidden | Handled | `_omitted(0)` is `""`; the escalation `rstrip`s the join, so no blank tail; the comment prints no marker. The capped comment branch cannot hide zero flags: it tests room against the all-flags marker, which is never shorter than the final one | none; probe `test_no_marker_when_no_flag_is_hidden` |
| 8 | The numbering when a path repeats three times | Handled | `A B A B A` prints `1 2 3` (A) then `4 5` (B); next steps read `**1, 2, 3**` and `**4, 5**` | nearest `test_should_number_the_next_step_against_the_printed_list_when_a_path_repeats_after_another` (two paths); probe `test_numbering_when_a_path_repeats_three_times` |
| 9 | A CRLF quote | Handled | 3 CRLF lines print verbatim inside one closed fence; a 40-line CRLF quote is cut at a line boundary and closed | none; probes `test_crlf_quote_is_kept_and_the_fence_closes`, `test_long_crlf_quote_truncates_on_a_line_boundary` |
| 10 | 100 flags with a 60 000-char quote (comment) | Handled | `64 982` chars, 86 flags, `… and 14 more` before the closed fence, `ACTION` last | none; probe `test_comment_keeps_a_sixty_thousand_char_quote_with_its_marker` |
| 11 | One flag line longer than the comment room | Handled | The line is not cut; the group is dropped and `… and 1 more` says so | none; probe `test_comment_handles_one_flag_line_longer_than_the_room` |
| 12 | A lock row with a numeric version | Handled | `version = 0.1` → flag `lib 0.1` | `test_should_flag_a_package_when_the_lock_row_holds_a_numeric_version` |

## Accepted, with reason

- **Case 2 marker.** The kept text is at most `CONTEXT_QUOTE_CHARS`; `ELLIPSIS` sits outside it, so the
  block is 2 001 characters. `_fits` measures the block, so no cap is broken.
- **First-group prefix (`:205-208`).** It also ends the loop. That is S3's chosen trade-off: show part of
  the first path rather than skip it. Not reported as a second finding.
- **`risk_flags.py:369-373`** stringifies `int` and `float` only. A bool or a TOML date version still
  drops the row; both are damaged-lock input, and the old code printed `True`/a date. No change.

## What this pass did not check

- The runner, the real `quotes` map, and the issue body. The numbering result rests on CommonMark's
  ordered-list rule, not on an observed GitHub render.
- `tests/uat/` and the VM, per the run rules. `factory-lab` was not started.
- The four repo gates and the mutants; the verifier owns those. The two rule test files were run to
  confirm the reviewed commit is green.
