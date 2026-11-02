---
title: 'Story 3.7 — Blueprint Change PRs from the PO and Architect Agents'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - .ai-aftifacts/implementation-artifacts/epic-3-context.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** FR-26 lets the PO (scope) and the Architect (design) propose Blueprint fixes, but the parts are loose: the Protected Files hook narrows only for `setup/*` (`protected_path.py:98-103`), the GitHub watch reads and stores the `main` head without comparing it (`watch_github_usecase.py:176-188`), and `SyncStagingHandler` never tells the PO that `main` moved. The two Role skills also say nothing about a Blueprint Change PR.

**Approach:** Make the code and the skills match AD-9 and AD-23. On a `blueprint/*` branch the hook refuses every Ticket Tree file to every Role and keeps only AD-23's Blueprint Change row, so a Blueprint Change PR carries Blueprint globs only. The watch sends `SyncStagingCommand` once per new `main` head and stores that head in a `finally`. The handler clears or opens the health problem `sync:main-staging`, and after a clean merge writes one `notice` item to the PO and wakes it. The PO and Architect skills get their Blueprint Change sections.

## Boundaries & Constraints

**Always:** a Blueprint Change PR is based on `main` and only the User merges it (AD-23); the PO writes `intent/**`, `prds/**`, `holdouts/**` and the Architect writes `architecture/**`, `design/**` on a `blueprint/*` branch; one `main` head gets exactly one sync; a `CF609` refusal is a health problem, never a retry from the watch loop; the handler payload stays `{}`; `shared/domain/` imports the standard library only.

**Never:** build the holdout read deny (`CF203`, Story 4.6); build the Blueprint drift list (Story 6.6, `epics.md:1779`); widen the `setup/*` row; give any other Role a Blueprint branch row; edit `.ai-aftifacts/planning-artifacts/`, `designs/`, `_bmad/`, `.claude/skills/bmad-*` or `_input/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| BLUEPRINT_PO | branch `blueprint/scope`, PO writes `prds/**` | allowed | N/A |
| BLUEPRINT_PO_OTHER | branch `blueprint/scope`, PO writes `architecture/**` | refused | `CF202` |
| BLUEPRINT_ARCHITECT | branch `blueprint/design`, Architect writes `design/**` | allowed | N/A |
| BLUEPRINT_ARCHITECT_OTHER | branch `blueprint/design`, Architect writes `holdouts/**` | refused | `CF202` |
| BLUEPRINT_TICKET_TREE | branch `blueprint/scope`, PO writes `epics.md` | refused: no Ticket Tree file enters a Blueprint Change PR | `CF202` |
| MAIN_FIRST | no `main_sha` in `github-watch.json` | one sync, the head stored | N/A |
| MAIN_MOVED | stored head differs from the read head | one sync and one new stored head | `CF609` logged, not raised |
| MAIN_SAME | stored head equals the read head | no sync, no write | N/A |
| MAIN_BAD | stored `main_sha` is not a 40-hex id | reads as no cursor, so one sync | N/A |
| SYNC_CLEAN | clean merge, old head ≠ new head | `notice` item to `po`, one wake, problem removed | N/A |
| SYNC_SAME_HEAD | clean merge, old head = new head | no item, no wake | N/A |
| SYNC_CONFLICT | the merge conflicts | problem `sync:main-staging`, the refusal re-raised | `CF609` |
| SYNC_RECOVERS | a `sync:main-staging` problem is open and the merge is clean | the problem is removed | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/protected_path.py` — `WRITABLE` rows (35-63), `SETUP`/`SETUP_WRITABLE` (67-70), `_row` (98-103). Add `BLUEPRINT_BRANCH`, one globs constant per Role reused by `WRITABLE` and by a new `BLUEPRINT_WRITABLE`; `_row` returns that row, not the Role's own.
- `runtime/celestia/shared/domain/rules/github_watch.py` — `main_cursor` at 80-83; `main_moved` goes beside it.
- `runtime/celestia/modules/observing/usecases/watch_github_usecase.py` — `execute` 63-82; `_main_sha` 176-188; `_save` 202-214. Keep the existing read order.
- `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py` — the whole file; style is `modules/publishing/commands/handlers/sync_board_handler.py` (constructor injection, `HealthProblemRepository`, `now`).
- `runtime/celestia/apps/runner_app.py` — `_command_handlers` 604-669, its call at 404-418, and `SyncStagingHandler(...)` at 630.
- `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py` — no change expected; `pr_base("blueprint") == "main"` at `rules/github_writes.py:32`.
- `skills/factory-po/SKILL.md` — add `### Blueprint changes` after `### The Plan PR`.
- `skills/factory-architect/SKILL.md` — add `## Answer a design question` after Boot.
- Test style: `modules/delivery/commands/handlers/test_sync_staging_handler.py`, `shared/domain/rules/test_protected_path.py`, `shared/files/repositories/test_po_skill_setup_stories.py` (helper `po_skill_section.section`).

## Tasks & Acceptance

**Execution:**
- [x] `protected_path.py` — `BLUEPRINT_BRANCH`, `PO_BLUEPRINT` and `ARCHITECT_BLUEPRINT` used by both `WRITABLE` and `BLUEPRINT_WRITABLE`; on a `blueprint/*` branch (case-folded) only the Blueprint row matches, before the Protected check — AD-9 `:301`, `:303`; AD-23 `:569`.
- [ ] `test_protected_path.py` — blueprint cases for both Roles, a refusal for the other Role's globs, and the unchanged non-Blueprint answer.
- [x] `github_watch.py` — `main_moved(document, head) -> bool` and `watch_snapshot(snapshots)` beside `main_cursor`.
- [x] `shared/transports/hooks/worktree_branch.py` — walk up to the nearest `.git`, so a nested cwd still answers its worktree's branch.
- [ ] `test_github_watch.py` — the table: no cursor, same head, moved head, bad stored head.
- [x] `watch_github_usecase.py` — wake the openers, send `SyncStagingCommand` when the stored head moved, then save the cursor; log `CF609`, let any other `FactoryError` out.
- [x] `test_watch_github_usecase.py` — sends once, sends nothing when equal, wakes on a failed sync, tolerates a torn or array-shaped watch file.
- [x] `sync_staging_handler.py` — inject `records`, `snapshots`, `health`, `bus` and `now`; read the pre-merge `main_sha` through `watch_snapshot`; clear the problem on a clean merge; `notice` + wake when old ≠ new; open the problem with the code and message for every `FactoryError`, then re-raise.
- [x] `test_sync_staging_handler.py` — notice + wake on a real move, none on an equal head or a first start, a second notice for the same head and a new previous, the merged head, problem and clear.
- [ ] `runner_app.py` — pass `records`, `snapshots`, `health`, `bus`; add `bus` to `_command_handlers` and its call.
- [ ] `skills/factory-po/SKILL.md` — `### Blueprint changes`: `bmad-correct-course` on `blueprint/<slug>`, Blueprint globs only, `celestia pr open --kind blueprint` (base `main` from the kind), plain summary first, only the User merges, holdout drafts are write-only, a gap blocks only the Stories that need it, and on a `notice` the PO re-checks `blueprint_refs` and opens one Plan PR for the affected Stories.
- [ ] `skills/factory-architect/SKILL.md` — `## Answer a design question`: a `higher` rung routed by the Delivery Manager is answered from the Blueprint with `bmad-architecture`; an unclear or wrong Blueprint becomes a Blueprint Change PR, never an invented design.
- [ ] `test_open_pr_usecase.py` — pin `kind: blueprint`: base `main`, summary first, no read-back wrapper.
- [ ] Skill-text tests — one new file per skill section, following `test_po_skill_setup_stories.py`.

**Acceptance Criteria:**
- `epics.md:1175-1176` — Given a `blueprint/*` branch, when the hook checks a write, then every Ticket Tree path is refused and the Role's Blueprint row decides the Protected paths (T1, AD-9 `:301`, AD-23).
- `epics.md:1176` — Given a Blueprint Change PR, when `celestia pr open` runs with `kind: blueprint`, then the base is `main` and the body starts with the plain summary (T7).
- `epics.md:1179-1180` — Given the PO drafts a Holdout Scenario, when it writes under `holdouts/` on `blueprint/<slug>`, then the write is allowed (T1); the read deny `CF203` is Story 4.6 and out of this build.
- `epics.md:1182-1183` — Given the Architect, when the Delivery Manager routes a `higher` rung to it, then its skill answers from the Blueprint with `bmad-architecture` (T5).
- `epics.md:1185-1187` — Given the User merged a change to `main`, when the watch sees a new head, then it sends one `SyncStagingCommand`, stores the head, and the PO gets one `notice` naming both SHAs (T2, T3, T6).

## Implementation Notes

- `may_write` answers a `blueprint/*` branch before its Protected check: the branch is case-folded, and only `BLUEPRINT_WRITABLE.get(role, ())` matches. `TICKET_TREE` now only composes `WRITABLE[Role.PO]`.
- The PO's ordinary row holds `PO_SCOPE` (`intent/**`, `prds/**`), not `holdouts/**`: AD-23 gives holdout drafts to the Blueprint Change row only.
- Both Blueprint rows carry `{BLUEPRINT}/sprint-change-proposal-*.md`, the file `bmad-correct-course` writes; the `implementation-artifacts` copy stays out.
- `main_moved` is one comparison: `main_cursor(document) != head`. A missing or unreadable cursor answers True, which sends the first sync. An all-zero `main_sha` names no head and reads as no cursor.
- `watch_snapshot` wraps the snapshot read: a torn file (`ValueError`) or a JSON array (not a `Mapping`) reads as no cursor, so the loop rewrites `github-watch.json` instead of dying every tick. Both the watch and the handler use it.
- The loop wakes the openers first, then syncs and saves: an item already written is never lost to a sync fault, and the save runs in a `finally`, so the head is stored whatever the sync answered (AD-7 `:260`). An `OSError` from that save is logged, never raised, so it cannot replace the sync error.
- The handler's try covers clone, fetch and merge, so every `FactoryError` opens `sync:main-staging`. The old head is `main_sha` from `github-watch.json`, which the watch has not moved while the sync runs. The new head is the one `_merge_and_push` merges, returned to the notice. With no cursor (the first start) no notice is written.
- A clean sync after a refused one writes its notice too: the handler notes that the problem was open before it removes it, and the summary says `main` and `staging` now agree at that head.
- The notice's request id names both SHAs, so the same head with another previous is a different write and never `CF104`.
- `worktree_branch.read` walks up from the hook's cwd to the nearest `.git`, so a cwd inside `.ai-aftifacts/planning-artifacts` still yields the worktree's branch.
- `po_skill_section.section` takes an optional `skill` path, so the new test can read the Architect skill with the same parser instead of copying it.
- `test_start_factory_usecase._real_target` builds the handler with real record, snapshot and health stores over its own home.
- `FakeRecords` in `delivery` follows the real request-id contract, so the double-write guard is testable.
- `tests/uat/run` is outside the ruff scope, and `.gitignore` keeps its `work-*` clones out of git.

## Spec Change Log

## Review Triage Log

Three review rounds, three fresh reviewers each, one lens per reviewer (Blind Hunter, Edge Cases Hunter,
Verification Gap Finder). The verifier re-ran the gates and falsified every fix after each round.

| Round | Finding | Lens | Severity | Decision | Fix |
| --- | --- | --- | --- | --- | --- |
| 1 | The planned hook change was a no-op: `epics.md` and every Ticket Tree file stayed writable on `blueprint/*`, because the row was read only for `PROTECTED` paths | Blind | High | Fixed | `TICKET_TREE` refused on a `blueprint/*` branch |
| 1 | The "send one sync" test could not fail: it asserted only the stored head | Verifier | Low | Fixed | Test asserts `synced == [SyncStagingCommand()]` |
| 1 | No test for a non-`CF609` sync failure propagating after the store | Verifier | Low | Fixed | `test_should_raise_a_sync_failure_other_than_cf609_out_of_the_loop` |
| 2 | A non-`CF609` sync failure advanced the cursor with no health problem, so `staging` stayed behind invisibly | Blind, Edge, Gap | High | Fixed by visibility, not by holding the head: AD-7:260 keeps "one head, one sync" | `sync:main-staging` opened for every sync failure |
| 2 | The `notice` id named only the head while its summary named both, so a second write of the same head with a different `previous` raised `CF104` after the push | Blind, Edge | Medium | Fixed | Id and summary both carry `previous` |
| 2 | The notice could name a head the merge did not include | Blind | Medium | Fixed | `_merge_and_push` returns the merged head |
| 2 | A truncated or non-object `github-watch.json` locked the loop out permanently | Edge | Medium | Fixed | `watch_snapshot` reads a bad file as no cursor |
| 2 | `Blueprint/scope` (wrong case), `README.md` and `runtime/*` escaped the Blueprint row | Edge | Medium | Fixed | Case-folded branch; the row decides every path on `blueprint/*` |
| 2 | A subdirectory `cwd` lost the branch, so no branch rule applied | Blind | Medium | Fixed for the branch; containment stays deferred (see `deferred-work.md`) | `worktree_branch._root` walks to the worktree |
| 2 | `_save` in `finally` could replace the sync error | Blind | Low | Fixed | The save logs an `OSError` instead of raising |
| 3 | `bmad-correct-course` writes its proposal under the Blueprint root, which the new rule refused: the AC's own workflow broke | Blind | High | Fixed | `CHANGE_PROPOSAL` allowed on a Blueprint branch for PO and Architect |
| 3 | A refused sync that later healed never woke the PO: the cursor already held the head | Blind, Edge | High | Fixed | A healed problem notifies, with the "now agree" summary |
| 3 | Clone and fetch failures never opened the health problem | Blind | Medium | Fixed | `try` covers clone, fetch and merge |
| 3 | The PO could write `holdouts/` on `story/*` and `plan/*` | Edge, UAT | Medium | Fixed | `PO_SCOPE` split; holdouts only on `blueprint/*` |
| 3 | The `notice` never met the real record store or its schema; the health file was only a fake | Gap | Medium | Fixed | Real-store tests for the notice, the health file and the double sync |
| 3 | `tests/uat/run/**` was inside the ruff scope and a run folder held a 909-file worktree clone | Gap | Low | Fixed | `extend-exclude`; `.gitignore` keeps the clone out |
| 3 | An all-zero `main_sha` read as a real cursor | Edge | Low | Fixed | All-zero reads as no cursor |

Accepted with a reason:

- **No PO wake on a refused merge.** `modules.md:165` gives the refusal a health problem, and the plan must
  follow what `staging` holds. The wake arrives on the healed clean sync.
- **Containment still uses the hook's `cwd`.** Fixing it needs the registry's worktree path, or a nested
  `.git` becomes a branch selector. Registered in `deferred-work.md`.
- **The PO's ordinary row still holds the Blueprint globs.** `plan_pr_only` refuses the merge (`CF412`);
  tightening the hook belongs with the unbuilt Protected-path-to-Bronze rule (AD-9:306).
- **AC 1177 and AC 1182-1183 are skill text only.** The runtime half belongs to Story 4.9 (park and pull)
  and the live turn to TC-3.7-04.

## Design Notes

**Blueprint branch: the Blueprint row answers first.** `blueprint/*` is case-folded, and `may_write` returns `_matches(relative, BLUEPRINT_WRITABLE.get(role, ()))` for every path before the Protected check. That refuses Ticket Tree files, `README.md`, `runtime/**` and any other plain file, which the old Protected-first order let through. A Role with no Blueprint row gets `()`. No other branch changes. The row also carries the `sprint-change-proposal-*.md` file that `bmad-correct-course` writes at the Blueprint root, so the AC's own workflow does not refuse itself.

**Holdouts are the Blueprint Change row's alone.** `holdouts/**` stays in `PO_BLUEPRINT` and leaves the PO's ordinary row, which now holds `PO_SCOPE`. A PO on `story/*` or `plan/*` cannot write a holdout draft (AD-23).

**An empty branch keeps the Role's row.** AD-8 makes a detached HEAD post-MVP, so an empty branch is not a Blueprint branch and is not failed closed; the hook keeps the Role's own row, as it does today.

**ADR-A — the cursor moves on sight; the refusal becomes visible.** AD-7 `:260` and `modules.md:215` keep one sync per head, and the Delivery Manager retries a refused sync with `celestia request sync-staging`. The save runs in a `finally` around the sync, so the head is stored whatever the sync answered: a clean merge, a `CF609` or any other `FactoryError`. The loop therefore does not hold the head back. Every `FactoryError` from the merge opens `sync:main-staging` with `f"{error.error_code.code} {error.message}"`, and the next clean sync removes it. `CF609` stays the one code the loop swallows; any other error propagates after the openers' wakes.

**ADR-B — a refused merge writes no notice.** `modules.md:165` gives the refusal a health problem, not a wake, and the plan must follow what `staging` actually holds. The `CF609` branch opens the problem and re-raises; no `notice` item is written on the refusal path. The PO learns of the repair when the next clean sync removes the problem: that sync writes one `notice` saying `main` and `staging` now agree at the head, even when the stored head equals the merged one.

**One constant, two uses.** `WRITABLE[Role.PO]` and `BLUEPRINT_WRITABLE[Role.PO]` name the same `PO_BLUEPRINT` tuple, so a change to AD-23's globs happens once.

**Old head.** The handler reads the old head from `github-watch.json` (`main_cursor`), which still holds the old head during the sync: the watch saves the new head in its `finally`, after the sync returns. The new head is the one `_merge_and_push` merges. With no cursor (the first start) there is no old SHA to name, so no notice is written.

## Verification

Verified on 2026-11-03. The four commands, from the repo root:

| Command | Observed |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `825 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `2840 passed` (baseline 2762) |
| `node --test "installer/**/test_*.mjs"` | `36 passed, 0 failed` |

`825` is the source tree with `tests/uat/run` excluded (`pyproject.toml` `extend-exclude`); the UAT run folders hold a worktree clone beside their evidence, and the case harness is checked by the run itself.

UAT, run `tests/uat/run/2026-11-03-06/` on the VM `factory-lab`:

| Case | Status on that run |
| --- | --- |
| TC-3.7-01 | PASS |
| TC-3.7-02 | PASS |
| TC-3.7-03 | part 1 PASS: the Blueprint-branch write is allowed and both `story/*` controls are `CF202`. Part 2 BLOCKED: the `CF203` read deny is Story 4.6 |
| TC-3.7-04 | BLOCKED: needs a real Claude Code turn, the User runs it |

An earlier run, `tests/uat/run/2026-11-03-05/`, failed TC-3.7-03 part 1 because the PO could still write `holdouts/` on a `story/*` branch; the `WRITABLE` split fixed it and run `2026-11-03-06` passes. TC-3.7-02 part 3 leaves the `CF609` problem open and runs no further sync, so the healed-sync notice is proved by `test_should_notify_the_po_when_a_refused_sync_heals_on_the_same_head` and a real-store probe, not by a case.

The verifier also ran TC-3.7-01's blocks and all three parts of TC-3.7-02 on the host, in a scratch `$RUN_DIR`: 17 denials and 17 alerts with the Plan and Dev writes allowed; one notice and one bell per new head, no second sync, and `CF609` opened `sync:main-staging` without a retry.

Two acceptance-criteria lines are skill text only, so no test or UAT case proves the behaviour:

| AC line | What carries it | Owning Stories |
| --- | --- | --- |
| 1177 "work blocked by that gap waits; other work continues" | the PO skill's `### Blueprint changes` section | Story 3.7 for the text; the runtime list of affected Stories is Story 6.6 (`blueprint_drift`), not built |
| 1182-1183 "the Architect answers design questions from the Blueprint using `bmad-architecture`" | the Architect skill's `## Answer a design question` section | Story 3.7 for the text; the live turn is TC-3.7-04, BLOCKED |
