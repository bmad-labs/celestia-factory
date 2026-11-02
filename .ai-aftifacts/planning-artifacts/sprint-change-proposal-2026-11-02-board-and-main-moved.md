# Sprint Change Proposal — the board carrier and the `main` cursor

- **Date:** 2026-11-02
- **Author:** correct-course subagent, for TanNT to approve
- **Scope:** Epic 3, Stories 3.6 and 3.7, still `backlog`
- **Branch at the time:** `feat/epic-3-plan-approval`, 6 commits ahead of `origin/main`, clean tree
- **Status:** approved by the User on 2026-11-02 (decisions 1–9; decision 6 amended so the cursor advances on observation).

This proposal settles four items in one pass: two blockers (G1, G16) and two stale clauses
(G2, G17). Each item has evidence, options, one recommendation, and the exact clause edit.

---

## 1. Issue summary

Epic 1 and Epic 2 are done. Epic 3 has Stories 3.1–3.5 and 3.8 done. Two Stories remain, and
each one needs a decision the design package does not make.

1. **G1 — the board has no carrier for a Story's Epic or order.** Story 3.6 accepts that every
   Story shows "with its Epic and order" (`epics.md:1156`). The board cache has only
   `story_id`, `issue`, `item_id`, and nothing in the design says where the Epic and the order
   live. A builder must invent the carrier, and the User sees the result every day.
2. **G16 — nothing detects a new `main` SHA.** Story 3.7 accepts that a new `main` SHA makes
   the runner merge `main` into `staging` and wake the PO Agent (`epics.md:1186-1187`). No
   module notices the SHA: `SyncStagingCommand` runs at start and on a DM request only, and
   the GitHub watch cursor has no `main` field.
3. **G2 — the board health problem has no key.** Story 3.6 says the runner "records a health
   problem with GitHub's message" (`epics.md:1165`). `HealthProblemRepository.add(key, message,
   now)` takes free text (`shared-domain.md:109`), and no line names the key.
4. **G17 — a stale row names `SyncBoardCommand` as a status writer.** `github.md:41` lists it
   among the board status writers. AD-11 and Story 3.6 say it never writes status.

Issue type for 1 and 2: a misunderstanding of the original requirement, found at build time.
Issue type for 3 and 4: a stale clause found at build time.

---

## 2. Impact analysis

### 2.1 Epic impact

No epic change. Epic 3 stays 8 Stories. No Story is added, removed, renumbered or deferred.
Story 3.6 and Story 3.7 keep their acceptance criteria word for word; only the design lines
behind them change. Epic ordering does not change.

### 2.2 Story impact

| Story | Impact |
| --- | --- |
| 3.6 | Buildable after this proposal. Gains a named carrier for the Epic and the order, and a named health key. `epics.md` unchanged. |
| 3.7 | Buildable after this proposal. Gains a `main` cursor, a watch trigger, and a named PO wake. `epics.md` unchanged. |
| 3.1–3.5, 3.8 | No change. No closed Story is reopened. No code change. |
| 6.6 | No change. It keeps ownership of the drift listing (see 4.2, note N1). |

### 2.3 Artifact conflicts

| Artifact | Conflict |
| --- | --- |
| `epics.md` | None. Both ACs are satisfiable as written. No edit proposed. |
| `ARCHITECTURE-SPINE.md` | AD-11 `:347` names the board text and structure but not the Epic/order carrier. AD-7 `:259-260` lists the `main` → `staging` sync triggers: start, Blueprint Change, Proposal, Setup. A watch trigger is missing. Both need one clause. |
| `designs/01-project-structure/` | `modules.md:197` (`SyncBoardCommand`), `:165` (`SyncStagingCommand`), `:215` (`WatchGitHubUseCase`), `:52` (`SyncStagingCommand` senders). |
| `designs/04-egress-api/github.md` | `:39-41` board rows, `:78` HTTP 403 row, `:87` "the four Watch commands", `:91` watch cost line. |
| `designs/06-data-modeling/` | `board.schema.json`, `board.jsonc`, `board.example.json`; `github-watch.schema.json`, `github-watch.jsonc`, `github-watch.example.json`. These files are hand-written sources: `tools/render_records.py` and `tools/render_api.py` do not generate them, and `tools/check_data.py` validates them. |
| `designs/README.md` | `:124` snapshot row for `board.json`. |
| `designs/02-factory-records/` | None. `inbox.item` `item: notice` already exists (`P_INBOX_ITEM.schema.json:17-27`, `inbox.item.md:27`). `health.digest` keeps its closed `check` list. |
| PRD | None. FR-6 and FR-26 are met as written. |
| UX | None. |

### 2.4 Technical impact

Code: no change to `runtime/`. Story 3.6 and Story 3.7 build `publishing`, `observing` and
`delivery` additions. Records: no new kind. Snapshots: two new fields (`main_sha`,
`epic_field_id`, `order_field_id`). GitHub calls: two new board rows and one new watch row.
Deploy: none.

---

## 3. Recommended approach

**Direct adjustment.** Edit the named clauses in the design package and the spine; then build
Stories 3.6 and 3.7 as written.

| Option | Verdict |
| --- | --- |
| Direct adjustment (chosen) | Each gap is one to five short clauses in existing files. No new record kind, no new module, no new command, no new config key. |
| Rollback | Not viable. Stories 3.1–3.5 and 3.8 are done and correct; neither gap is caused by them. |
| MVP review | Not viable. Both gaps are inside the MVP; cutting either drops FR-6 or FR-26. |

- Effort: low. About one design session for the edits; about half a day extra per Story.
- Risk: low. Every clause uses a mechanism that already exists: `gh project field-create`,
  `gh project item-edit --text|--number`, `GitHubApi.board_set(item, fields)`,
  `WatchGitHubUseCase` on timer `loop`, `WakeAgentCommand` with an `item`, `HealthProblemRepository.add/remove`.
- Timeline: no change. Story 3.6 and 3.7 stay in Epic 3 in that order.

---

## 4. Detailed change proposals

### 4.1 G1 — the board has no carrier for a Story's Epic or order

#### The gap

Story 3.6 accepts:

> `epics.md:1156` — "**And** every Story has one GitHub issue (label `factory:story`) added to project `board_project_number`, with its Epic and order"

The design has no carrier:

> `designs/06-data-modeling/board.schema.json:46-50` — `"required": [ "story_id", "issue", "item_id" ]`, and `:63` closes the item with `"additionalProperties": false`.
>
> `designs/06-data-modeling/board.jsonc:9` — `"items": [ { "story_id": "1-2", "issue": 40, "item_id": "PVTI_lAHOAB12cd4F" } ],   // Story -> its issue -> its board item`

`board.json` is the sync's own cache. The User never sees it. So the AC asks for something
the User can read on the board, and no design line says what that is.

The truth already holds both values: `factory-plan.yaml` gives `stories[].unit`
(`factory-plan.schema.json:67`) and the global order is the array position (AD-6
`ARCHITECTURE-SPINE.md:223-225`). Only the carrier is missing.

#### Options

| Criterion | (a) two `items[]` fields, `unit` and `order` | (b) issue title prefix | (c) issue body fields | (d) two Projects v2 fields, `Epic` and `Order` |
| --- | --- | --- | --- | --- |
| The User sees Epic and order on the board | **No.** `board.json` is runner state; the card shows the issue title and the project fields only | Yes, but only as text in the title | **No.** A project card does not show the issue body; the User must open each issue | **Yes.** One text column and one number column, sortable |
| The board is the User's view, the Ticket Tree is the truth (FR-6) | Fails the purpose: a copy in the cache that nobody reads | Plan data in a field the User can rename; the sync cannot tell a rename from drift | Same as (b) | Fields are derived values the runner rewrites on each sync; the plan stays the truth |
| A second sync adds no duplicate | Yes | Needs `gh issue edit`, which `github.md` has no row for, and a title match to find the issue | Same as (b) | Yes. Field lookup by name from `field-list`, item lookup from `board.json` |
| The cache finds the item without a search | Already true from `story_id`, so the new fields add nothing | No. The cache holds no carrier | No | Yes. Two field ids join the cached ids (the AC already caches "project, field and option ids", `epics.md:1157`) |
| Nothing extra for the User to configure by hand | Yes | Yes | Yes | Yes, because the runner creates either field when the board has none |

Rejected also: one combined text field `Epic 3 · #12`. It cannot sort, so the User still cannot
read the build order.

`gh project field-create --data-type TEXT|NUMBER` and `gh project item-edit --text|--number`
exist in the installed `gh` 2.103.0, which the Stack pins (`github.md:13`). `GitHubApi` already
exposes `board_set(item, fields)` (`shared-domain.md:123`), so no API change is needed.

#### Recommendation

**Option (d).** Two project fields:

- `Epic` — type `TEXT`. Value `<unit id> · <unit title>`. The title is the `## Epic N:` heading
  from `epics.md` for `flow: project`, or the `SPEC.md` H1 for `flow: quick`; the value falls
  back to the unit id when the sync cannot read a title. The glossary already says a work unit
  is the Factory's "Epic" (`epic-3-context.md:20`), so one field serves both flows.
- `Order` — type `NUMBER`. Value: the Story's 1-based index in `factory-plan.yaml`
  `stories[]`, so the board sorted by `Order` shows the build order of both flows.

The sync reads `field-list`, takes the field id when a field with that name exists, creates the
field when the board has none, and caches both ids in `board.json`. It sets both fields for every
Story on every sync. `gh project item-edit` changes one field per call for a non-draft item, so
this is two calls per Story per sync, and a sync runs only after a plan merge.

#### Clause edits

**E1 — `designs/06-data-modeling/board.schema.json`, `required` and `properties`.**

BEFORE (`:7-15`):

```json
  "required": [
    "owner",
    "project_number",
    "project_id",
    "status_field_id",
    "status_options",
    "items",
    "synced_at"
  ],
```

AFTER:

```json
  "required": [
    "owner",
    "project_number",
    "project_id",
    "status_field_id",
    "status_options",
    "epic_field_id",
    "order_field_id",
    "items",
    "synced_at"
  ],
```

BEFORE (`:42-48`, the two entries after `status_options`):

```json
    "items": {
      "type": "array",
```

AFTER: insert before `items`:

```json
    "epic_field_id": {
      "type": "string",
      "minLength": 1,
      "description": "Projects v2 TEXT field `Epic`; created by the sync when the board has none"
    },
    "order_field_id": {
      "type": "string",
      "minLength": 1,
      "description": "Projects v2 NUMBER field `Order`; created by the sync when the board has none"
    },
    "items": {
      "type": "array",
```

**E2 — `designs/06-data-modeling/board.jsonc`, after `status_options` (`:8`).**

AFTER (two new lines, before `"items"`):

```jsonc
  "epic_field_id": "PVTF_lAHOAB12ep",               // Projects v2 TEXT field "Epic": <unit id> · <unit title>
  "order_field_id": "PVTF_lAHOAB12or",              // Projects v2 NUMBER field "Order": 1-based index in factory-plan.yaml
```

Text and number field ids start `PVTF_`, not `PVTSSF_` (single-select).

**E3 — `designs/06-data-modeling/board.example.json`, after `status_options` (`:11`).**

AFTER: the same two keys with the same values as E2, before `"items"`.

**E4 — `designs/01-project-structure/modules.md:197`, `SyncBoardCommand` row.**

BEFORE:

```
| `SyncBoardCommand` | `delivery` | Logic in handler: reads `factory-plan.yaml`, `epics.md`, `SPEC.md`, `stories.yaml`; writes board text and structure, never status (AD-11) | `{}` |
```

AFTER:

```
| `SyncBoardCommand` | `delivery` | Logic in handler: reads `factory-plan.yaml`, `epics.md`, `SPEC.md`, `stories.yaml`; one issue per Story (label `factory:story`), one board item, and the project fields `Epic` (text, `<unit id> · <unit title>`) and `Order` (number, the Story's 1-based index in `factory-plan.yaml`); takes the field id from `field-list` and creates the field when the board has none, then caches both ids in `board.json`; writes board text and structure, never status (AD-11) | `{}` |
```

**E5 — `designs/04-egress-api/github.md`, board rows (`:39-41`).**

Add one row after `:39`:

```
| Board: create field | `gh project field-create <number> --owner <login> --name <name> --data-type TEXT --format json` (also `--data-type NUMBER`) | bot, or the board PAT | `SyncBoardCommand` handler, only when `field-list` has no field with that name | the new field id | the `field-list` name lookup makes it safe to repeat |
```

Add one row after `:41`:

```
| Board: set item field | `gh project item-edit --id <item> --project-id <project> --field-id <field> --text <text>` (Epic), `gh project item-edit --id <item> --project-id <project> --field-id <field> --number <n>` (Order) | bot, or the board PAT | `SyncBoardCommand` handler | exit code | `board.json` (the item id) |
```

**E6 — `ARCHITECTURE-SPINE.md:347`, AD-11 "Progress Board text and structure" row.**

BEFORE (last two sentences):

> "It never writes BMAD files and never writes status. `github-sync` is not used: it finds no 6.12.4 story files and writes into them (R58)."

AFTER:

> "It never writes BMAD files and never writes status. It carries each Story's Epic and order in two project fields, `Epic` (text) and `Order` (number, the Story's 1-based index in `factory-plan.yaml`), and creates either field when the board has none. `github-sync` is not used: it finds no 6.12.4 story files and writes into them (R58)."

**E7 — `designs/README.md:124`, snapshot row.**

BEFORE:

```
| — | `board.json` | snap | runner | Board sync: Story id → board item id and field option ids (D15) |
```

AFTER:

```
| — | `board.json` | snap | runner | Board sync: Story id → board item id, field ids and field option ids (D15) |
```

### 4.2 G16 — nothing detects a new `main` SHA

#### The gap

Story 3.7 accepts:

> `epics.md:1186-1187` — "**When** the runner sees a new `main` SHA / **Then** it merges `main` into `staging` and wakes the PO Agent, which re-checks the planned Stories and opens a Plan PR for the ones the change affects"

No line names who sees the SHA:

> `designs/01-project-structure/modules.md:52` — "| `SyncStagingCommand` | `delivery` | start |"
>
> `designs/01-project-structure/modules.md:151` — "| — `sync-staging` | inside `ExecuteRequestUseCase` | Runs `SyncStagingCommand` |"
>
> `designs/01-project-structure/modules.md:165` — "| `SyncStagingCommand` | `control`, this module | Logic in handler: merges `main` into `staging`; … lists Stories hit by Blueprint drift (`blueprint_drift`, AD-19) | `{}` |"

The watch cursor cannot hold it:

> `designs/06-data-modeling/github-watch.schema.json:7-13` — required: `"issues_since"`, `"escalations"`, `"silver_prs"`, `"plan_prs"`, `"updated_at"`.
>
> `designs/06-data-modeling/github-watch.schema.json:83` — `"additionalProperties": false`

The spine lists the triggers, and the watch is not one of them:

> `ARCHITECTURE-SPINE.md:260` — "The runner merges `main` into `staging` at start, and after any merged Blueprint Change PR, Proposal or Setup PR; …"

Nothing reports the merge either: the handler returns `{}`. Story 3.6's own AC already caches
a cursor this way for Plan PR comments (`github-watch.schema.json:59-78`), so one field joining
that snapshot is consistent.

#### Options

| Option | Trade-off |
| --- | --- |
| **(a) `main_sha` in `github-watch.json`**, compared each `loop` by `WatchGitHubUseCase` | One `gh` read per minute and one schema field. The trigger is visible in runner state, and a lost loop re-reads the same SHA. Chosen. |
| (b) No cursor: the watch sends `SyncStagingCommand` every loop, and the handler wakes the PO only when the merge brought commits | No schema change and no extra GitHub call, but every loop adds a fetch and a merge attempt on the gate clone, which also runs the per-loop state commit; the trigger becomes invisible (it lives in git output), and the runner cannot say "no change". |
| (c) A new snapshot `.factory/main.json`, written by `delivery` | One field gets its own file and a second writer of runner state; D21 already homes every GitHub cursor in `github-watch.json` (`designs/README.md:230`). |
| (d) A new record kind `main.synced` | A 40th record kind with schema, example, catalog entry and render; the AC needs no record, and the cursor already proves the SHA. |

#### Recommendation

**Option (a)**, with these five parts.

1. **Cursor.** `main_sha`, type `sha` (`_common.schema.json#/$defs/sha`, `^[0-9a-f]{40}$`), in
   `.factory/github-watch.json`. Required. Writer: `WatchGitHubUseCase`, every loop.
2. **Loop.** `observing` `WatchGitHubUseCase` on timer `loop` (60 s), `modules.md:215`. It runs
   one new watch call, `gh api repos/<r>/commits/main`, and reads `.sha`. Cost moves from
   "about 2 + …" to "about 3 + …" calls a minute (`github.md:91`).
3. **Command.** When the SHA differs from `main_sha`, the watch sends `SyncStagingCommand` to
   `delivery` after its commit, then writes `main_sha`. With no `main_sha` yet (a fresh state
   branch, or one from an earlier release) it sends the command once and stores the SHA, so a
   runner restart never misses a merge. If lost: the next loop sees the same SHA and sends the
   command again; a merge that already happened is a no-op, and the PO item is repeated once.
4. **What the runner does with the sync result.** Nothing about drift. `SyncStagingCommand`
   merges `main` into `staging`; on a conflict (`CF609`) it opens the health problem
   `sync:main-staging` with the conflicting paths in the message and closes it on the next clean
   sync. **As approved (decision 6, amended):** `main_sha` already moved when the watch saw the
   head, so one new head gets one sync and no loop repeats it; the DM runs `celestia request
   sync-staging` after the fix (that command exists, `modules.md:151`). The `blueprint_drift`
   list stays with Epic 6 Story 6.6 (see N1).
5. **The PO's inbox item.** After a clean merge the handler sends `WakeAgentCommand` to `po`
   with one `notice` item. `sessions` writes the `inbox.item`, as it does for every runner
   notice (`modules.md:61`). Fields: `to: po`, `item: notice` (already in the closed enum,
   `P_INBOX_ITEM.schema.json:17-27` — **no new value needed**), `ref: github-watch.json`,
   `summary: "main moved <old>→<new>: re-check the planned Stories against the new Blueprint (FR-26)."`

#### Clause edits

**F1 — `designs/06-data-modeling/github-watch.schema.json`, `required` (`:7-13`) and `properties`.**

BEFORE:

```json
  "required": [
    "issues_since",
    "escalations",
    "silver_prs",
    "plan_prs",
    "updated_at"
  ],
```

AFTER:

```json
  "required": [
    "issues_since",
    "main_sha",
    "escalations",
    "silver_prs",
    "plan_prs",
    "updated_at"
  ],
```

And insert before `"escalations"` (`:19`):

```json
    "main_sha": {
      "$ref": "_common.schema.json#/$defs/sha",
      "description": "Head of `main` seen by the last loop; a different head means merge main into staging and wake the PO"
    },
```

**F2 — `designs/06-data-modeling/github-watch.jsonc` and `github-watch.example.json`.**

AFTER, after `issues_since`:

```jsonc
  "main_sha": "9d4e0f1a2b3c4d5e6f708192a3b4c5d6e7f80912",   // head of main seen by the last loop; a new one wakes the PO
```

The example file gets the same value in JSON form. `tools/check_data.py` validates both.

**F3 — `designs/01-project-structure/modules.md:215`, `WatchGitHubUseCase` row.**

BEFORE (end of the row):

> "…writes one `inbox.item` per new User message and moves the cursor; after commit `WakeAgentCommand` to the owner (the DM, or the PO for a Plan PR). If lost: the next loop reads from the same cursor"

AFTER:

> "…writes one `inbox.item` per new User message and moves the cursor; reads the head of `main` and, when it differs from `main_sha`, after commit sends `SyncStagingCommand` and moves `main_sha` (a missing `main_sha` sends the command once and stores the head); after commit `WakeAgentCommand` to the owner (the DM, or the PO for a Plan PR). If lost: the next loop reads from the same cursor"

**F4 — `designs/01-project-structure/modules.md:165`, `SyncStagingCommand` row.**

BEFORE:

```
| `SyncStagingCommand` | `control`, this module | Logic in handler: merges `main` into `staging`; for a merged Setup PR, writes that Story's status-only `done` commit (`done_diff_only`, AD-6); lists Stories hit by Blueprint drift (`blueprint_drift`, AD-19) | `{}` |
```

AFTER:

```
| `SyncStagingCommand` | `control`, `observing`, this module | Logic in handler: merges `main` into `staging`; for a merged Setup PR, writes that Story's status-only `done` commit (`done_diff_only`, AD-6); lists Stories hit by Blueprint drift (`blueprint_drift`, AD-19); after a clean merge sends `WakeAgentCommand` with a `notice` item to `po`, whose `summary` names the old and the new `main` SHA; on `CF609` opens the health problem `sync:main-staging` with the conflicting paths, and the next clean sync removes it | `{}` |
```

**F5 — `designs/04-egress-api/github.md`, watch section.**

` :87` BEFORE: "…with the four Watch commands above." AFTER: "…with the five Watch commands above."

Add one row after `:45`:

```
| Watch `main` | `gh api repos/<r>/commits/main` | gate | `WatchGitHubUseCase` | `.sha` | — |
```

`:91` BEFORE: "Cost: about 2 + (open Escalations) + (waiting Silver PRs) + (open Plan PRs) `gh` calls a minute."
AFTER: "Cost: about 3 + (open Escalations) + (waiting Silver PRs) + (open Plan PRs) `gh` calls a minute."

**F6 — `ARCHITECTURE-SPINE.md:260`, AD-7 `main` → `staging` bullet.**

BEFORE:

> "The runner merges `main` into `staging` at start, and after any merged Blueprint Change PR, Proposal or Setup PR; for a Setup PR it writes that Story's status-only `done` in the same sync (AD-6)."

AFTER:

> "The runner merges `main` into `staging` at start, after any merged Blueprint Change PR, Proposal or Setup PR, and on the first loop that sees a `main` head other than the `main_sha` cursor in `github-watch.json`; after such a sync it wakes the PO Agent with a `notice` item; for a Setup PR it writes that Story's status-only `done` in the same sync (AD-6)."

### 4.3 G2 — the board health problem has no key (stale clause)

#### The gap

> `epics.md:1165` — "**Then** the runner does the board writes with it; else it records a health problem with GitHub's message"

> `designs/01-project-structure/shared-domain.md:109` — "`HealthProblemRepository` … `problems()`, `add(key, message, now)` (keeps `since` of an open key), `remove(key)`."

The repository takes free text, and its examples name only `timer:<entry>` and `config`
(`shared-domain.md:38`). Nothing names the board key.

#### Options

| Option | Trade-off |
| --- | --- |
| **(a) `board:sync`, named in the HTTP 403 row** | One clause, one writer (`SyncBoardCommand`), one reader (`celestia status`). Chosen. |
| (b) `board:write`, shared with `board status` | A `board-status` 403 is already answered to the DM as `CF502` (`github.md:78`), so no second writer exists; the wider name would claim a use nothing has. |
| (c) A new `health.digest` `check` value `board-error` | Widens a closed enum (`health.digest.md:28`) and waits 15 minutes for a condition that has its own home. A health problem is not a digest check. |

#### Recommendation

**Option (a).** Key `board:sync`, opened by the `SyncBoardCommand` handler when the board write
still fails after the PAT attempt, with GitHub's message as `message`, and removed by the next
successful sync. It lives in `registry/health.json`, not in `.factory/`, so no record kind is
added. `celestia status` shows it through `GetStatusUseCase` (`modules.md:42`). No wake is
added: the AC asks for a record, and the next plan merge retries the sync.

#### Clause edit

**G1 — `designs/04-egress-api/github.md:78`, `HTTP 403` other row in "Answer handling".**

BEFORE:

```
| `HTTP 403` other | Missing permission (for example the App on a user-owned board, R68) | `CF502` with GitHub's message; board commands switch to the PAT when one is configured |
```

AFTER:

```
| `HTTP 403` other | Missing permission (for example the App on a user-owned board, R68) | `CF502` with GitHub's message; board commands switch to the PAT when one is configured; when the board sync still fails, `SyncBoardCommand` opens the health problem `board:sync` with GitHub's message, and the next successful sync removes it (`HealthProblemRepository`, `registry/health.json`) |
```

### 4.4 G17 — `SyncBoardCommand` named as a status writer (stale clause)

#### The gap

> `designs/04-egress-api/github.md:41` — "| Board: set status | … | `ExecuteRequestUseCase` (`board-status`), `SyncBoardCommand` handler | exit code | — (setting twice is harmless) |"

Against:

> `designs/01-project-structure/modules.md:197` — "…writes board text and structure, never status (AD-11)"
>
> `ARCHITECTURE-SPINE.md:347` — "It never writes BMAD files and never writes status."
>
> `epics.md:1158` — "**And** it never writes a BMAD file and never sets a Story status"

#### Options

| Option | Trade-off |
| --- | --- |
| **(a) Drop `SyncBoardCommand` from the row** | One phrase. The row keeps its single-select detail and its one caller. Chosen. |
| (b) Delete the status row and use the generic field row (E5) for `board-status` | Bigger edit, loses the `--single-select-option-id` detail the DM path needs, and hides D15's status path. |
| (c) Let the sync write status | Contradicts `epics.md:1158` and AD-11. Rejected. |

#### Recommendation

**Option (a).**

#### Clause edit

**H1 — `designs/04-egress-api/github.md:41`.**

BEFORE:

```
| Board: set status | `gh project item-edit --id <item> --project-id <project> --field-id <field> --single-select-option-id <option>` | bot, or the board PAT | `ExecuteRequestUseCase` (`board-status`), `SyncBoardCommand` handler | exit code | — (setting twice is harmless) |
```

AFTER:

```
| Board: set status | `gh project item-edit --id <item> --project-id <project> --field-id <field> --single-select-option-id <option>` | bot, or the board PAT | `ExecuteRequestUseCase` (`board-status`) | exit code | — (setting twice is harmless) |
```

### 4.5 Notes on scope

**N1 — the drift list has no consumer in Story 3.7, on purpose.** `modules.md:165` says
`SyncStagingCommand` "lists Stories hit by Blueprint drift", but the listing is Epic 6 Story
6.6's: "**When** the runner runs `blueprint_drift` over every Story's `blueprint_refs` hashes /
**Then** it lists the Stories whose sections changed" (`epics.md:1778-1780`). Story 3.7's
"Must NOT" says "Do not invent a drift report". So this proposal does not wire a drift consumer.
Story 3.7's PO re-check is the Agent's own pass over `blueprint_refs` after the `notice`. Story
6.6 adds the list where the AC puts it.

**N2 — no new `inbox.item` value.** `notice` is in the closed enum
(`P_INBOX_ITEM.schema.json:17-27`). No edit to `P_INBOX_ITEM.schema.json`, `inbox.item.md` or
`_catalog.json`, so `tools/render_records.py` produces no change.

**N3 — the Setup-PR `done` gap stays open.** The sync handler still does not write a merged
Setup Story's `done` commit (`spec-3-4`, deferred line 102). F4 adds the PO notice and the
health key only; it does not claim the `done` path.

**N4 — pause does not gate the watch.** The sync and the PO notice are runner actions. Pause
gates Agent work and `celestia request` (`CF410`), not the GitHub watch; a paused PO reads the
notice on resume. No clause needed; recorded here so a builder does not add a pause check.

**N5 — verification of the edit.** After the edits, run from `designs/`:
`python3 tools/check_gh.py`, `uv run --with jsonschema --with referencing --with rfc3339-validator --with ruamel.yaml python tools/check_data.py`, `python3 tools/check_states.py`, and the JSON schema validation from `tools/README.md:27`. `check_gh.py` parses every `gh …` span, so E5's two new rows are checked against the installed `gh` 2.103.0.

---

## 5. Implementation handoff

- **Scope: Minor.** No backlog reorganization. Stories 3.6 and 3.7 already sit in Epic 3 in the
  right order; no Story is added or removed.
- **Who edits.** The User approves this proposal, then the design edits (E1–E7, F1–F6, G1, H1)
  are made in one commit on `feat/epic-3-plan-approval`, in the design package and the spine.
  `epics.md` is not touched.
- **Then.** Story 3.6 builds against E1–E7 and G1; Story 3.7 builds against F1–F6.
- **Success criteria.**
  - `tools/check_gh.py` and `tools/check_data.py` pass; `board.example.json` and
    `github-watch.example.json` validate against their schemas.
  - Story 3.6: one issue per Story; a first sync on a board without the fields creates exactly
    two fields; a second sync creates no field, issue or item; every Story's `Epic` and `Order`
    values equal its `factory-plan.yaml` `unit` and index; a 403 records
    `.factory`-external problem `board:sync` with GitHub's message.
  - Story 3.7: a new `main` head makes `main_sha` move, `main` merge into `staging`, and one
    `notice` reach the PO's `inbox.jsonl`; a conflicting `main` opens `sync:main-staging`.
  - Both Stories run their UAT on `factory-lab` (section 15), one run folder each, with evidence.
- **Deferred items that stay deferred** (`.ai-aftifacts/implementation-artifacts/deferred-work.md`,
  `spec-3-*` entries); this proposal closes none of them:
  - `spec-3-1`: the Blueprint hash rule lives only in the Story 3.1 spec (line 81-82).
  - `spec-3-1`: `blueprint_refs[].doc` has no path pattern (83-85).
  - `spec-3-1`: Setext headings are not sections (86-88).
  - `spec-3-2`: G13, the hook does not enforce the PO-only Ticket Tree rule (89-91).
  - `spec-3-3`: the BMAD file formats have no design entry (92-94).
  - `spec-3-4`: the two Gold readiness checks answer no (95-97).
  - `spec-3-4`: a readiness drop after a merge does not wake the DM (98-100).
  - `spec-3-4`: the sync does not write a merged Setup Story's `done` (101-103).
  - The `celestia stop` timing item from the 2026-11-02-06 UAT run (104-106).
  - Epic 3 context gaps G13, G14, G15 stay open; G1, G2, G16, G17 close with this proposal.

---

## Approval needed

1. **G1 carrier:** the board carries Epic and order in two Projects v2 fields, `Epic` (text,
   `<unit id> · <unit title>`) and `Order` (number, 1-based index in `factory-plan.yaml`), and
   the runner creates either field when the board has none — not an `items[]` field, not a title
   prefix, not the issue body.
2. **G1 cache:** `board.json` gains required `epic_field_id` and `order_field_id`; `items[]` keeps
   its three fields.
3. **G16 cursor:** `github-watch.json` gains a required `main_sha` (`sha`), written by
   `WatchGitHubUseCase` every loop.
4. **G16 trigger:** `observing` `WatchGitHubUseCase` sends `SyncStagingCommand` when the `main`
   head differs, and `observing` joins `control` and `delivery` as a sender.
5. **G16 wake:** after a clean sync the handler wakes the PO with one `notice` item (`ref:
   github-watch.json`, summary naming the old and new SHA); no new `inbox.item` value.
6. **G16 conflict:** on `CF609` the handler opens health problem `sync:main-staging` and the DM
   retries with `celestia request sync-staging`; the drift listing stays with Epic 6 Story 6.6.
7. **G2:** the board health problem key is `board:sync`.
8. **G17:** `github.md:41` loses `SyncBoardCommand`.
9. **Spine:** AD-11 (`:347`) and AD-7 (`:260`) each gain one clause, as written in E6 and F6.

## Follow-up decision 10 — the board sync runs on the loop timer (approved 2026-11-02)

Review of Story 3.6 found that sending `SyncBoardCommand` inside the merge path holds the runner's
one worker while `gh project` writes run about one per second. Four writes per Story plus two field
creates is about 33 s for the eight Stories of this Epic, past `RUNNER_ANSWER_TIMEOUT` (30 s,
`timings.py:64`), so the Delivery Manager would answer `CF601` after a merge that had already
succeeded.

Decision: `publishing`'s existing `loop` timer owns the send. It runs `SyncBoardCommand` only when
`board.json` is absent or its `synced_at` is older than the last `request.done` of a `merge`, so a
board that is behind catches up on the next tick and a failed sync retries there. The merge path no
longer sends it, so `celestia request merge` answers as soon as GitHub answers.

Clauses changed: `modules.md` `ExecuteRequestUseCase` merge row, the "Commands sent" row, and the
`SyncBoardCommand` row; `shared-domain.md`'s `board_set` signature. No change to `epics.md`.
