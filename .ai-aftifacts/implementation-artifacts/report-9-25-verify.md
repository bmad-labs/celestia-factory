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
