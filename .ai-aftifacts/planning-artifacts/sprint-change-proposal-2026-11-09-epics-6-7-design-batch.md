---
title: 'Design correction batch: Epics 6 and 7 build drift'
status: proposed
created: '2026-11-09'
tier: detail
owner_stories: ['6.3', '6.4', '6.6', '7.1', '7.3', '7.7']
supersedes:
  - sprint-change-proposal-2026-11-07-epic-6-3-design.md
  - sprint-change-proposal-2026-11-07-epic-6-4-design.md
  - sprint-change-proposal-2026-11-07-epic-6-6-design.md
  - sprint-change-proposal-2026-11-07-epic-7-1-cost.md
  - sprint-change-proposal-2026-11-07-epic-7-3-design.md
---

# Design correction batch — Epics 6 and 7

## 1. Issue summary

Five proposals from 2026-11-07 wait for the User. A check against `main` @ `373c442` found that
none can be applied as written:

- Some OLD text cites a wrong line or a wrong file.
- Some NEW text says what the code does not do.
- Stories that merged later (7.1, 7.7) made parts of them out of date.
- Each proposal misses design lines that the same code also made stale.
- Three proposals need a code or test edit in the same commit. Without that edit, `pytest` fails.

Two proposals (6.3, 6.4) also change the same sentence at `modules.md:150`.

This batch replaces all five. It gives each change as exact OLD/NEW text and adds the missed lines.
It also lists the code, test and record edits that must go in the same commit.

`D` below means
`.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs`.

## 2. Impact analysis

- **Epics.** No Epic, Story or acceptance criterion changes. `epics.md` is not edited.
- **PRD and spine.** No change. One spine conflict is out of scope; see section 6.
- **Design package.** Detail rows only, in 11 files. No contract is removed or renamed. No new record
  kind. No new `CF` code. Two code meanings get longer: `CF412` and `CF413`. One snapshot schema gets
  a new optional key: `budget.json` `history`.
- **Code.** Two message strings in `runtime/celestia/utils/error_codes.py`. One test file,
  `runtime/celestia/shared/files/repositories/test_schemas.py`. No behaviour change.
- **Records.** Story 7.3 spec and `tests/uat/test-plan.md` show `NOT RUN` for cases that passed.

## 3. Recommended approach

**Direct adjustment.** Apply every clause in section 4 in one commit on a `docs/` branch. Then run
the renderers and the four project checks. Risk is low: the code already does what the NEW text
says. Every clause was checked against the code at the cited `file:line`.

## 4. Detailed change proposals

### 4.1 `D/01-project-structure/modules.md`

**M1 — `:60`, `sessions` Controller row.**

OLD

```
| Controller | `SessionsController`: JSON-RPC `hook.session-start`, `agent.final-save`; timer `tick` |
```

NEW

```
| Controller | `SessionsController`: JSON-RPC `hook.session-start`, `agent.final-save`; timers `tick`, `loop` (`sessions.epic-restart`) |
```

Why: `sessions_module.py:41` registers `"loop": {"sessions.epic-restart": controller.epic_restart}`.

**M2 — `:68`, `ConfirmFinalSaveUseCase` row, the Does cell.**

OLD

```
Marks the shutdown step done, so the stop goes on before its timeout
```

NEW

```
Marks the shutdown step done, so the stop goes on before its timeout; on an `epic-restart` step with no `handover.written` of scope `epic` since its notice (`epic_handover_written`), logs the missed Epic Handover Note and never refuses the save
```

Why: `confirm_final_save_usecase.py:53-54` and `:58-70`.

**M3 — `:71`, `RestartOnSignalUseCase` row, the Does cell.**

OLD

```
At a safe point, restarts a session past its compaction, RSS or age limit (`signal-restart`)
```

NEW

```
At a safe point, restarts a session past its compaction, RSS or age limit (`signal-restart`); relaunches each ended step of a `restart` record, with no `--resume` when the step's `relaunch.fresh` is true (Epic restart)
```

Why: `restart_on_signal_usecase.py:163-170` relaunches done steps. `relaunch.py:33`:
`resume_session_id = None if fresh else session_id`.

**M4 — new row after `:72` (`CompactSessionUseCase`).**

```
| `EpicRestartUseCase` | `EpicRestartHandler`; timer `loop` (`sessions.epic-restart`, retries each pending ask) | FR-35, AD-1. Waits while the unit still runs a Story (`unit_still_running`), a Story is in `validating` or `reviewing` (`review_in_flight`), a Role is not idle, the plan does not read, or another stop owns `registry/stop.json`; a waiting ask is saved to `registry/epic-restart.json`. Else sends one `notice` per Role (Delivery Manager, Review Lead) keyed `runner:notice:epic-restart:<unit>:<last story>:<role>` (`epic_restart_key`), whose text names `celestia handover write --scope epic` before the final save; then writes one `restart`-mode record with a `NOTICE` step per Role, `end_reason: epic-restart` and `relaunch.fresh: true`. The tick's stop order ends each session (AD-1) and `RestartOnSignalUseCase` relaunches it. Drops the ask when every Role shows a landed restart (`epic_session_ended`); after 20 tries (`ATTEMPT_CAP`) opens the health problem `epic-restart:<unit>` and drops the ask. If lost: the `loop` entry retries the ask | — |
```

Why: `epic_restart_usecase.py:97-124` (`execute`), `:126-130` (`retry`), `:132-170` (`_land`),
`:340-355` (cap and `_give_up`).

**M5 — `:79`, `StopSessionCommand` row, the Sent by cell.**

OLD

```
| `StopSessionCommand` | `control`, `delivery`, `EpicRestartHandler` |
```

NEW

```
| `StopSessionCommand` | `control`, `delivery` |
```

Why: `epic_restart_handler.py:16` only calls `self._epic_restart.execute(command.work_unit)`.

**M6 — `:80`, `WakeAgentCommand` row, the Sent by cell.**

OLD

```
`control`, `clocks`, `delivery`, `metering`, `observing`, `talk`, `help`, `story`, this module
```

NEW

```
`control`, `clocks`, `delivery`, `metering`, `observing`, `knowledge`, `talk`, `help`, `story`, this module
```

Why: `announce_daily_review_usecase.py:55` sends `WakeAgentCommand(OPERATIONS_DIRECTOR, DAILY_REVIEW)`.

**M7 — `:81`, `EpicRestartCommand` row.**

OLD

```
| `EpicRestartCommand` | `delivery` (Retro PR merged) | Logic in handler: `StopSessionCommand` (`epic-restart`) then `LaunchSessionCommand` for the DM and the Review Lead; each new session reads its Handover Note first (FR-35) | `{work_unit}` |
```

NEW

```
| `EpicRestartCommand` | `delivery` (Retro PR merged, also on a replay) | Delegates to `EpicRestartUseCase`; each new session reads its Handover Note first (FR-35) | `{work_unit}` |
```

**M8 — `:89`, `clocks` Controller row.**

OLD

```
| Controller | `ClocksController`: timers `loop` (60 s), `tick` (inbox re-wake part), `daily` |
```

NEW

```
| Controller | `ClocksController`: timers `loop` (60 s), `tick` (inbox re-wake part) |
```

Why: `runner_app.py:457` registers only `{"tick": [], "loop": [], "token": []}`; `token` belongs to
`publishing`.

**M9 — `:100`, delete the `StartDailyReviewUseCase` row.** The daily review moved to `knowledge`
(M21). The Wiki publish moved to `publishing` (M19).

**M10 — `:106`, `WakeAgentCommand` row, the When cell.**

OLD `clock moves, deadlines, digests, daily review` → NEW `clock moves, deadlines, digests`

**M11 — `:107`, delete the `PublishWikiCommand` row.** `clocks` sends no `PublishWikiCommand`.

**M12 — `:132`, `RecordRunCostCommand` row.**

OLD

```
| `RecordRunCostCommand` | `story`, `delivery` | Delegates to `RecordRunCostUseCase` | `{story_id, state}` |
```

NEW

```
| `RecordRunCostCommand` | `story`, `delivery` | Delegates to `RecordRunCostUseCase`; the reading's request id is `runner:cost:<request_id>`, so a replay of the move writes no second reading | `{story_id, state, request_id}` |
```

Why: `record_run_cost_command.py:10-12`; `record_run_cost_usecase.py:65`.

**M13 — `:142`, `delivery` Writes row.**

OLD

```
`lab.created`, `lab.destroyed`, `worktrees.json`;
```

NEW

```
`lab.created`, `lab.destroyed`, `inbox.item` (PO and DM notices: `main` moved, Blueprint drift, retrospective due), `worktrees.json`;
```

**M14 — `:150`, the `merge` row. One rewrite for Stories 6.3, 6.4, 6.6, 7.1 and 7.7.**

OLD

```
After commit: no other command from this path — `cost.summary` belongs to Story 7.1, the readiness grade to the `delivery` loop (Story 5.9), the Wiki publish to Story 7.7 and the Epic restart to Story 6.3, and each Story sends its own. If lost: `ReconcileRunsUseCase` replays from the last record; outside-action keys find done work. A Plan PR takes AD-16's Plan branch: a Decision Record at the head SHA instead of a grade (`CF401`), `plan_pr_only` (`CF412`), one `approved_by` commit, no `done` commit.
```

NEW

```
After commit: `RecordRunCostCommand` for `merging` and `merged`, `AnnounceRetroCommand` `{story_id, ending: merged}` (also on a replayed merge; its key writes nothing twice) and `SummarizeStoryCostCommand`; a refused send is logged and never fails the merge. The readiness grade belongs to the `delivery` loop (Story 5.9). If lost: `ReconcileRunsUseCase` replays from the last record; outside-action keys find done work. A Plan PR takes AD-16's Plan branch: a Decision Record at the head SHA instead of a grade (`CF401`), `plan_pr_only` (`CF412`), one `approved_by` commit, no `done` commit; after the merge it reads the Blueprint drift at the fetched `origin/staging` tip (`blueprint_drift`). A `retro/*` PR takes AD-23's Retro row: `retro_pr_only` (`CF412`), `staging_move_harmless` (`CF402`), the Review Lead's `approve` verdict at the head SHA, and no Decision Record, grade, `approved_by` commit or `done` commit; after the merge, and again on a replay of a merged PR, it sends `EpicRestartCommand` `{work_unit}` and `PublishWikiCommand` `{reason: retro}`, and a refusal of either is logged, never raised.
```

Why: `execute_request_usecase.py:1198`, `:1225` (`_cost`), `:1067`, `:1101` (`_retro`, `_summarize`),
`:914-932` (`_reconcile_blueprint`), `:766-813` (`_merge_retro`), `:1228-1255` (`_epic_restart`,
`_publish_wiki`), `:1909-1920` (`_check_retro_paths`).

**M15 — new row after `:157` (`GradeReadinessUseCase`).**

```
| `AnnounceRetroUseCase` | `AnnounceRetroHandler` | FR-31: when the Story is its unit's last (`last_story_of_unit`), writes one `notice` to `delivery-manager` keyed `runner:retro:<unit>:<story-id>:<ending>`, naming `bmad-retrospective <target>` and the previous unit's retrospective that `origin/staging` holds; after commit one `WakeAgentCommand`, only when the item is new. A plan that does not read writes nothing | — |
```

Why: `announce_retro_usecase.py` `execute` and `_announce`; key from `plan_retro.py:31`.

**M16 — `:165`, `SyncStagingCommand` row, the Handler pattern cell.**

OLD

```
It writes no `done` commit and builds no drift list: a merged Setup Story's status-only `done` commit belongs to the Story merge path (Epic 5), and the Blueprint drift list is Story 6.6's (`epics.md`)
```

NEW

```
It writes no `done` commit: a merged Setup Story's status-only `done` commit belongs to the Story merge path (Epic 5). After a clean merge it also reads the plan and every referenced Blueprint section at the merged tree and runs `blueprint_drift` (Story 6.6): the health problem `blueprint:drift` lists each affected Story with its changed `<doc>#<anchor>` sections; a `done` Story gets one `notice` to the Delivery Manager keyed `runner:blueprint-drift:<story-id>:<digest>`, the content digest of its drifted sections; with drift, the PO `notice` also names the affected Stories and its id adds that digest; a failed read opens the health problem `blueprint:drift:unreadable` instead of claiming no drift
```

Why: `sync_staging_handler.py:86-104`, `:134`, `:144`, `:216-222`; `blueprint_drift_report.py:24`, `:72`,
`:78-84`.

**M17 — new row after `:165`.**

```
| `AnnounceRetroCommand` | `delivery` (merge path), `story` (a `parked` move) | Delegates to `AnnounceRetroUseCase` | `{story_id, ending}` |
```

**M18 — `:196`, `PublishWikiCommand` row, the Sent by cell.**

OLD `` `clocks`, `delivery` `` → NEW `` `publishing` (timer `loop`), `delivery` (a Retro PR merged) ``

**M19 — new row after `:190` (`PrepareStateUseCase`).**

```
| `PublishWikiUseCase` | timer `loop`, after `PrepareStateUseCase` | Sends `PublishWikiCommand` when `registry/wiki-publish.json` holds a pending publish, or when the `.factory/wiki/` digest (`wiki_digest`) differs from the last published one; an unchanged Wiki writes nothing. It runs before `knowledge.daily-review` on the same loop (AD-4) | `PublishResponse` |
```

Why: `publish_wiki_usecase.py:33-42`; `publishing_controller.py:25-33`.

**M20 — `:237`, `knowledge` Writes row.**

OLD `` `inbox.item` (lint notices) `` → NEW `` `inbox.item` (lint notices, the `daily-review` item) ``

**M21 — new row after `:244` (`LintWikisUseCase`).**

```
| `AnnounceDailyReviewUseCase` | timer `loop` (`knowledge.daily-review`) | FR-23: once a local day, appends one `inbox.item` `item: daily-review` to the Operations Director keyed `runner:daily-review:<local day>`, `ref` the Factory Wiki folder, its summary naming `reports/<day>.md`; after commit one `WakeAgentCommand`. If lost: the next loop finds no item for the day and writes it | — |
```

Why: `announce_daily_review_usecase.py:40-57`; `daily_review.py:20-38`; `knowledge_module.py:29-32`.

**M22 — `:285`, `SetRunStateUseCase` row, the Does cell.**

OLD

```
`claimed` also runs `can_claim`; `reviewing` also needs CI green and the App Validator passed at that SHA (`CF304`, read through `GitHubApi`); after commit `RecordRunCostCommand`, and on `claimed` `DispatchStoryCommand`.
```

NEW

```
`claimed` also runs `can_claim`, with the pending asks of `registry/epic-restart.json` (a file that does not read refuses `CF413` `epic-restart`); `reviewing` also needs CI green and the App Validator passed at that SHA (`CF304`, read through `GitHubApi`); after commit `RecordRunCostCommand`, on `claimed` `DispatchStoryCommand`, and on `parked` `AnnounceRetroCommand` `{story_id, ending: parked}` (a `FactoryError` or `OSError` from that send is logged and does not fail the park).
```

Why: `set_run_state_usecase.py:127-130`, `:216-226`, `:359-372`; `announce_retro_command.py:8`
`RETRO_EDGE_FAILURES = (FactoryError, OSError)`.

**M23 — new row after `:295` (story Commands sent).**

```
| `AnnounceRetroCommand` | `delivery` | a `parked` move |
```

### 4.2 `D/01-project-structure/shared-domain.md`

**S1 — new row after `:22` (`Config`), Entities table.**

```
| `EpicRestartAsk` | `registry/epic-restart.json` | One waiting Epic restart: `work_unit`, `story_id` (the unit's last Story; absent while the plan has not read), `requested_at`, `attempts`. Runner only |
```

Why: `shared/domain/entities/epic_restart_ask.py:17-27`.

**S2 — `:46`, `pr_grade` row, Input → output cell.**

OLD

```
CI results, App Validator results, verdict, risk flags at one SHA → `gold`, `silver` or `bronze` + reasons
```

NEW

```
CI results, App Validator results, verdict, risk flags and the Story's drifted Blueprint sections at one SHA → `gold`, `silver` or `bronze` + reasons; any drifted section is Bronze (`stale-blueprint`)
```

Why: `pr_grade.py:27`, `:48`, `:92-93`.

**S3 — `:50`, `can_claim` row, Input → output cell.**

OLD `` Story, plan, running Stories, budget, plan limits, `paused` → `yes` or the refusing code ``

NEW `` Story, plan, running Stories, budget, plan limits, `paused`, the units with a pending Epic restart → `yes` or the refusing code ``

Why: `can_claim.py:143-149`.

**S4 — new row after `:58` (`plan_pr_only`).**

```
| `retro_pr_only` | changed paths of a PR diff, and every path of its head tree → `ok`; else the first path that is not a Retro output; else, when no changed retrospective document stays in the head tree, that document, the first path, or `NO_RETRO_DOCUMENT`; else `sprint-status.yaml` when the head tree lacks it | AD-23 Retro row; caller `ExecuteRequestUseCase` merge, Retro branch |
```

Why: `retro_pr_only.py:25`, `:31-46`.

**S5 — `:59`, `blueprint_drift` row, Input → output cell.**

OLD `` `blueprint_refs` + current section hashes → affected Story ids (the hash rule is below) ``

NEW `` `blueprint_refs` + current section hashes → one `Drift` per affected Story: its id, its changed `<doc>#<anchor>` sections, and their content digest (the hash rule is below) ``

Why: `blueprint_drift.py:21-31`, `:69-70`.

**S6 — new row after S5.**

```
| `epic_restart` | plan, run states, records → `EPIC_RESTART_ROLES` (Delivery Manager, Review Lead); `unit_last_story`; `unit_still_running` and `review_in_flight` (the blocker text, or None); `epic_restart_key` (`runner:notice:epic-restart:<unit>:<last story>:<role>`); `epic_restart_notice` (the notice line); `epic_handover_written` and `epic_session_ended` (bool, from the records since the notice) | FR-35, AD-1 |
```

Why: `epic_restart.py:34`, `:37-97`.

**S7 — new row after `:118` (`WikiLintDayRepository`).**

```
| `EpicRestartRepository` | `JsonEpicRestartRepository` (`registry/epic-restart.json`) | `read() -> tuple[EpicRestartAsk, ...]`, `save(asks)`. Runner only, never committed |
```

Why: `shared/domain/repositories/epic_restart_repository.py:6-17`.

### 4.3 `D/01-project-structure/error-codes.md` and `runtime/celestia/utils/error_codes.py`

`utils/test_error_codes.py:19-31` requires the code message to equal the design meaning, byte for byte.
So each row below changes in both files, in the same commit.

**E1 — `CF412`, `error-codes.md:40` and `error_codes.py:137`.**

OLD meaning

```
A Plan PR changes a path that is not a Ticket Tree file; move that change to a Story PR
```

NEW meaning

```
A Plan, Retro or Wiki publish PR changes a path its kind may not carry, and the message names it: a Plan PR carries Ticket Tree files only, a Retro PR only retrospective outputs with one retrospective document and `sprint-status.yaml` kept, a Wiki publish PR only `factory_wiki_path`; move that change to its own PR
```

Raised-by cell OLD `` `merge` (Plan PR), `plan_pr_only` ``
→ NEW `` `merge` (Plan PR, Retro PR), `plan_pr_only`, `retro_pr_only`, `PublishWikiCommand` (`wiki_publish_only`) ``

Why: `CF412` is raised at `execute_request_usecase.py:1904` (Plan), `:1916` (Retro) and
`publish_wiki_handler.py:161`, `:185` (Wiki publish). Each call site keeps its own message.

**E2 — `CF413`, `error-codes.md:41` and `error_codes.py:142`.**

OLD meaning ends

```
the Lab loop cap, the Review Cycle cap, or the Lab's parked-Story cap
```

NEW meaning ends

```
the Lab loop cap, the Review Cycle cap, the Lab's parked-Story cap, or a pending Epic restart of another work unit (`epic-restart`)
```

Why: `can_claim.py:143-149`.

### 4.4 `D/README.md`

**R1 — `:164`, the `claimed` row, the claim order.**

OLD

```
and the Lab holds fewer than 2 other parked Stories (each `CF413`); the Factory is not paused (`CF410`);
```

NEW

```
and the Lab holds fewer than 2 other parked Stories (each `CF413`); no Epic restart ask is pending for another work unit (`CF413`); the Factory is not paused (`CF410`);
```

Why: `can_claim.py:143-149` checks the Epic restart after the parked-Story cap and before the pause.

### 4.5 `D/01-project-structure/README.md`

**P1 — `:73`.** OLD `# tick 5 s, loop 60 s, daily, token 55 min` → NEW `# tick 5 s, loop 60 s, token 55 min`

**P2 — `:124`, the `registry/` line.** OLD ends `stop.json, meter.json, runtime.json` → NEW ends
`stop.json, meter.json, runtime.json, epic-restart.json, wiki-lint.json, wiki-publish.json`

Why: `factory_home.py:50-61`. `wiki-lint.json` (Story 7.2) and `wiki-publish.json` (Story 7.7) are
missing from the line too.

**P3 — `:148`, `sessions` row.** OLD `` timer `tick` `` → NEW `` timers `tick`, `loop` ``

**P4 — `:149`, `clocks` row.**

OLD `` | `clocks` | business | runner | timers `loop`, `daily` | `sessions`, `publishing` by command | ``

NEW `` | `clocks` | business | runner | timers `loop`, `tick` | `sessions` by command | ``

**P5 — `:155`, `knowledge` row.**

OLD `` | `knowledge` | business | runner | JSON-RPC `agent.wiki.*` | repositories only | ``

NEW `` | `knowledge` | business | runner | JSON-RPC `agent.wiki.*`; timer `loop` | `sessions` by command | ``

### 4.6 `D/03-ingress-api/_api.json` (source; then render)

**A1 — `:2727`, `agent.review.verdict` description.**

OLD `"Review Lead only: approve or send back one PR SHA, a Story PR or a `plan/*` PR. Posts …"`

NEW `"Review Lead only: approve or send back one PR SHA, a Story PR, a `plan/*` PR or a `retro/*` PR. Posts …"`

**A2 — `:2737`, `story_id` description.**

OLD `"… Absent for a `plan/*` PR, which is keyed by `pr` and `sha`"`

NEW `"… Absent for a `plan/*` or `retro/*` PR, which is keyed by `pr` and `sha`; a Story id with either head answers `CF101`"`

Then, from `D`: `python3 tools/render_api.py`. It regenerates `rpc/agent.review.verdict.md`,
`.schema.json`, `rpc/openrpc.json`, and the `CF412`/`CF413` text it reads from `error-codes.md`.

Why: `submit_verdict_usecase.py:221-233`.

### 4.7 `D/02-factory-records/P_COST_READING.schema.json` (source; then render)

**C1 — `readings.items.properties`.** Replace

```json
          "cost_usd": {
            "$ref": "../06-data-modeling/_common.schema.json#/$defs/usd",
            "description": "Cumulative session cost at this moment"
          }
```

with

```json
          "cost_usd": {
            "$ref": "../06-data-modeling/_common.schema.json#/$defs/usd",
            "description": "Cumulative session cost at this moment"
          },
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

Both keys are optional. Then, from `D`: `python3 tools/render_records.py`. Only `cost.reading.md`
changes (two rows); the other generated files `$ref` the `P_*` file.

Why: the shipped copy `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_COST_READING.schema.json:39-47`
already holds this block. The writer is `record_run_cost_usecase.py:146-149`.

### 4.8 `D/06-data-modeling/` — `budget.json` `history`

**B1 — `budget.schema.json`, new property after `by_role`.** The schema has
`"additionalProperties": false` (`:96`), so without this a file with `history` is invalid.

```json
    "history": {
      "type": "object",
      "propertyNames": {
        "type": "string",
        "format": "date"
      },
      "additionalProperties": {
        "type": "object",
        "propertyNames": {
          "$ref": "_common.schema.json#/$defs/Role"
        },
        "additionalProperties": {
          "$ref": "_common.schema.json#/$defs/usd"
        }
      },
      "maxProperties": 31,
      "description": "Each kept local day's spend per Role, today included; COST_HISTORY_DAYS days kept (AD-13)"
    },
```

`history` stays out of `required`: a file from before Story 7.1 has none.

**B2 — `budget.jsonc`, new line after `:8` (`by_role`).**

```jsonc
  "history": {                                      // one entry per local day, 31 kept, today included: the day's spend per Role
    "2026-11-01": { "dev": 21.2, "validator": 6.4, "review-lead": 15.1, "delivery-manager": 3.1, "po": 2.2, "architect": 0.6, "operations-director": 2.8 },
    "2026-11-02": { "dev": 9.1, "validator": 4.2, "review-lead": 7.7, "delivery-manager": 3.9, "po": 2.5, "architect": 0.8, "operations-director": 3.2 }
  },
```

**B3 — `budget.jsonc:3`, Readers.** OLD `Readers: claim check (can_claim), status, daily review.`
→ NEW `Readers: claim check (can_claim), status, daily review, merge (cost.summary overhead).`

**B4 — `budget.jsonc:14`, after the last comment line, add:**

```jsonc
  // history is the only copy of a past day's totals: a Story that merges a day later splits the shared
  // Roles' cost of each day it was active from here. Each meter pass that changes a value replaces today's entry.
```

**B5 — `budget.example.json`, new key after `by_role`.** Same two entries as B2, so
`tools/check_data.py` proves the schema accepts them.

Why: `budget.py:32`, `:94-109`; `sum_meters_usecase.py:76`, `:137-139`; `limits.py:12`
`COST_HISTORY_DAYS = 31`; `summarize_story_cost_usecase.py` reads `history`.

### 4.9 `D/01-project-structure/configuration.md`

**G1 — "Fixed timings and limits", new row after `:109` (`Transcript keep`).**

```
| Cost history keep | 31 days (`COST_HISTORY_DAYS`) | AD-13, FR-23: a Story that merges up to a month after its first move still splits each active day's shared-Agent cost |
```

### 4.10 Code and test edits in the same commit

**K1 — `runtime/celestia/utils/error_codes.py:137` and `:142`.** The E1 and E2 meanings, verbatim.

**K2 — `runtime/celestia/shared/files/repositories/test_schemas.py`.** After C1 the design block no
longer appears in the design file, so the pending checks fail. Remove:

- the comment above `PENDING_DESIGN_CORRECTIONS` and the dict itself (`:18-41`);
- the pending branch in `test_should_equal_the_design_schema_when_a_copy_ships`, so it asserts
  `shipped == expected` for every file;
- `test_should_read_the_corrected_document_as_json_when_a_pending_correction_is_declared`, which then
  has nothing to check.

### 4.11 Record edits in the same commit

**K3 — `.ai-aftifacts/implementation-artifacts/spec-7-3-daily-report.md:147-153`.** Replace the sentence "Neither has run: no VM run was made for this Story." (it wraps across
`:147-148`) with "Both ran on the VM in `tests/uat/run/2026-11-07-13/`."
Status cells: `TC-7.3-01` → `PASS 2026-11-07 (run 2026-11-07-13), 15/15`; `TC-7.3-02` →
`PASS 2026-11-07 (run 2026-11-07-13), 17/17 mechanical; the analysis prose is BLOCKED (no harness runs a live Operations Director turn)`.

**K4 — `tests/uat/test-plan.md:473-474`.** Same two status values as K3.

**K5 — the five superseded proposals.** Set `status: superseded` and add
`superseded_by: sprint-change-proposal-2026-11-09-epics-6-7-design-batch.md`.

## 5. Implementation handoff

**Scope: Minor.** The Developer agent applies it directly.

Steps, on branch `docs/epics-6-7-design-batch`:

1. Apply 4.1 to 4.11.
2. From `D`: `python3 tools/render_records.py`, then `python3 tools/render_api.py`.
3. From `D`: `uv run --with jsonschema --with referencing --with rfc3339-validator --with ruamel.yaml python tools/check_data.py`.
4. From the repo root, the four project checks: `ruff format --check`, `ruff check`, `pytest`,
   `node --test "installer/**/test_*.mjs"`.
5. Show the User the diff. Commit only after the User says yes.

**Success criteria:**

- Every OLD text above is gone from its file. Every NEW text is present.
- `pytest` passes, including `test_error_codes.py` and `test_schemas.py`.
- `check_data.py` passes on `budget.example.json` with `history`.
- `grep -rn "daily" D/01-project-structure/README.md D/01-project-structure/modules.md` finds no `daily` timer.

## 6. Not in this batch

- **Spine conflict, Wiki publish frequency.** `ARCHITECTURE-SPINE.md:174` and `D/README.md:127` say
  the Wiki publishes "once a day, before the Operations Director's daily run, and after each merged
  Retro PR". The code (`publishing_controller.py:29`) checks on every 60 s loop. It publishes each time
  the Wiki digest changed, so it can publish more than once a day. This changes a spine sentence, so
  it needs its own `bmad-correct-course` and a User decision.
- **`AGENTS.md:369`** says `timers/ tick 5 s, loop 60 s, daily, token 55 min`. Fix it with
  `bmad-project-context`, not by hand.
- **`-H <spec folder path>` for a quick unit** (`epics.md:1730`, AD-6). Still unproven without a live
  run (`deferred-work.md:480-481`; Epic 6 retro `:175`). No wording change until a run settles it.
- **Story 6.4 AC 2 and AC 3** stay BLOCKED in `spec-6-4-epic-restart.md:275`. The UAT cases
  `TC-6.4-01…04` PASS; the batch does not change that record.
- **`WikiPublishRepository`** (Story 7.7) has no row in `shared-domain.md`. It was not in any of the
  five proposals; add it with the spine conflict above.
- **Pre-existing gaps** seen and left alone: `budget.jsonc` has no `guard_reason`; `AdvanceStopUseCase`
  has no row in `modules.md`.
