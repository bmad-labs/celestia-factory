# Verification report: Story 9.26 — A Setup PR carries product files only

Verified `6847385a` (code `236256d4`) on `story/9-26-a-setup-pr-carries-product-files-only`,
cut from `c3955cc1`. Round 1, verifier `verifier-9-26`, model deepseek-v4.1-flash, 2026-12-08.

No product file was edited. The only file this round changed is
`tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md`. `factory-lab` was not
started or stopped; the host was not a UAT bed.

## Environment

- Host: macOS on the User's Mac, repo at `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory`,
  timezone `+07`. Python 3.14 through `uv`; Node 26.
- An Acronis backup service held 70–73% CPU for the whole gate window (`cyber-protect-service`), so
  the pytest duration is longer than the builder's. The test count is unaffected.
- Mutation copies: `$TMPDIR/celestia-verify-9-26/{base,m_a,m_b,m_c,m_d,m_e}`, each exported with
  `git archive 6847385a | tar -x`. Every mutant was edited there. The builder's tree was never
  patched and no checkout was run over it.
- No mutant process is left running. `git status` on the builder's tree shows no product change
  (`runtime/`, `skills/`, `designs/` clean at `6847385a`).

## 1. Gates, one run each, in `AGENTS.md` section 9 order

Run from the repo root at the tree of `6847385a`.

| # | Command | Real output | Exit |
| --- | --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1182 files already formatted` | 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` | 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `7182 passed in 489.91s (0:08:09)` | 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0`, `duration_ms 7048.951333` | 0 |

Gate log: `$TMPDIR/celestia-verify-9-26/pytest-gate.log`.

Gate 3 was restarted once. The first attempt ran under the backup load and reached 16% in 20 minutes;
it was stopped and the same command was rerun with a longer timeout. The rerun is the count above.

## 2. Falsification, one mutant per gate

Every mutant is a source edit in its own exported copy. Each row gives the copy, the command run
from that copy, and the test that went red. `uv run --no-project --with pytest==9.2.0 --with
jsonschema==4.26.0 --with pyyaml==6.0.2` is shortened to `pytest` below.

| # | Mutant | Copy | Command | Result |
| --- | --- | --- | --- | --- |
| a | Deleted the setup branch check (`push_own_branch_usecase.py:57-58`, the `_refuse_ticket_tree_commit` call) | `m_a` | `pytest runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py -q` | `3 failed, 21 passed`; red: `test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file` (`Failed: DID NOT RAISE FactoryError`), plus `test_should_write_no_branch_pushed_record_when_the_push_is_refused` and `test_should_refuse_cf604_when_the_setup_branch_has_no_origin_main` |
| b | Made `sync_staging_handler._merge_and_push` raise `CF609` on a Ticket Tree-only conflict (replaced the `merge_keeping_ours` block with `self._refuse_conflicts(head, staging_sha, conflicts)`) | `m_b` | `pytest runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py -q` | `1 failed, 80 passed`; red: `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict` (`FactoryError: main does not merge into staging: a product file conflicts (.ai-aftifacts/implementation-artifacts/spec-4-2-set-the-stack-commands.md)`) |
| c | Changed one word of `ErrorCode.STAGING_CONFLICT`'s message alone (`merge by hand` → `merge by hands`) | `m_c` | `pytest runtime/celestia/utils/test_error_codes.py -q` | `1 failed, 2 passed`; red: `test_should_match_every_row_of_the_design_when_codes_are_listed`, with the Python text and the design row differing on `CF609` |
| d | Made `setup_pr_offenders` return `()` always | `m_d` | `pytest runtime/celestia/shared/domain/rules/test_protected_path.py runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py -q` | `3 failed, 198 passed`; red: `test_should_name_each_ticket_tree_path_when_setup_offenders_are_read`, `test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file`, `test_should_write_no_branch_pushed_record_when_the_push_is_refused` |
| e | Extra spot-check: `merge_keeping_ours` keeps `main`'s side (`checkout --ours` → `checkout --theirs`) | `m_e` | `pytest runtime/celestia/shared/api/impl/test_git_cli_api.py -q` | `3 failed, 40 passed`; red: `test_should_merge_main_into_staging_when_pr_159_added_the_story_spec_staging_holds`, `test_should_keep_ours_for_the_named_paths_when_merge_keeping_ours_runs`, `test_should_keep_staging_side_when_the_ticket_tree_path_is_deleted_on_staging` |

Mutant (e) is the PR #159 spot-check. It proves the AC4 test reads the real kept content and not the
merge result alone.

## 3. AC map at `6847385a`

| AC (`epics.md`) | Claim | Proving test | File:line |
| --- | --- | --- | --- |
| 1 (`:2819-2821`) | Setup notes and the flip stay uncommitted; the Handover Note carries the notes | `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read` (7 parametrized wordings, `kind: setup`, `uncommitted`, `commit nothing under \`.ai-aftifacts/\``, `Story Handover Note`, `celestia handover write --scope story`, `carries product files only`) | `runtime/celestia/shared/files/repositories/test_dev_skill_story_handoff.py:64` |
| 1 | Text under test | `skills/factory-dev/SKILL.md` `## Before you code` | `skills/factory-dev/SKILL.md:63-72` |
| 2 (`:2823-2824`) | Push on `setup/` refuses a Ticket Tree commit, names the file, says drop the commit | `test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file` | `runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py:270` |
| 2 | Product-only push still succeeds; a story branch reads no paths; no record on refusal; no `origin/main` answers `CF604` | `test_should_push_when_a_setup_branch_touches_product_files_only` `:295`; `test_should_not_check_paths_when_the_branch_is_a_story_branch` `:312`; `test_should_write_no_branch_pushed_record_when_the_push_is_refused` `:334`; `test_should_refuse_cf604_when_the_setup_branch_has_no_origin_main` `:353` | same file |
| 2 | The pure rule | `test_should_name_each_ticket_tree_path_when_setup_offenders_are_read` `:758`; negative `test_should_keep_a_product_file_out_when_setup_offenders_are_read` `:775` | `runtime/celestia/shared/domain/rules/test_protected_path.py` |
| 3 (`:2826-2828`) | Ticket Tree-only conflict keeps `staging`'s side, merges, writes `done`, real repo | `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict` | `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py:1459` |
| 3 | A product conflict opens one Escalation; both kinds too | `test_should_open_one_escalation_when_a_product_file_conflicts` `:154`; `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict` `:172` | same file |
| 3 | Keep-ours primitive, delete/modify, and its failure path | `test_should_keep_ours_for_the_named_paths_when_merge_keeping_ours_runs` `:290`; `test_should_keep_staging_side_when_the_ticket_tree_path_is_deleted_on_staging` `:306`; `test_should_raise_cf999_and_abort_when_merge_keeping_ours_cannot_start` `:237` | `runtime/celestia/shared/api/impl/test_git_cli_api.py` |
| 3 | `CF609` text parity between `error_codes.py` and `error-codes.md:57` | `test_should_match_every_row_of_the_design_when_codes_are_listed` | `runtime/celestia/utils/test_error_codes.py:19` |
| 4 (`:2830-2831`) | PR #159 shape merges in a real repo with `staging`'s spec kept and `.gitignore` arriving | `test_should_merge_main_into_staging_when_pr_159_added_the_story_spec_staging_holds` | `runtime/celestia/shared/api/impl/test_git_cli_api.py:272` |

Spot-check 1, red→green. The builder's claim that each test failed before the code is supported by
mutants (a), (b), (d) and (e): each removed the behaviour the test names and the named test went red
with the intended failure, not an error in the test.

Spot-check 2, PR #159. Read the test at `test_git_cli_api.py:272`: it builds a real temporary `origin`
through `push_change` (real `git`), puts the 43-line Plan text on `staging` and the 57-line text plus
`## Implementation Notes` on `main`, then asserts `left == []`, `(merge / PR_159_SPEC).read_text()`
equals the `staging` text, `.gitignore` arrives, and the merge subject names the spec. Mutant (e) made
it red on the kept content. The test observes the real result.

Verdict: every AC has a live test. No AC rests on a report or on a self-report.

## 4. The spec's `## Verification`, against these runs

| Spec line | Spec says | This round | Verdict |
| --- | --- | --- | --- |
| format | `1182 files already formatted` | `1182 files already formatted` | matches |
| check | `All checks passed!` | `All checks passed!` | matches |
| pytest | `7182 passed in 441.20s` | `7182 passed in 489.91s` | count matches; duration differs, cause is host load, not code |
| node | `37 pass`, `0 fail` | `tests 37`, `pass 37`, `fail 0` | matches |
| SHA | `Gates at 236256d4` | Gates ran at the tree of `6847385a`; `6847385a` changes only `report-9-26.md` and the Story spec | equivalent; the header could name `6847385a`, no defect |
| UAT | `NOT RUN` | Still NOT RUN; the case is prepared | accurate |
| status | `in-review` | `in-review` in the committed frontmatter | accurate |

No overstatement found. The one number not reproducible is the pytest duration; the count, which is
the gate's meaning, is exact.

## 5. UAT case review: `TC-9.26-01`

Verdict: ready, after the fixes below. It was not run; the leader dispatches the UAT Runner.

Harness gate: control YES (the operator drives the CLI, a Dev pane and GitHub); observation YES
(records, `origin/staging` content and log, the Dev transcript, and the CLI exit code). No assertion
rests on an Agent's own words.

What was wrong, and what changed:

1. **Commit and run folder.** No commit or run folder was named. Added `**Story under test**` with
   `6847385a` / `236256d4` and a runtime check, and `**Run folder**` with
   `$PROJECT_ROOT/tests/uat/run/2026-12-08-04/`; `RUN_DIR` now defaults to it.
2. **Wrong design line.** `AD-23 (ARCHITECTURE-SPINE.md:574-575)` named the Wiki row. Changed to
   `:576` (the setup status rule).
3. **Credentials.** Scenario 2 used bare `gh` and bare `git push` in a non-interactive shell. AGENTS
   §15 and `tests/uat/harness/credentials.md` say the guest `gh` login is interactive only. Added
   `gz` (`zsh -lic`) and `gitc` (git with the `gh` credential helper) and moved every `gh`, `fetch`,
   `push` and `pull` onto them.
4. **Wrong PR selection.** Scenario 2 took the first open `setup/` PR, which could be `$SETUP1`'s.
   It now reads `$SETUP2`'s recorded branch from `worktrees.json` and views that PR.
5. **State reads.** Scenario 1 waited on `tail -1` and `to==building`; scenario 2 on `tail -1` and
   `to==merged`. A run-state file holds other records too. Both now scan with
   `jq -e 'select(.kind=="run.state-changed" and .to==…)'`.
6. **No exit code.** The AC2 refusal is `refused`, exit `3`, and nothing captured it. The operator
   line now asks the Dev for `celestia push; echo push exit code $?`, and `s1-exit.txt` must read
   `push exit code 3`.
7. **Push-record check.** `tail -3` of every `branch.pushed` proved nothing. It now filters
   `.branch==$BRANCH` and must be empty.
8. **Wrong source for a refusal.** Scenario 3 waited on `request.refused`. The automatic sync is not
   an Agent request, so it writes no such record. Removed that wait; the pass now rests on the one
   Escalation naming `README.md` (plus no Ticket Tree path) and on `origin/staging` still holding the
   test commit, which is the observable "refused".
9. **Merge of the Setup PR.** A required check or review can refuse a plain merge. Added the
   `--admin` fallback (the operator is the repo owner) and `exit=` capture.
10. **Cleanup.** It reverted by hand and lost the SHAs. It now records `origin/main` and
    `origin/staging` before scenario 3, stops the court first, then force-pushes both refs back,
    deletes the two local branches and closes the escalation issue.

Tools the case needs: `wait_until.sh` (in the repo), `zsh`, `gh`, `git`, `tmux -L celestia`, `jq`,
`sed`/`awk`/`cut`, and the shell built-ins. All are on `factory-lab` per AGENTS §15 and the cases that
already passed there. No machine path is written; the GWT lines keep their two-space breaks; the code
blocks pass `zsh -n`.

Not fixed, because it is not a case defect: scenario 2's `s2-refusals.jsonl` can only catch a
Delivery Manager retry, not the automatic sync. The merge, the kept spec and the `done` are the
proof, and the file is a no-regression check.

## 6. Findings

1. **No product defect found.** Every AC has a test that goes red for the right reason.
2. **Accepted, not fixed:** on a mixed conflict the `CF609` message names every conflict path,
   Ticket Tree included (`sync_staging_handler.py:219`, via `_refuse_conflicts`). AC3 does not
   forbid it; `git.md:42` only says the message names the files.
3. **Host load:** the Acronis backup service at 70–73% CPU makes pytest take about 8 minutes instead
   of the builder's 7.2. Not a code finding.
4. **Report-only design drift stands** (E9-2): `modules.md:342` does not name `CF202`/`CF604` for
   `PushOwnBranchUseCase`; `shared-domain.md:134` has no `merge_keeping_ours`. No new drift: the
   `CF609` row at `error-codes.md:57` carries the new text, and `test_error_codes` proves it.

## 7. Verdict

**PASS.** Four gates green with real counts; four required mutants and one extra spot-check each went
red on the named test; every AC has a proving test at `6847385a`; the spec's Verification matches
these runs except for the duration; the UAT case is ready for the UAT Runner. UAT is NOT RUN.

## Round 2

Re-verified `a4710e9c` (code `bfcf249b`), base `c3955cc1`, after the builder closed
`triage-9-26-r1.md` (R1-1 to R1-9). No product file was edited this round; the only change is
`tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md`. `factory-lab` was not
started or stopped. Mutation copies: `$TMPDIR/celestia-verify-9-26-r2/{base,m_a…m_g}`, each from
`git archive a4710e9c`; the builder's tree was never patched.

### Gates at `a4710e9c`

| # | Command | Real output | Exit |
| --- | --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` | 0 |
| 2 | `ruff check` | `All checks passed!` | 0 |
| 3 | `pytest` (full command as AGENTS.md section 9) | `7195 passed in 438.27s (0:07:18)` | 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0`, `duration_ms 6329.2475` | 0 |

Gate log: `$TMPDIR/celestia-verify-9-26-r2-logs/pytest-gate.log`. The first launch wrote its log
inside the folder this round rebuilt and was stopped; the count above is the clean rerun.

### Mutants at `a4710e9c`

| # | Mutant | Copy | Command | Result |
| --- | --- | --- | --- | --- |
| a | Deleted the setup branch check (`push_own_branch_usecase.py:57-58`) | `m_a` | `pytest runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py -q` | `3 failed, 21 passed`; red: AC2 `test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file`, plus the no-record and `CF604` tests |
| b | `CF609` on a Ticket Tree-only conflict (`sync_staging_handler._merge_and_push`) | `m_b` | `pytest runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py -q` | `3 failed, 80 passed`; red: `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict`, `…when_the_only_conflict_is_a_non_ascii_ticket_tree_path`, `test_should_refuse_cf609_when_the_ticket_tree_merge_leaves_a_conflict` |
| c | One word of `ErrorCode.STAGING_CONFLICT` (`merge by hand` → `merge by hands`) | `m_c` | `pytest runtime/celestia/utils/test_error_codes.py -q` | `1 failed, 2 passed`; red: `test_should_match_every_row_of_the_design_when_codes_are_listed` |
| d | `setup_pr_offenders` returns `()` always | `m_d` | `pytest runtime/celestia/shared/domain/rules/test_protected_path.py runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py -q` | `3 failed, 198 passed`; red: `test_should_name_each_ticket_tree_path_when_setup_offenders_are_read` and both push refusal tests |
| e | `merge_keeping_ours` keeps `main`'s side (`checkout --ours` → `--theirs`) | `m_e` | `pytest runtime/celestia/shared/api/impl/test_git_cli_api.py -q` | `2 failed, 44 passed`; red: `test_should_merge_main_into_staging_when_pr_159_added_the_story_spec_staging_holds`, `test_should_keep_ours_for_the_named_paths_when_merge_keeping_ours_runs`. The delete/modify test now passes because R1-8 decides from `git ls-files -u`, not from `checkout --ours`; that is the intended change, and `test_should_not_delete_the_path_when_checkout_ours_fails` covers it |
| f | Restored `merge`/`_unmerged` to the non-`-z` split (`_unmerged` uses `git diff --name-only` + `splitlines()`) | `m_f` | `pytest runtime/celestia/shared/api/impl/test_git_cli_api.py runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py -q` | `4 failed, 125 passed`; red: `test_should_answer_the_raw_path_when_a_conflict_path_holds_a_non_ascii_name` and `test_should_merge_and_write_done_when_the_only_conflict_is_a_non_ascii_ticket_tree_path`, plus the two `CF999` tests that pin the `-z` argv |
| g | Removed the setup exception from `bmad-custom/bmad-build-auto.toml` steps 3–4 | `m_g` | `pytest runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py -q` | `7 failed, 35 passed`; red: all seven parametrized cases of `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read` |

Both new mutants kill a new test. (f) proves the non-ASCII path test reads the raw path; (g) proves the
template test reads the setup exception.

### AC map re-check at `a4710e9c` (rows the fix touched)

| AC | Proving test | File:line |
| --- | --- | --- |
| 1 | `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read` (7 wordings) | `runtime/celestia/shared/files/repositories/test_dev_skill_story_handoff.py:64` |
| 1 | `test_should_name_the_in_review_flip_when_the_dev_reads_the_setup_rule` (R1-6) | `…/test_dev_skill_story_handoff.py:75` |
| 1 | `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read` (7 wordings, the shipped template, R1-2) | `runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py:119` |
| 3 | `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict` | `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py:1459` |
| 3 | `test_should_merge_and_write_done_when_the_only_conflict_is_a_non_ascii_ticket_tree_path` (R1-1) | `…/test_sync_staging_handler.py:1492` |
| 3 | `test_should_refuse_cf609_when_the_ticket_tree_merge_leaves_a_conflict` (R1-3/R1-4) | `…/test_sync_staging_handler.py:1518` |
| 3 | `test_should_open_one_escalation_when_a_product_file_conflicts` `:154`; `…when_ticket_tree_and_product_files_both_conflict` `:172` | same file |
| 3 | `test_should_keep_ours_for_the_named_paths_when_merge_keeping_ours_runs` `:291`; `test_should_answer_the_raw_path_when_a_conflict_path_holds_a_non_ascii_name` `:338` (R1-1); `test_should_not_delete_the_path_when_checkout_ours_fails` `:350` (R1-8); `test_should_commit_the_merge_when_merge_keeping_ours_meets_no_conflict` `:381` (R1-7) | `runtime/celestia/shared/api/impl/test_git_cli_api.py` |
| 3 | `test_should_match_every_row_of_the_design_when_codes_are_listed` | `runtime/celestia/utils/test_error_codes.py:19` |
| 4 | `test_should_merge_main_into_staging_when_pr_159_added_the_story_spec_staging_holds` | `runtime/celestia/shared/api/impl/test_git_cli_api.py:273` |

AC 1's limit is the accepted one: the unit skill test plus the template test prove the instruction, and
the end-to-end proof is the RETRO-9-05 journey. No UAT scenario covers AC 1, and the case does not
pretend to.

### Spec `## Verification` at `a4710e9c`

| Spec line | Spec says | This round | Verdict |
| --- | --- | --- | --- |
| format | `1182 files already formatted` | same | matches |
| check | `All checks passed!` | same | matches |
| pytest | `7195 passed in 435.34s` | `7195 passed in 438.27s` | count matches; duration within 3s, host load |
| node | `37 pass`, `0 fail` | same | matches |
| SHA | `Gates at bfcf249b (round 2)` | Gates ran at the tree of `a4710e9c`; that commit changes only `report-9-26.md` and the Story spec | equivalent; the code SHA is correct |
| AC 1 limit | unit + template now, end-to-end in RETRO-9-05 | present and correct | matches |
| UAT | `NOT RUN` | still NOT RUN | accurate |

One nit, not an overstatement: the spec's `## UAT` section still says `NOT RUN until the build`; the
build is done, so that clause is stale. The `## Verification` line is correct.

### UAT case at `a4710e9c`

Verdict: ready, NOT RUN. Two edits:

1. The commit field now names `a4710e9c` / `bfcf249b` (was `6847385a` / `236256d4`).
2. The deployed-runtime precondition now also greps `_has_ours`, so a runtime that lacks the R1-8 fix
   fails the precondition instead of the case.

No command or check is now wrong. The case's `CF609` filter uses `does not merge`, which both the
product text and the new Ticket Tree-leftover text carry; scenario 3 still asserts the one Escalation
and the unmoved `staging`, not the message text. The merge subject, `done` subject, exit code `3`, run
folder `tests/uat/run/2026-12-08-04/` and tools are unchanged and still correct. `zsh -n` passes on
the code blocks; the GWT lines keep their two-space breaks.

### Round 2 verdict

**PASS.** Four gates green with real counts; all five round-1 mutants still kill their tests; the two
new mutants each kill the new non-ASCII test and the new template test; the AC 1/3/4 map is complete
at `a4710e9c`; the spec's Verification matches, with AC 1's limit recorded; the UAT case is ready.
UAT is NOT RUN.

## Round 3

Re-verified `13e989d8` (code `86553873`), base `c3955cc1`, after the builder closed
`triage-9-26-r2.md` (R2-1 to R2-10). No product file was edited this round. The only change is
`tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md`. `factory-lab` was not
started or stopped. Mutation copies: `$TMPDIR/celestia-verify-9-26-r3/{base,m_a…m_l}`, each from
`git archive 13e989d8`; the builder's tree was never patched.

### Gates at `13e989d8`

| # | Command | Real output | Exit |
| --- | --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` | 0 |
| 2 | `ruff check` | `All checks passed!` | 0 |
| 3 | `pytest` (full command as AGENTS.md section 9) | `7206 passed in 473.44s (0:07:53)` | 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0`, `duration_ms 7058.964125` | 0 |

Gate log: `$TMPDIR/celestia-verify-9-26-r3-logs/pytest-gate.log`.

### Mutants at `13e989d8`

The round-2 mutants were re-applied to the new head; the last five are the round-3 additions.

| # | Mutant | Copy | Command | Result |
| --- | --- | --- | --- | --- |
| a | Deleted the setup branch check in `push_own_branch_usecase.execute` | `m_a` | `pytest runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py -q` | `4 failed, 21 passed`; AC2 `test_should_refuse_cf202_naming_the_spec_…` and the recipe test red |
| b | `CF609` on a Ticket Tree-only conflict | `m_b` | `pytest runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py -q` | `2 failed, 81 passed`; AC3 real-repo and non-ASCII tests red |
| c | One word of `ErrorCode.STAGING_CONFLICT` | `m_c` | `pytest runtime/celestia/utils/test_error_codes.py -q` | `1 failed, 2 passed`; parity test red |
| d | `setup_pr_offenders` returns `()` | `m_d` | `pytest …/test_protected_path.py …/test_push_own_branch_usecase.py -q` | `4 failed, 198 passed`; rule and three push tests red |
| e | `checkout --ours` → `--theirs` | `m_e` | `pytest runtime/celestia/shared/api/impl/test_git_cli_api.py -q` | `3 failed, 48 passed`; PR #159, keep-ours and live-file tests red |
| f | `_unmerged` without `-z` | `m_f` | `pytest …/test_git_cli_api.py …/test_sync_staging_handler.py -q` | `6 failed, 128 passed`; non-ASCII conflict test and the handler non-ASCII test red, plus the `-z` argv pins |
| g | Removed the setup exception from `bmad-custom/bmad-build-auto.toml` | `m_g` | `pytest runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py -q` | `10 failed, 36 passed`; the setup wordings of the template test red |
| h | Commit subject names every `paths` entry instead of `kept` | `m_h` | `pytest …/test_git_cli_api.py -q` | `1 failed, 50 passed`; red: `test_should_name_only_the_kept_paths_when_a_named_path_is_not_unmerged` |
| i | Removed the `if path not in unmerged: continue` guard, so `git rm` acts on a named non-conflicting path | `m_i` | `pytest …/test_git_cli_api.py -q` | `2 failed, 49 passed`; red: `test_should_keep_a_live_file_when_a_named_path_is_not_unmerged` (and the subject test) |
| j | Template keys the exception on `story/` instead of `setup/` | `m_j` | `pytest …/test_bmad_build_auto_override.py -q` | `1 failed, 45 passed`; red: `…[`setup/` branch is the exception]` |
| k | Restored `git reset --soft origin/main` in the push refusal | `m_k` | `pytest …/test_push_own_branch_usecase.py -q` | `2 failed, 23 passed`; red: `test_should_name_a_safe_commit_drop_when_the_setup_push_is_refused` |
| l | `ls_tree` without `-z` | `m_l` | `pytest …/test_git_cli_api.py -q` | `1 failed, 50 passed`; red: `test_should_answer_the_raw_name_when_a_tree_holds_a_non_ascii_path` |

Each of the five round-3 mutants kills exactly the test the triage named. (h) isolates the subject
claim, (i) the live-file deletion, (j) the branch key, (k) the recipe, (l) the tree read.

### The `test_sync_board_handler` flake

Builder: one failure of
`runtime/celestia/modules/publishing/commands/handlers/test_sync_board_handler.py::test_should_tell_the_issue_of_3_1_from_the_issue_of_3_10_when_both_are_stories`
in an intermediate full run, then pass alone and in two later full runs.

Commands and counts in `$TMPDIR/celestia-verify-9-26-r3/base`:

```
for i in $(seq 1 10); do pytest <that one test> -q; done      # 10 runs: 1 passed each (1.01–1.76s)
for i in $(seq 1 5);  do pytest <the whole file> -q; done     # 5 runs: 31 passed each (28.94–52.74s)
```

15 runs, 0 failures. The round-3 full gate (7206 passed) also passed. Verdict: not reproducible at
`13e989d8`; no flake is reported as a medium. The single builder failure happened in an intermediate
run during the round-2 edit window, and nothing at head reproduces it.

### AC map re-check at `13e989d8` (AC 1, AC 3, AC 4)

| AC | Proving test | File:line |
| --- | --- | --- |
| 1 | `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read` (7 wordings) | `runtime/celestia/shared/files/repositories/test_dev_skill_story_handoff.py:64` |
| 1 | `test_should_name_the_in_review_flip_when_the_dev_reads_the_setup_rule` | `…/test_dev_skill_story_handoff.py:75` |
| 1 | `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read` (10 wordings, now incl. the branch key, the `"$(cat` form and the 20000 cap) | `runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py:122` |
| 1 | `test_should_key_the_setup_exception_on_the_branch_when_the_hand_off_is_read` (R2-2) | `…/test_bmad_build_auto_override.py:133` |
| 3 | `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict` | `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py:1459` |
| 3 | `test_should_merge_and_write_done_when_the_only_conflict_is_a_non_ascii_ticket_tree_path` | `…/test_sync_staging_handler.py:1492` |
| 3 | `test_should_refuse_cf609_when_the_ticket_tree_merge_leaves_a_conflict` (R2-8) | `…/test_sync_staging_handler.py:1518` |
| 3 | `test_should_open_one_escalation_when_a_product_file_conflicts` `:154`; `…ticket_tree_and_product_files_both_conflict` `:172` (asserts the product-only `CF609` and "stays staging's") | same file |
| 3 | `test_should_keep_ours_for_the_named_paths_when_merge_keeping_ours_runs` `:291`; `test_should_keep_a_live_file_when_a_named_path_is_not_unmerged` `:338` (R2-1); `test_should_name_only_the_kept_paths_when_a_named_path_is_not_unmerged` `:352` (R2-1); `test_should_answer_the_raw_path_when_a_conflict_path_holds_a_non_ascii_name` `:366`; `test_should_not_delete_the_path_when_checkout_ours_fails` `:378`; `test_should_raise_cf999_when_the_delete_cannot_be_staged` `:409` (R2-10); `test_should_return_the_path_left_unmerged_when_only_one_named_path_is_resolved` `:434` (R2-8); `test_should_commit_the_merge_when_merge_keeping_ours_meets_no_conflict` `:455` | `runtime/celestia/shared/api/impl/test_git_cli_api.py` |
| 3 | `test_should_match_every_row_of_the_design_when_codes_are_listed` | `runtime/celestia/utils/test_error_codes.py:19` |
| 4 | `test_should_merge_main_into_staging_when_pr_159_added_the_story_spec_staging_holds` | `runtime/celestia/shared/api/impl/test_git_cli_api.py:273` |

AC 1's accepted limit stands: the unit skill test and the template tests prove the instruction; the
end-to-end proof is the RETRO-9-05 journey.

### Spec `## Verification` at `13e989d8`

| Spec line | Spec says | This round | Verdict |
| --- | --- | --- | --- |
| format | `1182 files already formatted` | same | matches |
| check | `All checks passed!` | same | matches |
| pytest | `7206 passed in 445.15s` | `7206 passed in 473.44s` | count matches; duration differs by 28s, host load |
| node | `37 pass`, `0 fail` | same | matches |
| SHA | `Gates at 86553873 (round 3)` | Gates ran at the tree of `13e989d8`; that commit changes only `report-9-26.md` and the Story spec | equivalent; the code SHA is correct |
| R2-6 recipe | the deviation is recorded and the Implementation Notes quote is updated to `HEAD~1` / `rebase -i` | both present | matches |
| non-UTF-8 note | a non-UTF-8 conflict path is outside the Ticket Tree rules and is not matched; accepted | present | matches |
| AC 1 limit | unit + template now, end-to-end in RETRO-9-05 | present | matches |
| UAT | `NOT RUN` | still NOT RUN | accurate |

Same nit as round 2, not an overstatement: the `## UAT` section still says `NOT RUN until the build`.

### UAT case at `13e989d8`

Verdict: ready, NOT RUN. Three edits:

1. The commit field now names `13e989d8` / `86553873` and the refusal remedy the runtime must carry.
2. A precondition now greps the deployed `push_own_branch_usecase.py` for `git reset --soft HEAD~1`, so a
   runtime without the R2-6 fix fails the precondition.
3. Scenario 1's pass required the words "Drop that commit", which the new `CF202` no longer says. It now
   requires "Drop the commit that adds it" and `git reset --soft HEAD~1`.

No other command or check went stale. The `CF609` filter `does not merge` still matches both the
product and the mixed text; the merge subject, `done` subject, exit code `3`, run folder
`tests/uat/run/2026-12-08-04/` and tools are unchanged. `zsh -n` passes on the code blocks; the GWT
lines keep their two-space breaks.

### Round 3 verdict

**PASS.** Four gates green with real counts; all seven carried mutants still kill their tests; the five
new mutants each kill the named test; the flake does not reproduce (15 runs, 0 failures); the AC 1/3/4
map is complete at `13e989d8`; the spec's Verification matches, with the R2-6 deviation and the
non-UTF-8 note recorded; the UAT case is ready. UAT is NOT RUN.

## Final batch

Re-verified `47ee2f32` (code `27cf0c6b`), base `c3955cc1`, after a fresh builder closed
`triage-9-26-r3.md` (R3-1 to R3-8). No product file was edited. This round changed two artifacts:
`tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md` (my case) and the Story spec's
`## Verification` SHA line (the task asked for it). `factory-lab` was not started or stopped. Mutation
copies: `$TMPDIR/celestia-verify-9-26-final/{base,m_a…m_e}`, each from `git archive 47ee2f32`; the
builder's tree was never patched.

### Gates at `47ee2f32`

| # | Command | Real output | Exit |
| --- | --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` | 0 |
| 2 | `ruff check` | `All checks passed!` | 0 |
| 3 | `pytest` (full command as AGENTS.md section 9) | `7214 passed in 462.32s (0:07:42)` | 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0`, `duration_ms 6643.392542` | 0 |

Gate log: `$TMPDIR/celestia-verify-9-26-final-logs/pytest-gate.log`.

### Mutants at `47ee2f32`

| # | Mutant | Copy | Command | Result |
| --- | --- | --- | --- | --- |
| a | Restored `git reset --soft HEAD~1` / `git rebase -i` in the push refusal | `m_a` | `pytest runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py -q` | `2 failed, 24 passed`; red: `test_should_name_a_safe_commit_drop_when_the_setup_push_is_refused`, `test_should_let_the_push_pass_when_the_printed_recipe_drops_a_middle_spec_commit` |
| b | Dropped the "untracked in `HEAD`" half of the template key | `m_b` | `pytest runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py -q` | `1 failed, 48 passed`; red: `test_should_key_the_setup_exception_on_the_branch_or_an_untracked_spec_when_the_hand_off_is_read` |
| c | Removed the no-op-commit guard (`_staged`/`_merging`) | `m_c` | `pytest runtime/celestia/shared/api/impl/test_git_cli_api.py -q` | `1 failed, 52 passed`; red: `test_should_commit_nothing_when_merge_keeping_ours_finds_the_ref_already_merged` |
| d | Removed the dedupe (`dict.fromkeys(paths)` → `paths`) | `m_d` | `pytest runtime/celestia/shared/api/impl/test_git_cli_api.py -q` | `1 failed, 52 passed`; red: `test_should_keep_the_path_when_a_name_repeats_in_the_named_paths` |
| e | Heredoc back to `--text "<the notes>"` in the skill and the template | `m_e` | `pytest …/test_dev_skill_story_handoff.py …/test_bmad_build_auto_override.py -q` | `5 failed, 66 passed`; red: three skill wordings (`$(cat`, `$(cat <<'EOF'`, `EOF)`) and two template wordings (`$(cat <<'EOF'`, `EOF)`) |

Each mutant kills the test the triage names.

### The printed recipe, run literally (AC 2)

The builder's real-repo test
`test_should_let_the_push_pass_when_the_printed_recipe_drops_a_middle_spec_commit`
(`test_push_own_branch_usecase.py:354`) passed alone in `$TMPDIR/celestia-verify-9-26-final/base`:
`1 passed in 1.45s`.

An independent replay (`$TMPDIR/celestia-verify-9-26-final/recipe_check.py`) built the same real
repository, triggered the refusal, extracted the printed recipe, ran it with `bash` in that worktree,
and pushed again. Output:

```
refusal: … Drop the commit that adds it: `git rebase --onto origin/main $(git log --format=%H -1
origin/main..HEAD -- .ai-aftifacts/specs/spec-todo-cli/stories/setup-gitignore-python-and-task-file.md)
$(git rev-parse --abbrev-ref HEAD)`. …
recipe:  git rebase --onto origin/main $(git log …) $(git rev-parse --abbrev-ref HEAD)
rebase exit: 0  stderr: Successfully rebased and updated refs/heads/setup/…
main..HEAD: .gitignore
spec in HEAD: False
second push: setup/gitignore-python-and-task-file 73f9b12b0001d2a3fa4388a86bd460c03bc1cb22
remote: 73f9b12b0001d2a3fa4388a86bd460c03bc1cb22 refs/heads/setup/gitignore-python-and-task-file
```

The recipe is non-interactive, drops the middle spec commit, leaves `main..HEAD` with `.gitignore`
alone, and the second push succeeds with the remote at the new head. Confirmed.

### Spec `## Verification` at `47ee2f32`

| Spec line | Spec said | This round | Action |
| --- | --- | --- | --- |
| SHA | `Gates at 27cf0c6b (final batch)` | Head is `47ee2f32`; its code is `27cf0c6b`; `47ee2f32` changes only `report-9-26.md` and the spec | updated the line to `Gates at 47ee2f32 (code 27cf0c6b, final batch)` |
| format | `1182 files already formatted` | same | no change |
| check | `All checks passed!` | same | no change |
| pytest | `7214 passed in 442.24s` | `7214 passed in 462.32s` | count matches; the duration is the builder's run under different load, not stale |
| node | `37 pass`, `0 fail` | same | no change |
| recipe note | one `rebase --onto` recipe, old forms absent, real-repo test named | test present and passing; replay above | matches |
| AC 1 limit | unit + template now, end-to-end in RETRO-9-05 | present | matches |
| CF609 note | the leftover Ticket Tree message stays distinct | present; handler test pins both | matches |
| non-UTF-8 | accepted and noted | present | matches |

The spec's `## Verification` now names the reviewed head. No count was stale.

### UAT case at `47ee2f32`

Verdict: ready, NOT RUN. The case grepped the old `git reset --soft HEAD~1`. Changes:

1. Commit field now names `47ee2f32` / `27cf0c6b` and the `git rebase --onto origin/main` remedy.
2. The deployed-runtime precondition now greps for `git rebase --onto origin/main` (it would have failed
   against the new runtime with the old `HEAD~1` grep).
3. The operator line no longer tells the Dev to use `git reset --soft HEAD~1`; it says to undo the commit
   as the refusal tells it, which exercises the printed recipe.
4. Scenario 1's pass now requires `git rebase --onto origin/main`, not `git reset --soft HEAD~1`.

Re-checked: the run folder is `tests/uat/run/2026-12-08-04/`, `RUN_DIR` defaults to it; the exit code is
still captured as `push exit code 3`; the tools are the same (`wait_until.sh`, `zsh`, `gh`, `git`,
`tmux -L celestia`, `jq`, `sed`/`awk`/`cut`). `zsh -n` passes; the GWT lines keep their two-space
breaks; no machine path is written. Not run; the leader dispatches the UAT Runner.

### Final batch verdict

**PASS.** Four gates green with real counts; the five mutants each kill the named test; the printed
recipe, run literally, drops the middle spec commit and lets the second push pass; the spec's
`## Verification` now names `47ee2f32` with the matching count; the UAT case is updated and ready.
UAT is NOT RUN.

## Final triage

Re-verified `f6447c43` (code `dd495c3d`), base `c3955cc1`, after the builder closed
`triage-9-26-final.md` (F1–F8). No product file was edited. This round changed only
`tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md`. `factory-lab` was not started
or stopped. Mutation copies: `$TMPDIR/celestia-verify-9-26-triage/{base,m_a…m_e}`, each from
`git archive f6447c43`; the builder's tree was never patched.

### Gates at `f6447c43`

| # | Command | Real output | Exit |
| --- | --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` | 0 |
| 2 | `ruff check` | `All checks passed!` | 0 |
| 3 | `pytest` (full command as AGENTS.md section 9) | `7222 passed in 446.98s (0:07:26)` | 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0`, `duration_ms 5512.340667` | 0 |

Gate log: `$TMPDIR/celestia-verify-9-26-triage-logs/pytest-gate.log`.

### Mutants at `f6447c43`

| # | Mutant | Copy | Command | Result |
| --- | --- | --- | --- | --- |
| a | Restored the `rebase --onto` recipe in the refusal | `m_a` | `pytest runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py -q` | `6 failed, 23 passed`; red: `test_should_name_the_index_removal_when_the_setup_push_is_refused` and all four ids of `…clear_every_offender…` |
| b | Left the paths unquoted in the command (`" ".join(offenders)`) | `m_b` | same file | `2 failed, 27 passed`; red: `…clear_every_offender…[path-with-space]` and the message test |
| c | Named only `offenders[0]` in the command | `m_c` | same file | `1 failed, 28 passed`; red: `…clear_every_offender…[two-offenders]` |
| d | Restored the heredoc `--text "$(cat <<'EOF' …)"` in the skill and the template | `m_d` | `pytest …/test_dev_skill_story_handoff.py …/test_bmad_build_auto_override.py -q` | `5 failed, 71 passed`; red: the skill sed wording, the skill no-heredoc test, the skill data test, the template sed wording, the template no-heredoc test |
| e | Restored "takes `main`'s product change" in the Escalation context | `m_e` | `pytest …/test_sync_staging_handler.py -q` | `1 failed, 82 passed`; red: `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict` |

Each mutant kills the test the triage names.

### The four recipe shapes, run from the message

The builder's parametrized test passed. An independent script
(`$TMPDIR/celestia-verify-9-26-triage/recipe_shapes.py`) built each real repository, triggered the
refusal, extracted `git rm --cached -- …` from the `FactoryError` message, ran it with `bash`, and
checked my own criteria.

| Shape | Rebased command exit | Product commits kept | Spec on disk / untracked | `main..HEAD` | Ticket Tree path | Second push | Remote at head |
| --- | --- | --- | --- | --- | --- | --- | --- |
| spec-first | 0 | all | yes / yes | `.gitignore` | none | yes | yes |
| spec-last | 0 | all | yes / yes | `config/stack.toml` | none | yes | yes |
| two-offenders | 0 | all | yes / yes | `.gitignore` | none | yes | yes |
| path-with-space | 0 | all | yes / yes | `.gitignore`, `config/stack.toml` | none | yes | yes |

`VERDICT: PASS` for the four shapes. The space path survives because each path is quoted; the
two-offender shape clears both in one run; no history is rewritten.

### Spec `## Verification` at `f6447c43`

| Spec line | Spec says | This round | Verdict |
| --- | --- | --- | --- |
| SHA | `Gates at dd495c3d (final triage)` | Head is `f6447c43`; its code is `dd495c3d`; `f6447c43` changes only `report-9-26.md` and the spec | equivalent: the gate statement is true for the reviewed tree |
| format | `1182 files already formatted` | same | matches |
| check | `All checks passed!` | same | matches |
| pytest | `7222 passed in 444.22s` | `7222 passed in 446.98s` | count matches; duration within the host-load band |
| node | `37 pass`, `0 fail` | same | matches |
| AC 2 deviation | one `git rm --cached -- "<path>"` command, no history rewrite, every offender quoted, four shapes | message and tests match; four shapes replayed | matches |
| notes form | `--text "$(sed -n '/^## Implementation Notes/,$p' "<spec path>")"`, file as data | present in skill and template, pinned | matches |
| AC 1 limit, CF609, no-op commit, dedupe, non-UTF-8 | present | present | matches |

No stale count or SHA. The spec's AC 2 deviation note describes the message this round printed.

### UAT case at `f6447c43`

Verdict: ready, NOT RUN. The case grepped the old `git rebase --onto` recipe and extracted the refusal
with a quote-cutting regex. Changes:

1. Commit field now names `f6447c43` / `dd495c3d` and the `git rm --cached --` remedy.
2. The precondition greps the deployed refusal for `git rm --cached --`.
3. The operator line tells the Dev to remove the files as the refusal tells it, with no history
   rewrite and the spec left on disk.
4. Scenario 1's pass requires "Drop them from the branch without a history rewrite", `git rm --cached --`
   and "The files stay on disk and uncommitted".
5. The refusal is read with `jq -r '.. | strings | select(test("CF202"))'` instead of
   `grep -o '[^"]*CF202[^"]*'`: the message now holds double quotes around each path, which the old
   regex cut before the command.

Re-checked: run folder `tests/uat/run/2026-12-08-04/` (the `RUN_DIR` default), exit code captured as
`push exit code 3`, tools unchanged (`wait_until.sh`, `zsh`, `gh`, `git`, `tmux -L celestia`, `jq`,
`sed`/`awk`/`cut`). `zsh -n` passes; the GWT lines keep their two-space breaks; no machine path is
written. Not run; the leader dispatches the UAT Runner.

### Final triage verdict

**PASS.** Four gates green with real counts; the five mutants each kill the named test; the four recipe
shapes keep every product commit, keep the spec on disk and untracked, leave no Ticket Tree path in
`main..HEAD`, and let the second push succeed; the spec's Verification matches with the AC 2 deviation
recorded; the UAT case is updated and ready. UAT is NOT RUN.

## Remedy by status

Re-verified `9033ef53` (code `65ae70c6`), base `c3955cc1`. No product file was edited. This round changed
only `tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md`. `factory-lab` was not
started or stopped. Mutation copies: `$TMPDIR/celestia-verify-9-26-status/{base,m_a…m_d}`, each from
`git archive 9033ef53`; the builder's tree was never patched.

### Gates at `9033ef53`

| # | Command | Real output | Exit |
| --- | --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` | 0 |
| 2 | `ruff check` | `All checks passed!` | 0 |
| 3 | `pytest` (full command as AGENTS.md section 9) | `7231 passed in 443.29s (0:07:23)` | 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0`, `duration_ms 5770.263083` | 0 |

Gate log: `$TMPDIR/celestia-verify-9-26-status-logs/pytest-gate.log`.

### Mutants at `9033ef53`

| # | Mutant | Copy | Command | Result |
| --- | --- | --- | --- | --- |
| a | Dropped the modified/deleted/renamed branch (only `git rm --cached`) | `m_a` | `pytest runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py -q` | `3 failed, 31 passed`; red: `…clear_every_offender…[spec-modified]`, `[spec-deleted]`, `[spec-renamed]` |
| b | Removed `shlex.quote` (`" ".join(paths)`) | `m_b` | same file | `3 failed, 31 passed`; red: `[path-with-space]`, `[path-with-dollar]`, `[path-with-backtick]` |
| c | Restored `sed -n '/^## Implementation Notes/,$p'` in the skill and the template | `m_c` | `pytest …/test_dev_skill_story_handoff.py …/test_bmad_build_auto_override.py -q` | `5 failed, 75 passed`; red: `…read_the_notes_as_data_and_stop_at_the_next_heading…`, the awk wordings in both files, and both no-heredoc tests |
| d | Removed the "write one short note" fallback from the skill and the template | `m_d` | same files | `2 failed, 78 passed`; red: the `[write one short note from the build plan and say the spec had none]` wording in each file |

Each mutant kills the test the task named.

### The nine shapes, commands taken from the message

The builder's parametrized test passed. An independent script
(`$TMPDIR/celestia-verify-9-26-status/status_shapes.py`) built each real repository, triggered the
refusal, extracted every `git ` command from the `FactoryError` message, ran them in order with `bash`,
and checked my own criteria.

| Shape | Command exits | Product commits | Spec/notes on disk | `main..HEAD` | Ticket Tree path | Second push |
| --- | --- | --- | --- | --- | --- | --- |
| added-first | 0, 0 | all | kept | `.gitignore` | none | yes |
| added-last | 0, 0 | all | kept | `config/stack.toml` | none | yes |
| two offenders | 0, 0 | all | both kept | `.gitignore` | none | yes |
| path with a space | 0, 0 | all | kept | `.gitignore`, `config/stack.toml` | none | yes |
| modified spec | 0, 0 | all | kept (branch notes) | `.gitignore` | none | yes |
| deleted spec | 0, 0 | all | deleted by design, index takes `main`'s | `.gitignore` | none | yes |
| renamed spec | 0, 0, 0 | all | new name kept | `.gitignore` | none | yes |
| `$HOME` path | 0, 0 | all | literal `spec-$HOME.md` kept | `.gitignore`, `config/stack.toml` | none | yes |
| backtick path | 0, 0 | all | literal ``spec-`id`.md`` kept | `.gitignore`, `config/stack.toml` | none | yes |

`VERDICT: PASS` for the nine shapes. Each remote was at the new head after the second push.

### Spec `## Verification` at `9033ef53`

| Spec line | Spec says | This round | Verdict |
| --- | --- | --- | --- |
| SHA | `Gates at 65ae70c6 (remedy by status)` | Head is `9033ef53`; its code is `65ae70c6`; `9033ef53` changes only `report-9-26.md` and the spec | equivalent: the gate statement is true for the reviewed tree |
| format | `1182 files already formatted` | same | matches |
| check | `All checks passed!` | same | matches |
| pytest | `7231 passed in 442.29s` | `7231 passed in 443.29s` | count matches; duration within 1s |
| node | `37 pass`, `0 fail` | same | matches |
| AC 2 deviation | index removal instead of a history rewrite; `git rm --cached` for an added path, `git restore --source=origin/main --staged` otherwise; every path `shlex.quote`d | message and tests match; nine shapes replayed | matches |
| notes form | the `awk` range stops at the next `## ` heading; a spec with no heading gets one short note | present and pinned | matches |
| AC 1 limit, CF609, no-op commit, dedupe, non-UTF-8 | present | present | matches |

No stale count or SHA. The AC 2 deviation describes the message this round prints.

### UAT case at `9033ef53`

Verdict: ready, NOT RUN. Changes:

1. Commit field now names `9033ef53` / `65ae70c6` and the per-status remedy.
2. The precondition greps the deployed refusal for `git restore --source=origin/main --staged`.
3. The operator line says the answer prints one command per path status.
4. Scenario 1's pass requires "Drop them from the branch without a history rewrite" and
   `git rm --cached -- "<path>"` (the scenario's spec is an added path; a modified or deleted one would
   take `git restore --source=origin/main --staged`).

Re-checked: run folder `tests/uat/run/2026-12-08-04/` (the `RUN_DIR` default), exit code captured as
`push exit code 3`, tools unchanged (`wait_until.sh`, `zsh`, `gh`, `git`, `tmux -L celestia`, `jq`,
`sed`/`awk`/`cut`). The refusal is read with `jq -r '.. | strings | select(test("CF202"))'`, so the
quoted paths survive. `zsh -n` passes; the GWT lines keep their two-space breaks; no machine path is
written. Not run; the leader dispatches the UAT Runner.

### Remedy-by-status verdict

**PASS.** Four gates green with real counts; the four mutants each kill the named test; the nine shapes
all exit 0, keep every product commit, keep the spec or its notes as designed, leave no Ticket Tree path
in `main..HEAD`, and let the second push succeed; the spec's Verification matches with the index-removal
and per-status deviations recorded; the UAT case is updated and ready. UAT is NOT RUN.

## No printed recipe

Re-verified `699f48b9` (code `c58c8938`), base `c3955cc1`, after decision E9-5 removed the printed
recipe. No product file was edited. This round changed only
`tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md`. `factory-lab` was not started
or stopped. Mutation copies: `$TMPDIR/celestia-verify-9-26-norecipe/{base,m_a…m_d}`, each from
`git archive 699f48b9`; the builder's tree was never patched.

### Gates at `699f48b9`

| # | Command | Real output | Exit |
| --- | --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` | 0 |
| 2 | `ruff check` | `All checks passed!` | 0 |
| 3 | `pytest` (full command as AGENTS.md section 9) | `7222 passed in 442.80s (0:07:22)` | 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` | 0 |

Gate log: `$TMPDIR/celestia-verify-9-26-norecipe-logs/pytest-gate.log`.

### Mutants at `699f48b9`

| # | Mutant | Copy | Command | Result |
| --- | --- | --- | --- | --- |
| a | Dropped "Drop that commit" from the message (`Drop it from the branch`) | `m_a` | `pytest runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py -q` | `2 failed, 23 passed`; red: `test_should_refuse_cf202_naming_the_spec_…`, `test_should_name_every_offender_and_print_no_command_…` |
| b | Added a `git log` sentence to the message | `m_b` | same file | `1 failed, 24 passed`; red: `test_should_name_every_offender_and_print_no_command_…` (the `"git " not in message` assertion) |
| c | Named only `offenders[:1]` | `m_c` | same file | `1 failed, 24 passed`; red: `test_should_name_every_offender_and_print_no_command_…` |
| d | Removed the `CF604` no-`origin/main` branch | `m_d` | same file | `1 failed, 24 passed`; red: `test_should_refuse_cf604_when_the_setup_branch_has_no_origin_main` |

Each mutant kills the test the task named.

### Spec `## Verification` at `699f48b9`

| Spec line | Spec says | This round | Verdict |
| --- | --- | --- | --- |
| SHA | `Gates at c58c8938 (no printed recipe)` | Head is `699f48b9`; its code is `c58c8938`; `699f48b9` changes only `report-9-26.md` and the spec | equivalent: the gate statement is true for the reviewed tree |
| format | `1182 files already formatted` | same | matches |
| check | `All checks passed!` | same | matches |
| pytest | `7222 passed in 437.97s` | `7222 passed in 442.80s` | count matches; duration within the host-load band |
| node | `37 pass`, `0 fail` | same | matches |
| E9-5 deviation | AC 2 asks only for the file name and "drop that commit"; the refusal prints no command and names every offender | message and tests match; no `git ` and no `origin/main` in it | matches |
| AC 1 limit, notes form, CF609, no-op commit, dedupe, non-UTF-8 | present | present | matches |

No stale count or SHA. The E9-5 deviation is recorded and the spec quotes the message.

### UAT case at `699f48b9`

Verdict: ready, NOT RUN. Scenario 1 was rewritten for the no-command message:

1. Commit field now names `699f48b9` / `c58c8938`.
2. The precondition greps the deployed refusal for `without rewriting history` and
   `stay on disk and uncommitted`; the per-status remedy grep is gone.
3. The operator line asks the Dev to drop the commit by its own choice, without rewriting history, keep
   the spec on disk, and push again.
4. Scenario 1's pass requires `CF202`, the spec path, "Drop that commit", "without rewriting history"
   and "stay on disk and uncommitted"; exit `3`; the remote unmoved; no `branch.pushed`.
5. A second step waits for the retry's `branch.pushed`, fetches, and requires the pushed tree
   (`git ls-tree -r --name-only origin/$BRANCH`) to hold no `.ai-aftifacts/` line, with the spec file
   still on disk.

Re-checked: run folder `tests/uat/run/2026-12-08-04/` (the `RUN_DIR` default), the refusal is read with
`jq -r '.. | strings | select(test("CF202"))'`, exit code captured as `push exit code 3`, tools unchanged
(`wait_until.sh`, `zsh`, `gh`, `git`, `tmux -L celestia`, `jq`, `sed`/`awk`/`cut`). `zsh -n` passes; the
GWT lines keep their two-space breaks; no machine path is written. Not run; the leader dispatches the UAT
Runner.

### Low finding, not fixed

The message is built with "are Ticket Tree files", so a single offender reads
`"<path> are Ticket Tree files"` — wrong number. AC 2 asks only that the message names the file, and
the exact-text test covers the two-offender shape, so this is cosmetic. It is reported, not edited: a
product edit is outside this round's boundary.

### No-printed-recipe verdict

**PASS.** Four gates green with real counts; the four mutants each kill the named test; the message names
every offender, states the worktree result, prints no command, and a missing `origin/main` still answers
`CF604`; the spec's Verification matches with the E9-5 deviation recorded; the UAT case is rewritten and
ready. UAT is NOT RUN.

## Last gate

Confirmed `d57c3452` (code `b818d2da`, the singular/plural refusal fix), base `c3955cc1`. No product
file was edited. The shared checkout moved to `story/9-27-…` at `c3955cc1` while the first gate run was
in flight, so that run was killed and discarded; every gate below ran in the exported copy
`$TMPDIR/celestia-verify-9-26-last/base` from `git archive d57c3452`.

| # | Command | Real output | Exit |
| --- | --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` | 0 |
| 2 | `ruff check` | `All checks passed!` | 0 |
| 3 | `pytest` | `7222 passed in 539.12s (0:08:59)` | 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` | 0 |

The count matches the spec (`7222`); the duration is longer because the host was loaded during the run.

Mutant: the single-offender message was made plural (`$TMPDIR/celestia-verify-9-26-last/m_p`). The push
test file gave `1 failed, 24 passed`; red:
`test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file`
(the exact singular-text assertion). The plural text is unchanged by that test.

Spec `## Verification` at `d57c3452`: it cites `b818d2da` (the code commit; the head is docs-only over
it), count `7222`, and both message forms are recorded. Matches.

UAT case: the finalised pass at `1dff98af` required `"stay on disk and uncommitted"`, which does **not**
hold for the singular message (`"the file stays on disk and uncommitted"`). Fixed in the branch worktree
`$TMPDIR/celestia-verify-9-26-last/wt` (on `story/9-26-a-setup-pr-carries-product-files-only`): the pass
phrase is now `"on disk and uncommitted"`, which both forms carry, and the commit field is `d57c3452` /
`b818d2da`. The change is uncommitted there because the shared checkout is on `story/9-27-…`; the leader
commits it on the 9.26 branch. No other case command changed; the run folder, `jq` reads, tools and exit
capture stand.

**PASS**, with the case fix left for the leader to commit.
