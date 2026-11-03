# Correct Course — Epic 4 open gaps

- Date: 2026-11-03
- Trigger: `epic-4-context.md` §10, compiled at `6fc8008`. Six blocking gaps (G19–G24) and three record-only gaps (G26, G27, G28) checked against the current tree.
- Mode: Batch
- Status: **Proposed — not applied.** No file under `designs/`, `epics.md`, the spine or the code tree is changed by this document. `AGENTS.md` §6 keeps planning-document edits with the User.
- Scope: design package and `epics.md` text, plus one design-tool defect (`tools/render_api.py`). No new AD. No rename. Two schema constraints added (`run.state-changed.sha` on `claimed`), one field added to the session registry (`holdout_read`), one enum value added (`health-problem`), one error code added (`CF413`). No field type changes.

- User review pack: `sprint-change-proposal-2026-11-03-epic-4-open.html` (same clauses, readable in minutes)

## 1. Issue Summary

Epic 4's context read Epic 4 against the code and the design package. Nine gaps stay open. Six of them stop a Story from starting, because the Story cannot tell which document wins. Three are wording gaps that cost nothing today but mislead the reader, and one of those (G26) would mislead Epic 5 into a false constraint.

Each gap below names the conflict, the evidence on both sides, and the smallest correction as OLD → NEW. Every OLD quote was re-read from the file at `6fc8008`, not from the context summary.

## 2. Decisions and Answers

### D1 — G19: a Lab `general` Channel with the DM cannot exist under D24

`epics.md:1236` gives the Lab `general` Channel three members: the Dev Agent, the App Validator and the Delivery Manager. D24 defines a Lab Channel as one whose members are all in that Lab, and the Delivery Manager is a shared Agent with no Lab:

- `designs/README.md:233`: "holding its channels (`channels/`, every member in that Lab; a `lab-<n>-` name prefix is dropped from the file name)"
- `ARCHITECTURE-SPINE.md:602`: "or for a Lab channel (every member in Lab `n`) `.factory/labs/lab-<n>/channels/<name>.jsonl`"
- `06-data-modeling/README.md:78`: "channels whose members are all in this Lab"

The rule is implemented and would refuse the name: `common_lab` answers `None` as soon as one member is shared (`runtime/celestia/shared/domain/rules/channel.py:55-58`), and `name_problem` then refuses a `labs/` path (`:74-76`).

The second half is the writer row. `designs/README.md:102` gives `channel.created` to the runner "for the sender's `celestia channel post`", but `channel post` never writes a header: it refuses when none exists (`talk/usecases/post_to_channel_usecase.py:44-48`). `celestia channel create` does write one (`03-ingress-api/rpc/agent.channel.create.md:2,20`), and so does the runner's own start path (`talk/usecases/ensure_general_channel_usecase.py:42`, which writes `channel.created` as `runner` for the shared `general`). Neither is covered, so a runner-written Lab header has no row.

**Correction, part 1** — D24 admits the DM as an extra member:

> OLD: `holding its channels (`channels/`, every member in that Lab; a `lab-<n>-` name prefix is dropped from the file name)`
> NEW: `holding its channels (`channels/`: every Lab member, plus the Delivery Manager as an extra member where the Lab needs one; a `lab-<n>-` name prefix is dropped from the file name)`

**Correction, part 2** — the spine Convention carries the same clause:

> OLD: `or for a Lab channel (every member in Lab `n`) `.factory/labs/lab-<n>/channels/<name>.jsonl``
> NEW: `or for a Lab channel (every Lab member is in Lab `n`; the Delivery Manager may join it as an extra member, being shared) `.factory/labs/lab-<n>/channels/<name>.jsonl``

**Correction, part 3** — the record catalog names every writer:

> OLD (writer cell, `designs/README.md:102`): `runner, for the sender's `celestia channel post`; for `dm-*`, from the `PostToolUse` hook`
> NEW: `runner: for the sender's `celestia channel create` or `channel post`; for `dm-*`, from the `PostToolUse` hook; for the shared `general` header at start and a Lab's `general` header at Lab create, on its own`

**Correction, part 4** — the layout comment:

> OLD (`06-data-modeling/README.md:78`): `# channels whose members are all in this Lab`
> NEW: `# channels whose Lab members are all in this Lab (the DM may join)`

**Code follows in Story 4.1**, not here. Two paths exist and the Story picks one:

- The runner writes the Lab header itself, as `EnsureGeneralChannelUseCase` already does. No rule is consulted, so `name_problem` needs no change. This keeps `epics.md:1236` as written.
- The DM runs `celestia channel create lab-<n>-general`. Then `common_lab` must treat the Delivery Manager as a wildcard member, or the call is refused `CF101`.

Recommendation: the runner path. It matches `epics.md:1236` and keeps the DM the author of names only (D14).

**Blocks build: yes (Story 4.1).**

### D2 — G20: the claim checks have one code for four of them and no canon row

`epics.md:1256` lists eight checks. `error-codes.md` names a code for four: `CF411`, `CF408`, `CF409`, `CF410` (`:36-39`). `approved_by`, an unfinished dependency, an overlapping `touches` list and another Lab holding the Story have none. The canon claim row repeats the hole:

- `designs/README.md:163`: "DM picks the next ready Story: deps `done`, no `touches` overlap with a running Story, budget and plan limits under 90 %" — no plan membership, no `approved_by`, no other-Lab rule, no codes.
- `shared-domain.md:49` promises the code: "`can_claim` | Story, plan, running Stories, budget, plan limits, `paused` → `yes` or the refusing code".
- `03-ingress-api/rpc/agent.run.set.md:45-58` lists no code for the four.

`CF413` is free: the 4xx block runs `CF401`–`CF412` (`error-codes.md:29-40`).

**Correction, part 1** — the canon row names every check, in order:

> OLD (`designs/README.md:163`, Trigger cell): `DM picks the next ready Story: deps `done`, no `touches` overlap with a running Story, budget and plan limits under 90 %`
> NEW: `DM picks the next ready Story, after `can_claim` answers yes in this order: the Story is in `factory-plan.yaml` (`CF411`); its work unit has `approved_by`, every `depends_on` Story is `done`, no running Story has overlapping `touches`, and no other Lab holds it (each `CF413`); the Factory is not paused (`CF410`); budget and plan limits are under 90 % (`CF408`, `CF409`)`

**Correction, part 2** — one code, message names the failed check, in the pattern of `CF610`:

OLD (`error-codes.md:40`), then insert one row:

```
| refused | CF412 | `PLAN_PATH_REFUSED` | A Plan PR changes a path that is not a Ticket Tree file; move that change to a Story PR | `merge` (Plan PR), `plan_pr_only` |
```

NEW: that row unchanged, then:

```
| refused | CF413 | `STORY_NOT_READY` | This Story is not ready to start; the message names the failed check: `approved_by`, a dependency that is not `done`, an overlapping `touches` list, or another Lab that holds it | `celestia run set claimed`, `can_claim` |
```

**Correction, part 3** — the RPC error table gains it after the other claim checks:

OLD (`03-ingress-api/_api.json:2419-2422`, `agent.run.set` `errors`, entry 10):

```
      [
        "CF409",
        "Plan limit at 90 %"
      ],
```

NEW: that entry unchanged, then:

```
      [
        "CF413",
        "Not ready to start: the message names the failed check"
      ],
```

Alternative the User may prefer: keep `CF303` for "another Lab holds the Story" (`error-codes.md:27`), and `CF413` for the other three. I did not propose it: `CF303` is about the writer Role not owning the target state, and a Lab holding a Story is not a Role.

**Blocks build: yes (Story 4.2).**

### D3 — G21: `can_claim` has no Story statuses as input

`epics.md:1256` requires "every `depends_on` Story is `done`". `done` is a BMAD status, not a plan field: the plan keeps no status and says so (`06-data-modeling/factory-plan.example.yaml:47`, "Not stored here: Story status (BMAD story spec frontmatter, `sprint-status.yaml`)"); the authority is the spec frontmatter, mirrored in `sprint-status.yaml` (`ARCHITECTURE-SPINE.md:215`). The `Story` entity has no status field at all (`runtime/celestia/shared/domain/entities/story.py:15-30`), and `PlanRepository` exposes `stories()`, `story(story_id)`, `work_units()` (`shared-domain.md:110`). So the input list at `shared-domain.md:49` names "Story" but the entity cannot answer the question.

**Correction** — the entity carries the status and names its one source:

> OLD (`shared-domain.md:14`): `Plan fields by the PO Agent only; BMAD status by the Dev Agent up to `in-review` / `blocked`; `done` by the runner (AD-11)`
> NEW: `Plan fields by the PO Agent only; `status` is BMAD's, read from the story spec frontmatter and never from `factory-plan.yaml` (`sprint-status.yaml` is its mirror in the project flow), written by the Dev Agent up to `in-review` / `blocked` and by the runner for `done` (AD-11)`

With that, `can_claim`'s "Story" input at `:49` already covers a dependency's status through `PlanRepository.story()`. No edit at `:49` is needed, and no second reader is invented.

**Blocks build: yes (Story 4.2).**

### D4 — G22: `baseline_revision` has no writer

`ReadBuildResultUseCase` compares `HEAD` with `baseline_revision` (`epics.md:1317`; AD-6, `ARCHITECTURE-SPINE.md:236`), and `run.build-result` requires the field (`run.build-result.md:30`). Nothing writes it. `run.state-changed.sha` is optional and scoped from `validating` on (`run.state-changed.md:31`), and `worktrees.json.head` moves every loop (`worktrees.jsonc:13`).

**Correction** — reuse `sha`, require it on `claimed`, and say what it holds:

> OLD (`02-factory-records/P_RUN_STATE.schema.json`, `sha`): `"description": "The SHA the state is about (validating onward)"`
> NEW: `"description": "The SHA the state is about: the `origin/staging` commit the Story worktree starts from on `claimed`; the validated, reviewed or graded SHA from `validating` on"`

> OLD (`02-factory-records/P_RUN_STATE.schema.json:67-71`):
>
> ```
>       "then": {
>         "required": [
>           "lab_id"
>         ]
>       }
> ```
>
> NEW: that block with `"lab_id",` gaining a line `"sha"` after it.

> OLD (`run.state-changed.md:38`, regenerated): `- When `to` is `claimed`: `lab_id` required.`
> NEW (rendered from the change above): `- When `to` is `claimed`: `lab_id`, `sha` required.`

**Consequence the gap did not name.** The catalog example "DM claims Story 1-2" carries no `sha` (`02-factory-records/_catalog.json`), so the constraint invalidates it. The same edit adds it:

> OLD (`_catalog.json:1133-1135`):
>
> ```
>           "to": "claimed",
>           "lab_id": "lab-1",
>           "reason": "Next ready Story in the global order",
> ```
>
> NEW: the same, with `"sha": "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b",` inserted after `"lab_id"`.

**Code follows in Story 4.2**, not here: `SetRunStateUseCase` reads `origin/staging` through `GitApi.ref_sha` at claim time, before dispatch. The option of writing the baseline at dispatch instead was rejected: `run.build-result` may then need a baseline for a Story whose claim record has none, and the claim record is the one that already exists at that point.

**Blocks build: yes (Story 4.5; the writer belongs to Story 4.2).**

### D5 — G23: the holdout-read transcript rule has no carrier

`epics.md:1345-1346` and AD-10 (`ARCHITECTURE-SPINE.md:321`: "A transcript that holds holdout text is never resumed by a non-Validator Role") state the rule. Nothing records it. The registry entry closes its shape with `additionalProperties: false` and has `story_id` only (`06-data-modeling/registry-sessions.schema.json:87-100`), and `relaunch_command` resumes on the transcript's existence alone (`runtime/celestia/modules/sessions/usecases/relaunch.py:18-26`).

**Correction** — one boolean on the registry entry, set where the alert is already written:

> OLD (`registry-sessions.schema.json:87-89`):
>
> ```
>           "story_id": {
>             "$ref": "_common.schema.json#/$defs/storyId"
>           },
> ```
>
> NEW: that block unchanged, then one property beside it:
>
> ```
>           "holdout_read": {
>             "type": "boolean",
>             "description": "Set by the runner when it writes a `guard.alert` with `rule: holdout-read` for this session; such a session is never resumed by a non-Validator Role (AD-10)"
>           },
> ```

> OLD (`registry-sessions.jsonc:17`): `"story_id": "1-2"                             // Dev Agent sessions only`
> NEW: `"story_id": "1-2",                            // Dev Agent sessions only` then `"holdout_read": false                          // set from a `guard.alert` rule `holdout-read`; never resumed by a non-Validator (AD-10)`

> OLD (`ARCHITECTURE-SPINE.md:321`): `- A transcript that holds holdout text is never resumed by a non-Validator Role (R12).`
> NEW: `- A transcript that holds holdout text is never resumed by a non-Validator Role (R12). The session registry carries `holdout_read` for it, set from a `guard.alert` with `rule: holdout-read`, and the resume path refuses such a session for every Role but the App Validator.`

The field is not required, so an existing `sessions.json` still validates. `guard.alert` already carries `agent_id` and `session_id` for this rule (`guard.alert.md:34`), and the constant exists (`constants/alerts.py:4`).

**Code follows in Story 4.6**: the runner sets the boolean when it writes that alert, and `relaunch_command` refuses the resume.

**Blocks build: yes (Story 4.6). Open question for the User at §6.**

### D6 — G24: `health.digest` has no `check` value for another Story's problems

`epics.md:1454` asks the digest to carry "health problems recorded by other stories". The enum closes the list:

`P_HEALTH.schema.json:26-33` — `stuck-lab`, `stale-claim`, `dependency-changed`, `staging-failing`, `blocked-session`, `hung-session`. `registry/health.json` keys such as `board:sync`, `sync:main-staging`, `timer:<entry>` and `config` fit none (`shared-domain.md:109`).

**Correction** — one enum value:

> OLD (`P_HEALTH.schema.json:26-33`):
>
> ```
>             "enum": [
>               "stuck-lab",
>               "stale-claim",
>               "dependency-changed",
>               "staging-failing",
>               "blocked-session",
>               "hung-session"
>             ]
> ```
>
> NEW: the same list, with `"health-problem",` added after `"hung-session"`.

> OLD (`health.digest.md:28`, regenerated): `Values: `stuck-lab`, `stale-claim`, `dependency-changed`, `staging-failing`, `blocked-session`, `hung-session``
> NEW (rendered): `Values: `stuck-lab`, `stale-claim`, `dependency-changed`, `staging-failing`, `blocked-session`, `hung-session`, `health-problem``

**Blocks build: yes (Story 4.11).**

### D7 — G26: the `agent.request` merge rule is right; the renderer lost its `not`

Reported as "`agent.request` requires `work_unit` on every merge". The contract does not. `_api.json` already conditions it (`03-ingress-api/_api.json:3152-3170`):

```
        {
          "if": {
            "properties": {
              "action": {
                "const": "merge"
              }
            },
            "not": {
              "required": [
                "story_id"
              ]
            }
          },
          "then": {
            "required": [
              "work_unit"
            ]
          }
        }
```

`tools/render_api.py:135-142` `conditions()` reads `rule["if"]["properties"]` and `rule["then"]["required"]` only, so it prints the `not` clause as nothing. `agent.request.md:37` is therefore "When `action` is `merge`: `work_unit` required." The description on the same page is correct (`agent.request.md:7`, from `_api.json:3029`): "A `merge` of a Story PR names `story_id`; a `merge` of a Plan PR names `work_unit`."

So no schema or wording change is needed. The `.md` is generated; hand-editing it would be overwritten.

**Correction** — the renderer renders the `not`:

OLD (`tools/render_api.py:139-141`):

```python
        for field, test in rule["if"]["properties"].items():
            values = test["enum"] if "enum" in test else [test["const"]]
            tests.append(f"`{field}` is " + " or ".join(f"`{v}`" for v in values))
```

NEW: those three lines unchanged, then:

```python
        if absent := rule["if"].get("not", {}).get("required"):
            tests.append(" and ".join(f"`{field}` is absent" for field in absent))
```

Rendered result, `agent.request.md:37`: "- When `action` is `merge` and `story_id` is absent: `work_unit` required." Line 36 stays "When `action` is `merge`: `pr`, `sha` required."

**Blocks build: no for Epic 4. Not a runtime block for Epic 5 either** — the schema already accepts a Story merge without `work_unit`. It blocks only a reader, and a Story 5.x implementation that trusts the rendered page would add a needless requirement.

### D8 — G27: the claim refusal order disagrees

`epics.md:1256` lists budget and plan limits before pause, so `CF408`/`CF409` would answer first. The built rule answers `CF410` first (`runtime/celestia/shared/domain/rules/budget_guard.py:18-32`, docstring `:19-23`), and `agent.run.set.md:54-56` already orders `CF410`, `CF408`, `CF409`. Story 1.14's test pins it, and `deferred-work.md:47-48` names the test Story 4.2 must write.

**Correction** — the same line as D2, one edit serves both. The delta is the order: pause moves before budget and plan limits, and the other-Lab check moves to the `CF413` group.

> OLD (`epics.md:1256`): `**Then** the runner applies `can_claim`: the Story is in `factory-plan.yaml` (`CF411`), its work unit has `approved_by`, every `depends_on` Story is `done`, no running Story has overlapping `touches`, budget and plan limits are under 90 % (`CF408`, `CF409`), the Factory is not paused (`CF410`), and no other Lab holds it`
> NEW: `**Then** the runner applies `can_claim`, in this order: the Story is in `factory-plan.yaml` (`CF411`), its work unit has `approved_by` (`CF413`), every `depends_on` Story is `done` (`CF413`), no running Story has overlapping `touches` (`CF413`), no other Lab holds it (`CF413`), the Factory is not paused (`CF410`), and budget and plan limits are under 90 % (`CF408`, `CF409`)`

Do not apply D2's `epics.md` edit and this one separately: they are one replacement of the same line.

**Blocks build: no** (the code is already right; only the AC sentence lies).

### D9 — G28: the dispatch prompt has no text carrier

AD-6 fixes the dispatch content (`ARCHITECTURE-SPINE.md:219-221`, table rows "Dev Agent dispatch, first run" and "any later run"). `modules.md:156` says `DispatchStoryUseCase` sends "the dispatch prompt (AD-6)". No document says what else the prompt holds, and the code builds only the Role line (`runtime/celestia/shared/domain/rules/first_prompt.py:4-6`: `f"Load the factory-{role} skill and follow its boot read order."`).

**Correction** — the sender row names both lines, and reuses `first_prompt()` as line one:

> OLD (`modules.md:156`): `sends `LaunchSessionCommand` for `lab-<n>-dev` with the dispatch prompt (AD-6)`
> NEW: `sends `LaunchSessionCommand` for `lab-<n>-dev` with a first prompt of two lines: `Load the factory-dev skill and follow its boot read order.` (`first_prompt`), then AD-6's dispatch line — the flow form on a first run, the story spec path on a later run`

AD-6 needs no edit: it already fixes the second line's content. No code change: Story 4.3 appends line two, and Story 4.9's resume path passes the spec-path form.

**Blocks build: no.**

## 3. Files to Change

Hand-authored sources:

- `designs/README.md` — D24 member clause (D1, part 1); the `channel.created` writer cell `:102` (D1, part 3); the `— → claimed` trigger cell `:163` (D2, part 1).
- `ARCHITECTURE-SPINE.md` — the Channel files Convention `:602` (D1, part 2); AD-10 `:321` (D5).
- `designs/06-data-modeling/README.md` — the layout comment `:78` (D1, part 4).
- `designs/01-project-structure/error-codes.md` — new `CF413` after `CF412` (D2, part 2).
- `designs/03-ingress-api/_api.json` — `agent.run.set` `errors`, `CF413` after `CF409` (D2, part 3).
- `designs/01-project-structure/shared-domain.md` — the `Story` entity row `:14` (D3).
- `designs/02-factory-records/P_RUN_STATE.schema.json` — `sha.description` and the `claimed` branch of `allOf` (D4).
- `designs/02-factory-records/_catalog.json` — the "DM claims Story 1-2" example gains `sha` (D4).
- `designs/06-data-modeling/registry-sessions.schema.json` and `.jsonc` — `holdout_read` (D5).
- `designs/02-factory-records/P_HEALTH.schema.json` — `health-problem` (D6).
- `designs/01-project-structure/modules.md` — the `DispatchStoryUseCase` row `:156` (D9).
- `epics.md` — Story 4.2's `can_claim` line `:1256` (D2 + D8, one edit).
- `designs/tools/render_api.py` — `conditions()` renders `not` (D7).

Generated, to re-run after the sources:

- `tools/render_records.py` → `run.state-changed.md`, `health.digest.md`, `run.state-changed.examples.json`, `health.digest.examples.json`, the record README index.
- `tools/render_api.py` → `rpc/agent.run.set.md`, `rpc/agent.request.md`, `rpc/openrpc.json`, the API README index.
- `tools/render_record_catalog.py` (if its `--check` reads the catalog examples).

Shipped copies, byte-equal by test (`runtime/celestia/shared/files/repositories/test_schemas.py:47-55`):

- `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_RUN_STATE.schema.json`
- `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_HEALTH.schema.json`

Code the Stories own, not this proposal: `channel.py` (only if Story 4.1 takes the DM path, D1), `SetRunStateUseCase` reading `origin/staging` (D4, Story 4.2), the registry write and the relaunch check (D5, Story 4.6), the second prompt line (D9, Story 4.3), `can_claim` itself (D2/D3, Story 4.2).

## 4. Not a Design Change

- **G32** (one slash in the five settings templates) is a code fix and is out of this batch. Story 4.10's AC already requires the double slash (`epics.md:1438-1439`).
- **G25** (`dependency-changed` reads a list Story 6.6 owns) is out of this batch. Its correction is one clause in `modules.md:99`, and no Epic 4 Story needs it to start.
- **G29, G30, G31** stay as `epic-4-context.md` records them. Each is one clause, none blocks a Story, and none is in this batch.

## 5. Verified Closed

**G15 — `touches` may be empty.** Closed. `factory-plan.schema.json` gives `touches` `"minItems": 1`, and `shared-domain.md:50` reads "`touches` holds at least one glob: a docs-only Story names the document it writes, never an empty list". The remaining work is code: `touches_overlap` does not exist yet (`runtime/celestia/shared/domain/rules/` holds no such module), and Story 4.2 owns it.

**G18 — the `SyncStagingCommand` drift list.** Closed. `modules.md:165` now reads "It writes no `done` commit and builds no drift list: … the Blueprint drift list is Story 6.6's". The register entry `RETRO-3-03` still reads open (`sprint-status.yaml:201`) although the correction landed at `6fc8008`. That is an implementation-artifact line, not a design change.

**Two Epic 3 register entries also closed at `6fc8008`.** `deferred-work.md:84` (`blueprint_refs[].doc` accepts any string) — `factory-plan.schema.json` now pins `"pattern": "^\\.ai-aftifacts/planning-artifacts/(intent|prds|architecture|design|holdouts)/"`. `deferred-work.md:93` (the project-flow formats have no design entry) — `06-data-modeling/README.md:48-53` now names the BMAD skill that writes each file.

**Epic 3 deferred items Epic 4 owns**, checked against the register:

| Item | Register line | Closes at |
| --- | --- | --- |
| A Lab Role's session is skipped, not resumed: its worktree is not `work/<role>` | `deferred-work.md:14-15` | Story 4.3, Story 4.9 |
| The pause gate `CF410` has no reader | `:29-30` | Story 4.2 (and D8's order) |
| The claim guard `CF408`/`CF409` has no caller | `:47-48` | Story 4.2 (and D2's codes) |
| The Story-end notice has a text but no sender | `:72-73` | Story 4.5 |
| The two Gold readiness checks answer no | `:96-97` | Story 4.7 writes the results; Story 5.9 grades |
| A session whose `cwd` is a subdirectory is refused on paths it may write | `:120-121` | Story 4.3 touches the worktree root; the register names no owner |

## 6. Open Question

**G23 — is a refused holdout read the same as a read?** The correction in D5 sets `holdout_read` from a `guard.alert` with `rule: holdout-read`. That alert is written when the guard **denies** a read (`ARCHITECTURE-SPINE.md:319`, `guard.alert.md:26`). A denied read puts no holdout text in the transcript, so the boolean is then conservative: it marks an attempt, not a read. A read that succeeds leaves no alert at all, because the MVP accepts `Bash` reads (`ARCHITECTURE-SPINE.md:318`) and the deny rule is silent.

So no detector exists for the literal rule "a transcript that holds holdout text". The two ways out:

1. **Conservative, cheapest.** Mark the session on any alert. A session that tried once is never resumed by a non-Validator. Cost: an Agent that made one denied attempt loses its transcript at the next restart and starts fresh, so the DM may re-dispatch a Story that had context to keep.
2. **Literal, needs a detector.** Read the transcript at resume and look for holdout text. The runner would hold holdout content, which no document allows today, and `celestia session-log` is the only named reader (`ARCHITECTURE-SPINE.md:323`).

**Question for the User:** take option 1, and accept that an attempt ends a transcript? Or take option 2 and add the detector as its own Story, leaving `holdout_read` unset until then?

The proposal above assumes option 1. Story 4.6 cannot start without an answer, because the setter and the test both depend on it.

## 7. Check Results at Proposal Time

No baseline run in this batch. The renderers write into `designs/` and this proposal changes nothing there, so a run would only re-create the committed files. After approval, run, in this order: `render_records.py`, `render_api.py`, `check_api.py`, `check_records_negative.py`, then copy the two schemas into `runtime/` and run `pytest` for `test_schemas.py`.

## 8. Not Applied

Nothing here is written to `designs/`, `epics.md` or the spine. The User approves the list; the leader routes it. After approval, the code-owned items in §3 stay with their Stories and are not done as part of this change.
