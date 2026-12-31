# 06 — Data Modeling

The Factory has no database. Its data is files (AD-4, AD-5):

- **Blackboard** `.factory/` on branch `factory/state` (gate clone): append-only JSONL logs (records, shapes in
  [`../02-factory-records/`](../02-factory-records/)) and snapshots (shapes here). The runner is the only writer (D20) and
  commits and pushes once per loop.
- **Ticket Tree** on `staging`: BMAD's own files plus the Factory index `factory-plan.yaml` (AD-6).
- **Config** on `main` (Protected), deployed read-only: `factory.toml`, Profiles, Term Sets, `quality.toml` (AD-22).
- **Runner-only state** outside `.factory/`: the registry, meter files, the spool.

Diagrams: [`erd.puml`](erd.puml) ([svg](erd.svg)) · [`run-states.puml`](run-states.puml) ([svg](run-states.svg)) ·
[`help-escalation-states.puml`](help-escalation-states.puml) ([svg](help-escalation-states.svg)). The state diagrams
are pictures of the canon tables ([`../README.md`](../README.md) "Status transitions"); `tools/check_states.py`
diffs their edges with the tables. Shared ids and enums: [`_common.schema.json`](_common.schema.json).

## Files

`<agent-dir>` is `agents/<id>/` for shared Agents and `labs/<lab-id>/agents/<id>/` for Lab Agents (D25).

JSON files have three parts: `<name>.jsonc` (annotated), `<name>.schema.json`, `<name>.example.json`. TOML and YAML
files carry their notes as comments, so the example is also the annotated shape: `<name>.example.<toml|yaml>` +
`<name>.schema.json`.

| File (on disk) | One per | Writer | Shape |
| --- | --- | --- | --- |
| `.factory/contacts.json` | Factory | runner (seed at `start`); DM (`celestia contacts set`) | [jsonc](contacts.jsonc) · [schema](contacts.schema.json) · [example](contacts.example.json) |
| `.factory/control.json` | Factory | runner (`control.*`) | [jsonc](control.jsonc) · [schema](control.schema.json) · [example](control.example.json) |
| `.factory/budget.json` | day | runner (meter pass) | [jsonc](budget.jsonc) · [schema](budget.schema.json) · [example](budget.example.json) |
| `.factory/worktrees.json` | Factory | runner | [jsonc](worktrees.jsonc) · [schema](worktrees.schema.json) · [example](worktrees.example.json) |
| `.factory/github-watch.json` | Factory | runner (`WatchGitHubUseCase`) | [jsonc](github-watch.jsonc) · [schema](github-watch.schema.json) · [example](github-watch.example.json) |
| `.factory/board.json` | Factory | runner (`SyncBoardCommand`) | [jsonc](board.jsonc) · [schema](board.schema.json) · [example](board.example.json) |
| `.factory/change-issues.json` | Factory | runner (`MergeProposalUseCase`, `WatchGitHubUseCase`, `ReportChangesUseCase`) | [jsonc](change-issues.jsonc) · [schema](change-issues.schema.json) · [example](change-issues.example.json) |
| `~/.celestia/<repo>/registry/sessions.json` | Mac | runner | [jsonc](registry-sessions.jsonc) · [schema](registry-sessions.schema.json) · [example](registry-sessions.example.json) |
| `~/.celestia/<repo>/registry/stop.json` | stop in progress | runner | runner-only progress, no schema: `mode` is `stop` for the Factory stop or `restart` for a per-session restart; absent when no stop runs. `control.status` reads `stopping` while either mode runs, never `restarting` |
| `.ai-aftifacts/implementation-artifacts/factory-plan.yaml` | project | PO Agent, by Plan PR | [annotated example](factory-plan.example.yaml) · [schema](factory-plan.schema.json) |
| `.factory-runtime/config/factory.toml` | product repo | the User, by PR | [annotated example](factory-config.example.toml) · [schema](factory-config.schema.json) |
| `.factory-runtime/config/profiles/<role>.toml` | Role | the User, by PR | [annotated example](profile.example.toml) · [schema](profile.schema.json) |
| `.factory-runtime/config/term-sets/<name>.toml` | Term Set | the User, by PR | [annotated example](term-set.example.toml) · [schema](term-set.schema.json) |
| `.factory-runtime/config/quality.toml` | product repo | the User, by PR | [annotated example](quality.example.toml) · [schema](quality.schema.json) |
| `~/.celestia/<repo>/meter/<session_id>.json`, `.state.json` | session | status line app / runner | [`../05-claude-code-integration/`](../05-claude-code-integration/) (`meter`, `compaction-state`) |
| `.factory/**/*.jsonl` (40 record kinds) | — | runner | [`../02-factory-records/`](../02-factory-records/) |

## BMAD files

The Ticket Tree holds BMAD's own files beside `factory-plan.yaml`. The installed BMAD skills own their format and
their path; the Factory reads them (`PlanRepository`, `SyncBoardCommand`) and never writes them.

| Flow | File | Written by |
| --- | --- | --- |
| project | `planning_artifacts/epics.md` | `bmad-create-epics-and-stories` |
| project | `implementation_artifacts/sprint-status.yaml` | `bmad-build` |
| project | `implementation_artifacts/epic-<N>-context.md` | `bmad-build` (`compile-epic-context`) |
| project | `implementation_artifacts/spec-<epic>-<story>-<slug>.md` (the story spec) | `bmad-build` |
| quick | `<spec folder>/SPEC.md` | `bmad-spec` |
| quick | `<spec folder>/stories.yaml` | `bmad-spec`, Story Breakdown |
| quick | `<spec folder>/stories/<id>-<slug>.md` (the story spec) | `bmad-build` |

`planning_artifacts` and `implementation_artifacts` are the BMAD config paths; in this repo they are
`.ai-aftifacts/planning-artifacts/` and `.ai-aftifacts/implementation-artifacts/`.

## Layout of `.factory/`

```
.factory/
├── contacts.json  control.json  budget.json  worktrees.json  github-watch.json  board.json  change-issues.json     # snapshots
├── decisions.jsonl  escalations.jsonl  requests.jsonl  labs.jsonl  health.jsonl  alerts.jsonl  # logs
├── agents/<fixed id>/                # shared Agents (PO, Architect, DM, Review Lead, Operations Director)
│   ├── diary/entries.jsonl  memory/entries.jsonl  handover/notes.jsonl
│   ├── inbox.jsonl  sessions.jsonl
├── channels/<name>.jsonl            # Factory channels; first line: channel.created (members, visibility)
├── help/requests.jsonl
├── runs/<story-id>/state.jsonl  holdouts.jsonl  cost.jsonl  grades.jsonl  <run evidence files>
├── reviews/<pr>/<sha>.json          # written once per SHA
├── blueprint-reviews/<pr>/<sha>.json  # written once per SHA (D34)
├── grades/readiness.jsonl  staging-holdouts.jsonl
├── wiki/  index.md  log.md  <topic pages>        # Factory Wiki working copy (published to staging, D17)
├── labs/<lab-id>/                    # one folder per Lab (D24), kept after the Lab closes
│   ├── agents/<fixed id>/            # Lab Agents (D25): same files as a shared Agent folder
│   ├── channels/  general.jsonl  dm-<dev>-<validator>.jsonl   # channels whose Lab members are all in this Lab (the DM may join)
│   └── wiki/  index.md  log.md  <pages>           # the Lab Wiki
├── wiki-proposals/  index.jsonl  <id>.md
├── runner/sleeps.jsonl
└── archive/                          # rolled-over logs, old snapshot versions, rejected/ (never deleted)
```

## Write rules

| Rule | Detail |
| --- | --- |
| One writer | The runner writes every file under `.factory/` (D20); the Agent-owned records are written for the bound caller (AD-11) |
| Append | One record per call: open with `O_APPEND`, take `flock`, write one line, `fsync`, release. A record never spans two lines |
| Snapshot | Write `<name>.json.tmp`, `fsync`, rename; the old version goes to `archive/<name>/<time>.json` first |
| Rollover | A log over 5 MB `[ASSUMPTION]` moves to `archive/<path>/<time>.jsonl`; readers that tail it read both. Nothing is deleted (NFR-4) |
| Commit | `CommitStateUseCase` once per loop (60 s); the commit diff must match the runner's own write journal |
| Hook spool | `spool/hooks.jsonl` is the one file several processes append to (hook scripts): `flock` + one line each, drained and truncated by the runner (D13) |

## Lookups

No database indexes: the runner is the only writer, so it keeps small in-memory indexes, rebuilt from the files at
start.

| Lookup | Served by | Used by |
| --- | --- | --- |
| `request_id` → record, per file | in-memory map, filled on each append | every write command (idempotency, `CF104`) |
| current run state per Story | last `run.state-changed` per `runs/<story-id>/state.jsonl` | `can_claim`, `Run.move`, dispatch, status |
| unacked inbox items per Agent | `inbox.item` minus `inbox.acked` per `<agent-dir>/inbox.jsonl` | `celestia inbox`, `RewakeInboxesUseCase` |
| open Help Requests and Escalations | records without a closing record | the 60 s clocks |
| last checkpoint per Agent | latest `handover.written` with scope `checkpoint` | active compaction (D23) |
| display name ↔ fixed id | active Term Set + `labs.jsonl` | `RecordSentMessageUseCase`, status |
| Story → BMAD spec, board item | `factory-plan.yaml`, BMAD paths (AD-6), `board.json` | dispatch, merge, board sync |

## Derived values (not stored)

| Value | Computed from | Where |
| --- | --- | --- |
| Story run state | last `run.state-changed` | `Run` entity |
| Lab loops and Review Cycles | the run history (`Run.cycles`) | grades, the 5-cycle cap, `cost.summary` |
| Help Request and Escalation status | their records | `HelpRequest`, `Escalation` entities |
| Display names | Term Set + `labs.jsonl` | presenters, `SendMessage` names |
| Per-Story cost | `cost.reading` records | `cost.summary` at merge |
| Story status on the board | Story spec status + run state | Delivery Manager, through `celestia board status` (the runner executes it) |

## Delta vs the spine

| Change | Why |
| --- | --- |
| `contacts.json` holds only `may_message`; it no longer maps display names to fixed ids (spine AD-3) | The map is derived from the Term Set and `labs.jsonl`; storing it would be a second copy that could drift (one fact, one place) |
| NEW snapshots `github-watch.json`, `board.json` | The GitHub watch cursor (D21) and the board ids (D15) need a home |
| NEW `factory-plan.yaml` field `approved_by` on a work unit | Links the split or new-Epic approval (FR-5) to its Decision Record, so `can_claim` can check it |

## Render and check

```sh
cd 06-data-modeling && for f in *.puml; do plantuml -tsvg -failfast2 "$f"; done && cd ..
V <skill>/scripts/validate_json.py 06-data-modeling .
uv run --with jsonschema --with referencing --with rfc3339-validator --with ruamel.yaml python tools/check_data.py
python3 tools/check_states.py
```
