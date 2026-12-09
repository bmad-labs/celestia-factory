# Verification: Story 9.25 — The Silver ask reads in 30 seconds

Verifier round 1, 2026-12-09. Contract: ACs `epics.md:2797-2809`; spec
`spec-9-25-the-silver-ask-reads-in-30-seconds.md`; approved plan `plan-9-25.md` (Q1 `**1, 2**:`,
Q2 exact root only); J7 evidence `tests/uat/run/2026-12-08-01/findings.md:95-104`; builder report
`report-9-25.md`.

- Branch `story/9-25-the-silver-ask-reads-in-30-seconds` at `9775006e`; code commit `8d687c95`;
  base `37b5ebaf`; worktree `/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/celestia-work-9-25`.
- Diff `8d687c95..9775006e` is the report and the spec only (110 insertions, 2 deletions). The
  code under test is `8d687c95`; the gate commit is identical.
- Own exported copy: `/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/celestia-verify-9-25`,
  `git archive 9775006e`. No VM. No product code edited.

## Gate 1: four repo checks at `9775006e`

Run in the exported copy, `AGENTS.md` section 9 order.

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` (exit 0) |
| 2 | `ruff check` | `All checks passed!` (exit 0) |
| 3 | `pytest` (full) | `7234 passed in 729.07s (0:12:09)` (exit 0) |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` (exit 0) |

Targeted runs in the same copy: `test_silver_review.py` + `test_risk_flags.py` = 83 passed (33 + 50).
Consumers: `test_execute_request_usecase.py -k "silver or grade"` 55 passed (247 deselected);
`test_open_escalation_usecase.py` 12 passed. All match `report-9-25.md`.

## Gate 2: mutants in separate exported copies

Each copy is the same export; one edit; one targeted run.

| Mutant | Edit | Test | Actual red |
| --- | --- | --- | --- |
| (a) quote per flag | `_group_block` emits `_quote_lines(flag.path, quotes)` inside the per-flag loop | `test_should_print_the_uv_lock_quote_once_when_issue_138_has_20_flags_on_it` | `assert 20 == 1` at `test_silver_review.py:402`; the cap test also red |
| (b) no dedupe | `_group_block` writes one `**n**: text` line per flag, no `covered` map | `test_should_print_one_recommendation_line_when_flags_share_it` | `assert 3 == 1` at `test_silver_review.py:465` |
| (c) include the root | `_is_project_root` returns `False` | `test_should_not_flag_todo_0_1_0_when_uv_lock_marks_it_editable` | subject list starts `['todo 0.1.0', …]` at `test_risk_flags.py:631`; virtual and major-bump tests red too |
| (d) skip every package | `_is_project_root` returns `True` | `test_should_still_flag_a_new_registry_package_when_uv_lock_adds_one` | `assert () == (RiskFlag(...),)` at `test_risk_flags.py:660`; todo and virtual tests red too |

All four required mutants go red on the named test. (d) also proves the guard is narrow: the same
mutant kills the registry-package test, so the root skip is not "skip everything".

## Gate 3: J7 replay

Input: `ISSUE_138` (the 20 J7 subjects, `todo 0.1.0` included) as 20
`RiskFlag("unplanned-dependency", "uv.lock", subject)`; quote `UV_LOCK_QUOTE`; PR 137 at
`71982beecf80`.

- `escalation_context` length: **4 554** characters (J7 record: 9 260).
- Fence count: **1** `\`\`\`diff` for the one path.
- Numbered flag lines: **20**.
- `review_comment` for the same input: **1 391** characters, **1** fence, **20** numbered lines.
- Cap replay (200 flags, one path, 1 500-character quote): **83** flag lines kept, `… and 117 more`,
  **19 924** characters, **1** fence.
- AC 2 replay: a `uv.lock` with the `todo 0.1.0` root plus the 19 registry rows returns **19** flags,
  **none** names `todo`; first subject `ast-serialize 0.13.1`, last `typing-extensions 4.16.0`.

The whole ask is one block. The User reads 20 lines, one fence, then one next step per package.

~~~text
PR 137 at `71982beecf80` is Silver. Every risk flag, its changed lines and the next step:

1. `unplanned-dependency` at `uv.lock`: ast-serialize 0.13.1
2. `unplanned-dependency` at `uv.lock`: chardet 7.7.0
3. `unplanned-dependency` at `uv.lock`: click 8.5.1
4. `unplanned-dependency` at `uv.lock`: colorama 0.4.6
5. `unplanned-dependency` at `uv.lock`: coverage 7.18.0
6. `unplanned-dependency` at `uv.lock`: grimp 3.20
7. `unplanned-dependency` at `uv.lock`: iniconfig 2.3.1
8. `unplanned-dependency` at `uv.lock`: jinja2 3.1.6
9. `unplanned-dependency` at `uv.lock`: librt 0.17.0
10. `unplanned-dependency` at `uv.lock`: markdown-it-py 4.3.0
11. `unplanned-dependency` at `uv.lock`: markupsafe 3.0.4
12. `unplanned-dependency` at `uv.lock`: mdurl 0.1.2
13. `unplanned-dependency` at `uv.lock`: mypy-extensions 1.2.0
14. `unplanned-dependency` at `uv.lock`: packaging 26.4
15. `unplanned-dependency` at `uv.lock`: pathspec 1.1.1
16. `unplanned-dependency` at `uv.lock`: pluggy 1.7.0
17. `unplanned-dependency` at `uv.lock`: pygments 2.21.0
18. `unplanned-dependency` at `uv.lock`: rich 15.0.0
19. `unplanned-dependency` at `uv.lock`: todo 0.1.0
20. `unplanned-dependency` at `uv.lock`: typing-extensions 4.16.0
```diff
@@ -0,0 +1,662 @@
+line 1
+line 2
+line 3
+line 4
+line 5
+line 6
+line 7
+line 8
+line 9
+line 10
+line 11
…
```
**1**: Approve if ast-serialize 0.13.1 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**2**: Approve if chardet 7.7.0 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**3**: Approve if click 8.5.1 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**4**: Approve if colorama 0.4.6 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**5**: Approve if coverage 7.18.0 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**6**: Approve if grimp 3.20 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**7**: Approve if iniconfig 2.3.1 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**8**: Approve if jinja2 3.1.6 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**9**: Approve if librt 0.17.0 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**10**: Approve if markdown-it-py 4.3.0 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**11**: Approve if markupsafe 3.0.4 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**12**: Approve if mdurl 0.1.2 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**13**: Approve if mypy-extensions 1.2.0 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**14**: Approve if packaging 26.4 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**15**: Approve if pathspec 1.1.1 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**16**: Approve if pluggy 1.7.0 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**17**: Approve if pygments 2.21.0 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**18**: Approve if rich 15.0.0 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**19**: Approve if todo 0.1.0 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
**20**: Approve if typing-extensions 4.16.0 is a package you want in this product (licence: the lock file names no licence); otherwise send it back and say which to drop.
~~~

Note: this AC 1 replay supplies the flag list, so `todo 0.1.0` appears here by construction. AC 2
removes it when flags are computed from the manifest (19 flags, no `todo`, measured above). The two
ACs are separate inputs, not one flow.

## Gate 4: AC map at `9775006e`

| AC | Behaviour | Code | Test |
| --- | --- | --- | --- |
| 1 | group flags by path, first-seen order | `silver_review.py:101` `_groups` | `test_silver_review.py:427` numbering `1, 3, 2` |
| 1 | PR comment: one fence per path, every number once | `silver_review.py:114` `review_comment`, `:183` `_quote_lines` | `test_silver_review.py:407` |
| 1 | context: one fence and 20 numbered lines for J7 | `silver_review.py:128` `escalation_context`, `:153` `_group_block` | `test_silver_review.py:391` |
| 1 | answer stays last with shared path | `silver_review.py:114-126` | `test_silver_review.py:444` |
| 1 | identical recommendation once, with its numbers (`**1, 2, 3**:`) | `silver_review.py:153-162` | `test_silver_review.py:456` |
| 1 | cap counts flags left out, one fence | `silver_review.py:164` `_fits`, `:170` `_prefix_that_fits`, `:189` `_omitted` | `test_silver_review.py:469` |
| 2 | skip `{ editable = "." }` root | `risk_flags.py:375` `_is_project_root` | `test_risk_flags.py:623` |
| 2 | skip `{ virtual = "." }` root | `risk_flags.py:375` | `test_risk_flags.py:635` |
| 2 | registry package still flags | `risk_flags.py:358` `_toml_packages` | `test_risk_flags.py:647` |
| 2 | product version bump raises no `major-upgrade` | `risk_flags.py:358-381` | `test_risk_flags.py:663` |
| 2 | `pyproject.toml` name still not read | `risk_flags.py:91` `dependency_flags` | `test_risk_flags.py:676` |
| 2 | `package-lock.json` root still skipped | `risk_flags.py:91` | `test_risk_flags.py:687` |

Q1 check: the recommendation prefix is `**1, 2, 3**: ` (`silver_review.py:161`). Q2 check: only
`editable`/`virtual` equal to `"."` is skipped (`risk_flags.py:381`); a workspace sibling with
`editable = "packages/foo"` stays flagged. Both match the approved plan.

## Spec `## Verification` check

| Spec claim | This run |
| --- | --- |
| format 1182 files | same |
| check all passed | same |
| pytest 7234 passed in 431.97s | 7234 passed in 729.07s (other suites ran on the host; count same) |
| node 37 pass, 0 fail | same |
| AC 1: 33 passed | same |
| AC 2: 50 passed | same |
| J7 context 4 554 characters, one fence | same |
| cap 83 kept, `… and 117 more` | same |
| consumers 55 and 12 passed | same |
| UAT NOT RUN | correct; the UAT pass is batched |

The spec is accurate at `9775006e`.

## UAT case check: `TC-9.25-01` (not run)

| Dimension | Finding |
| --- | --- |
| commit | The precondition says "built from the Story's commit" but names no SHA and no check command. Not a false-pass risk: a runtime without 9.25 prints 20 fences and 20 flags, so both scenarios go red. |
| tools | `uv`, `python -I`, `grep`, `wc`, all in the guest. No court, token, keychain or `cua-vm`. `RiskFlag` takes 4 fields (`risk_flags.py:70-73`), matching `RiskFlag("unplanned-dependency", "uv.lock", subject, None)`. |
| exit capture | No `$?` and no `set -e`. A failed command leaves the evidence file absent, so the pass condition cannot read a false value. Minor style gap, not a blocker. |
| run folder | `tests/uat/run/2026-12-09-01/` exists on the host but holds the **9.26 run 2** evidence (8 files) and no `fixture/`. The case uses `$RUN_DIR`, so the batched run needs a fresh folder, for example `2026-12-09-02/`. |
| format | Every `**Given**`/`**When**`/`**Then**`/`**And**` line ends with two spaces. No machine path. |

Case verdict: READY to run, with the run-folder note. No case edit needed.

## Findings

- No blocker. AC 1 and AC 2 are implemented and each has a test that fails under the matching mutant.
- The named run folder is occupied by 9.26 run 2. Use a new folder for the batched 9.25 UAT.
- The case does not pin the deployed commit. Keep it as is: the failures are loud, so a stale
  runtime cannot pass.
- `shared-domain.md:49` is under-descriptive after this Story. The builder reported it and did not
  edit it; the diff confirms no design file changed. Correct per Policy.
- Pre-existing: `review_comment` cuts at 65 000 characters mid-fence. Unchanged by this Story.

## Verdict

**PASS.** Gates green at `9775006e`; four mutants red on the named tests; J7 replay readable
(4 554 characters, 1 fence, 20 lines); AC 1 and AC 2 covered. UAT case READY, not run by design.
No VM started (`tart-box status`: `factory-lab is off`); no process left running; temp copies removed.

## Round 2

Round 2 verification, 2026-12-09. Head `3d89ee8d`; code commit `7b5e8741`; base `37b5ebaf`. The builder
closed `triage-9-25-r1.md` S1-S9. Own exported copy
`/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/celestia-verify-9-25-r2`, `git archive 3d89ee8d`,
with a local git index. No VM. No product code edited.

Diff `9775006e..3d89ee8d`: 2 product files, 2 test files, the builder report and the spec. Docs commit
`3d89ee8d` changes no code.

### Gates at `3d89ee8d`

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` (exit 0) |
| 2 | `ruff check` | `All checks passed!` (exit 0) |
| 3 | `pytest` (full) | `7241 passed in 666.66s (0:11:06)` (exit 0) |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` (exit 0) |

Rule files: `test_silver_review.py` 37 + `test_risk_flags.py` 53 = 90 passed. Consumers:
`test_execute_request_usecase.py -k "silver or grade"` 55 passed; `test_open_escalation_usecase.py`
12 passed.

### Mutants

Nine separate copies; one edit each; one targeted run.

| Mutant | Edit | Named test | Actual red |
| --- | --- | --- | --- |
| (a) quote per flag | `_group_block` quotes every flag | `test_should_print_the_uv_lock_quote_once…` (`test_silver_review.py:429`) | `assert 20 == 1` at `:440` |
| (b) drop recommendation dedupe | one `**n**: text` line per flag | `test_should_print_one_recommendation_line…` (`:532`) | FAILED, count 3 vs 1 |
| (c) include editable root | `_is_project_root` returns `False` | `test_should_not_flag_todo_0_1_0…` (`test_risk_flags.py:623`) | FAILED, list starts `todo 0.1.0` |
| (d) skip every `[[package]]` | `_is_project_root` returns `True` | `test_should_still_flag_a_new_registry_package…` (`:647`) | FAILED, `() == (RiskFlag(…),)` |
| (e) plain slice at `COMMENT_CHARS` | `review_comment` returns `body[:COMMENT_CHARS-1] + …` | `test_should_close_the_fence…two_thousand_flags…` (`test_silver_review.py:167`) | `assert False` at `:180` (answer cut) |
| (f) number by input position | round-1 `_groups` (`enumerate` before grouping) | `test_should_number_every_flag_in_print_order…` (`:483`) | `['1', '3', '2'] == ['1', '2', '3']` at `:497`; the next-step test also red |
| (g) drop quote truncation | `_quote_lines` ignores `limit` | `test_should_read_the_later_path…` (`:500`) | `'1. … first.py' in '… and 2 more'` fails at `:514` |
| (h) drop numeric stringify | a non-`str` version is skipped | `test_should_flag_a_package_when_the_lock_row_holds_a_numeric_version` (`test_risk_flags.py:663`) | `() == (RiskFlag(… 'lib 0.1'),)` at `:671` |
| (i) drop the marker from `_fits` | `_fits` candidate omits `_omitted` | `test_should_keep_the_marker_inside_the_cap…` (`test_silver_review.py:207`) | `assert 20003 <= 20000` at `:217` |

All nine go red on the required test. (c) and (d) are opposites: one keeps the root, one drops every
package. Both die, so the guard is neither too narrow nor too wide.

### Three shapes

| Shape | Length | Fences (closed) | Last line | Marker | Kept / hidden |
| --- | --- | --- | --- | --- | --- |
| issue #138 context, 20 flags | 4 554 | 1 (yes) | `**20**: Approve if typing-extensions 4.16.0 …` | none | 20 / 0 |
| 14 paths × 1 392-char quote, context | 18 470 | 12 (yes) | `… and 2 more` | `… and 2 more` | 12 / 2 |
| 2 000 flags on one path, comment | 64 987 | 1 (yes) | `**Approve** it and I merge it as it is. …` | `… and 961 more` | 1 039 / 961 |

Every fence is closed (`count("```") == 2 × count("```diff")`). The 2 000-flag comment holds the marker
before the quote and `ACTION` last. The 14-path context keeps 12 and names 2, not the triage's 3; the
builder measured the same and pinned 2. Re-checked beside these: cap test 83 kept, `… and 117 more`,
19 924 characters; the 25 000-character first quote case is 2 370 characters with 2 closed fences.

### AC map at `3d89ee8d`

| AC | Behaviour | Code | Test |
| --- | --- | --- | --- |
| 1 | group by path, number in print order | `silver_review.py:104` `_groups` | `test_silver_review.py:465`, `:483` |
| 1 | PR comment cut on whole lines, closed fence, `ACTION` last, marker names dropped flags | `:129` `review_comment`, `:147` `_comment_within_cap`, `:183` `_room` | `:151`, `:167` |
| 1 | context: one fence and 20 lines for #138 | `:188` `escalation_context`, `:213` `_group_block` | `:429` |
| 1 | recommendation once under its numbers | `:213-224` | `:532` |
| 1 | cap + marker count flags | `:226` `_fits`, `:232` `_prefix_that_fits`, `:260` `_omitted` | `:207` |
| 1 | one over-long quote is cut so a later path prints | `:245` `_quote_lines` | `:500` |
| 2 | skip `{ editable = "." }` and `{ virtual = "." }` root | `risk_flags.py:379` `_is_project_root` | `test_risk_flags.py:623`, `:635` |
| 2 | registry package still flags | `:358` `_toml_packages` | `:647` |
| 2 | numeric lock version is stringified | `:371` | `:663` |
| 2 | workspace sibling stays flagged (Q2 (a)) | `:379` | `:687` |
| 2 | `pyproject.toml` name not read; no-name project still works | `:91` `dependency_flags` | `:699`, `:715` |

Q1 unchanged: prefix `**1, 2, 3**: ` (`silver_review.py:222`). Q2 unchanged: only `"."` is skipped
(`risk_flags.py:384`).

### `CONTEXT_QUOTE_CHARS` tuned constant

`silver_review.py:28-30`:

```python
# One quote may take a tenth of the Escalation context: an oversized lock hunk would starve every later
# path, while a quote from `quoted()` stays under 1 500 characters.
CONTEXT_QUOTE_CHARS = CONTEXT_CHARS // 10
```

Value 2 000. The comment states the mechanism (one tenth of the 20 000-char context) and the reason
(an oversized hunk would starve later paths; a normal `quoted()` quote is under 1 500). Meets the
tuned-constant rule. The S3 measurement shows the effect: a 25 000-character quote is cut to ≤ 2 000,
so the second path survives.

### Spec `## Verification` at `3d89ee8d`

| Spec claim | This run |
| --- | --- |
| format 1182 files | same |
| check all passed | same |
| pytest 7241 passed in 695.74s | 7241 passed in 666.66s (host contention differs; count same) |
| node 37 pass, 0 fail | same |
| silver 37, risk 53 | 90 together, same |
| #138: 4 554 characters, one fence | same |
| cap test 83 kept, `… and 117 more` | same |
| 2 000 flags: 64 987 characters, one closed fence, marker before quote, `ACTION` last | same |
| over-long quote cut, later path prints | 2 370 characters, 2 closed fences |
| 25 000-char case | same |
| consumers 55 and 12 | same |
| UAT NOT RUN | correct; batched |

The spec is accurate at `3d89ee8d`.

### UAT `TC-9.25-01`

Case file unchanged (`9775006e..3d89ee8d` touches no UAT case). Still READY, not run. GWT lines end
with two spaces; no machine path; `$RUN_DIR` is used. The assigned run folder is
`tests/uat/run/2026-12-09-05/`; it does not exist yet, so the batch creates it. That folder is free:
the host holds `2026-12-09-01` for 9.26 run 2 and none later. Commit, tools and exit-capture notes from
Round 1 stand; the 2 000-flag and marker changes do not alter the case's commands or pass values.

### Round 2 findings

- No blocker. S1-S5, S7 and S9 are closed and pinned by tests.
- The S5 triage said the 14-path marker names 3; the code and the test say 2. The builder recorded the
  deviation and pinned the measured value. The sum is right (12 + 2 = 14), so this is a triage text
  error, not a code error.
- The PR comment is now capped on whole lines with a closed fence and `ACTION` last. The 44-flag test
  replaces its exact-length assertion with `<= 65 000`, fence parity, the marker and `ACTION` last.
- `shared-domain.md:49` remains under-descriptive; unchanged, reported for the correct-course batch.
- Pre-existing and out of scope: `_package_lock` keeps only `node_modules/` keys (S8).

### Round 2 verdict

**PASS.** Gates green at `3d89ee8d`; nine mutants red on the named tests; three shapes measured and
readable; AC 1 and AC 2 covered; `CONTEXT_QUOTE_CHARS` documented with its reason; UAT case READY with
run folder `tests/uat/run/2026-12-09-05/`. No VM; no process left running; temp copies removed.

## Round 3

Round 3 verification, 2026-12-09. Head `c397f5cd`; code commit `e84a8d84`; base `37b5ebaf`. The
builder closed `triage-9-25-r2.md` W1-W4 plus the blind lows R1 (exact-limit cut) and R2 (docs). Own
exported copy `/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/celestia-verify-9-25-r3`,
`git archive c397f5cd`, with a local git index. No VM. No product code edited.

Diff `3d89ee8d..c397f5cd`: `silver_review.py` (loop skip, whole-line quote cut), both test files, the
builder report and the spec. The docs commit `c397f5cd` changes no code.

### Gates at `c397f5cd`

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` (exit 0) |
| 2 | `ruff check` | `All checks passed!` (exit 0) |
| 3 | `pytest` (full) | `7246 passed in 950.61s (0:15:50)` (exit 0) |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` (exit 0) |

Rule files: `test_silver_review.py` 41 + `test_risk_flags.py` 54 = 95 passed. Consumers:
`test_execute_request_usecase.py -k "silver or grade"` 55 passed; `test_open_escalation_usecase.py`
12 passed.

### Mutants

Five separate copies; one edit each; one targeted run.

| Mutant | Edit | Named test | Actual red |
| --- | --- | --- | --- |
| (a) end the loop on a non-fitting group | `break` dedented out of `if index == 0` (`silver_review.py:208`) | `test_should_read_the_later_path_when_a_middle_group_is_larger_than_the_context` (`test_silver_review.py:522`) | `'102. … tests/test_x.py' in '… and 101 more'` fails at `:536` |
| (b) ignore `CONTEXT_QUOTE_CHARS` in the prefix fit | `_group_block(group[:size], quotes)` at `:238` | `test_should_keep_one_fence_when_five_hundred_flags…` (`:541`) | `assert 0 >= 1` at `:554` (no fence, 501 hidden) |
| (c) cut mid-line | `_quote_lines` uses `quote[:limit]` | `test_should_end_a_multi_line_quote_on_a_whole_line…` (`:559`) | `assert '+l' == '…'` at `:571` |
| (d) reorder marker and fence | marker moved after the quote in `_comment_within_cap` (`:177`) | `test_should_close_the_fence…two_thousand_flags…` (`:168`) | `assert 64865 < 63351` at `:186` (marker index after fence) |
| (e) cut at `limit + 1` | guard becomes `len(quote) > limit + 1` (`:254`) | `test_should_keep_a_quote_at_the_context_limit…` (`:575`) | `assert 2001 <= 2000` at `:590` |

All five go red on the required test. (d) proves the marker/fence order is pinned; (e) proves the cut
is at the limit, not one past it.

### Measurements

| Shape | Length | Fences (closed) | Last line | Marker | Kept / hidden |
| --- | --- | --- | --- | --- | --- |
| issue #138, 20 flags, context | 4 554 | 1 (yes) | `**20**: Approve if typing-extensions 4.16.0 …` | none | 20 / 0 |
| 14 paths × 1 392-char quote, context | 18 470 | 12 (yes) | `… and 2 more` | `… and 2 more` | 12 / 2 |
| 2 000 flags on one path, comment | 64 987 | 1 (yes) | `**Approve** it and I merge it as it is. …` | `… and 961 more` | 1 039 / 961 |
| 500 flags + 25 000-char quote, context | 19 979 | 1 (yes) | `… and 92 more` | `… and 92 more` | 409 / 92 |
| 3 groups (`a.py`, 100 `uv.lock`, `tests/test_x.py`), context | 355 | 2 (yes) | `… and 100 more` | `… and 100 more` | 2 / 100 |

Every fence is closed (`count("```") == 2 × count("```diff")`). The 3-group shape prints `src/a.py`
and `tests/test_x.py` around the dropped middle group, so W1 holds. The 500-flag shape keeps 409 lines
and one fence, so W2 holds.

Exact-limit check, beside the table: a 2 000-character quote is kept verbatim (block 2 000, ends on the
input's last characters). A 2 001-character quote is cut to a 2 000-character block that ends `…`.

### AC map at `c397f5cd`

| AC | Behaviour | Code | Test |
| --- | --- | --- | --- |
| 1 | group by path, number in print order | `silver_review.py:104` `_groups` | `test_silver_review.py:485` |
| 1 | PR comment cut on whole lines, closed fence, `ACTION` last, marker before quote | `:129` `review_comment`, `:147` `_comment_within_cap`, `:183` `_room` | `:152`, `:168` |
| 1 | context: one fence and 20 lines for #138 | `:188` `escalation_context`, `:213` `_group_block` | `:431` |
| 1 | recommendation once under its numbers | `:213-224` | `:606` |
| 1 | cap + marker count flags | `:226` `_fits`, `:232` `_prefix_that_fits`, `:262` `_omitted` | `:209` |
| 1 | cap one quote; whole lines only; exact limit | `:245` `_quote_lines` | `:559`, `:575` |
| 1 | scan past a later group that does not fit; first group keeps prefix | `:198-208` | `:522`, `:541` |
| 2 | skip `{ editable = "." }` and `{ virtual = "." }` root | `risk_flags.py:379` `_is_project_root` | `test_risk_flags.py:623`, `:635` |
| 2 | registry package still flags | `:358` `_toml_packages` | `:647` |
| 2 | numeric version stringified; non-scalar skipped | `:371` | `:663`, `:674` |
| 2 | workspace sibling stays flagged (Q2 (a)) | `:379` | `:698` |
| 2 | `pyproject.toml` name not read; no-name project still works | `:91` `dependency_flags` | `:699`, `:726` |

Q1 unchanged: prefix `**1, 2, 3**: ` (`silver_review.py:222`). Q2 unchanged: only `"."` is skipped
(`risk_flags.py:384`).

### `CONTEXT_QUOTE_CHARS` tuned constant

Unchanged at `silver_review.py:28-30`:

```python
# One quote may take a tenth of the Escalation context: an oversized lock hunk would starve every later
# path, while a quote from `quoted()` stays under 1 500 characters.
CONTEXT_QUOTE_CHARS = CONTEXT_CHARS // 10
```

Value 2 000. The reason is stated. W2 threads it through the prefix fit at `:238` as well as the normal
block at `:200`, so the cap now holds on both paths. The 500-flag measurement (19 979 characters, one
fence) shows the result.

### Spec `## Verification` at `c397f5cd`

| Spec claim | This run |
| --- | --- |
| format 1182 files | same |
| check all passed | same |
| pytest 7246 passed in 724.81s | 7246 passed in 950.61s (host contention differs; count same) |
| node 37 pass, 0 fail | same |
| silver 41, risk 54 | 95 together, same |
| #138: 4 554 characters, one fence | same |
| cap test 83 kept, `… and 117 more` | same (re-checked 83 / 117 / 19 924) |
| 2 000-flag comment: 64 987, one closed fence, marker before quote, `ACTION` last | same |
| 500 flags + 25 000-char quote: one fence, 409 lines, ≤ 20 000 | 19 979, one fence, 409 kept, `… and 92 more` |
| exact 2 000 kept; 2 001 cut to 2 000 | same |
| later path prints when the middle group does not fit | 3-group: both paths, 355 characters, marker 100 |
| consumers 55 and 12 | same |
| UAT NOT RUN | correct; batched |

The spec is accurate at `c397f5cd`.

### UAT `TC-9.25-01`

Case file unchanged (`3d89ee8d..c397f5cd` touches no UAT file). Still READY, not run. GWT lines end
with two spaces; no machine path; `$RUN_DIR` is used. Assigned run folder
`tests/uat/run/2026-12-09-05/` does not exist yet and is free; the batch creates it. Round 1 commit,
tools and exit-capture notes stand.

### Round 3 findings

- No blocker. W1-W4, R1 and R2 are closed and pinned by tests.
- W1: a later group that does not fit is skipped and the loop continues. The first group keeps its
  prefix truncation. The marker counts every dropped flag, including the skipped group.
- W2: the prefix fit now passes `CONTEXT_QUOTE_CHARS`, so a 25 000-character first quote no longer
  empties the context. Kept 409 of 501.
- W3/W4: the truncation ends on a whole line plus `…`; the marker precedes the fence; a non-scalar
  `version` is skipped.
- The builder's 409 kept matches my measurement. The 3-group context is 355 characters with 2 closed
  fences, not 1; the middle quote is dropped with its group.
- `shared-domain.md:49` remains under-descriptive; unchanged, reported for the correct-course batch.

### Round 3 verdict

**PASS.** Gates green at `c397f5cd`; five mutants red on the named tests; five shapes measured and
readable; AC 1 and AC 2 covered; `CONTEXT_QUOTE_CHARS` documented and applied on both fit paths; UAT
case READY with run folder `tests/uat/run/2026-12-09-05/`. No VM; no process left running; temp copies
removed.

## Final confirmation (`59f2a4ae`)

Head `59f2a4ae`; code commit `a5af023e`; tests only over the `c397f5cd` PASS. Gates at the head:
format 1182 files; check all passed; `pytest` `7248 passed in 652.15s (0:10:52)`; node 37 pass, 0 fail.
Rule files 97 passed (41 + 56), matching the spec's counts.

Two added tests, each red on its named mutant and green at the head:

- `test_should_end_a_multi_line_quote_on_a_whole_line_when_it_is_one_character_past_the_limit` — with the
  pre-fix `_quote_lines` arithmetic the block is 2 001 characters: `assert 2001 <= 2000` at
  `test_silver_review.py:575`.
- `test_should_skip_a_package_lock_row_when_its_version_is_not_a_scalar` (2 params) — with the
  `package-lock` non-scalar guards relaxed, both forms flag `lib`: `(RiskFlag(…),) == ()` at
  `test_risk_flags.py:700`.

Spec `## Verification` count 7248 matches; my run reports no warnings (the spec run's six were pytest
temp-dir cleanup in an unrelated test). **PASS.** No VM; no process left running; temp copies removed.
