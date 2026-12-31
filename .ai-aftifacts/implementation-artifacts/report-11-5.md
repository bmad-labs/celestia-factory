# Report: Story 11.5, Work of the same kind shares one PR

Head before this report: `3a957418`. Base: `db6aee5b`. Branch `feat/11-5-work-of-the-same-kind-shares-one-pr`. 11 commits, 113 files, no attribution line. No merge, no push, no GitHub call. VM not started.

## Result

- Built. Spec `spec-11-5-work-of-the-same-kind-shares-one-pr.md` status `done`, sprint status `review`.
- Python: 9465 passed, all parts exit 0. Two test files that read the API files ran again after the last text commit: 25 passed.
- Installer: 124 passed, 0 failed.
- `ruff format --check`, `ruff check`: clean.
- Design: `render_records.py` 44, `render_api.py` 52 methods; `check_records_negative.py` 497 cases 0 accepted; `check_api.py`, `check_data.py`, `check_gh.py`, `check_states.py` 0 problems.
- VM cases `TC-11.5-01` to `04`: written, `NOT RUN`.

## Waits for the User

Both are design text that the approved change plan does not name. Neither is changed.

1. `designs/07-sequences/03-grade-and-merge.puml:107`. The Retro path publishes no Wiki.
   - Old: `ER -> AFTER : SummarizeStoryCost; SyncBoard (Plan PR);\nPublishWiki + EpicRestart (Retro PR)`
   - New: `ER -> AFTER : SummarizeStoryCost; SyncBoard (Plan PR);\nEpicRestart (Retro PR)`
2. `ARCHITECTURE-SPINE.md:544` (AD-19). The clause does not name `sha` (decision row 17).
   - Old: `When the PO Agent checked that a Story still fits the changed section, it calls `celestia request refresh-refs` with the Story ids. The runner writes the new hashes of those Stories on `staging` in one commit, with no PR.`
   - New: `When the PO Agent checked that a Story still fits the changed section, it calls `celestia request refresh-refs` with the Story ids and `sha`, the `staging` commit that it checked. The runner writes on `staging` the hashes that the sections of those Stories have at `sha`, in one commit, with no PR, and writes nothing when a named section changed after `sha`.`

## Criteria

Test paths from `runtime/celestia/`.

| # | Criterion | Code | Tests |
|---|---|---|---|
| 1 | One Wiki PR a day; Retro opens none | `modules/publishing/usecases/publish_wiki_usecase.py:43` | `modules/publishing/usecases/test_publish_wiki_usecase.py:111`, `:124`, `:137`; `modules/publishing/commands/handlers/test_publish_wiki_handler.py:343`; `modules/delivery/usecases/test_execute_request_usecase.py:7022`, `:7035` |
| 2 | Second change = one more commit on the day's PR | `skills/factory-operations-director/SKILL.md` `## Proposals` | `shared/files/repositories/test_operations_director_skill_proposals.py`; `TC-11.5-02` |
| 3 | User-only change or repair has its own PR | `skills/factory-operations-director/SKILL.md:426-427` | same; `modules/github_writes/usecases/test_open_pr_usecase.py:1458`; `TC-11.5-02` |
| 4 | One open Plan PR per unit | `modules/github_writes/usecases/open_pr_usecase.py:198`, `shared/domain/rules/open_pr_limit.py:31` | `test_open_pr_usecase.py:1310`, `:1328`, `:1370`, `:1606`; `shared/domain/rules/test_open_pr_limit.py` |
| 5 | One Blueprint PR per Role and grade | `open_pr_usecase.py:232`, `open_pr_limit.py:63` | `test_open_pr_usecase.py:1498`, `:1523` |
| 6 | One row per change; undo of one row | `shared/domain/rules/change_issue.py:100` | `shared/domain/rules/test_change_issue.py:26`, `:39`, `:61`, `:84`; `modules/delivery/usecases/test_merge_proposal_usecase.py:229`; `test_reconcile_runs_usecase.py:873`; `TC-11.5-04` (undo) |
| 7 | `refresh-refs`: one commit, no PR | `modules/delivery/usecases/refresh_refs_usecase.py:84` | `modules/delivery/usecases/test_refresh_refs_usecase.py:109`, `:127`, `:173`, `:189`, `:213`, `:255`, `:271` |
| 8 | Unconfirmed Story keeps its hash | same | `test_refresh_refs_usecase.py:109`; `shared/domain/rules/test_blueprint_drift.py:140` |
| 9 | One setup Story for the known setup work | `skills/factory-po/SKILL.md` setup section | `shared/files/repositories/test_po_skill_setup_stories.py:104`; `TC-11.5-03` |

## Review

Sessions: Blind Hunter `a980a52b1ec219b06` (opus, high), Edge Case Hunter `a1753445223db9713` (opus, high), Verification Gap `ae386b0d5ed2dcb9a` (sonnet, medium). Builder of the code: `ac0eaa28e85a6876c`.

28 rows in the spec `## Review Triage Log`: 20 patched, 7 rejected, 1 deferred.

Main patches (`bc2be3bd`, `ede1539b`):

- A repeat of `pr open` for a merged Plan PR failed when GitHub deleted the branch.
- A second Wiki PR could open the same day after a crash or a PR that the User closed.
- The change issue could pass GitHub's body limit; long cells are now clipped.
- A `#` line in a code fence of `epics.md` could let a second Plan PR open.
- A merged PR of a fork could refuse a Factory branch.
- Four older VM cases and `TC-7.6-02` still used the removed request fields and skill text.

Rejected:

- Two refs with the same old hash answer `CF610`: needs two equal sections; nothing wrong is written.
- A stray file in the gate worktree would go to `staging`: only the runner writes there.
- A crash between merge and row write leaves one row, not many: the User can still undo the PR.
- Nothing ties `changes` to commits: a check needs a new contract field.
- "Criterion 8 half proven": the hash test and the existing grade rule prove it.
- "No runtime evidence": the VM cases are the verifier's run.
- A Plan PR that names no work unit is not limited: the limit is per unit.

Deferred (in `deferred-work.md`): the one-open-PR limit is checked at `pr open` only, not at `push`. Blocker: a refusal at push is new behavior.

Closed and removed from `deferred-work.md`: the Wiki-before-state-commit loop item, the `bronze_approver` item, the merged Profile or term set item, the Review Lead example item.

## Not verified

- No VM case ran. No block of them ran against the harness. `TC-11.5-01` to `04` and the edited older cases may need script fixes on the first run.
- Agent behavior (criteria 2, 3, 9, the undo of criterion 6) rests on skill text only.
- No real GitHub answer was read for `gh pr list --state merged`.
- `fake-gh.py` `pr list --head` now follows `--state`. Older cases that use the stand-in did not run again.

## Choices that the spec did not name

- `proposal/<date>-2` when the day's PR is merged, or holds 20 changes.
- `proposal/repair-undo-<slug>` for an undo.
- A `blueprint:drift` problem that the health digest did not yet report can still let a grade say `stale-blueprint` (the digest runs every 15 awake minutes).

## Smell check

- Long Method: `modules/github_writes/usecases/open_pr_usecase.py` `execute` grew. Accepted: one ordered list of checks before one write.
- Large Class: `modules/delivery/usecases/execute_request_usecase.py` was large before; it got dispatch lines only.
- Duplicated Code: the local day is computed in `publish_wiki_usecase.py` and `publish_wiki_handler.py`. Accepted: one line. The "one Blueprint PR per grade" text is in the PO and Architect skills. Accepted: each Role reads its own skill.
- The other nine: no.
