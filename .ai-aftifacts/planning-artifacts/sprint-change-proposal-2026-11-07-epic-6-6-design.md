---
title: 'Design correction: the `SyncStagingCommand` row after Story 6.6'
status: superseded
superseded_by: sprint-change-proposal-2026-11-09-epics-6-7-design-batch.md
created: '2026-11-07'
tier: detail
owner_story: '6.6'
---

# Design correction — `modules.md:165` drift-list ownership

**Why a proposal.** `AGENTS.md` forbids a design edit during build. Story 6.6 built the Blueprint drift
list, so the `SyncStagingCommand` row now states the opposite of the code. This proposal records the
exact change for the User to apply, or to reject.

**Tier: detail.** Boundary line: `epics.md:1773` gives the drift list to Story 6.6 ("the runner runs
`blueprint_drift` over every Story's `blueprint_refs` hashes" on each `main` → `staging` sync), and the
row itself already says "the Blueprint drift list is Story 6.6's (`epics.md`)". The correction states
the list now exists; it removes nothing and changes no contract a reader relies on.

## Clause

`designs/01-project-structure/modules.md:165`, the `SyncStagingCommand` row.

**OLD**

> It writes no `done` commit and builds no drift list: a merged Setup Story's status-only `done` commit
> belongs to the Story merge path (Epic 5), and the Blueprint drift list is Story 6.6's (`epics.md`)

**NEW**

> It writes no `done` commit: a merged Setup Story's status-only `done` commit belongs to the Story
> merge path (Epic 5). After a clean merge it also reads the plan and every referenced Blueprint section
> at the merged tree and runs `blueprint_drift` (Story 6.6): `blueprint:drift` lists each affected Story
> with its changed `<doc>#<anchor>` sections, a `done` Story gets one `notice` to the Delivery Manager
> keyed by the Story and the content digest of its drifted sections, and a failed read opens
> `blueprint:drift:unreadable` instead of claiming no drift

## Evidence

- `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py` — the drift read and the
  two inbox items after `_merge_staging`.
- `runtime/celestia/modules/delivery/usecases/blueprint_drift_report.py` — `drift_at` and
  `reconcile_drift`, shared with the merge path.
- `runtime/celestia/shared/domain/rules/blueprint_drift.py` — the rule and `Drift.digest`.
- Story 6.6 spec, `## Verification`: AC 1 tests and UAT `TC-6.6-01`, `TC-6.6-04` PASS on
  `tests/uat/run/2026-11-07-02/`.

## Not in this proposal

The `AD-11` writer table is unchanged: the runner writes `registry/health.json`, and the sync handler
runs in the runner. No error code, no record kind, and no schema changes.
