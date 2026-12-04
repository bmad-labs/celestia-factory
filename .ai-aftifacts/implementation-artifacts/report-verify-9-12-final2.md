# Verify report — Story 9.12, final confirmation 2 (F1 and parity)

Verifier `verifier-9-12`, no lens set. Object: head `a5bef97d` ("fix(9-12): keep the check cause at a 64 KB
summary"), base `67de6ed`. No product code, design, record or test was edited. No merge, push or VM call was
made.

**Verdict: PASS.** Gates green at 6202 on the live tree. F1 is fixed and pinned: a 64 KB single-line summary
keeps the check name and a head+tail fragment in `CF304` and in the DM `detail`. The total cap and the marker
hold. The shipped `P_RUN_STATE` copy equals the design and the catalog is regenerated, so the two failures of
the last run are gone. Two low wording gaps remain; neither blocks merge.

## 1. Four gates (live tree, `a5bef97d`)

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1137 files already formatted`; exit 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`; exit 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6202 passed**, 0 failed, 366.70 s |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

No parity failure: `test_schemas.py` and `test_agent_command_catalog.py` both pass. `report-build-9-12.md:189`
records 6202.

## 2. The F1 fix

`review_packet.py:142-159` now builds each check line through `_cut_line`, which keeps the first
`LINE_HEAD_CHARS` 200 and the last `LINE_TAIL_CHARS` 800 characters with an ellipsis when the line is longer.
`_not_passing` still bounds the join with `REFUSAL_LIMIT - len(prefix)`, and the outer `[:REFUSAL_LIMIT]` cut
stays for the Holdout branches.

Measured on a clean export of `a5bef97d`:

| Input | `CF304` |
| --- | --- |
| one check, 320-line 64 KB summary | 1044 chars; starts `factory-quality is not green at \`aaaaaaa\`: factory-quality/tests: failure — E   line 1 xxx…`; ends inside `E   line 320` |
| six checks, 64 KB each | 3070 chars; names `factory-quality/check-1`; ends `… and 3 more checks` |
| one failed criterion id of 5000 chars | 4000 chars (outer cap) |

The DM item's `detail` is `PR <n> at <sha>:\n` plus the same refusal, sliced at 4000; the new use-case test
asserts the name, `HEAD-FRAGMENT` and `TAIL-FRAGMENT` in both the message and the `detail`.

## 3. Mutations (own export of `a5bef97d`)

| Mutation | Result |
| --- | --- |
| Remove the head+tail cut (`_failure_line` returns the raw line) | **4 failed**: both 64 KB tests and both head+tail tests, in `test_review_packet.py` and `test_set_run_state_usecase.py` |
| Remove the marker (`marker = ""`) | **1 failed**: `test_should_cap_the_whole_refusal_when_six_checks_fail` ends without the marker |
| Remove the outer `[:REFUSAL_LIMIT]` slice | 1 passed; see O1 |
| Revert the shipped `P_RUN_STATE.schema.json` to `4b620348` | **1 failed**: `test_should_equal_the_design_schema_when_a_copy_ships[02-factory-records/P_RUN_STATE.schema.json]` |

Export: `git archive a5bef97d` in a scratch folder with no `.git`; every file restored from
`git show a5bef97d:<path>`. The repo was never modified.

## 4. Wording fixes

- **F2 (record).** Fixed: `spec-9-12.md:15` now says each line keeps its first 200 and last 800 characters and
  the whole refusal is bounded at 4000; the `## Length cap` paragraph says the same.
- **F3 (key).** Half fixed: `report-build-9-12.md:20` now names
  `runner:review-blocked:<story>:<sha>:<refusal digest>`, and its Final fix section says the UAT case line is
  left for the case owner. `TC-9.12-01:117` still says `runner:review-blocked:<story>:<sha>`. The case is
  `NOT RUN`, so no false evidence is produced, but its Then is stale. See F1 below.

## 5. AC5 and the record

AC5 holds at every measured size: the refusal and the DM item name the check, carry the summary and the
output's head and tail, stay inside 4000, and the marker names the checks left out. AC1–AC4 are unchanged and
their tests pass in the 6202 run.

Record counts: `report-build-9-12.md:189` says 6202. The Story record (`spec-9-12.md`) still ends at the round-3
table with 6200; no 6202 table exists there. See F2 below.

## 6. Findings

| # | Severity | Finding | Evidence |
| --- | --- | --- | --- |
| F1 | Low | The UAT case's Scenario 5 still names the DM key without the refusal digest. It is `NOT RUN`, and the build report records the deviation. | `TC-9.12-01:117`; `report-build-9-12.md:192` |
| F2 | Low | The Story record has no gate table for the head under review; 6202 lives only in the build report. | `spec-9-12.md:233` (6200); `report-build-9-12.md:189` (6202) |
| O1 | Observation | The checks branch is bounded inside `_not_passing`, so removing the outer `[:REFUSAL_LIMIT]` slice does not red the six-check test. The slice is still needed for the Holdout branches: a 5000-char criterion measured 4000 exactly. A test that fails on that slice would pin it. | `review_packet.py:44,123-141` |

## 7. Safe to merge

**Yes.** The four gates pass at 6202 with parity restored, F1 is fixed with four tests that red when the cut is
removed, and the parity test reds when the shipped copy is reverted. F1 and F2 are one-line wording fixes: the
UAT case line (case owner's) and a 6202 row in the Story record. O1 is a coverage nicety, not a defect.
