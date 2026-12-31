# Celestia Factory — Design Package

Detailed design derived from [`../ARCHITECTURE-SPINE.md`](../ARCHITECTURE-SPINE.md). This file is the **naming canon**:
every folder uses the names, kinds, tools, and shapes below. When a folder and this file disagree, this file wins; fix
the folder. When this file and the spine disagree, the spine wins; fix this file. When the spine and the PRD disagree,
the spine wins and the difference is listed as a PRD correction.

Sources:
- [`../ARCHITECTURE-SPINE.md`](../ARCHITECTURE-SPINE.md) (AD-1 … AD-24, Conventions, Structural Seed)
- [`../research-backlog.md`](../research-backlog.md) and [`../research/`](../research/) (R-numbers)
- [`../../../prds/prd-celestia-factory-2026-10-29/prd.md`](../../../prds/prd-celestia-factory-2026-10-29/prd.md) (FR-1 … FR-38, NFR-1 … NFR-6, SM-1 … SM-10)
- [`../../../intent/ai-software-factory/`](../../../intent/ai-software-factory/) (intent, fr, nfr, confirm-tech, diagrams)
- [`../../../../../.knowledge-base/technical/application-design/clean-architecture-nestjs.md`](../../../../../.knowledge-base/technical/application-design/clean-architecture-nestjs.md) (team application design guide, D18)

Level: **Medium**. Scope: the MVP of the spine. `[POST-MVP]` rules appear only as named seams, never as built parts.

## Folders

| Folder | Holds | Adaptation |
| --- | --- | --- |
| [`00-c4/`](00-c4/) | Context and container views | — |
| [`01-project-structure/`](01-project-structure/) | Source tree, modules, shared domain, error codes, configuration | Clean Architecture + Modular per the team guide, in Python (D18); five process apps instead of one `main` |
| [`02-factory-records/`](02-factory-records/) | One file per `.factory/` record kind, envelope, schemas, examples | Renamed from `02-domain-events`: the Factory has no event bus; its "events" are JSONL records on the blackboard. `kind` is the code |
| [`03-ingress-api/`](03-ingress-api/) | What the Factory serves: the runner control socket (`agent.*`, `control.*`, `hook.*`), the `celestia` CLI, the `factory` skill | No REST, gRPC or Kafka. An OpenRPC file replaces OpenAPI and proto (D20) |
| [`04-egress-api/`](04-egress-api/) | What the Factory calls: GitHub through the `gh` CLI, git remote, `claude` CLI, tmux, launchd, keychain | GitHub calls are `gh` commands, checked against the installed `gh` instead of an OpenAPI lint (D22) |
| [`05-claude-code-integration/`](05-claude-code-integration/) | Two-way contracts with Claude Code: hooks (stdin → stdout), status line, messaging socket, file doorbell, `--settings` files | Renamed from `05-<vendor>-integration`: Claude Code is the one vendor that calls the Factory back |
| [`06-data-modeling/`](06-data-modeling/) | ERD of `.factory/` and config files, `factory-plan.yaml`, snapshots, state diagrams | Files, not tables. One `.jsonc` + schema + example per file kind |
| [`07-sequences/`](07-sequences/) | Overview sequence, the main Story flow in three parts, active compaction | Medium level: overview + the main flow, split by size; other flows are Low level, not built |
| [`09-story-pipeline/`](09-story-pipeline/) | Hand SVG of one Story from claim to merge, two lanes, every exit | Renamed from `09-data-pipeline`: the unit of work is a Story |
| [`tools/`](tools/) | Generators and validators | — |

Dropped: `08-class-diagrams/` (Low level only), `10-engine-workflow/` (no external workflow engine).

## Terms

A word the PRD, BMAD and the contracts use with different meanings.

| Term | Meaning in this package |
| --- | --- |
| Epic | A **work unit**: a project-flow Epic or a quick-flow spec folder (AD-6). Every Epic rule (split approval, retro, restart) applies to both |
| Story status | The BMAD value in the story spec frontmatter (`draft` … `done`). Never a run state |
| Run state | The Factory's live state of one Story in `.factory/runs/<story-id>/` (`claimed` … `merged`) |
| `blocked` (BMAD) | A Story spec status: the Lab run halted. Handled by the Delivery Manager (FR-30) |
| `blocked` (Agent) | The runner's mark for a session that waits on a permission prompt or is `waiting` in `claude agents --json` (AD-12, AD-15) |
| Approved | A Review Lead verdict file with `verdict: approve` (AD-14). Never a GitHub approval |
| User approval | A Decision Record (FR-18). Never an Agent's claim, never a GitHub review alone |
| `required` | In a schema: the writer always sets the field. A field the writer may lack is optional, whatever the PRD calls it |
| Doorbell | A wake line with no work in it. The work is fetched with `celestia inbox` (AD-12) |
| Bot / gate identity | In the MVP both are the one Factory App (AD-14). The names stay, so the post-MVP split changes no contract |

## Identifiers

| Name | Value |
| --- | --- |
| System | `celestia-factory` |
| Runner CLI | `celestia` (runs `uv run --no-project <runtime>/runner/cli.py`) |
| User skill | `factory` (`.claude/skills/factory/`, in the User's own Claude Code) |
| Role skills | `factory-po`, `factory-architect`, `factory-delivery-manager`, `factory-review-lead`, `factory-operations-director`, `factory-dev`, `factory-validator` |
| Agent fixed ids | `po`, `architect`, `delivery-manager`, `review-lead`, `operations-director`, `lab-<n>-dev`, `lab-<n>-validator` (AD-2). Schema pattern in [`06-data-modeling/_common.schema.json`](06-data-modeling/_common.schema.json) |
| Lab id | `lab-<n>`, `n` from 1, never reused in a project |
| Factory Story id | quick: `<spec-slug>.<id>`; project: `<epic>-<story>` (AD-6) |
| Work unit id | quick: `spec-<slug>`; project: `epic-<N>` |
| Record id | UUIDv7 string |
| Request id | client-chosen string, unique per writer; the idempotency key of a write (AD-5) |
| Outside-action key | `<kind>:<story-or-pr>:<sha-or-seq>` (AD-16) |
| Help id, Escalation id | Record id of the `help.opened` / `escalation.opened` record |
| Error code | `CF<NNN>`, grouped by hundreds ([`01-project-structure/error-codes.md`](01-project-structure/error-codes.md)) |
| Time | ISO-8601 UTC strings everywhere; day boundary for the budget is local midnight (AD-13) |
| Home | `~/.celestia/<repo>/` — `<repo>` is `<owner>-<name>` of the GitHub remote |
| Agent folder `<agent-dir>` | `.factory/agents/<id>/` for shared Agents; `.factory/labs/<lab-id>/agents/<id>/` for Lab Agents (`lab-<n>-dev`, `lab-<n>-validator`) (D25) |

## Endpoints

The Factory has no network server. These are its endpoints.

| Endpoint | Transport | Direction | Carries |
| --- | --- | --- | --- |
| Runner control socket | Unix socket `~/.celestia/<repo>/registry/runner.sock`, JSON-RPC 2.0, one JSON object per line | `celestia` CLI (User and Agents), hooks → runner | Runner methods (API list). Caller bound by the peer's process tree (AD-2) |
| Session inbox socket | `$CLAUDE_CODE_MESSAGING_SOCKET` of each session | runner → session | Doorbell line (AD-12 step 1) |
| File doorbell | `~/.celestia/<repo>/registry/doorbell/<fixed-id>.bell` | runner → session | Doorbell line (AD-12 step 2) |
| Meter files | `~/.celestia/<repo>/meter/<session_id>.json` | status-line script → runner | Status-line JSON (AD-13) |
| Blackboard | `~/.celestia/<repo>/gate/state/.factory/` on `factory/state` | runner → files | Records (catalog below) |
| GitHub | `gh` CLI with the App installation token in `GH_TOKEN` (one direct HTTPS call mints the token) | runner → GitHub | PRs, reviews, comments, issues, check runs, merges, Projects v2 |
| git remote | HTTPS with the App token | runner (also for `celestia push`) → GitHub | Branch pushes |

Every record uses the envelope in [`02-factory-records/_envelope.schema.json`](02-factory-records/_envelope.schema.json):
`id`, `time`, `agent`, `kind`, `request_id`, then the kind's fields (spine Conventions + AD-5 request id). A reader
ignores kinds it does not act on and fields it does not know.

## Record catalog

`kind` is the code. Path is relative to `.factory/`. Class: **log** = append-only JSONL; **snap** = file replaced
whole by its one owner, old version kept in `archive/` (AD-5).

| Kind | Path | Class | Writer | Written when |
| --- | --- | --- | --- | --- |
| `diary.journal`, `diary.decision`, `diary.lesson` | `<agent-dir>/diary/entries.jsonl` | log | owner, `celestia diary add` | The Agent records work, a decision with its reason, or a lesson |
| `memory.added`, `memory.retired` | `<agent-dir>/memory/entries.jsonl` | log | owner, `celestia memory add` / `_retire` | The Agent adds or retires a lasting note |
| `handover.written` | `<agent-dir>/handover/notes.jsonl` | log | owner, `celestia handover write` | Before an Epic restart, at the end of a Dev Agent Story session (FR-35, AD-1), or as a state checkpoint before a compaction (D23) |
| `session.started`, `session.ended` | `<agent-dir>/sessions.jsonl` | log | runner | A Claude Code session starts or resumes / ends (AD-1). See D11 |
| `inbox.item`, `inbox.acked` | `<agent-dir>/inbox.jsonl` | log | runner (for the sender's command, or its own notice) / runner, for the owner's `celestia inbox` | Work or a notice waits for the Agent / the Agent took it |
| `hold.draft-cleared` | `<agent-dir>/inbox.jsonl` | log | runner, for the User's `celestia hold <agent> --clear-draft` | The User cleared a stuck draft; the cleared line is kept (RD-2) |
| `turn.ended` | `<agent-dir>/turns.jsonl` | log | runner, for the owner's `celestia turn done`, or for the Stop contract after 8 blocks | A turn ended with nothing next (`none`, with the Agent's reason) or unsettled (`unsettled`) (AD-26) |
| `channel.created`, `channel.member-added`, `channel.message` | `channels/<name>.jsonl`; Lab channels in `labs/<lab-id>/channels/` (D24) | log | runner: for the sender's `celestia channel create` or `channel post`; for `dm-*`, from the `PostToolUse` hook; for the shared `general` header at start and a Lab's `general` header at Lab create, on its own | A Channel opens, gains a member, or carries a message (AD-3) |
| `help.opened`, `help.replied`, `help.moved-up` | `help/requests.jsonl` | log | requester; helper; runner or requester | A Help Request opens, gets an answer, a wait reply or a `cannot-help` reply, or moves up a step (FR-34) |
| `escalation.opened`, `escalation.answered`, `escalation.default-used`, `escalation.closed` | `escalations.jsonl` | log | DM, RL or OD; recording Agent; runner; opener, or OD for a runner Escalation | An Escalation opens on its PR or as an issue, the User answers, the deadline uses a safe default, or it closes (FR-17) |
| `decision.recorded` | `decisions.jsonl` | log | Agent that heard the User, `celestia decision record` | The User approved or answered in words (FR-18, AD-14) |
| `run.state-changed` | `runs/<story-id>/state.jsonl` | log | owner of the target state (AD-11) | A Story's run state changes (Status transitions) |
| `run.build-result` | `runs/<story-id>/state.jsonl` | log | runner | The runner read a Lab run result from the spec, `git status` and `HEAD` (AD-6) |
| `branch.pushed` | `pushes.jsonl` | log | runner, for the caller's `celestia push` | An Agent pushed its own branch; the head SHA is in the record (AD-8, AD-26) |
| `holdout.result` | `runs/<story-id>/holdouts.jsonl`; `grades/staging-holdouts.jsonl` for `staging` runs (AD-20) | log | App Validator, `celestia holdout result` | One scenario ran, or one acceptance criterion was proven, on one SHA: `{scenario_id or criterion, sha, result}`, result `pass` or `fail` (AD-10) |
| `cost.reading`, `cost.summary` | `runs/<story-id>/cost.jsonl` | log | runner | A run state changed (reading) / the Story merged (summary) (AD-13) |
| `grade.pr` | `runs/<story-id>/grades.jsonl` | log | runner | A PR SHA got its PR Grade (FR-33) |
| `grade.readiness` | `grades/readiness.jsonl` | log | runner | `staging` was graded after a merge (FR-32) |
| `review.verdict` | `reviews/<pr>/<sha>.json` | snap, written once | Review Lead, `celestia review verdict` | The reviewer finished one PR SHA (AD-21) |
| `blueprint.review` | `blueprint-reviews/<pr>/<sha>.json` | snap, written once | Operations Director, `celestia blueprint review` | One PR SHA that changes a Blueprint file was compared with the User's direction (AD-16, D34) |
| `request.submitted`, `request.done`, `request.refused` | `requests.jsonl` | log | runner | The DM asked the runner for a privileged action, and its outcome (AD-16) |
| `lab.created`, `lab.destroyed` | `labs.jsonl` | log | runner, on the DM's `lab-create` / `lab-destroy` request | A Lab slot opens with its generated names, or closes (FR-37) |
| `wiki.proposed`, `wiki.proposal-closed` | `wiki-proposals/index.jsonl` (+ `wiki-proposals/<id>.md`) | log | any Agent / Librarian | A Wiki Proposal is filed / the Librarian merged or declined it (FR-22) |
| `health.digest` | `health.jsonl` | log | runner | The 15-minute health script ran (FR-27) |
| `obligation.overdue` | `obligations.jsonl` | log | runner, the obligation sweep | An obligation passed its deadline and the runner rang its owner again, raised a health problem, or opened an Escalation (AD-26) |
| `guard.alert` | `alerts.jsonl` | log | runner, from a hook report | A hook denied a holdout read, a Protected write, or a bad session (AD-9, AD-10) |
| `runner.sleep` | `runner/sleeps.jsonl` | log | runner | The runner saw a wall-clock gap over 60 s (AD-12) |
| — | `contacts.json` | snap | runner (seed at `start`); DM, `celestia contacts set` | A court starts with contacts; contacts change (AD-3) |
| — | `control.json` | snap | runner | Pause, resume, `hold` flags (AD-1) |
| — | `budget.json` | snap | runner | Every meter pass (AD-13) |
| — | `worktrees.json` | snap | runner | Worktree create, park, remove, and every loop (AD-8) |
| — | `github-watch.json` | snap | runner | Every loop: cursor of the GitHub watch (D21) |
| — | `change-issues.json` | snap | runner | After each `merge-proposal`, when the User merged a Blueprint Change PR, and on the loop: the open `Blueprint Changed` issues and their rows (D32) |
| — | `board.json` | snap | runner | Board sync: Story id → board item id, field ids and field option ids (D15) |
| — | `wiki/**`, `labs/<lab-id>/wiki/**` | snap (pages), log (`log.md`) | Librarian (Factory Wiki); that Lab's Agents and the DM (Lab Wiki, shared) | Wiki pages change (FR-22) |
| — | `factory_wiki_path` on `staging` (default `docs/wiki/`), outside `.factory/` | copy | runner, by Wiki publish PR | Daily before the Operations Director run, when `.factory/wiki/` changed; at most one publish PR per local day, and no publish for a Retro PR (D17, AD-4) |

## API list

Agents call the Factory with the `celestia` CLI in `Bash` (D20). Each Agent command is one JSON-RPC method on the
runner socket: `celestia <words>` ↔ `agent.<words joined by dots>`. Input is a JSON object on stdin, or flags (with any flag, stdin is not read); output
is the response object on stdout.

| Group | Agent commands (method) |
| --- | --- |
| memory | `celestia diary add`, `celestia memory add`, `celestia memory retire`, `celestia handover write`, `celestia final-save` |
| wiki | `celestia wiki propose`, `celestia wiki write`, `celestia wiki decline` (Factory Wiki: the Librarian writes and declines; Lab Wiki: that Lab's Agents and the DM) |
| talk | `celestia channel create`, `celestia channel add-member`, `celestia channel post`, `celestia inbox`, `celestia contacts set` (DM) |
| help and User | `celestia help-request open`, `celestia help-request reply`, `celestia help-request move-up`, `celestia escalation open`, `celestia decision record` |
| story | `celestia run set`, `celestia holdout result` (App Validator), `celestia review verdict` (Review Lead), `celestia worktree list`, `celestia board status` (DM) |
| github | `celestia push`, `celestia pr open`, `celestia pr show`, `celestia pr close`, `celestia comment`, `celestia issue open` |
| runner | `celestia request <action>` (DM): `merge`, `grade`, `sync-staging`, `lab-create`, `lab-destroy`; (Operations Director): `merge-proposal`; `celestia blueprint review` (Operations Director) |
| read | `celestia records tail`, `celestia records search`, `celestia records show`, `celestia session-log` (Operations Director) |

| Group | Names |
| --- | --- |
| Runner socket — control | `control.status`, `control.start`, `control.pause`, `control.resume`, `control.stop`, `control.hold`, `control.auth`, `control.login` |
| Runner socket — Agent commands | `agent.*`, one per command above (33) |
| Runner socket — hooks | `hook.session-start`, `hook.message-sent`, `hook.alert`, `hook.stop`, `hook.pre-compact`, `hook.stop-failure` |
| User CLI | `celestia install-check`, `celestia start`, `celestia open`, `celestia status`, `celestia pause`, `celestia resume`, `celestia stop`, `celestia hold`, `celestia smoke-test`, `celestia auth`, `celestia login [--code <code> \| --clipboard] [--cancel]` |
| User skill | `factory start <blueprint path>`, `factory open`, `factory status`, `factory pause`, `factory resume`, `factory stop`, `factory hold <agent>` |
| Hooks (Claude Code → hook script) | `SessionStart`, `PreToolUse`, `PostToolUse`, `Stop`, `PreCompact`, `StopFailure`, `FileChanged`, `CwdChanged` |

## Status transitions

### Story run state

States: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged`. Only the writer named
in each row writes the target state (AD-11). Every row writes one `run.state-changed` record.

| From | To | Trigger | Writer |
| --- | --- | --- | --- |
| — | `claimed` | DM picks the next ready Story, after `can_claim` answers yes in this order: the Story is in `factory-plan.yaml` (`CF411`); its work unit has `approved_by`, every `depends_on` Story is `done`, no running Story has overlapping `touches`, and no other Lab holds it (each `CF413`); the Story has spent fewer than 3 Lab loops, its Review Cycle count is under 5 or a `rescue` Escalation the User answered covers it, and the Lab holds fewer than 2 other parked Stories (each `CF413`); no Epic restart ask is pending for another work unit (`CF413`); the Factory is not paused (`CF410`); budget and plan limits are under 90 % (`CF408`, `CF409`) | DM |
| `claimed` | `building` | The new Dev Agent session boots on the Story; or the runner, when a live Dev session pushed a new head without the move (R21) | Dev Agent, runner |
| `building` | `validating` | The runner's `run.build-result` says `in-review`; the App Validator starts on that SHA | App Validator |
| `building` | `parked` | `run.build-result` says `blocked` and the gap needs the User, or the Story is paused | DM |
| `building` | `claimed` | `run.build-result` says `blocked`; the DM replanned and re-dispatches (counts as a Lab loop) | DM |
| `validating` | `reviewing` | CI green and every acceptance criterion and Holdout Scenario passed on that SHA; the reviewer starts | Review Lead |
| `validating` | `claimed` | A validation failed; the DM re-dispatches (counts as a Lab loop; 3 loops → replan once → rescue, FR-8) | DM |
| `reviewing` | `grading` | Verdict `approve` and every finding settled; the DM's `grade` request runs | runner |
| `reviewing` | `claimed` | Verdict `send-back`; the DM sends the fix list (one Review Cycle) | DM |
| `grading` | `merging` | Grade Gold or Silver, with a Decision Record at that SHA when that grade waits for the User (`gold_approver`, `silver_approver`); the DM's `merge` request runs | runner |
| `grading` | `claimed` | Grade Bronze (one Review Cycle) | DM |
| `grading` | `parked` | The grade waits for the User's approval | DM |
| `parked` | `claimed` | The User answered, or the gap closed; the DM re-dispatches | DM |
| `parked` | `merging` | The User approved the graded SHA, or a changed key needs no approval any more; the DM's `merge` request runs | runner |
| `merging` | `merged` | Squash merge to `staging` succeeded | runner |
| `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked` | `merged` | A `kind: setup` Story only: the User merged its Setup PR to `main`, and the `main` → `staging` sync wrote its status-only `done` (AD-7, R14) | runner |
| `merging` | `claimed` | Merge refused `stale-base`; the Lab rebases (no Review Cycle) | DM |
| `merging` | `claimed` | Merge refused for any other reason (`CF401`); the runner writes the move as the refused request's last step, so the Story never sits at `merging` | runner |
| `claimed`, `building`, `validating`, `reviewing` | `parked` | An Escalation on this Story is open | DM |
| `claimed` | `parked` | The dispatch after the claim was refused because a live session holds the Lab; the park names the holder, and the DM re-claims when the holder's session ends (D31) | runner |

5 Review Cycles without approval → rescue Escalation (FR-11). Diagram: [`06-data-modeling/run-states.puml`](06-data-modeling/run-states.puml).

### Help Request

| From | To | Trigger | Writer |
| --- | --- | --- | --- |
| — | `open` | `celestia help-request open` at a step (`lab`, `delivery-manager`, `higher`) | requester |
| `open` | `open` | A helper replies "working on it, N min": the step clock waits N minutes | helper |
| `open` | `answered` | A helper answers | helper |
| `open` | `moved-up` | 5 minutes with no reply, the wait ran out, or the helper says it cannot help. A new `open` request at the next step links back with `parent_id` | runner (clock) or requester |

From step `higher`, moving up means the DM opens an Escalation. The DM, Review Lead and Operations Director may open an
Escalation at once (FR-16).

### Escalation

| From | To | Trigger | Writer |
| --- | --- | --- | --- |
| — | `open` | `celestia escalation open` posts the question: a comment on the PR it names, else a GitHub issue (FR-17 fields, deadline 24 h by default) | DM, RL or OD |
| `open` | `answered` | The User answered; the Agent that saw it wrote a Decision Record | recording Agent |
| `open` | `default-used` | Deadline passed (sleep skipped) and `default_safe: true` | runner |
| `answered`, `default-used` | `closed` | The opener acted on the answer and closed it, with its issue when it has one (a PR stays open); for an Escalation the runner opened, the Operations Director acted on the answer and closed it. The runner closes one whose PR merged or closed, or whose approval question a new grade replaced or a changed `gold_approver` or `silver_approver` made needless | opener; OD for a runner Escalation; runner |

## Decision register

Upstream decisions live in the spine (AD-n). This register holds only the decisions made for this package.

| # | Decision | Decided by | Lives in |
| --- | --- | --- | --- |
| D1 | Level Medium; package inside the architecture folder; adapted folder set above | User, 2026-10-30 | this file |
| D2 | One runner control socket (JSON-RPC 2.0 over a Unix socket) carries every call into the runner: User CLI, Agent commands, hook reports | agent default | `03-ingress-api/` |
| D3 | Reads go through three generic commands (`celestia records tail`, `celestia records search`, `celestia records show`) with a `record` argument, not one command per record | agent default | `03-ingress-api/` |
| D4 | `celestia escalation open` is its own command, so the FR-17 fields are schema-checked and the runner gets the deadline | agent default | `03-ingress-api/` |
| D5 | `celestia review verdict` writes the verdict file and posts the GitHub review (one inline comment per finding) in one call, keyed by PR + SHA | agent default | `03-ingress-api/` |
| D6 | Record envelope = spine Conventions + `request_id` (AD-5 idempotency) | agent default | `02-factory-records/` |
| D7 | Error codes `CF<NNN>`, grouped by hundreds | agent default | `01-project-structure/error-codes.md` |
| D8 | A Help Request is one record per step; moving up closes the step (`moved-up`) and opens the next with `parent_id` | agent default | Status transitions |
| D9 | Hooks never write `.factory/`. They report to the runner socket; the runner writes `channel.message` (`dm-*`), `guard.alert` and `run.build-result` | agent default | `05-claude-code-integration/` |
| D10 | Each Agent has an inbox log. Doorbells carry no work; `celestia inbox` returns the unacked `inbox.item` records | agent default | `02-factory-records/` |
| D11 | `sessions.jsonl` holds two kinds, `session.started` (also on resume, with `resumed: true`) and `session.ended`; the one-line-per-session view is derived. Spine AD-1 wording is corrected at close | User, 2026-10-30 | `02-factory-records/`, spine AD-1 |
| D12 | Agents do not call GitHub themselves. The runner reads GitHub with `gh` and the installation token in `GH_TOKEN`, and delivers what an Agent needs as an `inbox.item`; `secrets/` stays denied to every Role but the App Validator. A `PreToolUse` tripwire still denies `gh` write subcommands; writes go through `celestia` commands | User, 2026-10-30, amended 2026-11-05 | `04-egress-api/`, `05-claude-code-integration/` |
| D13 | When the runner socket is down, deny hooks still decide locally and fail closed; report-only hooks append to `~/.celestia/<repo>/spool/hooks.jsonl`, which the runner drains on start | User, 2026-10-30 | `05-claude-code-integration/` |
| D14 | The DM generates Lab names and passes them in `celestia request lab-create`; the runner writes `lab.created` with them. The DM stays the only author of names (AD-11) | User, 2026-10-30 | `03-ingress-api/` |
| D15 | `celestia board status` is executed by the runner, like every board write, so the board has one writer with the App token or the PAT (AD-14, R68) | agent default | `01-project-structure/modules.md` |
| D16 | Runner cadences: tick 5 s (status, meter, wakes, inbox re-wake), loop 60 s (clocks, guards, `factory/state` commit), final-save timeout 180 s | agent default `[ASSUMPTION]` | `01-project-structure/configuration.md` |
| D17 | The Factory Wiki is published from `.factory/wiki/` to `staging` at `factory_wiki_path` (default `docs/wiki/`) by a runner Wiki publish PR, so it reaches `main` with each Release. Lab Wikis stay on `factory/state`. A `staging` move that touches only the wiki path is not `stale-base` | User, 2026-10-30 | spine AD-4, AD-9, AD-11, AD-16, AD-22, AD-23 |
| D18 | The Factory code follows the team Clean Architecture + Modular guide (`clean-architecture-nestjs.md`) 1:1 in Python 3.14: `modules/<module>/` with one controller, use cases, commands, events, request/response/presenter models; `shared/domain/` with entities, value objects, rules, enums, repository and API interfaces; implementations in `shared/files/` and `shared/api/impl/`; one app per process in `apps/`. Not hexagonal ports and adapters | User, 2026-10-30 | `01-project-structure/` |
| D19 | Each Role skill documents only the commands its Role may call (22–28 of 31); the runner refuses any other with `CF201`. | User, 2026-10-30 | `03-ingress-api/agent-commands.md` |
| D20 | Agents call the Factory with the `celestia` CLI in `Bash`, not an MCP server. The CLI is a thin client of the runner socket; the runner executes every Agent command and binds the caller by the socket peer's process tree (its registered `claude` ancestor). No broker process; the runner is the only writer of `.factory/` | User, 2026-10-30 | spine AD-2, AD-5, AD-14, AD-17; `03-ingress-api/` |
| D21 | The runner polls GitHub every loop for what the User writes (no webhook reaches the Mac): comments on open Escalations and on open Plan PRs, reviews and comments on PRs that wait for the User's approval and on PRs that hold an open Escalation, and new User issues. Each becomes an `inbox.item` (`user-reply` to the Escalation's opener or the PO for a Plan PR, `user-review` to the DM for a PR that waits for approval, `user-issue` to the DM); the cursor is `github-watch.json` | agent default | `04-egress-api/github.md`, `01-project-structure/modules.md` |
| D22 | The runner calls GitHub through the `gh` CLI (high-level commands, `gh api` for reviews with inline comments and check runs), with the installation token in `GH_TOKEN` and its own `GH_CONFIG_DIR`. Only the token mint and the App identity lookup (`GET /app`, `GET /users/<slug>[bot]`, once per runner process, for the commit author) are direct HTTPS calls, because `gh` cannot sign the App JWT | User, 2026-10-30 | `04-egress-api/github.md`, spine AD-14 |
| D23 | Active compaction: the runner starts every planned compaction at an idle safe point, per Role settings, after the Agent wrote a state checkpoint (`celestia handover write --scope checkpoint`). After the compaction the runner sends a restore message: read the checkpoint and the recent Diary, then continue. A busy session past `late_checkpoint_at` gets a "checkpoint due" note after each tool call. Claude Code's auto and idle compaction stay on as the backstop | User, 2026-10-30 | spine AD-1; `01-project-structure/modules.md`; `05-claude-code-integration/compaction.md` |
| D24 | Each Lab has one folder, `.factory/labs/<lab-id>/`, holding its channels (`channels/`: every Lab member, plus the Delivery Manager as an extra member where the Lab needs one; a `lab-<n>-` name prefix is dropped from the file name) and its Lab Wiki (`wiki/`). Factory channels stay in `.factory/channels/`. A Lab folder is kept after the Lab closes. Channel names and commands do not change | User, 2026-10-30 | spine Conventions; `06-data-modeling/README.md` |
| D25 | A Lab Agent's folder (Diary, Memory, Handover Notes, inbox, sessions) lives in its Lab's folder, `.factory/labs/<lab-id>/agents/<agent-id>/`; shared Agents keep `.factory/agents/<agent-id>/`. Paths write it as `<agent-dir>` | User, 2026-10-30 | canon Identifiers; `06-data-modeling/README.md` |
| D26 | `celestia start` opens the Factory view itself: after the tmux session is up, it tells iTerm2 (AppleScript) to open a window running `tmux -L celestia -CC attach -d -t factory` through a login shell, which gives the control client the tty that a bare AppleScript `command` lacks. The session holds two windows, which iTerm2 shows as two tabs when `OpenTmuxWindowsIn` is `2` ("Open tmux windows as tabs in the attaching window"; on 3.6.10, "When attaching, restore windows as: Tabs in the attaching window") and `AutoHideTmuxClientSession` is on ("Automatically bury the tmux client session after connecting"): `Factory`, one pane per shared Agent, and `Labs`, one pane per Lab Agent. With that pair not set, the view may show more than one window or an extra tab; the CLI then prints both settings and the attach command, still opens the view, and exits 0. An empty `Labs` tab holds one placeholder pane that says so, and the first Lab Agent replaces it. A view already attached is left alone, so `celestia open` adds no second window. `celestia open` (skill: `factory open`) reopens it. Setting `open_iterm_on_start`, default true. Without iTerm2 the CLI prints the attach command | User, 2026-10-30, revised 2026-11-10 | spine AD-1; `03-ingress-api/user-control.md`; `04-egress-api/macos-host.md`; `04-egress-api/tmux.md` |
| D27 | Smarter idle compaction: the runner's idle trigger needs at least `active_compact_idle_min_tokens` tokens (Profile key, default 100K, was a fixed 200K) and new activity since the session's last compaction. Activity = the meter's `cost.total_cost_usd` above `quiet_baseline_cost_usd`, saved when the session first goes idle after its restore. The `active_compact_at` trigger is unchanged | User, 2026-10-30 | spine AD-1; `05-claude-code-integration/compaction.md`; `06-data-modeling/profile.schema.json` |
| D28 | Stack presets: the installer asks for the product's stack (`node`, `python`, `go`, `other`). The preset sets the stack settings: `app_start_command`, `test_command` and the `quality.toml` check commands. `other` leaves them `""` (not set). A not-set stack setting never refuses the start: the PO Agent plans a `kind: setup` Story that reads the repo and sets them, and its PR targets `main`, so the User merges it. Until then CI reports a not-set check as failed "not set". User and account settings keep no preset and still refuse the start with `CF604`. A re-install replaces Factory-owned folders and never touches `config/`; it refuses with `CF615` when that would delete a change the product made to a Factory file, unless `--force` is given | User, 2026-10-31; the `CF615` check 2026-12-24 | `01-project-structure/configuration.md`; `06-data-modeling/quality.schema.json`, `factory-config.schema.json`; epics Stories 1.2, 1.3, 1.7, 3.4, 5.1 |
| D29 | The Quality Contract's check-run names are the interface between CI and the PR Grade: `factory-quality` is the gate, `factory-quality/<check>` one per check, `factory-quality/contract` the contract check, `factory-quality/tests` the tests, and `quality-weakened` the carrier that holds every weakening finding. Every Factory check run carries `external_id: factory-quality:<sha>`, which is how the runner tells its own run from another workflow's run of the same name | agent default | `04-egress-api/github.md`; `workflows/factory-quality.yml`; `01-project-structure/configuration.md` |
| D30 | No silent stop (AD-26): Agents choose the next step; every Agent turn ends with an outcome (a `celestia` write, a `SendMessage`, or `celestia turn done --reason`), checked by the `Stop` hook's `hook.turn-check` for every Role; every open piece of work is an obligation with an owner and a deadline, derived from the records, and the runner's sweep rings the owner again, then raises a health problem, then opens an Escalation; every launch passes `--disallowedTools AskUserQuestion` | agent default | `09-story-pipeline/obligations.md`, `05-claude-code-integration/hooks.md`, `04-egress-api/claude-cli.md` |
| D31 | Journey findings J1-J7 and N1-N7 (`sprint-change-proposal-2026-12-08-journey-findings.md`, decisions D1-D9): the `claimed` row has a time deadline `claim_wait_min`; a claim whose dispatch a live session refused is parked by the runner, naming the holder; `run.build-result` carries the proved `pr`; a `SendMessage` `to` falls back from display name to `agent_id`, `session_id`, then a unique prefix; the runner restarts a session in `blocked-session` or `deaf-session` after `blocked_session_restart_min`, inside AD-1's limits, and opens one Escalation per owner only when the limit is reached; a `main` -> `staging` conflict on Ticket Tree paths only keeps `staging`'s side; a `PermissionRequest` hook answers every permission prompt from the Factory guard, so no prompt reaches a pane; a lost Claude login pauses waking and dispatch and asks the User once to run `celestia login`; a missing plan is a PO obligation (`plan_wait_min`); every Role's `env` sets `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1` | User, 2026-12-08 | `09-story-pipeline/obligations.md`, `05-claude-code-integration/hooks.md`, `04-egress-api/git.md`, `01-project-structure/configuration.md`, `01-project-structure/shared-domain.md`, `02-factory-records/P_BUILD_RESULT.schema.json`, `P_HEALTH.schema.json` |
| D32 | The Operations Director changes the Factory and merges design changes (User, 2026-12-24): with `director_merges_proposals = true` the runner merges a Proposal, or a design-only Blueprint Change, that touches no User-only path, after the Review Lead verdict and the start check. One issue per day, `Blueprint Changed — <date>`, lists every such merge for the User. A runtime that does not complete a loop is replaced by the last good one, and two deploys are at least 60 min apart | User | AD-1, AD-9, AD-16, AD-21, AD-23; `04-egress-api/github.md`, `04-egress-api/macos-host.md`, `01-project-structure/modules.md` |
| D33 | Agents finish their own PRs (User, 2026-12-25, `.ai-aftifacts/specs/spec-agents-finish-prs/`): the Agent that opened a PR closes it with `celestia pr close`; the User is assigned or mentioned only with a question, and the assignment ends with the answer. The Agent that owns a PR answers each review comment, and the Review Lead settles it with `celestia comment` `resolves`; an open one stops an `approve`, a grade and every merge (`CF415`). GitHub holds the state, so no record of a thread exists. The User sets for each grade who approves a Story merge: `gold_approver`, `silver_approver` | User | `04-egress-api/github.md`, `01-project-structure/configuration.md`, `01-project-structure/modules.md`, `03-ingress-api/rpc/agent.pr.close.md` |
| D34 | The User sets how much they approve (User, 2026-12-30): a Blueprint Change PR gets a PR Grade from what it changes, and `gold_approver`, `silver_approver` and `bronze_approver` say who merges each grade; a failed check always stops the merge. The Operations Director reviews each Blueprint change with `celestia blueprint review`, and its summary and diagram go on the PR and into the day's `Blueprint Changed` issue. `director_merges_proposals` covers Proposals only, is `true` by default, and only the budget, settings, permissions and workflows stay with the User. Every Role may research with `bmad-deep-recon`. Work of the same kind shares one PR: Wiki and Proposal per day, Plan per work unit, Blueprint Change per author Role and grade; `celestia request refresh-refs` renews section hashes with no PR. It replaces the design-only rule of D32 and the two-key rule of D33 | User | AD-4, AD-6, AD-9, AD-16, AD-19, AD-21, AD-22, AD-23; `04-egress-api/github.md`, `01-project-structure/configuration.md`, `01-project-structure/modules.md`, `01-project-structure/shared-domain.md` |

## Open items

Upstream open research (R67, R68, R69, R76, R77, R78, R79, R81, R82) stays in [`../research-backlog.md`](../research-backlog.md).

| # | Question | Owner | Current assumption |
| --- | --- | --- | --- |
| DQ-1 | Check-run names may hold only letters, digits, `-` and `_` (GitHub docs via Context7); the spine's merge gate is `factory/graded` | User | `[ASSUMPTION]` Rename to `factory-graded` if the R74 scratch test refuses the slash ([`04-egress-api/README.md`](04-egress-api/README.md)) |
| DQ-2 | Pre-trust key name in the Factory Claude config | agent | `[ASSUMPTION]` `projects["<cwd>"].hasTrustDialogAccepted`; checked by the smoke test |
| DQ-3 | Input field names Claude Code 2.1.308 sends to `StopFailure` (the failure kind) and `FileChanged` (the changed path) | agent | Settled 2026-12-08, 2.1.308: `error` (`authentication_failed`, `server_error`) and `last_assistant_message`; `file_path` and `event`; `PermissionRequest` also carries `tool_name`, `tool_input`, `permission_mode`, `permission_suggestions` ([`05-claude-code-integration/hooks.md`](05-claude-code-integration/hooks.md)) |

## PRD corrections

Places where this package (and the spine) now say something different from the PRD. Each waits for the PRD owner
(the User) to accept; the spine wins until then.

| # | PRD text | Now | Source |
| --- | --- | --- | --- |
| P1 | FR-19: "Channel files are written only through the Factory's channel scripts … Claude Code hooks check every write" | Agents write Channels with `celestia channel` commands; the runner is the only writer and checks membership and append-only itself. Hooks only report `SendMessage` | D20 |
| P2 | FR-37: "The Delivery Manager records each generated name next to the Lab's fixed id in `.factory/`" | The DM generates the names and passes them in `celestia request lab-create`; the runner records `lab.created` | D14 |
| P3 | FR-6: "The Delivery Manager updates a Story's board status … through a status script" | Through `celestia board status`; the runner makes the board write | D15, D20 |
| P4 | FR-22 and FR-36 (Lab Wikis shared) | Unchanged in the PRD; the spine (AD-11) and this package now match it: that Lab's Agents and the DM write the Lab Wiki | T5 |
| P5 | (new, no PRD text) The runner polls GitHub for the User's answers and issues; active compaction with a checkpoint; the iTerm2 view opens on start; one folder per Lab; idle compaction only after new activity, from 100K tokens | D21, D23, D24, D25, D26, D27 | — |
| P6 | FR-36: "Before any Agent session ends — a restart at an Epic boundary (FR-35), a pause (FR-2), the end of a Story run, or the end of a daily run — the Agent saves what it learned one last time" | A pause stops no process, so it asks for no final save. The ends that stop a session keep it: `epic-restart`, `story-end`, `runtime-update` and `stop` | AD-1 |

