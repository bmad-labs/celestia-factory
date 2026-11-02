# Sprint Change Proposal — settle the Plan PR merge contract

- Date: 2026-11-02
- Status: Approved by the User on 2026-11-02 (all five items, plus both side fixes; refusal code CF412). Executed.
- Trigger: the Epic 3 gap list found four blocking contract holes for Story 3.5, plus one
  documentation mismatch. The build cannot start Story 3.5 without inventing a contract
- Mode: Batch
- Scope: Minor (no Epic is added, removed or resequenced; no Story and no acceptance criterion
  changes)

## 1. Issue Summary

Story 3.5 sends the Delivery Manager a `merge` request for a Plan PR
(`epics.md:1133-1137`). The design has no Plan PR branch for that path, no owner for the
`approved_by` line it must write, no pure rule for its path check, no cursor for the User's
comment, and one record with two writers.

Five items block the build. Each one is a missing or contradictory clause, not a new feature.

| Gap | Statement | Evidence |
| --- | --- | --- |
| G4 | Story 3.5 says the runner sets `approved_by` during the merge. AD-11 gives every plan write to the PO through a Plan PR. The runner's only plan write is the status-only `done` commit, and `done_diff_only` limits that commit to status lines | `epics.md:1136`; `ARCHITECTURE-SPINE.md:336`, `:345`; `shared-domain.md:54`; `factory-plan.schema.json:42-45` |
| G5 | `agent.request` requires `story_id`, `pr` and `sha` for `merge`, and the merge path looks for a PR grade, pushes a `done` commit keyed by Story id, and would refuse a Plan PR with `CF403`. A Plan PR has no Story id and, in Epic 3, no grade | `agent.request.md:35`; `modules.md:150`; `ARCHITECTURE-SPINE.md:450-453`, `:547` |
| G6 | Story 3.5 needs "every path is a Plan PR glob". The pure-rule table has no Plan-path rule, and AD-23 holds the globs | `epics.md:1135`; `shared-domain.md:51-56`; `ARCHITECTURE-SPINE.md:547` |
| G10 | The GitHub watch keeps two PR cursors and names no Plan PR, so a User comment on a waiting Plan PR cannot become an `inbox.item` | `epics.md:1130-1131`; `github-watch.schema.json:7-57`; `modules.md:215` |
| G11 | `request.submitted` names the DM as its writer and `story` as its module, while `modules.md` writes it in `delivery` and the canon says the runner | `request.submitted.md:8-9`; `modules.md:142,148`; `designs/README.md:113`; `_catalog.json:1611-1612` |

Two more defects were found while reading. They belong to these items and are closed with them,
not as new scope:

- A Decision Record for a Plan PR must name the PR and its head SHA, but `decision.recorded` asks
  for `pr` and `sha` only on `silver-pr` (`decision.recorded.md:38`; `P_DECISION.schema.json:45-48`).
  G5 cannot check what G5 does not require.
- AD-23 writes the Plan row glob `epics.md` as a bare name (`ARCHITECTURE-SPINE.md:547`). The file
  is `<planning_artifacts>/epics.md` (`06-data-modeling/README.md:57-65`; `factory-plan.example.yaml:9`).

## 2. Impact Analysis

- **Epic 3:** Story 3.5 can be built. No acceptance criterion changes. Story 3.2 and 3.3 already
  produce the files the new rule allows (`epics.md:1072`, `:1090`).
- **Epic 5:** the lighter rule for in-Epic Plan PRs (a Review Lead verdict, no User approval)
  lands as a second precondition on the same merge branch. This proposal leaves a named place for it
  and does not decide it (`epics.md:1143`).
- **Epic 6:** a Retro PR merge has the same "no Story id, no grade" shape (`ARCHITECTURE-SPINE.md:547`).
  This proposal names the Plan branch only. Epic 6 must name the Retro branch, or reuse this one.
- **PRD:** no change. FR-5, FR-18, FR-12, FR-26 and FR-29 are satisfied as written.
- **Spine:** four clauses in AD-7, AD-11, AD-16 and AD-23. No AD is added or removed.
- **Designs:** `shared-domain.md` (two rule rows), `modules.md` (three rows), `error-codes.md`
  (one code, one message), `github-watch` (one cursor), `_api.json` and two `P_*.schema.json`
  sources, one catalog row.
- **Code:** no Epic 3 code exists for these paths yet. The first user is Story 3.5.
- **User time:** one approval decision. No new UAT case.

## 3. Recommended Approach

Direct Adjustment: five decisions, each one the smallest clause that removes the hole.

| Gap | Decision | Why this way |
| --- | --- | --- |
| G4 | The runner writes `approved_by` in one commit on the Plan PR head, right before the squash merge. One line, one work unit, its value is the Decision Record the runner just checked | AD-11 keeps one writer per record and already grants the runner the `done` commit for the same reason: the merge is the only moment that knows the answer. A PO write needs a second commit after the approval, which changes the SHA the User approved and races the DM's merge |
| G5 | A named Plan PR branch in the merge path: kind from the head branch `plan/<slug>`, a Decision Record at the head SHA instead of a grade, no `done` commit, `SyncBoardCommand` after | The PR kind already fixes the branch and the base (AD-23, AD-7). A branch of the existing use case adds no command and no record |
| G6 | One new pure rule `plan_pr_only`, and one new code `CF412` for its refusal | The rule table is where a path decision belongs. The refusal needs a message that names the path and a code whose name says what to do |
| G10 | A third cursor `plan_prs`, with its own discovery call | The receiver differs: a Plan PR comment wakes the PO, a Silver PR review wakes the DM. One array cannot carry two receivers without hiding the choice |
| G11 | Writer `runner, on the DM's request`; module `delivery` | This is what `modules.md:142` and `designs/README.md:113` already say. The catalog is the outlier |

Options rejected:

- **Rollback:** nothing to roll back. Every gap is a hole in a document, not broken code.
- **MVP review:** no requirement is at risk. FR-5 asks for exactly the behaviour this proposal
  names.
- **A new record kind for plan approval:** the Decision Record already exists and is "the only
  approval that counts" (`decision.recorded.md:11`, FR-18). A second record would break AD-11.
- **Register a waiting Plan PR as a `silver_prs` entry:** smaller in bytes, wrong in meaning, and
  it hides the receiver.

Effort: small. Risk: low. Each item is checked by one unit test on a pure rule, or by one
assertion on a rendered document.

## 4. Detailed Change Proposals

### 4.0 The merge order, stated once

G4, G5 and G6 all sit in one list. This is that list. Every other change below points to it.

**File:** `ARCHITECTURE-SPINE.md`, AD-16, after step 5 of the Merge list (line 454), before
"No GitHub approval is used" (line 455).

```markdown
  - **Plan PR merge** (AD-23 Plan row, Story 3.5). A Plan PR has no Story id and, in Epic 3, no
    grade. The runner picks this branch by the PR head branch `plan/<slug>` before it looks for
    a grade, so `CF403` never applies. Checks, in this order:
    1. The PR is open, its base is `staging`, its head branch is `plan/<slug>`, and its head SHA is
       the request's `sha`. Else `CF101`, and the message names the branch and the base.
    2. A `decision.recorded` exists with `pr` = this PR, `sha` = that head SHA, `subject` = `split`
       or `new-epic`, and `work_unit` = the request's `work_unit`. This record replaces the grade.
       In Epic 3 it also replaces the Review Lead verdict; Epic 5 adds the verdict for in-Epic
       changes. Else `CF401`.
    3. `staging_move_harmless` passes. Else `CF402`.
    4. `plan_pr_only` passes over the diff `staging`...head. Else `CF412`, and the message names the
       first path that is not a Ticket Tree file.
    5. The runner pushes one commit on the head with the gate identity. It adds
       `approved_by: <decision id>` to that work unit and changes nothing else.
    6. `done_diff_only` passes from the approved SHA to the new head.
    7. It posts the check run `factory/graded` on the new head SHA (DQ-1: the name is still an
       assumption) with conclusion `success`, squash-merges, and writes `request.done` with the
       outside key `merge:<pr>:<sha>`.
    8. After the merge: `SyncBoardCommand` only. No `done` commit, no readiness grade, no cost
       summary, no Wiki publish, no Epic restart.
```

Reuse note: the existing "It merges one PR at a time" (step 5, line 454) already covers Plan PRs and
Retro PRs together (`ARCHITECTURE-SPINE.md:241`). No new lock.

### 4.1 G4 — one writer and one moment for `approved_by`

**1. AD-11, runner row** — `ARCHITECTURE-SPINE.md:345`.

OLD:

```markdown
| Story `done` (spec and `sprint-status.yaml` status lines), merge to `staging` | runner, on the Delivery Manager's request (AD-16) |
```

NEW:

```markdown
| Story `done` (spec and `sprint-status.yaml` status lines), the `approved_by:` line of a merged Plan PR's work unit, merge to `staging` | runner, on the Delivery Manager's request (AD-16) |
```

AD-11 is not weakened. The PO still owns every plan line the Factory reads
(`ARCHITECTURE-SPINE.md:336`). `approved_by` is the merge's own stamp, as `done` already is.

**2. AD-7, branch rule** — `ARCHITECTURE-SPINE.md:257`.

OLD:

```markdown
    - `story/*`, `setup/*`, `plan/*`, `retro/*`, `blueprint/*`, `proposal/*`, `wiki/*` — no deletion. The bot pushes; the gate may push `story/*`.
```

NEW:

```markdown
    - `story/*`, `setup/*`, `plan/*`, `retro/*`, `blueprint/*`, `proposal/*`, `wiki/*` — no deletion. The bot pushes; the gate may push `story/*` and `plan/*`, and only the one commit AD-16 adds to a PR head.
```

**3. `done_diff_only`** — `01-project-structure/shared-domain.md:54`.

OLD:

```markdown
| `done_diff_only` | diff from graded SHA to new head → bool (only allowed status lines) | AD-6, AD-16 |
```

NEW:

```markdown
| `done_diff_only` | diff from the graded or approved SHA to the new head, and the PR kind → bool (Story PR: only the allowed status lines, AD-6; Plan PR: only the `approved_by:` line of the requested work unit) | AD-6, AD-16 |
```

**4. `delivery` writes row** — `01-project-structure/modules.md:140`.

OLD (tail of the cell):

```markdown
`worktrees.json`; `done` commits |
```

NEW:

```markdown
`worktrees.json`; `done` commits, and the `approved_by` commit of a Plan PR |
```

No change to `factory-plan.schema.json:42-45` or `factory-plan.example.yaml:11`. The field stays
optional and "absent until approved"; only its writer and moment are now named.

### 4.2 G5 — the Plan PR branch of the merge path

The merge order is §4.0. This section changes the contract that feeds it.

**1. `agent.request` input rule** — `03-ingress-api/_api.json:3122-3134`. The current rule makes
`story_id` mandatory for every `merge`, so a Plan PR cannot be requested.

OLD:

```json
        {
          "if": {
            "properties": {
              "action": {
                "enum": [
                  "merge",
                  "grade"
                ]
              }
            }
          },
          "then": {
            "required": [
              "story_id",
              "pr",
              "sha"
            ]
          }
        }
```

NEW:

```json
        {
          "if": {
            "properties": {
              "action": {
                "const": "grade"
              }
            }
          },
          "then": {
            "required": [
              "story_id",
              "pr",
              "sha"
            ]
          }
        },
        {
          "if": {
            "properties": {
              "action": {
                "const": "merge"
              }
            }
          },
          "then": {
            "required": [
              "pr",
              "sha"
            ]
          }
        }
```

**2. `agent.request` description** — `03-ingress-api/_api.json:3017` block, `description` line.
The renderer cannot print an "either field" rule (`tools/render_api.py:137-142`), so the choice goes
in the description, which renders in the `Description` row.

OLD:

```json
    "description": "Delivery Manager only: ask the runner to grade, merge, sync staging, or create or destroy a Lab. The runner checks every precondition; the outcome comes to your inbox.",
```

NEW:

```json
    "description": "Delivery Manager only: ask the runner to grade, merge, sync staging, or create or destroy a Lab. A `merge` of a Story PR names `story_id`; a `merge` of a Plan PR names `work_unit`. The runner checks every precondition; the outcome comes to your inbox.",
```

**3. `P_REQUEST_SUBMITTED.schema.json`** — same split, at lines 90-111, so `request.submitted`
accepts the same input as the request that wrote it. Apply the identical `allOf` change, and extend
the `work_unit` description at line 50-53:

OLD:

```json
    "work_unit": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/workUnit",
      "description": "lab-create: the unit the Lab serves"
    },
```

NEW:

```json
    "work_unit": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/workUnit",
      "description": "lab-create: the unit the Lab serves; plan merge: the unit the Plan PR adds"
    },
```

**4. The record G5 checks must name the PR and the SHA.** `P_DECISION.schema.json:45-48`:

OLD:

```json
    "sha": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/sha",
      "description": "silver-pr: the graded SHA the approval covers"
    },
```

NEW:

```json
    "sha": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/sha",
      "description": "silver-pr: the graded SHA the approval covers; split or new-epic: the Plan PR head SHA"
    },
```

And the same sentence on the `pr` field (line 42), plus both fields in `_api.json:2152-2157` so
`celestia decision record --help` prints it:

```json
        "pr": {
          "$ref": "common:prNumber",
          "description": "GitHub pull request number; required when a `split` or `new-epic` approval covers a Plan PR"
        },
        "sha": {
          "$ref": "common:sha",
          "description": "Full git commit SHA; required when a `split` or `new-epic` approval covers a Plan PR"
        },
```

No new conditional rule. A split approved in a session with no PR stays valid for its own purpose;
it cannot approve a merge. The refusal is `CF401` and the DM asks the PO for a PR-scoped record.

**5. `modules.md` merge row** — `01-project-structure/modules.md:150`, tail of the `Does` cell.

OLD:

```markdown
If lost: `ReconcileRunsUseCase` replays from the last record; outside-action keys find done work |
```

NEW:

```markdown
If lost: `ReconcileRunsUseCase` replays from the last record; outside-action keys find done work. A Plan PR takes AD-16's Plan branch: a Decision Record at the head SHA instead of a grade (`CF401`), `plan_pr_only` (`CF412`), one `approved_by` commit, no `done` commit, then `SyncBoardCommand` only |
```

**6. AD-23 Plan row, "Merged by" cell** — `ARCHITECTURE-SPINE.md:547`. The cell says the gate
merges "after Review Lead verdict", which Epic 3 does not have (`epics.md:1143`).

OLD:

```markdown
gate, after Review Lead verdict (+ User for first split and new Epic)
```

NEW:

```markdown
gate, with a Decision Record for that PR and head SHA (AD-16); Review Lead verdict for in-Epic changes from Epic 5
```

**7. `CF401` message** — `01-project-structure/error-codes.md:29`.

OLD:

```markdown
| refused | CF401 | `GRADE_BLOCKS_MERGE` | The PR is not Gold, or Silver with a User approval, at this SHA | `merge` |
```

NEW:

```markdown
| refused | CF401 | `GRADE_BLOCKS_MERGE` | The PR is not Gold, or Silver with a User approval, or a Plan PR with a Decision Record, at this SHA | `merge` |
```

**8. `Read PR` reads the branch** — `04-egress-api/github.md:30`. The runner needs the head branch
to pick the branch of the merge path.

OLD:

```markdown
| Read PR | `gh pr view <n> --repo <r> --json number,url,headRefOid,state,mergedAt` | gate | `ExecuteRequestUseCase` (`grade`, `merge`) | `headRefOid`, `state`, `mergedAt` | — |
```

NEW:

```markdown
| Read PR | `gh pr view <n> --repo <r> --json number,url,headRefOid,headRefName,state,mergedAt,baseRefName` | gate | `ExecuteRequestUseCase` (`grade`, `merge`) | `headRefOid`, `headRefName`, `baseRefName`, `state`, `mergedAt` | — |
```

### 4.3 G6 — the Plan-path rule

**1. The rule** — `01-project-structure/shared-domain.md`, a new row after `wiki_publish_only`
(line 56).

```markdown
| `plan_pr_only` | changed paths of a PR diff, and the project's `planning_artifacts` and `implementation_artifacts` roots → `ok`, or the first path that is not a Plan path (AD-23 Plan row: `<planning_artifacts>/epics.md`, `.ai-aftifacts/specs/**`, `<implementation_artifacts>/sprint-status.yaml`, `<implementation_artifacts>/epic-*-context.md`, `<implementation_artifacts>/factory-plan.yaml`) | AD-23; caller `ExecuteRequestUseCase` merge, Plan branch |
```

Input: the changed paths of the PR diff, from `gh pr view --json files` or the local diff.
Output: `ok`, or the first offending path, which `CF412` prints. Caller: the merge step 4 of §4.0.
The roots come from the BMAD config (`06-data-modeling/README.md:57-65`). `.ai-aftifacts/specs/**`
is literal, as Story 3.2 and `factory-plan.example.yaml:14` write it.

**2. The refusal code** — `01-project-structure/error-codes.md`, a new row after `CF411` (line 39).
This is not a new command and not a new record. A path refusal needs its own message and its own
remedy: move the change to a Story PR. `CF401` cannot carry that, because its remedy is an approval.

```markdown
| refused | CF412 | `PLAN_PATH_REFUSED` | A Plan PR changes a path that is not a Ticket Tree file; move that change to a Story PR | `merge` (Plan PR), `plan_pr_only` |
```

### 4.4 G10 — the watch names Plan PRs

Decision: a third cursor `plan_prs`. The entry is created by the watch when it sees an open PR whose
head branch starts `plan/`, and dropped when that PR merges or closes. It holds the same two fields
as `silver_prs`, because the watch reads the same command for both
(`04-egress-api/github.md:43`).

**1. Schema** — `06-data-modeling/github-watch.schema.json`. Add to `required` (lines 7-12):

```json
    "plan_prs",
```

and add this property after the `silver_prs` block (line 57):

```json
    "plan_prs": {
      "type": "array",
      "items": {
        "type": "object",
        "required": [
          "pr",
          "seen_until"
        ],
        "properties": {
          "pr": {
            "$ref": "_common.schema.json#/$defs/prNumber"
          },
          "seen_until": {
            "$ref": "_common.schema.json#/$defs/date"
          }
        },
        "additionalProperties": false
      },
      "description": "Open Plan PRs, and the last User comment time read"
    },
```

**2. Example** — `06-data-modeling/github-watch.example.json`, after the `silver_prs` array:

```json
  "plan_prs": [
    {
      "pr": 51,
      "seen_until": "2026-11-02T09:08:00Z"
    }
  ],
```

**3. Annotated shape** — `06-data-modeling/github-watch.jsonc`, one line after `silver_prs`:

```jsonc
  "plan_prs": [ { "pr": 51, "seen_until": "2026-11-02T09:08:00Z" } ],      // open Plan PRs: last User comment read
```

**4. Watch row** — `01-project-structure/modules.md:215`.

OLD:

```markdown
| `WatchGitHubUseCase` | timer `loop` | Polls comments on open Escalations, reviews and comments on waiting Silver PRs, and new issues by the User (D21); writes one `inbox.item` per new User message and moves the cursor; after commit `WakeAgentCommand` to the owner. If lost: the next loop reads from the same cursor | `ObserveResponse` |
```

NEW:

```markdown
| `WatchGitHubUseCase` | timer `loop` | Polls comments on open Escalations and on open Plan PRs, reviews and comments on waiting Silver PRs, and new issues by the User (D21); adds an open `plan/*` PR to `plan_prs` on sight and drops it when the PR merges or closes; writes one `inbox.item` per new User message and moves the cursor; after commit `WakeAgentCommand` to the owner (the DM, or the PO for a Plan PR). If lost: the next loop reads from the same cursor | `ObserveResponse` |
```

**5. Canon** — `designs/README.md:230` (D21).

OLD:

```markdown
comments on open Escalations, reviews and comments on waiting Silver PRs, and new User issues. Each becomes an `inbox.item` (`user-reply`, `user-review`, `user-issue`)
```

NEW:

```markdown
comments on open Escalations and on open Plan PRs, reviews and comments on waiting Silver PRs, and new User issues. Each becomes an `inbox.item` (`user-reply` to the Escalation's opener or the PO for a Plan PR, `user-review` to the DM for a Silver PR, `user-issue` to the DM)
```

**6. `04-egress-api/github.md`** — the watch needs one discovery call, because no event tells the
runner that a Plan PR opened.

- Line 43, operation name only: `Watch Silver PRs` → `Watch PRs that wait for the User (Silver, Plan)`.
  The command and the fields stay.
- After line 44, a new row:

```markdown
| Watch open Plan PRs | `gh pr list --repo <r> --state open --json number,headRefName,headRefOid` | gate | `WatchGitHubUseCase` | `number`, `headRefName` starting `plan/`, `headRefOid` | — |
```

- Lines 86-90, the prose:

OLD:

```markdown
No webhook reaches the Mac, so the runner polls what the User writes, every loop (60 s), with the three Watch
commands above. Each new User message becomes one `inbox.item`: `user-reply` to the Escalation's opener,
`user-review` to the DM for a Silver PR, `user-issue` to the DM for a new issue (FR-14). The cursor lives in the
snapshot `github-watch.json`; a lost loop loses nothing, because the next loop reads from the same cursor. Cost: about
1 + (open Escalations) + (waiting Silver PRs) `gh` calls a minute.
```

NEW:

```markdown
No webhook reaches the Mac, so the runner polls what the User writes, every loop (60 s), with the four Watch
commands above. Each new User message becomes one `inbox.item`: `user-reply` to the Escalation's opener, or to the PO
for a Plan PR; `user-review` to the DM for a Silver PR; `user-issue` to the DM for a new issue (FR-14). The cursor
lives in the snapshot `github-watch.json`; a lost loop loses nothing, because the next loop reads from the same
cursor. Cost: about 2 + (open Escalations) + (waiting Silver PRs) + (open Plan PRs) `gh` calls a minute.
```

### 4.5 G11 — one writer and one module for `request.submitted`

**File:** `02-factory-records/_catalog.json:1611-1612`. This is a rendered source; do not edit
`request.submitted.md` by hand (`tools/README.md:8`).

OLD:

```json
    "writer": "DM (`celestia request`, `celestia board status`)",
    "module": "story",
```

NEW:

```json
    "writer": "runner, on the DM's request (`celestia request`, `celestia board status`)",
    "module": "delivery",
```

Then run `python3 tools/render_records.py` from `designs/`. `request.submitted.md:8-9` and the
02 index row follow. The `agent` field of the record stays the caller's fixed id
(`request.submitted.md:62`, `_envelope.schema.json`), so no example changes. This matches
`designs/README.md:113` and `modules.md:142`.

### 4.6 Files touched and apply order

| # | File | Change | Item |
| --- | --- | --- | --- |
| 1 | `ARCHITECTURE-SPINE.md` | AD-16 Plan PR merge bullet (new) | G5, order |
| 2 | `ARCHITECTURE-SPINE.md` | AD-11 row 345, AD-7 line 257, AD-23 cell 547 | G4, G5 |
| 3 | `01-project-structure/shared-domain.md` | `done_diff_only` row 54, new `plan_pr_only` row | G4, G6 |
| 4 | `01-project-structure/modules.md` | rows 140, 150, 215 | G4, G5, G10 |
| 5 | `01-project-structure/error-codes.md` | CF401 message 29, new CF412 row | G5, G6 |
| 6 | `04-egress-api/github.md` | Read PR row 30, watch rows 43-44, prose 86-90 | G5, G10 |
| 7 | `03-ingress-api/_api.json` | `agent.request` description + input rule; `agent.decision.record` `pr`/`sha` | G5 |
| 8 | `02-factory-records/P_REQUEST_SUBMITTED.schema.json` | input rule + `work_unit` description | G5 |
| 9 | `02-factory-records/P_DECISION.schema.json` | `pr`/`sha` description | G5 |
| 10 | `02-factory-records/_catalog.json` | `request.submitted` writer and module | G11 |
| 11 | `06-data-modeling/github-watch.schema.json`, `.example.json`, `.jsonc` | `plan_prs` | G10 |
| 12 | `designs/README.md` | D21 line 230 | G10 |

Order: 1, then 2, then 3-5 (they quote the spine text), then 7-9, then 6, then 11, then 10, then
12. Re-render after 7, 8, 9 and 10:

```sh
cd .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs
python3 tools/render_api.py
python3 tools/render_records.py
```

The renderers write `agent.request.md`, `agent.decision.record.md`, `request.submitted.md`,
`decision.recorded.md`, `openrpc.json`, the `*.schema.json` copies under `03-ingress-api/rpc/`, and
the two README indexes. No other file changes.

## 5. Implementation Handoff

- **Scope:** Minor. Direct implementation by the Developer agent. No Epic, Story or acceptance
  criterion changes, so no backlog reorganisation.
- **Approver:** the User. The proposal touches the spine and the naming canon.
- **Success criteria:**
  - Story 3.5 has no unanswered contract question: one writer for `approved_by`, one merge branch,
    one path rule, one cursor, one writer for `request.submitted`.
  - `python3 tools/render_api.py` and `render_records.py` leave no diff on the files this proposal
    does not name.
  - The design checks pass: `tools/check_api.py`, `tools/check_data.py`,
    `tools/check_records_negative.py`, `tools/check_states.py`, `render_c4.py`.
  - A unit test per pure rule: `plan_pr_only` allows the five Plan globs and refuses a mixed diff;
    `done_diff_only` allows the `approved_by:` line for a Plan PR and refuses a second plan line.
- **Test plan:** one test beside `shared/domain/rules/plan_pr_only.py`, one for the widened
  `done_diff_only`, one refusal test on `ExecuteRequestUseCase` for a Plan PR with no Decision
  Record (`CF401`) and one for a mixed diff (`CF412`).
- **Not in scope:** the Retro PR branch (Epic 6), the Review Lead verdict for in-Epic Plan PRs
  (Epic 5), any change to `epics.md`, any code.

## 6. Open points for the User

1. `CF412` is a new code. If the User prefers no new code, the alternative is `CF401` with the path
   in the message, and `plan_pr_only` named in the message text.
2. DQ-1 stays open: the check-run name `factory/graded` is still an assumption
   (`designs/README.md:245`). A Plan PR posts it with conclusion `success`, so the name applies to
   plans as well as Stories.
3. The Retro PR (Epic 6) has the same "no Story id, no grade" shape and no branch. This proposal
   does not settle it.
