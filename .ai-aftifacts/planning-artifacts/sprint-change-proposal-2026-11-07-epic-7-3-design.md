---
title: 'Design correction: the daily review trigger after Story 7.3'
status: superseded
superseded_by: sprint-change-proposal-2026-11-09-epics-6-7-design-batch.md
created: '2026-11-07'
tier: detail
owner_story: '7.3'
---

# Design correction — the daily review trigger

**Why a proposal.** Story 7.3 built the daily review notice. The design rows name a `clocks` use case
on a `daily` timer that also publishes the Wiki. No `daily` timer exists, `PublishWikiCommand` belongs
to Story 7.7, and the AC asks for the first loop of the day.

**Tier: detail.** Boundary: AD-12 ("the runner owns every clock and wakes Agents"); the AC at
`epics.md` Story 7.3 states "the first loop of a day".

## Clauses

1. `modules.md:100` — OLD `StartDailyReviewUseCase` / timer `daily` / sends `PublishWikiCommand`; NEW `AnnounceDailyReviewUseCase` in `knowledge`, on the `loop`, writes one `inbox.item` `item: daily-review` keyed `runner:daily-review:<local day>` to `operations-director`, then one `WakeAgentCommand`; no publish.
2. `modules.md:107` — remove the `PublishWikiCommand` row; Story 7.7 owns the publish.
3. `modules.md:89` — drop `daily` from the `ClocksController` timer list; the runner registers `tick`, `loop` and `token`.
4. `modules.md:243-245` — add the daily-review row to the knowledge writes table.

## Evidence

- `runtime/celestia/modules/knowledge/usecases/announce_daily_review_usecase.py`
- `runtime/celestia/shared/domain/rules/daily_review.py`
- Story 7.3 spec; UAT `TC-7.3-01`, `TC-7.3-02` PASS on `tests/uat/run/2026-11-07-13/`.
