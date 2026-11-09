---
title: 'Design correction: the cost reading and the budget history after Story 7.1'
status: superseded
superseded_by: sprint-change-proposal-2026-11-09-epics-6-7-design-batch.md
created: '2026-11-07'
tier: detail
owner_story: '7.1'
---

# Design correction — three clauses Story 7.1 needs

**Why a proposal.** `AGENTS.md` forbids a design edit during build. Story 7.1 stores two cache counts on
a cost reading, keeps a month of day totals in `budget.json`, and carries the move's request id in the
cost command. The design package names none of the three clauses. This proposal records the exact change for the
User to apply, or to reject.

**Tier: detail.** No boundary moves: `epics.md:1801-1807` already asks for both cache counts on a stored
reading and a cost per Role and Story; AD-13 already says "Each stored reading also keeps
`prompt_cache.cache_write_tokens` and `recache_tokens_if_cold`" and "sums the cost per Role, per Story
and per day into `.factory/budget.json`". Story 7.1 makes the code match those sentences.

## Clause 1 — `P_COST_READING` keeps the two cache counts

`designs/02-factory-records/P_COST_READING.schema.json`, `readings.items.properties`.

**ADD** after `cost_usd`:

```json
          "cache_write_tokens": {
            "type": "integer",
            "minimum": 0,
            "description": "Prompt-cache tokens written, when the status line reported them (AD-13)"
          },
          "recache_tokens_if_cold": {
            "type": "integer",
            "minimum": 0,
            "description": "Tokens a cold wake would re-read, when the status line reported them (AD-13)"
          }
```

Both are optional: a status line that reports neither writes neither key. `designs/02-factory-records/`
is rendered from the schema: `python3 tools/render_records.py` refreshes `cost.reading.md`,
`cost.reading.schema.json` and the README index.

## Clause 2 — `budget.json` keeps the day totals

`designs/06-data-modeling/budget.jsonc`.

**ADD** after `by_role`:

```jsonc
  "history": {                                      // one entry per day, 31 days kept: the day's spend per Role
    "2026-11-06": { "dev": 21.2, "validator": 6.4, "review-lead": 15.1, "delivery-manager": 3.1, "po": 2.2, "architect": 0.6, "operations-director": 2.8 }
  },
```

**REPLACE** the last comment line:

OLD

```jsonc
  // Not stored: per-Story cost. It lives in runs/<story-id>/cost.jsonl (cost.reading, cost.summary).
```

NEW

```jsonc
  // Not stored: per-Story cost. It lives in runs/<story-id>/cost.jsonl (cost.reading, cost.summary).
  // history is the only copy of a past day's totals: a Story that merges a day later splits the shared
  // Roles' cost of each day it was active from here.
```

The meter pass upserts today's `by_role` into `history` and drops a day older than
`COST_HISTORY_DAYS` (`shared/domain/constants/limits.py`, 31 days). The file is a snapshot with no
schema: `Budget.from_document` ignores a key it cannot read, so an older file without `history` still
loads.

## Clause 3 — `RecordRunCostCommand` carries the move's request id

`designs/01-project-structure/modules.md`, the `metering` "Commands owned" row for
`RecordRunCostCommand`.

OLD

> | `RecordRunCostCommand` | `story`, `delivery` | Delegates to `RecordRunCostUseCase` | `{story_id, state}` |

NEW

> | `RecordRunCostCommand` | `story`, `delivery` | Delegates to `RecordRunCostUseCase`; the reading's request id is `runner:cost:<request_id>`, so a replay of the move writes no second reading | `{story_id, state, request_id}` |

## Evidence

- `runtime/celestia/modules/metering/usecases/record_run_cost_usecase.py` — one `cost.reading` per
  move, keyed by the move, holding each session's `cache_write_tokens` and `recache_tokens_if_cold`
  when the status line reported them.
- `runtime/celestia/shared/domain/entities/budget.py` — `history`, written at most once per day.
- `runtime/celestia/modules/metering/usecases/sum_meters_usecase.py` — the upsert and the 31-day pruned
  write.
- `runtime/celestia/modules/metering/usecases/summarize_story_cost_usecase.py` — the overhead split that
  reads `history`.
- Tests `runtime/celestia/modules/metering/usecases/test_record_run_cost_usecase.py`,
  `test_summarize_story_cost_usecase.py`, `test_sum_meters_usecase.py`, and
  `runtime/celestia/shared/files/repositories/test_schemas.py`, which holds the shipped schema to the
  design plus exactly these two properties until this proposal lands.
- UAT `tests/uat/testcases/TC-7.1-01-…md` and `TC-7.1-02-…md`.

## Not in this proposal

- No new record kind, no new `CF` code, no schema for `budget.json`.
- `cost.summary` and its fields are unchanged: the design already carries every field Story 7.1 writes.
- The `AD-11` and `AD-13` text is unchanged: both already say what this Story builds.
