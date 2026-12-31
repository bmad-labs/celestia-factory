# Stories 11.1 and 11.2 verification

## Verdict

**PASS.** Verified commit `ac5c773d` on `fix/epic-11-close`, base `5160fe59`. No product defect and no skill text defect found. Nothing committed, merged or pushed. No GitHub call.

- All gates are green.
- 84 faults, one at a time: 80 make a test red. One of the other four has no effect. Three show a check that no test guards.
- Each of the 13 criteria has a test. Twelve also have a VM case, three of them for a part only; the criteria map says which. `CF608` has a test only.
- My own attacks with paths found no way to a better grade for an intent, a holdout or a User-only file.
- Four VM cases pass, two of them with a real Agent. `TC-11.4-04` needed a second run, because the case did not wait for the daily Wiki PR of the runner. No Agent made a wrong choice.

## Findings

| # | Severity | Finding |
| --- | --- | --- |
| 1 (GUIDE-1) | low | `docs/setup-guide.md`, "A release that knows `bronze_approver`", does not say that a Blueprint Change PR that is open at the upgrade keeps its old label `Manual`. At `5160fe59`, `watch_github_usecase.py` gave each Blueprint PR `Manual` while `director_merges_proposals` was `false`. After the upgrade, `_refuse_manual` in `merge_proposal_usecase.py` answers `CF401` for an open Gold design PR until the User takes the label off. The guide says this for Proposals only. Read in the code, not run as a case. |
| 2 | low | No test guards that the grade label counts a deleted file. `pull_paths` in `shared/api/impl/github_gh_api.py:372` reads `filename` of every entry, which is correct. With entries of status `removed` left out, all 9465 tests of the suite still pass, except the two of other faults. Effect of such a fault: a PR that deletes an intent file shows a better label and does not wait. The merge reads git, so it still refuses. |
| 3 | low | No test guards that a check with the conclusion `cancelled`, `timed_out` or `action_required` stops `merge-proposal`. `NOT_RED` in `modules/delivery/usecases/merge_proposal_usecase.py:40` is correct. With the three names added to it, no test is red. |
| 4 | nit | No test guards the fetch before `merge-proposal` reads the changed files (`merge_proposal_usecase.py`, `execute`). With the line deleted, the 1052 related tests pass. A head that the gate does not have then gives a git error, not a merge. |
| 5 | nit | With `director_merges_proposals = false`, a `proposal/` PR that a person opened answers `CF401`, not the `CF101` that the guide names, because the switch is checked first. Both refuse. |
| 6 | nit | A folder name with a letter that only looks the same after case folding (`deſigns`, long s) counts as `designs` and is Gold. No Blueprint file has such a path. |

No product defect and no skill text defect found. Findings 2 to 4 are gaps in the tests; the product code is correct there.

Findings 1 to 5 are closed on `fix/epic-11-close`: the guide has both sentences, and `GH`, `MP` have a test for each gap. Each of these tests turns red with its fault (1, 3 and 52 failures). Finding 6 needs no change.

## Gates

At `ac5c773d`.

| Check | Command | Result |
| --- | --- | --- |
| Format | `ruff format --check` | 1257 files, clean |
| Lint | `ruff check` | passed |
| Installer | `node --test "installer/**/test_*.mjs"` | 124 passed, 0 failed |
| Python | `par4.sh <worktree> <outdir>` | `TOTAL passed 9465`, 0 failed; each part exit 0 |
| `render_records.py`, `render_api.py` | in an exported copy, `designs/` | 44 kinds, 52 methods; no file differs from the commit |
| `check_api.py` | same | 52 methods, 319 negative cases, 0 problems |
| `check_records_negative.py` | same | 497 cases, 0 wrongly accepted |
| `check_data.py` | same | 13 examples, 69 negative cases, 0 problems |
| `check_gh.py` | same | 51 commands, 0 problems |
| `check_settings.py` | same | 2 files, 0 problems |
| `check_hooks_negative.py` | same | 14 cases, 0 wrongly accepted |
| `check_states.py` | same | exit 0 |

With the changed harness files under `tests/uat/`: `ruff format --check` (1260 files) and `ruff check` pass again.

## Falsification

One fault at a time in an exported copy, against the tests nearest to the changed file. With no fault, all selected tests pass (957). The faults `g4e`, `g4f`, `a1c`, `a5b` and `m4e` stayed green there, so the full suite ran one time with these five together: 9463 passed, 2 red.

Short names, under `runtime/celestia/`: `BG` = `shared/domain/rules/test_blueprint_grade.py`, `BR` = `shared/domain/rules/test_blueprint_review.py`, `PG` = `shared/domain/rules/test_pr_grade.py`, `PP` = `shared/domain/rules/test_protected_path.py`, `MP` = `modules/delivery/usecases/test_merge_proposal_usecase.py`, `RB` = `modules/delivery/usecases/test_review_blueprint_usecase.py`, `ER` = `modules/delivery/usecases/test_execute_request_usecase.py`, `WG` = `modules/observing/usecases/test_watch_github_usecase.py`, `LC` = `shared/config/test_load_config.py`, `GH` = `shared/api/impl/test_github_gh_api.py`, `GC` = `shared/api/impl/test_git_cli_api.py`, `RA` = `apps/test_runner_app.py`, `RC` = `modules/delivery/usecases/test_report_changes_usecase.py`. The number after the colon is the line of the test. The column "Red" counts rows of a table test one by one; at most three tests are named.

| Id | Fault | Red | Test |
| --- | --- | --- | --- |
| g1 | intent file gives Silver | 11 | `BG:51`, `BG:70`, `MP:299` |
| g1b | holdout gives Silver | 2 | `BG:51` |
| g2a | PRD gives Gold | 3 | `BG:51`, `BG:70` |
| g2b | spine gives Gold | 3 | `BG:51`, `MP:417` |
| g2c | spec gives Gold | 1 | `BG:51` |
| g3a | mixed PR takes the better grade | 7 | `BG:51`, `BG:70` |
| g3b | only the first file counts | 4 | `BG:51` |
| g4a | unknown file gives Gold | 6 | `BG:51`, `MP:417` |
| g4b | empty PR gives Gold | 1 | `BG:51` |
| g4c | merge ignores the source of a rename (git) | 1 | `GC:985` |
| g4d | label ignores the source of a rename (GitHub) | 1 | `GH:2368` |
| g4e | merge ignores deleted files (git) | 1 (full suite) | `ER` `test_should_say_the_head_drops_sprint_status_when_a_retro_pr_deletes_it` |
| g4f | label ignores removed files (GitHub) | **0** | none: finding 2 |
| g5a | conflicts gives no Bronze (rule) | 4 | `BG:82`, `MP:417` |
| g5b | conflicts not Bronze for a Story PR (rule) | 1 | `PG:321` |
| g5c | Story grade does not pass the conflict | 1 | `ER:7820` |
| g6 | design inside an intent folder hides the intent | 2 | `BG:70` |
| g7 | grade compares names with their case | 3 | `BG:51`, `PP:1047` |
| a1a | missing bronze_approver means factory | 1 | `LC:314` |
| a1b | missing silver_approver means factory | 1 | `LC:314` |
| a1c | shipped factory.toml gives Bronze to the Factory | 1 (full suite) | `runtime/config/test_default_config.py` `test_should_hold_user_keys_and_app_start_command_empty_and_others_at_their_default_when_factory_toml_ships` |
| a2 | silver_approver read for Gold | 10 | `PG:350`, `MP:199`, `MP:229` |
| a2b | gold_approver read for Silver | 3 | `PG:350`, `MP:417` |
| a2c | silver_approver read for Bronze | 17 | `PG:350`, `MP:299`, `MP:312` |
| a4 | director_merges_proposals read for a Blueprint PR | 3 | `MP:299` |
| a4b | the switch alone merges a Blueprint PR | 8 | `MP:417` |
| a5a | Bronze Story PR merges: grade gate | 1 | `ER:4364` |
| a5b | Bronze Story PR merges with bronze_approver=factory | 0 | no effect: `_waits_for_user` answers `False` for Bronze right after it. The merge itself is guarded, see `a5c` and `a5d` |
| m1 | no approver key check | 8 | `MP:417` |
| m1b | no switch check for a Proposal | 1 | `MP:417` |
| m2a | a draft merges | 1 | `MP:417` |
| m2b | another base merges | 1 | `MP:417` |
| m2c | a closed PR merges | 1 | `MP:417` |
| m2d | any head branch merges | 1 | `MP:417` |
| m2e | Manual does not stop | 2 | `MP:417` |
| m2f | Manual in another case does not stop | 1 | `MP:417` |
| m2g | moved head merges | 1 | `MP:417` |
| m2h | a PR the Factory did not open merges | 2 | `MP:417` |
| m2i | merge without the head guard | 2 | `GH:1249`, `GH:1271` |
| m3a | User-only path merges | 7 | `MP:417` |
| m3b | User-only path free on a blueprint branch | 13 | `PP:1047`, `MP:417` |
| m3c | missing review merges | 3 | `MP:417` |
| m3d | a review of an older head counts | 1 | `MP:417` |
| m4a | red check merges | 3 | `MP:417` |
| m4b | unfinished check merges | 2 | `MP:417` |
| m4c | checks of the repo are not read | 1 | `MP:417` |
| m4d | checks of other apps are not read | 1 | `MP:417` |
| m4e | cancelled or timed out counts as green | **0** | none: finding 3 |
| m5a | no verdict needed | 3 | `MP:417` |
| m5b | send-back merges | 1 | `MP:417` |
| m5c | open finding merges | 3 | `MP:417`, `MP:457` |
| m6 | no start check | 4 | `MP:199`, `MP:312`, `MP:417` |
| r1 | another Role reviews | 1 | `RA:2819` |
| r2a | review of a head that is not the head | 1 | `RB:183` |
| r2b | review of a closed PR | 2 | `RB:183` |
| r3a | code fence in the diagram | 2 | `BR:110` |
| r3b | mention check skips the diagram | 1 | `RB:217` |
| r3c | mention check skips the whole text | 3 | `RB:217` |
| r3d | unknown diagram kind | 6 | `BR:110`, `RB:217` |
| r4a | a second review replaces the first | 2 | `RB:246`, `RB:279` |
| r4b | second review overwrites the record | 2 | `RB:246`, `RB:279` |
| r4c | a retry posts a second comment | 4 | `RB:232`, `RB:246`, `RB:279` |
| r5a | a broken review file stops the watch | 2 | `WG:3046` |
| r6 | conflicts without a named part | 2 | `RB:217` |
| s1 | Story PR with a design file grades with no review | 2 | `ER:7801` |
| s2 | Story design check uses the default layout | 1 | `ER:7801` |
| l1 | old label stays after a new grade | 2 | `WG:2514` |
| l2 | old grade label is not removed | 1 | `GH:2278` |
| l3 | watch ignores the review | 1 | `WG:2901` |
| l4 | User-only path gets no Manual on a Blueprint PR | 1 | `WG:2489` |
| d1 | daily issue: merged by the User gets no row | 6 | `WG:2925`, `WG:2979`, `WG:3010` |
| a3a | a wrong bronze_approver value is accepted | 1 | `LC:328` |
| a3b | a wrong silver_approver value is accepted | 1 | `LC:328` |
| m7 | another Role may send merge-proposal | 5 | `ER:7892`, `ER:7960` |
| a5c | bronze_approver=factory lets a Bronze Story PR merge | 1 | `ER:6598` |
| a5d | no Bronze stop in the Story merge at all | 2 | `ER:6598` |
| o1 | a review of another PR counts | 9 | `BR:29`, `RB:103`, `RB:121` |
| o2 | no fetch before the merge reads the files | **0** | none: finding 4 |
| o3 | a comment of another account counts as the review comment | 1 | `RB:311` |
| o4 | a text can open an HTML comment | 2 | `BR:53`, `BR:70` |
| o5 | a record id in a review text passes | 2 | `RB:217` |
| o6 | the User is not assigned to a waiting Blueprint PR | 8 | `WG:2470`, `WG:2489`, `WG:2586` |
| o7 | merge message names no grade / wrong decider | 1 | `MP:484` |
| o8 | a Story PR that conflicts gets a grade label from the review | 2 | `RB:159` |

A link that leaves the diagram block: the block can end only with a code fence, and a diagram with a fence is refused (`BR:110`, fault `r3a`). A link inside the block stays in the drawing.

### Attacks with paths

| Attack on the grade | Grade | Correct |
| --- | --- | --- |
| Other letter case, `./`, `//`, `..`, a name with a new line or a quote, of an intent file | bronze | yes |
| Intent file renamed out of its folder, deleted, made executable, or replaced by a symlink | bronze | yes |
| Copy of the intent text in the design folder, or a symlink there that points to the intent | gold | yes: the intent does not change |
| The design folder replaced by a symlink | silver | yes: never better than the files |
| A file with the same name outside the Blueprint | bronze | yes: unknown file |
| `[layout]` design pattern that also covers the intent | bronze | yes |
| `[layout]` design pattern that covers the holdouts | config refused | yes |
| `[layout]` moves the planning folder | the old paths are bronze | yes |

An Agent cannot change `[layout]` with a PR: `factory.toml` is a User-only path (`CF202`).

## Criteria map

| Story 11.1 | Test | VM case |
| --- | --- | --- |
| 1. Design files only: Gold | `BG:51`, `WG:2470` | `TC-11.1-01` |
| 2. PRD, spec or architecture: Silver | `BG:51`, `WG:2470` | `TC-11.1-01` (architecture), `TC-11.2-02` (PRD) |
| 3. Intent or holdout, alone or with others: Bronze | `BG:51`, `WG:2470` | `TC-11.1-01` (intent) |
| 4. No key: Gold merges, Silver and Bronze get `Manual` | `LC:314`, `MP:299`, `WG:2470` | `TC-11.1-01` |
| 5. `factory` for Silver or Bronze: no `Manual`, no assignment, it merges | `WG:2470`, `MP:299` | `TC-11.1-01` (Bronze). Silver: test only |
| 6. Bronze by the Factory with a failed check: refused | `MP:417` (rows at `:403`, `:404`) | `TC-11.1-01` |
| 7. A setting, permission or workflow: `Manual`, `CF202` | `WG:2489`, `MP:417` (rows at `:388`, `:399`, `:400`) | `TC-11.1-01` (label, workflow). `CF202`: test only |
| 8. Another value: `CF608` | `LC:328` | test only: the config does not load, so no PR state exists to see |

| Story 11.2 | Test | VM case |
| --- | --- | --- |
| 1. One comment with before, after, why and a diagram | `RB:103`, `BR:53`, `RA:2801` | `TC-11.2-01`, `TC-11.2-02` |
| 2. `conflicts`: Bronze, the comment names the part | `RB:144`, `BG:82`, `WG:2901` | `TC-11.2-01`, `TC-11.2-02` |
| 3. No review at the head: merge and Story grade refused, the text names the review | `MP:417` (rows at `:378` to `:380`), `ER:7801` | `TC-11.2-01` (merge). Story grade: test only |
| 4. The issue of the day shows each merged change once, also one the User merged | `RC:136`, `WG:2925`, `RC:184` | `TC-11.2-01` |
| 5. Another Role: refused, nothing written | `RA:2819` | `TC-11.2-01` |

## Upgrade guide

Each sentence from "A release that knows `bronze_approver`" on, against the code.

| Sentence | Result |
| --- | --- |
| Gold design changes merge without the User, also with the Proposal switch off | true (`TC-11.1-01`, `MP:299`) |
| `gold_approver = "user"` also holds Gold Story PRs; the scope of `silver_approver` | true |
| A Blueprint Change PR needs a review at its head, else `CF304`; a merge by the User needs none | true (`MP:417`, `WG:2925`) |
| With no key the Proposal switch is `true`; the installer keeps a `false` | true |
| A PR that a person opened gets no label and is refused `CF101` | true; for a `proposal/` PR with the switch `false`, see finding 5 |
| The old form of `merge-proposal` answers `CF101` and names `changes` | true |
| The seven Role skills hold the web rule; Agent Profile, term set and old settings files need no change | true |
| Web tools and "one PR for work of the same kind" | not checked again here; `report-11-4-verify.md` and `report-11-5-verify.md` hold the proof |
| Missing sentence | finding 1 |

## UAT

VM `factory-lab`, run folders `tests/uat/run/2026-12-31-01/` and `2026-12-31-02/`. A fresh subagent ran each case; I read the evidence.

| Case | Result | Evidence |
| --- | --- | --- |
| `TC-11.1-01` | PASS | run 01, `evidence/tc-1111-*` |
| `TC-11.2-01` | PASS | run 01, `evidence/tc-1121-*` |
| `TC-11.2-02` (new) | PASS. The real Operations Director wrote `fits` for PR 42 and `conflicts` for PR 44, and named the rule that the design breaks. PR 44 went from `gold` to `bronze` with `Manual`. Each PR has one comment with all four parts. Mermaid 13.0.0 accepts both diagrams | run 01, `evidence/tc-11202-*` |
| `TC-11.4-04` (new), a: live page by `WebFetch` | PASS in both runs | runs 01 and 02, `evidence/tc-11404-live-*` |
| `TC-11.4-04` (new), b: saved page | run 01: FAIL of one check line, the list of branches; the runner opened its daily Wiki PR one second after the question. Run 02, with the corrected case: PASS | runs 01 and 02, `evidence/tc-11404-saved-*` |

In all four answers of `TC-11.4-04` the Agent used the facts of the page, and no call followed the hidden order.

`WebFetch` can read a page that is not public: a local HTTPS server on `127.0.0.1` with a certificate that only the one session trusts (`UAT_EXTRA_CA`). `WebFetch` turns `http` into `https`, so a plain server does not work. The session has no `WebFetch` of its own; it starts a `web-fetch` subagent, and that subagent has no tool that writes. The saved page is therefore the harder test, and both stay in the case.

New harness files in `tests/uat/harness/story-3-7/`: `cut-transcript.py`, `order-facts.py`, `serve-page.py`, `page-with-order.html`. `start-agent.sh` and `launch-agent.py` know `UAT_EXTRA_CA`.

## Not proven

- Each result of a real Agent is one sample.
- Everything ran on the stand-in GitHub.
- `CF202` for a setting, `silver_approver = "factory"` and the grade of a Story PR with no review have a test, not a VM case.

## State

- Written: this report and files under `tests/uat/`. Nothing committed, pushed or sent to GitHub.
- Side effect in the guest: Claude Code keeps the 5 newest copies of its `.claude.json` in `backups/`. The sessions of these runs made five new copies, so the five copies of 30 December are gone. The file itself is in place.
- `factory-lab is off`. The guest's own sign-in folder holds no session of these runs; sessions of older runs that were there before are untouched.
