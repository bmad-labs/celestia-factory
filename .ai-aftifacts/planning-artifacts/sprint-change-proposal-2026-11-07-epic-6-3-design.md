---
title: 'Design correction: the retrospective path after Story 6.3'
status: superseded
superseded_by: sprint-change-proposal-2026-11-09-epics-6-7-design-batch.md
created: '2026-11-07'
tier: detail
owner_story: '6.3'
---

# Design correction — the retrospective path

**Why a proposal.** `AGENTS.md` forbids a design edit during build. Story 6.3 added the unit-end notice,
the `retro/*` PR kind and the verdict for a Story-less PR. Six design lines and one catalogue row now
state less than the code does. Each clause below is additive: no contract is removed or renamed.

**Tier: detail.** Boundaries: AD-6's Retrospective paragraph (the Retro PR carries only the three
output classes and merges on the Review Lead's verdict), AD-11 (the runner and the owning Agent write
each record), AD-23's Retro row (author, paths, target, merger). Every clause states a mechanism those
lines already require.

## Clauses

**1. `designs/01-project-structure/modules.md:150`, the merge row of `ExecuteRequestUseCase`.**
OLD: "no other command from this path".
NEW: "it also sends `AnnounceRetroCommand` when the merged PR closes a work unit (Story 6.3)".

**2. `modules.md:163`, the delivery commands-owned table.**
NEW row: `AnnounceRetroCommand` | `delivery` (merge path), `story` (a `parked` move) | `AnnounceRetroHandler` → `AnnounceRetroUseCase` | `{story_id, ending}`. The use case writes one `notice` to `delivery-manager`, keyed `runner:retro:<unit>:<story-id>:<ending>`, then one wake.

**3. `modules.md:283`, the `SetRunStateUseCase` row.**
NEW clause: "on a move to `parked` it sends `AnnounceRetroCommand`, and a refused send logs without failing the park (Story 6.3)".

**4. `designs/01-project-structure/shared-domain.md:58`, the rules table.**
NEW row: `retro_pr_only` | changed paths + the head tree → `ok`, or the first path that is not a Retro output, `sprint-status.yaml` when the head tree lacks it, or `NO_RETRO_DOCUMENT` | AD-23 Retro row.

**5. `designs/01-project-structure/error-codes.md:40`, `CF412`.**
OLD: "A Plan PR changes a path that is not a Ticket Tree file."
NEW: "A Plan PR changes a path that is not a Ticket Tree file, or a Retro PR changes a path that is not a retrospective output (or omits `sprint-status.yaml`)."
The same row's raised-by cell gains "`merge` (Retro PR), `retro_pr_only`".

**6. `designs/03-ingress-api/agent.review.verdict.md:7` and `:20`.**
OLD: "`plan/*`".
NEW: "`plan/*` or `retro/*`". A Story id with either head answers `CF101`.

**7. `designs/README.md`, the item-key catalogue.**
NEW: `runner:retro:<unit>:<story-id>:<ending>`, ending `parked` or `merged`; one item per unit, Story and ending.

## Evidence

- `runtime/celestia/modules/delivery/usecases/announce_retro_usecase.py`
- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` (`_merge_retro`, `_retro`)
- `runtime/celestia/shared/domain/rules/plan_retro.py`, `retro_pr_only.py`
- Story 6.3 spec, `## Verification`; UAT `TC-6.3-01…05` PASS on `tests/uat/run/2026-11-07-03/` and `2026-11-07-04/`.

## Open, not proposed

`epics.md:1730` and AD-6 say `-H <spec folder path>` for a quick unit. The installed BMAD skill accepts a
named folder as stories mode, but whether it takes the folder after `-H` is unproven without a live run.
No wording change is proposed until a live run settles it; Story 6.3 records the gap as BLOCKED.
