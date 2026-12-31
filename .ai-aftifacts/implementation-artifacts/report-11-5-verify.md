# Story 11.5 verification

## Verdict

**PASS.** Verified commit `45c4ef6e` on `feat/11-5-work-of-the-same-kind-shares-one-pr`, base `db6aee5b`. No product defect and no skill text defect found. Nothing committed, merged or pushed. No GitHub call.

- All gates are green.
- Each requested fault makes at least one test red.
- Each of the nine criteria has a test and a VM case.
- Ten VM cases pass. `TC-11.5-03` needed three runs, because the setup of the case was wrong two times. No Agent made a wrong choice.
- Two small findings about tests. They do not block.

## Findings

| # | Severity | Finding |
| --- | --- | --- |
| 1 | low | No test guards the call of `same_but_hashes` in `_push` of `modules/delivery/usecases/refresh_refs_usecase.py`. With the call deleted, all 857 tests pass. The call is not reachable today: `with_new_hashes` replaces only strings of 64 hex characters. The next guard, the compare of the parsed plan, is tested. |
| 2 | nit | `shared/files/repositories/test_po_skill_setup_stories.py:93` is named `test_should_state_one_setup_story_per_failed_check_when_the_po_reads_the_setup_section`. Criterion 9 says the opposite: one setup Story for all. The check in the test is correct; only the name is old. |

## Gates

| Check | Command | Result |
| --- | --- | --- |
| Format | `ruff format --check` | 1257 files, clean |
| Lint | `ruff check` | passed |
| Installer | `node --test "installer/**/test_*.mjs"` | 124 passed, 0 failed |
| Python | `par4.sh <worktree> <outdir>` | `TOTAL passed 9465`, 0 failed; each part exit 0 |
| `render_records.py`, `render_api.py` | from `designs/`, two times each | 44 kinds, 52 methods; no file changed |
| `check_api.py` | from `designs/` | 52 methods, 319 negative cases, 0 problems |
| `check_records_negative.py` | from `designs/` | 497 cases, 0 wrongly accepted |
| `check_data.py` | from `designs/` | 13 examples, 69 negative cases, 0 problems |
| `check_gh.py` | from `designs/` | 51 commands, 0 problems |
| `check_settings.py` | from `designs/` | 2 files, 0 problems |
| `check_hooks_negative.py` | from `designs/` | 14 cases, 0 wrongly accepted |
| `check_states.py` | from `designs/` | exit 0, no difference |
| `render_c4.py`, `render_pipeline.py`, `xmllint` | in an exported copy | 0 problems, no file changed |
| `plantuml` | in an exported copy | 8 diagrams, 0 failed |
| `validate_json.py` | in an exported copy, 4 folders | 3 folders `BAD 0`; `05-claude-code-integration` `BAD 1` (`hook-io.examples.json[13]`). The base `db6aee5b` gives the same line and this Story does not change that folder |

## Falsification

One exported copy of the commit for each fault. The run in each copy held the 29 changed test files (857 tests). Faults `b` and `m` also ran 38 tests of `test_execute_request_usecase.py`. The copy with no fault: all passed.

Short names, under `runtime/celestia/`: `PW` = `modules/publishing/usecases/test_publish_wiki_usecase.py`, `PH` = `modules/publishing/commands/handlers/test_publish_wiki_handler.py`, `PC` = `modules/publishing/test_publishing_controller.py`, `ER` = `modules/delivery/usecases/test_execute_request_usecase.py`, `OP` = `modules/github_writes/usecases/test_open_pr_usecase.py`, `OL` = `shared/domain/rules/test_open_pr_limit.py`, `MP` = `modules/delivery/usecases/test_merge_proposal_usecase.py`, `RR` = `modules/delivery/usecases/test_reconcile_runs_usecase.py`, `RF` = `modules/delivery/usecases/test_refresh_refs_usecase.py`, `BR` = `shared/domain/rules/test_blueprint_refs.py`, `SM` = `shared/domain/rules/test_staging_move.py`, `DR` = `modules/knowledge/usecases/test_announce_daily_review_usecase.py`, `CI` = `shared/domain/rules/test_change_issue.py`.

| Fault | Red | Test |
| --- | --- | --- |
| a. no day gate of the Wiki | 3 | `PW:111`; `PH` `test_should_open_no_second_wiki_pr_that_day_when_the_first_one_left_no_merged_save` (2 rows) |
| b1. a merged Retro PR publishes | 1 | `ER:7022` |
| b2. a repeat for a merged Retro PR publishes | 1 | `ER:7035` |
| c1. no state commit after a failed publish | 2 | `PC` `test_should_commit_state_and_raise_the_failure_when_a_loop_step_fails[publish_error]`, `test_should_log_both_and_raise_the_first_when_publish_and_board_sync_fail` |
| c2. no state commit after a failed board sync | 2 | the same tests, row `[sync_error]` |
| d. no Plan PR limit | 4 | `OP:1310`, `OP:1578` (2 rows), `OP:1619` |
| e. the Blueprint limit ignores the Role | 1 | `OP:1523` `[case1]` |
| f1. it ignores the review (use case) | 1 | `OP:1523` `[case2]` |
| f2. it ignores the review (rule) | 2 | `OP:1523` `[case2]`, `OL:155` |
| g1. no merged-branch check | 3 | `OP:1407` (3 rows) |
| g2. no answer to a repeat of the same request | 2 | `OP` `test_should_answer_the_merged_pr_when_the_request_that_opened_it_is_repeated`, `test_should_answer_the_merged_plan_pr_when_origin_deleted_its_branch` |
| h. one row for a list of changes | 1 | `MP:229` |
| i1. an old record with `change` and `reason` is not read | 1 | `RR` `test_should_replay_a_merge_proposal_as_the_director_when_no_outcome_names_it` |
| i2. an old record gets another identity | 1 | the same test |
| j. `refresh-refs` hashes the tip | 2 | `RF:173` `[the section moved]`, `RF:213` `[the section moved meanwhile]` |
| k. no ancestor check | 2 | `RF:173` `[another branch]`, `[an unknown sha]` |
| l. it writes a Story that the PO did not name | 1 | `RF:109` |
| m. it takes another Role | 2 | `ER:7960` (Delivery Manager, Operations Director) |
| n. the second try does not compare again | 1 | `RF:213` `[the section moved meanwhile]` |
| o. `same_but_hashes` always true | 2 | `BR` `test_should_tell_whether_only_hashes_differ_when_a_plan_was_rewritten` (2 rows) |
| p1. an unknown file in `config/` is harmless | 1 | `SM` `[unknown config file]` |
| p2. a file in a subfolder of `profiles/` is harmless | 1 | `SM` `[file below a profiles folder]` |
| p3 (extra). a script in `profiles/` is harmless | 1 | `SM` `[script beside the profiles]` |
| q. `silver_approver` is a harmless switch | 1 | `SM` `[who approves]` |
| r. no daily item when the read of the PRs fails | 1 | `DR` `test_should_write_the_item_without_the_list_when_github_does_not_answer` |

Ten more faults of my own. Nine are red: the Wiki day saved at the merge only; the day lost when a cut publish ends; a PR that the Factory did not open counts for the limit; no compare of the parsed plan; no check for a section that is gone; no fetch before the limit; a picture on each row; no change number in the row; `epics.md` ignored for the unit.

One is green: the call of `same_but_hashes` deleted in `refresh_refs_usecase.py`. See finding 1.

### Tries to break the rules

Real git repos, the real `RefreshRefsUseCase` and the real `_plan_units`. No fault found.

- `refresh-refs` on a plan with CRLF lines, a hash in double or single quotes, a comment on the hash line, the old hash in a comment, a folded value, a quoted id, a BOM, and no newline at the end: one line changed (two with the comment that repeats the hash), each other byte stayed, one commit.
- Two Stories that share one section: with one named, only that one changed; with both named, both changed.
- `id` not the first key of an entry: `CF610`, nothing written. An upper case hash: the plan schema refuses it.
- Plan branches: a branch behind `staging` names only its own unit, also after it merged `staging`. A new order of Stories, CRLF in `epics.md` and a new intro text name no unit.

## Criteria map

Short names as above. `PO` = `shared/files/repositories/test_po_skill_setup_stories.py`, `OD` = `shared/files/repositories/test_operations_director_skill_proposals.py`, `BD` = `shared/domain/rules/test_blueprint_drift.py`.

| # | Criterion (`epics.md:3149`) | Test | VM case |
| --- | --- | --- | --- |
| 1 | One Wiki PR a day, none for a merged Retro PR | `PW:111`, `PW:124`, `PW:137`, `PH:343`, `PH:798`, `ER:7022`, `ER:7035` | `TC-11.5-01` |
| 2 | A second Factory change is one more commit on the PR of the day | `OD:58` (skill text) | `TC-11.5-02` |
| 3 | A change for the User, or a repair, has its own PR | `OD:58` (skill text), `OP:1458` | `TC-11.5-02` |
| 4 | A second Plan PR of a unit is refused `CF101` | `OP:1310`, `OP:1328`, `OP:1370`, `OP:1578`, `OP:1619` | `TC-11.5-01` |
| 5 | A second Blueprint Change PR of one Role and grade is refused | `OP:1498`, `OP:1523`, `OL:155` | `TC-11.5-01` |
| 6 | One row per change; the User can undo one row | `CI:26`, `CI:39`, `CI:61`, `CI:84`, `MP:229`, `RR:857`, `RR:873` | `TC-11.5-01` (rows), `TC-11.5-04` (undo) |
| 7 | `refresh-refs` writes the hashes in one `staging` commit, no PR | `RF:109`, `RF:127`, `RF:173`, `RF:189`, `RF:213`, `RF:255`, `RF:271`, `ER:7960` | `TC-11.5-01` |
| 8 | A Story that the PO did not confirm keeps its hash and `stale-blueprint` | `RF:109`, `BD:140`, `ER:4078` | `TC-11.5-01` |
| 9 | One setup Story holds all known setup work | `PO:104` (skill text) | `TC-11.5-03` |

## UAT

VM `factory-lab`, real runner, stand-in GitHub, local origin. The verifier read the evidence of each case. Paths are under `tests/uat/run/`.

| Case | Result | Run | Evidence |
| --- | --- | --- | --- |
| `TC-11.5-01` | PASS | `2026-12-30-09` | `evidence/TC-11.5-01-console.txt`, `evidence/tc-11501-*` |
| `TC-11.5-02` | PASS, real Operations Director | `2026-12-30-11` | `evidence/tc-11502-facts.txt`, `-day.txt`, `-gh-state.json`, `-transcript-cut.txt` |
| `TC-11.5-03` | PASS, real PO | `2026-12-30-11` | `evidence/tc-11503-facts.txt`, `-plan.yaml`, `-transcript-cut.txt` |
| `TC-11.5-03`, two earlier runs | NOT RUN, wrong setup, no assertion ran | `2026-12-30-09`, `2026-12-30-10` | `evidence/runner.log` |
| `TC-11.5-04` | PASS, real Operations Director | `2026-12-30-11` | `evidence/tc-11504-facts.txt`, `-transcript-cut.txt` |
| `TC-11.1-01` | PASS | `2026-12-30-09` | `evidence/tc-1111-*` |
| `TC-11.2-01` | PASS | `2026-12-30-09` | `evidence/tc-1121-*` |
| `TC-11.3-01` | PASS | `2026-12-30-09` | `evidence/tc-11301-*` |
| `TC-9.30-01` | PASS | `2026-12-30-09` | `evidence/tc-9301-*` |
| `TC-7.7-01` | PASS; the test plan had it as NOT RUN | `2026-12-30-09` | `evidence/tc-7701-*` |
| `TC-pq-03` | PASS | `2026-12-30-09` | `evidence/tc-pq03-*` |

- **The deploy in `TC-11.3-01` (`deferred-work.md:643`):** it does not disturb the later steps. The runner deployed the merged runtime at 14:17:35. The nine later requests came from 14:17:39 to 14:17:41, and each got the expected code. The runner log shows no session restart. The point can close.
- **`TC-11.5-04`:** the Operations Director did the undo in its boot turn, from the comment in its inbox. The typed line of the case came 51 seconds after the PR.
- **`TC-11.5-03`:** the setup Story also names `src/version_compare.py` and its test file. The case allows this.

## Changes under `tests/uat/`

- `harness/story-3-7/launch-agent.py`: the test session gets `cleanupPeriodDays: 3650`, a documented setting of Claude Code. The shared folder is not changed for it.
- `TC-11.5-03`: the case waits for the deploy of the changed `config/` before it starts the PO. It stops the runner, writes the readiness grade and its journal line, and starts the runner again. The text that the PO gets is the same.
- `TC-11.5-04`: the wait and the branch look at `proposal/` heads only, because a Wiki PR can open in the same minute.
- `TC-7.7-01`, `TC-pq-03`, `TC-9.30-01`, `TC-11.1-01`, `TC-11.2-01`: the precondition quotes the real text of `tart-box status`.
- Status lines of the ten cases and of `test-plan.md`; run folders `2026-12-30-09`, `-10` and `-11`.

## Guest

- Claude Code did no clean-up of old sessions: `.last-cleanup` is unchanged, and the lists of `projects`, `session-env`, `sessions`, `file-history` and `shell-snapshots` are the same as before.
- Removed, only what the test sessions made: five transcripts, five `session-env` folders, 13 history lines, one trust entry, four lock and temporary files, and the scratch folders.
- One difference stays: Claude Code keeps five backups of `.claude.json`. The test sessions pushed out the old backups in `backups/`, so five new ones are there.
- Not touched: the product repo of the guest, its `~/.celestia` registry, its Factory settings and its `gh` login.
- `tart-box status`: `factory-lab is off`.

## Not verified

- Real GitHub: checks, rulesets and the App token.
- Each real-Agent result is one sample.
- Criteria 2, 3 and 9 are skill text. No code refuses a second Proposal PR on one day.
- `TC-7.6-02` stays NOT RUN, as agreed.
