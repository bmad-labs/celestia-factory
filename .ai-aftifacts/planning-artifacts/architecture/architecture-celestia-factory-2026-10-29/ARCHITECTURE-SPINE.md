---
name: 'Celestia Factory'
type: architecture-spine
purpose: build-substrate
altitude: feature
paradigm: 'supervised actors on a shared blackboard'
scope: 'Celestia Factory v1: runner, Agent sessions, messaging, .factory/ state, clones and worktrees, guards (hooks, sandbox, GitHub rulesets), GitHub flow, BMAD-METHOD v6 integration, install and operations'
status: final
created: '2026-10-29'
updated: '2026-10-30'
binds: [FR-1, FR-2, FR-3, FR-4, FR-5, FR-6, FR-7, FR-8, FR-9, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, FR-16, FR-17, FR-18, FR-19, FR-20, FR-21, FR-22, FR-23, FR-24, FR-25, FR-26, FR-27, FR-28, FR-29, FR-30, FR-31, FR-32, FR-33, FR-34, FR-35, FR-36, FR-37, FR-38, NFR-1, NFR-2, NFR-3, NFR-4, NFR-5, NFR-6]
sources:
  - .ai-aftifacts/planning-artifacts/prds/prd-celestia-factory-2026-10-29/prd.md
  - .ai-aftifacts/planning-artifacts/prds/prd-celestia-factory-2026-10-29/addendum.md
  - .ai-aftifacts/planning-artifacts/intent/ai-software-factory/intent.md
  - .ai-aftifacts/planning-artifacts/intent/ai-software-factory/confirm-tech.md
  - research/runner-tradeoffs.md
  - reviews/
companions:
  - research-backlog.md
---

# Architecture Spine — Celestia Factory

## Design Paradigm

**Supervised actors on a shared blackboard.**

- **Actors** — one always-on, named Claude Code session per Agent. Mailbox = Claude Code cross-session `SendMessage`. Actors share nothing except the blackboard and messages.
- **Blackboard** — the only shared state: `.factory/` (branch `factory/state`), the Ticket Tree (branch `staging`), and GitHub (issues, PRs, Progress Board).
- **Broker** — one Factory MCP server per session, launched by the runner with the Agent's identity bound at launch. It is the only path from an actor to the blackboard, to GitHub writes, and to privileged requests.
- **Process supervisor** — the runner: a Python process that starts, watches, restarts and times the actors in tmux, meters cost, and executes every privileged action. It spends no tokens, makes no product decisions and never runs product code.
- **Guards** — three walls, each enough alone for its scope: Claude Code hooks (intent rules), the Claude Code OS sandbox (file, network and process reach), GitHub rulesets (what any identity can push or merge).

| Layer | Source (Protected, on `main`) | Runs from |
| --- | --- | --- |
| Process supervisor: runner, clocks, meter, privileged actions | `.factory-runtime/runner/` | locked deploy `~/.celestia/<repo>/runtime/<sha>/`, outside the sandbox |
| Broker: Factory MCP server (helper tools) | `.factory-runtime/broker/` | locked deploy, one process per session, outside the sandbox |
| Guards: hooks, settings, sandbox profiles | `.factory-runtime/hooks/`, `settings/`, `sandbox/` | locked deploy |
| Actor behavior: Role skills | `.claude/skills/factory-*/` | each worktree's project skills (read-only to Agents) |
| Configuration: Profiles, Term Sets, User settings, Quality Contract | `.factory-runtime/config/` | locked deploy |
| Blackboard data | — | `~/.celestia/<repo>/gate/state/.factory/` on `factory/state` |

## Invariants & Rules

![Celestia Factory — allowed dependencies](diagrams/dependency-rules.svg)

<details>
<summary>Mermaid source</summary>

```mermaid
flowchart TD
  User([User]) -->|User login: approve, merge, answer| GH[GitHub]
  Runner[Runner] -->|start, restart, clock, wake| Actors[Agent sessions]
  Runner -->|launch, bind id| Broker[Factory MCP broker per session]
  Actors -->|SendMessage| Actors
  Actors -->|helper tools| Broker
  Broker -->|locked writes| BB[(.factory/ on factory/state)]
  Broker -->|bot identity: PRs, comments, issues| GH
  Broker -->|privileged request| Runner
  Runner -->|gate identity: merge, done, status, factory/state push| GH
  CI[CI on GitHub] -->|Quality Contract + tests, by SHA| GH
  Guards[Hooks + sandbox] -.->|allow or block every tool call| Actors
  GH -->|ruleset-gated merge| Staging[(staging: code + Ticket Tree)]
  Main[(main)] -->|sync at start + after Blueprint / Proposal merge| Staging
  Staging -.->|Release merge, AD-24, opt-in| Main
```

</details>

Arrows are the only allowed dependencies. Actors reach the blackboard, GitHub writes and the runner only through their broker. No identity an Agent can reach writes `main`. The runner never executes product code.

### AD-1 — One always-on session per Agent, in tmux, under the runner [ADOPTED]

- **Binds:** FR-2, FR-3, FR-35, FR-36, T1
- **Prevents:** Roles sharing a session; sessions started outside the runner; two processes resuming one session; lost work at shutdown.
- **Rule:**
  - The runner starts every Agent as an interactive `claude` session in its own tmux window, shown in iTerm2 via `tmux -CC`. All Agent sessions share one Factory Claude config folder, `CLAUDE_CONFIG_DIR=~/.celestia/<repo>/claude/`, separate from the User's own `~/.claude`, so cross-session `SendMessage` finds every Agent (R60) [ADOPTED]. Every session has its own working directory (AD-8), so its transcripts land in its own `projects/<cwd-slug>/` folder.
  - Sessions keep their full history until auto-compaction; Agents never clear their context.
  - Sessions stay on until the Factory stops. Exceptions:
    - the Delivery Manager and the Review Lead restart at each Epic boundary with a Handover Note (FR-35);
    - Lab Agents stop when their Lab is destroyed;
    - every session restarts at its next safe point when the runner deploys a new runtime SHA.
  - The runner sets the session id before start. It restarts a dead session with `--resume <id>` and passes every launch flag again. It holds a lock per session id.
  - **Session tracking.** The runner appends one line per Claude Code session to `.factory/agents/<fixed-id>/sessions.jsonl`: `session_id`, `started`, `ended`, `end_reason` (`epic-restart`, `runtime-update`, `crash`, `lab-destroyed`, `stop`), `model`, `effort`, `autocompact_window`, `runtime_sha` and `transcript` path. A session's Profile never changes while it runs; a Profile change takes effect at the next restart. A resume keeps its line; a new session id adds a line.
  - Transcripts are kept for 30 days: every `--settings` file pins `cleanupPeriodDays: 30` [ADOPTED]. `sessions.jsonl` lines are kept forever, even after their transcript is gone (R51).
  - The runner runs under a launchd `KeepAlive` job. On start, it adopts live tmux windows whose `claude` pid matches the registry, and resumes the rest.
  - **Control contract.** The runner talks to a session only through its broker and a wake.
    - **Boot.** The first prompt names the Role skill. The read order is: Handover Note, Agent Memory, User Priorities, Blueprint terms.
    - **Pause.** The paused state is persisted in `.factory/control.json`. Paused sessions finish their current step and take no new work.
    - **Shutdown.** The runner sends `shutdown`. The Agent does its final save (FR-36) and calls `factory_final_save_done`. The runner stops the session after that call, or after a timeout. After a timeout, it logs a missed save.

### AD-2 — Identity is bound by the runner at launch [ADOPTED, amended]

- **Binds:** FR-9, FR-18, FR-19, NFR-2, T11
- **Prevents:** an Agent acting as another Agent through env vars, helper scripts or a resumed session.
- **Rule:**
  - The runner launches each session's broker with that session's fixed id and Role. Every broker tool acts as that id and accepts no identity argument.
  - Hooks resolve the actor from `session_id` and the runner registry (session id, `claude` pid, launch nonce). The registry is deny-read to every session. Session ids alone are not secret (AD-1 records them); the pid and nonce are.
  - `FACTORY_AGENT_ID` and `FACTORY_ROLE` exist for display and logging only. Nothing trusts them.
  - Fixed ids: `po`, `architect`, `delivery-manager`, `review-lead`, `operations-director`, `lab-<n>-dev`, `lab-<n>-validator`.

### AD-3 — Messages: SendMessage by display name, recorded by fixed id [ADOPTED, amended]

- **Binds:** FR-10, FR-15, FR-16, FR-19, FR-34, FR-37, T3
- **Prevents:** unrecorded agent talk; messages that skip the help ladder; messages lost to approval prompts; history broken by renamed Labs.
- **Rule:**
  - Agents talk 1:1 with `SendMessage`, addressed by the session's display name (`claude --name <display name>`). The runner refuses to start two sessions with one name.
  - `.factory/contacts.json` maps display names to fixed ids and lists whom each Agent may message. Only the Delivery Manager changes it, with `factory_contacts_set`.
  - A `PreToolUse` hook on `SendMessage` blocks recipients not in the sender's contacts. A `PostToolUse` hook records the delivered message through the broker, in Channel `dm-<id-a>-<id-b>`.
  - Group talk (`general`, `lab-<n>-general`, interviews) uses `factory_channel_post`. The broker records the message and delivers it to each member.
  - Discussion about one PR stays in that PR's GitHub threads (FR-10).
  - Every `--settings` file sets `crossSessionInbound: "accept"` and `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=0`.

### AD-4 — `.factory/` lives once, on branch `factory/state`, in the gate clone [ADOPTED, amended]

- **Binds:** FR-19, FR-21, FR-22, FR-36, NFR-4, T2
- **Prevents:** per-worktree copies of channels and diaries diverging; Agents moving the state ref; factory history reaching `main`.
- **Rule:**
  - The only copy of `.factory/` is the worktree `~/.celestia/<repo>/gate/state/` on `factory/state`. It is in the runner's own clone, which no session can write.
  - `factory/state` never merges into `staging` or `main`.
  - Nothing in `.factory/` is deleted. Oversize files roll into `.factory/archive/`.

### AD-5 — Blackboard writes go through broker tools; the runner is the only committer [ADOPTED, amended]

- **Binds:** FR-17, FR-19, FR-21, FR-22, FR-34, FR-35, FR-36, NFR-4
- **Prevents:** Agents hand-editing long files; forged records; racing writers; conflicting commits.
- **Rule:**
  - Agents write `.factory/` only through broker tools. Each call writes one entry under a file lock, stamped with the bound id, and never needs the Agent to read the whole file:
    - `factory_diary_add` (`journal`, `decision`, `lesson`)
    - `factory_memory_add`, `factory_memory_retire`
    - `factory_handover_write`
    - `factory_wiki_propose`, `factory_wiki_write` (Curator only)
    - `factory_help_open`, `factory_help_reply`, `factory_help_move_up`
    - `factory_channel_create`, `factory_channel_add_member`, `factory_channel_post`
    - `factory_holdout_result`, `factory_review_verdict`
    - `factory_run_set`, `factory_contacts_set`
    - `factory_worktree_list` (read-only; shared Agents)
    - `factory_decision_record` (AD-14)
  - Reads go through `factory_<record>_tail`, `_search` and `_show`.
  - `factory_session_log <fixed-id> [--session <id>] [--story <story-id>]` serves an Agent's Claude Code transcript, read-only. Only the Operations Director's broker serves it (AD-10).
    - `--story` returns only the slice of each session between that Story's run-state changes (AD-11), so a work review never loads a whole long-lived session.
    - The Operations Director digests a slice with a helper subagent first and reads raw turns only where the digest points.
  - Two record classes:
    - **Logs** (Diary, Channels, Help, runs history, results, verdicts) — append-only. Retiring a Memory entry appends a `retire` entry.
    - **Snapshots** (`contacts.json`, `budget.json`, `control.json`, Wiki pages) — replaced whole by their single owner. The broker keeps the old version in `archive/`.
  - Only the runner runs `git commit` and `git push` on `factory/state`, once per loop. It checks each diff against the broker's write journal and the class rules. A refused change is moved to `archive/rejected/` and logged, so later commits still go through.

### AD-6 — Ticket Tree: BMAD 6.12.4 quick and project flows, mixed per requirement, on `staging`, changed only by PR [ADOPTED, amended]

- **Binds:** FR-4, FR-5, FR-6, FR-26, FR-29, FR-30, FR-31
- **Prevents:** a Ticket Tree shape that no BMAD tool reads; two flows in one project fighting over order or ids; two copies of Story status; Labs racing on shared plan files; plan edits bypassing review; `done` written before merge; a plan change pulling the spec out from under a running build.
- **Rule:**
  - One project mixes both flows. The PO Agent picks the flow **per requirement**: quick flow for a small, self-contained requirement (one spec folder, a few Stories); project flow for a requirement that needs Epics. It records the choice and a one-line reason for each work unit in `factory-plan.yaml`. Each flow uses only BMAD's own files and paths, on `staging`:

| | Quick flow (`bmad-spec`) | Project flow (`bmad-create-epics-and-stories`, `bmad-sprint-planning`) |
| --- | --- | --- |
| Plan | `.ai-aftifacts/specs/spec-<slug>/SPEC.md`, `stories.yaml` (order, no status) | `.ai-aftifacts/planning-artifacts/epics.md` |
| Status | each story spec's frontmatter | each story spec's frontmatter, mirrored in `.ai-aftifacts/implementation-artifacts/sprint-status.yaml` |
| Story spec | `spec-<slug>/stories/<id>-<slug>.md` | `.ai-aftifacts/implementation-artifacts/spec-<epic>-<story>-<slug>.md` |
| Epic context | — | `.ai-aftifacts/implementation-artifacts/epic-<N>-context.md` |
| BMAD Story id | `stories.yaml` `id` | `<epic>-<story>` (e.g. `3-2`) |
| Factory Story id | `<spec-slug>.<id>` | `<epic>-<story>` |
| Dev Agent dispatch | `bmad-build-auto` folder + id | `bmad-build-auto` epic story |

  - BMAD files keep BMAD's format. One Factory index for the whole project, `.ai-aftifacts/implementation-artifacts/factory-plan.yaml`, lists:
    - every **work unit** — a project-flow Epic or a quick-flow spec folder — with its `flow`, its BMAD path and the reason for the flow;
    - every Story across both flows, in one global build order, by Factory Story id, with `depends_on` (Factory Story ids, across flows), `touches` (path globs), `blueprint_refs` (AD-19) and `kind` (`feature`, `fix`, `setup`).
  - A work unit is the Factory's "Epic" in both flows: it gets the User's approval as a new Epic (FR-5), a retrospective, and the Delivery Manager and Review Lead restart at its end (FR-35). Units run one after another in `factory-plan.yaml` order; only look-ahead (AD-20) overlaps them (R58).
  - The Ticket Tree changes only through two kinds of PR:
    - **Story PR** — carries only that Story's own spec file. A Lab run ends at `in-review` or `blocked`. A `_bmad/custom/` override stops `bmad-build-auto` from writing `done` (R39). A Story PR never touches `sprint-status.yaml`, `epics.md`, epic context or `factory-plan.yaml`.
    - **Plan PR** from the PO Agent — Ticket Tree files only. In the project flow, it also carries `sprint-status.yaml` (from `bmad-sprint-planning`) and each new Epic's compiled `epic-<N>-context.md`, so Labs never build it themselves (R56). The first split and each new Epic need a User Decision Record (FR-5). In-Epic changes merge after Review Lead review. A Plan PR that changes the spec of a claimed Story is Bronze until the Delivery Manager parks that Story.
  - `done` is written by the merge action (AD-16): one commit on top of the graded SHA that changes only status lines. These are the story spec `status: done` and, in the project flow, that Story's line in `sprint-status.yaml` (and its Epic's line when it is the Epic's last Story).
  - Live states (`claimed`, `building`, and so on) stay in `.factory/runs/`. `sprint-status.yaml` holds only plan states and `done`.

### AD-7 — Branch topology, enforced by GitHub rulesets [ADOPTED, amended]

- **Binds:** FR-12, FR-26, FR-29, NFR-2
- **Prevents:** Agents writing `main`; merges that skip grading; Labs building on a stale Blueprint.
- **Rule:**
  - Branches: `main`, `staging`, `factory/state`, `story/<id>-<slug>`, `plan/<slug>`, `blueprint/<slug>`, `proposal/<slug>`.
  - Rulesets:
    - `main` — only the User may merge; the gate identity may also merge `staging` into `main` when `allow_main_merge` is on (AD-24).
    - `staging` — merges only by the gate identity, after its required status check.
    - `factory/state` — only the gate identity may push; no force-push.
    - `story/*` — the bot and the gate may push.
    - `plan/*`, `blueprint/*`, `proposal/*` — the bot may push.
  - Blueprint Change PRs and Proposal PRs target `main`; only the User merges them.
  - The runner merges `main` into `staging` at start, and after any merged Blueprint Change PR or Proposal.
  - `staging` reaches `main` only by the User, or by the runner under AD-24.

### AD-8 — Factory-owned clones outside the product repo

- **Binds:** FR-4, FR-7, FR-25, FR-26, T7
- **Prevents:** Labs sharing a working copy; shared Agents deciding or helping without seeing a Lab's current state; one Role switching a branch under another; Agents writing the shared `.git` (refs, config, hooks) that the runner pushes from; Agents disturbing the User's checkout.
- **Rule:**
  - The User's checkout is never used by Agents or the runner.
  - **Gate clone** — `~/.celestia/<repo>/gate/`. Runner only. It holds `state/` (`factory/state`) and the merge workspace.
  - **Work clone** — `~/.celestia/<repo>/work/`, with one worktree set per actor:
    - `staging/` — `staging` HEAD, read-only to every Agent, updated only by the runner;
    - `lab-<n>/story-<id>/` — one per active or parked Story of Lab `n`;
    - `<role>/` — for the PO, Architect and Operations Director, on their own `plan/`, `blueprint/` or `proposal/` branch;
    - `delivery-manager/`, `review-lead/` and `lab-<n>/validator/` — the session working directories of those Agents, so no two sessions share a transcript folder.
  - Each session's sandbox may write only its own worktree set. Writes to `.git/config`, `.git/hooks` and refs other than its own branches are denied.
  - **Lab visibility.** The runner keeps `.factory/worktrees.json`: for each worktree, its owner (fixed id), Lab, Story, branch, path, HEAD SHA, and whether it has uncommitted changes. It updates the file on every worktree create, park, remove and runner loop.
  - The shared Agents (Delivery Manager, Review Lead, PO, Architect, Operations Director) may **read** every Lab worktree, including uncommitted work, to decide or to help (FR-27, FR-34). They never write to it. They find it with `factory_worktree_list` or `worktrees.json`.
  - Read access comes from permission rules (`Read`, `Grep`, `Glob` and read-only `git` on `work/lab-*/**`), not from `--add-dir`, so the sandbox never makes those paths writable (R59).
  - The holdout hook (AD-10) still applies inside every Lab worktree. The Review Lead's per-PR reviewer subagent still sees only its review packet (AD-21), never a Lab worktree. Lab Agents read only their own Lab.
  - The runner runs git with hooks and fsmonitor disabled.

### AD-9 — Protected Files: explicit globs, Role-scoped write rights, pinned settings [ADOPTED, amended]

- **Binds:** FR-9, FR-25, FR-26, FR-37, NFR-2
- **Prevents:** an Agent editing guards to switch them off; the walls blocking the Roles that must author Protected changes.
- **Rule:**
  - Protected globs:
    - Blueprint: `.ai-aftifacts/planning-artifacts/{intent,prds,architecture,design}/**`, `.ai-aftifacts/planning-artifacts/holdouts/**`;
    - User Priorities: the path set in `factory.toml`;
    - Factory: `.factory-runtime/**`, `.claude/**`, `.mcp.json`, `_bmad/custom/**`;
    - CI: `.github/workflows/**`.
  - Ticket Tree files are not Protected. Only the PO Agent writes them (AD-23).
  - Write rights per Role and PR kind are fixed in AD-23. Each sandbox profile denies all other Protected globs.
  - After each merge to `main`, the runner deploys `.factory-runtime/` to `~/.celestia/<repo>/runtime/<sha>/`. The deploy is read-only to sessions. The runner checks its hash every loop.
  - Every `--settings` file pins `disableAllHooks: false`, the sandbox profile and the permission mode. Hooks fail closed: if a hook errors, the call is denied.
  - A PR that touches Protected paths outside its AD-23 row is Bronze.

### AD-10 — Holdout Scenarios: plain files in the repo, read-blocked by hook for all but the App Validator [ADOPTED, amended]

- **Binds:** FR-8, FR-9, FR-15, FR-32, T6
- **Prevents:** holdout content reaching the Dev Agent or the Review Lead through tool calls, transcripts, the app under test, or messages.
- **Rule:**
  - Holdouts stay in the repo at `.ai-aftifacts/planning-artifacts/holdouts/` as plain files. They are not encrypted [ADOPTED].
  - A `PreToolUse` hook denies every tool call that reads or names the holdout path (`Read`, `Grep`, `Glob`, `Bash`, subagents) unless the actor is an App Validator (AD-2). The hook fails closed.
  - The App Validator reads holdouts directly from its own worktree. It runs them in every Lab loop (FR-8). Each run tests a clean checkout of a committed SHA, started in a separate sandbox that cannot read the holdout path.
  - Each session's transcript folder (`~/.celestia/<repo>/claude/projects/<its cwd-slug>/`) is deny-read to every other session. The one exception is the Operations Director, through `factory_session_log`, with full access to every log, the App Validator's included [ADOPTED].
  - So the Operations Director is a holdout reader. It never writes holdout content anywhere. Its broker rejects any Wiki, Proposal, Channel, message or GitHub write whose text overlaps holdout scenario text [ASSUMPTION].
  - Results go out only through `factory_holdout_result`: `{scenario_id, sha, pass|fail}`. Scenario ids and one-line titles are public.
  - The App Validator never writes holdout content to a Channel, Wiki, Diary, message or PR.

### AD-11 — Single owner per shared record [amended]

- **Binds:** FR-6, FR-10, FR-22, FR-27, FR-30, FR-31, FR-32, FR-33, NFR-3
- **Prevents:** two writers of one record or one field.
- **Rule:** Each record, or each run state, has exactly one writer. The broker enforces it by the bound id.

| Record | Only writer |
| --- | --- |
| Ticket Tree plan (quick: `SPEC.md`, `stories.yaml`; project: `epics.md`, `sprint-status.yaml` plan states, `epic-<N>-context.md`; both: `factory-plan.yaml`) | PO Agent, via Plan PR |
| Story spec status up to `in-review` / `blocked` | Dev Agent (`bmad-build-auto`), in the Story PR |
| Run state `claimed`, `parked` | Delivery Manager |
| Run state `building` | Dev Agent |
| Run state `validating` | App Validator |
| Run state `reviewing` | Review Lead |
| Run states `grading`, `merging`, `merged` | runner |
| `contacts.json`, Lab names | Delivery Manager |
| Story `done`, merge to `staging` | runner, on the Delivery Manager's request (AD-16) |
| Progress Board status | Delivery Manager, through `factory_board_status` |
| Progress Board text and structure | PO Agent, `github-sync` after a merged Plan PR (project flow: reads `epics.md`; quick flow: custom prompt over `SPEC.md` and `stories.yaml`). It never writes status. |
| Review verdict (`.factory/reviews/<pr>/<sha>.json`): approve or send back, findings, blocking flags | Review Lead, through `factory_review_verdict` |
| PR Grade, Readiness Grade | grade scripts in the runner, from CI results and verdicts |
| Holdout results | App Validator |
| Diary, Agent Memory, Handover Note | the owning Agent |
| Decision Record (`.factory/decisions.jsonl`) | the Agent that heard the User, through `factory_decision_record` |
| Lab Wiki | Lab Agents propose; the Delivery Manager (Curator) writes pages |
| Factory Wiki | Operations Director (Librarian), from Wiki Proposals |
| Registry, budget, health digest, `control.json`, `agents/<id>/sessions.jsonl`, `worktrees.json` | runner |

### AD-12 — The runner owns every clock and wakes Agents [amended]

- **Binds:** FR-17, FR-23, FR-27, FR-34, NFR-3
- **Prevents:** each Agent measuring timeouts its own way; timer-driven LLM turns.
- **Rule:**
  - The runner computes all clocks from `.factory/` timestamps: Help Request ages (each 5-minute step starts when the request is recorded), Escalation deadlines, and the daily Operations Director run. Agents keep no timers.
  - Every 15 minutes, the runner runs the health digest script. It wakes the Delivery Manager only when the digest finds a problem (FR-27).
  - **Wake** (R20, tested on 2.1.308) [ADOPTED]. A wake is only a doorbell: `[factory-wake id=<id>] New work is waiting. Call factory_inbox.` The work itself comes through the broker. The runner records each wake id in a wake ledger, so hooks can tell a runner wake from an Agent message or a User turn, and a wake never counts as a Decision Record. The runner tries, in order:
    1. **Inbox socket** — it writes one JSON line, `{"type":"user","message":{"role":"user","content":"<doorbell>"}}`, to the session's messaging socket. A runner-owned `SessionStart` hook saves the socket path (`$CLAUDE_CODE_MESSAGING_SOCKET`) to the registry. This wakes an idle session in under a second, costs no tokens, and does not touch a half-typed User draft.
    2. **Hook doorbell** — a runner-owned `asyncRewake` hook, armed from `Stop`, waits on a FIFO only the runner can write, and exits 2 to wake the session. The runner re-arms it before its timeout (R63).
    3. **`send-keys`** — one short fixed line, only when `claude agents --json` shows the session idle and no tmux client is attached to that window, so it cannot glue onto the User's typing [ADOPTED].
    4. **Resume** — stop the session and resume it with the doorbell as its first prompt.
  - Every `--settings` file keeps `crossSessionInbound: "accept"`. A `UserPromptSubmit` hook drops wakes whose id is not in the ledger or is already used (R62).

### AD-13 — Budget is metered by the runner from the status line [amended]

- **Binds:** NFR-3, SM-6, FR-23, FR-25
- **Prevents:** Roles counting cost differently; a Story starting over budget; cost judged per turn instead of per finished Story.
- **Rule:**
  - Every `--settings` file sets a status-line command that reports `cost.total_cost_usd` per session to the runner. The runner sums the cost per Role, per Story and per day into `.factory/budget.json`.
  - **Story cost ledger.** Sessions live across many Stories, so the runner takes each session's cost reading at every run-state change (AD-11). It records the cost per Story in `.factory/runs/<story-id>/cost.jsonl`:
    - Lab Agent cost while the Lab works on that Story, and the Review Lead's reviewer subagent for its PR, count exactly;
    - Delivery Manager, PO, Architect and Operations Director cost counts as shared overhead per day, split across the Stories active that day.
  - When a Story merges, the runner writes its summary: cost per Role, total cost, Lab loops, Review Cycles, the Profile each Role used (model, effort, window), changed lines and files, and the Story kind (`feature`, `fix`, `setup`). The Operations Director compares Stories by this summary (FR-23).
  - The unit is list-price USD (R14). The day boundary is local midnight.
  - The Factory refuses to start while the budget setting is empty.
  - At 90 %, the runner refuses new claims. At 100 %, the runner tells all Agents to finish their current step and wait.

### AD-14 — Separate GitHub identities; Agent writes go through the broker [amended]

- **Binds:** FR-12, FR-17, FR-18, FR-33, NFR-1, NFR-2, T11
- **Prevents:** Agents acting as the User on GitHub; one Agent posting as another; Escalations that never notify the User; untraceable approvals.
- **Rule:** Three identities.
  - **User** — the User's own login. It merges Blueprint Change PRs and Proposals to `main`, and Releases unless AD-24 is on.
  - **Bot** (GitHub App) — every Agent PR, comment, issue and branch push. Only brokers hold its write token, and they refresh it. Agents write to GitHub only through broker tools: `factory_push` (own branches only), `factory_pr_open`, `factory_comment`, `factory_issue_open`. Each write carries the bound fixed id in a marker that the broker records in `.factory/`. Sandboxed `Bash` gets a read-only token.
  - **Gate** (GitHub App, runner only) — merges to `staging`, the required status check, `done` commits and `factory/state` pushes.
  - The User's credentials are never reachable from an Agent session.
  - **Decision Records** [ADOPTED]:
    - The User approves in plain words ("yes"), anywhere: a GitHub comment or review, or an Agent's tmux window.
    - The Agent that heard it records the Decision Record with `factory_decision_record`. The record holds the question, the User's words, where they were said (link or session turn), and the bound Agent id.
    - The broker stores it in `.factory/decisions.jsonl` and posts a copy on the related issue or PR, so the User sees every recorded approval and can correct it.
    - The Agent's record counts as approval. No author check is made.
    - It approves Silver PRs, the split (FR-5), Escalation answers and new Epics. It never merges a PR to `main`. With AD-24 on, it can approve one Release merge to `main` and its deploy.
  - The Review Lead's approval is its verdict file (AD-11), not a GitHub approval.

### AD-15 — Every Agent session runs in the Claude Code OS sandbox [amended]

- **Binds:** FR-9, NFR-2
- **Prevents:** `Bash` getting around path-matching hooks; secrets leaving the machine; Agents reaching other sessions, the runner or the User's Claude login.
- **Rule:** Each Role has a sandbox profile in the locked deploy:
  - Write access only to its own worktree set (AD-8), within its AD-23 globs. Shared Agents also get read access to `work/lab-*/` (AD-8).
  - `denyRead` on:
    - `~/.celestia/<repo>/{registry,secrets,gate,runtime/*/secrets}`;
    - other sessions' transcript folders in the Factory config folder;
    - the holdout path, for every Role except the App Validator (backs up the AD-10 hook);
    - the User's credentials, `~/.ssh` and the keychain.
  - A network allowlist for `Bash`: GitHub read, plus package registries. The Anthropic API is not on it. `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB` strips auth variables from child processes.
  - No access to the tmux socket, the Docker socket, or other sessions' messaging sockets: `allowUnixSockets` unset, `allowAllUnixSockets: false`, `allowUnsandboxedCommands: false`, no `excludedCommands`, and no mods except the runner's (R37, R47).
  - Sessions never use `bypassPermissions`. A permission prompt makes the Agent `blocked`.

### AD-16 — Privileged actions are executed by the runner on request [amended]

- **Binds:** FR-12, FR-30, FR-32, FR-33, NFR-2
- **Prevents:** an LLM pressing merge; merging anything but the graded SHA; racing merges; double actions after a crash; product code running with the gate identity.
- **Rule:**
  - The Delivery Manager decides. It calls `factory_request` with `merge`, `grade`, `sync-staging`, `lab-create` or `lab-destroy`. The runner checks every precondition itself, and executes or refuses with a reason.
  - Grades are computed only from results keyed by SHA: CI checks (tests and Quality Contract, AD-18), App Validator results, and the Review Lead verdict. The runner never executes product code.
  - Merge:
    1. Preconditions: Gold, or Silver with a User approval, at the graded SHA.
    2. The runner pushes the status-only `done` commit with the gate identity.
    3. It merges with the head equal to that commit.
    4. It merges one PR at a time.
  - If `staging` moved since the grade, the runner refuses the merge with `stale-base`. The Lab rebases, and the PR is validated, reviewed and graded again. A move that changed only Ticket Tree status lines (the `done` commits of other Stories) is not `stale-base`.
  - Every outside action (create a PR, issue, Escalation or comment; merge) carries an idempotency key `<kind>:<story-or-pr>:<sha-or-seq>`. The runner and the broker look for the key on GitHub before they act.

### AD-17 — Agent sessions do not load the User's personal Claude setup

- **Binds:** NFR-2, FR-3
- **Prevents:** the User's global CLAUDE.md, plugins, MCP servers or hooks changing Agent behavior or cost.
- **Rule:** The runner starts every session with:
  - `--setting-sources project` (only the worktree's project skills and CLAUDE.md);
  - `--settings` from the locked deploy;
  - `--strict-mcp-config` with only the Factory broker;
  - the Profile's `--model` and `--effort`.

  The User's own settings, plugins and MCP servers never load (R43).

### AD-18 — Quality gates are deterministic, protected, and run in CI [ASSUMPTION]

- **Binds:** FR-8, FR-9, FR-32, FR-33, NFR-5
- **Prevents:** Agents passing by weakening tests or loosening checks; Review Leads judging what a script can measure; product code running on the Mac outside a sandbox.
- **Rule:**
  - Each product repo has a Protected Quality Contract (`.factory-runtime/config/quality.toml`). It lists lint, type, coverage-on-changed-lines, duplication and architecture-conformance checks with thresholds. Only the User can loosen a threshold.
  - A Protected CI workflow runs the contract and the tests on every PR SHA and compares them with the merge base.
  - A weakened or removed test, or a loosened gate config, is a risk flag, so the PR is Silver.
  - The Review Lead's review packet includes the CI results.

### AD-19 — Every Story names the Blueprint sections it implements

- **Binds:** FR-4, FR-26, NFR-1
- **Prevents:** Stories drifting from the Blueprint unnoticed after a Blueprint Change PR.
- **Rule:**
  - Each Story entry in `factory-plan.yaml` lists `blueprint_refs` entries of the form `{doc, anchor, sha256}`. The hash is over the section text from its heading to the next heading of the same or a higher level, with whitespace normalized.
  - After each `main` → `staging` sync, a runner script lists the affected Stories:
    - an open PR on an affected Story is Bronze (`stale-blueprint`) until it is revalidated;
    - a `done` Story that is affected gets a re-check Story.

### AD-20 — Flow rules

- **Binds:** FR-4, FR-5, FR-7, FR-17, FR-32
- **Prevents:** a whole Lab idling on one human wait; empty pipelines at Epic edges; Labs colliding at run time; a Readiness Grade that can never reach Gold.
- **Rule:**
  - **Park and pull.** A Story waiting on the User is parked; its worktree stays under `lab-<n>/`. The Lab takes the next ready Story. A Lab holds at most 2 parked Stories. Parked Stories move with their Lab at an Epic restart.
  - **Look ahead.** The PO Agent opens the next Epic's Plan PR when the current Epic's last Story starts.
  - **Order.** The Delivery Manager claims the next Story by the global order in `factory-plan.yaml` and `depends_on`, across both flows. Inside a unit, that order matches BMAD's own order (`stories.yaml` or `epics.md`). Stories with overlapping `touches` globs never run at the same time.
  - **Lab isolation.** Each Lab gets its own port range (`4000 + 100·n`), database name and container project name, `lab-<n>`.
  - **Staging validation.** After each merge to `staging`, the Delivery Manager asks an idle App Validator to run all Holdout Scenarios on the new `staging` SHA. The Readiness Grade reads those results.

### AD-21 — Review protocol

- **Binds:** FR-9, FR-10, FR-11, NFR-5
- **Prevents:** stale reviewer context; duplicated review work; findings handled one by one.
- **Rule:**
  - The review starts only after CI is green and the App Validator has passed for that SHA.
  - For each PR, the Review Lead starts one fresh reviewer subagent on the graded SHA. The input packet is the Blueprint refs, the Story, the diff, the CI results and the holdout results.
  - Each cycle's findings are posted as one GitHub review (one inline comment per finding) and recorded in the verdict file. They go to the Lab as one list.
  - Lens charter:
    - `bmad-build-auto` self-review keeps only edge cases and verification gaps;
    - the App Validator judges behavior;
    - the Review Lead judges Blueprint fit and maintainability.
  - The 10-exchange disagreement cap (FR-10) and the 5-cycle cap (FR-11) stand.

### AD-22 — User settings and secrets have one home

- **Binds:** FR-1, FR-7, FR-28, FR-33, FR-37, NFR-2, NFR-3
- **Prevents:** settings scattered and read differently; secrets inside reach of sessions.
- **Rule:**
  - `.factory-runtime/config/factory.toml` (Protected) holds:
    - `budget_usd_per_day`, `max_labs`, `active_term_set`;
    - the `always_review` globs, `user_priorities_path` and `user_github_login`;
    - the bot and gate app ids;
    - `app_start_command`, `app_env_keys`, `claude_code_version`;
    - `allow_main_merge` and `allow_production_deploy` (both `false` by default), and `deploy_command` or `deploy_workflow`.
  - The Factory refuses to start while a required key is empty, or while `claude --version` differs from the pin.
  - Secrets live in the macOS keychain. The runner loads them into `~/.celestia/<repo>/secrets/`, which is deny-read to every session:
    - the bot write token — only brokers get it;
    - the gate token;
    - the app secrets named in `app_env_keys` — the runner passes them only into the app-under-test sandbox.

### AD-23 — Write matrix: PR kind × Role × paths × identity × target

- **Binds:** FR-1, FR-4, FR-12, FR-25, FR-26, NFR-2
- **Prevents:** walls that block a Role's assigned work; any Role writing outside its kind of change.
- **Rule:**

| PR kind | Author Role | Writable globs in its worktree | Pushed by | Target | Merged by |
| --- | --- | --- | --- | --- | --- |
| Story | Dev Agent | everything except Protected globs and other Ticket Tree files; its own Story spec file | bot | `staging` | gate, by grade |
| Plan | PO Agent | `epics.md`, `.ai-aftifacts/specs/**`, `.ai-aftifacts/implementation-artifacts/{sprint-status.yaml,epic-*-context.md,factory-plan.yaml}` | bot | `staging` | gate, after Review Lead verdict (+ User for first split and new Epic) |
| Blueprint Change | PO Agent (scope) or Architect Agent (design) | Blueprint globs; PO holdout drafts go to `holdouts/` (write only, the PO cannot read them back) | bot | `main` | User |
| Proposal | Operations Director | `.factory-runtime/**`, `.claude/**`, `_bmad/custom/**`, `.github/workflows/**` | bot | `main` | User |
| Setup (FR-1: CI, app start) | Dev Agent | as Story, plus `.github/workflows/**` | bot | `main` | User |

### AD-24 — Optional Release to `main` and production deploy, off by default

- **Binds:** FR-12, FR-13, FR-18, FR-38, NFR-2
- **Prevents:** an Agent merging to `main` or deploying; a deploy without the User's "yes" for that Release; a deploy of anything but the checked SHA.
- **Rule:**
  - The two switches in `factory.toml` are `allow_main_merge` and `allow_production_deploy`. Both are `false` by default. Deploy requires `allow_main_merge`. Only the User turns them on, by merging a Proposal or an edit to `main`.
  - When a switch is on, the Delivery Manager's Release report asks for "merge to `main`" and "deploy". The answer is a Decision Record for that Release's `staging` SHA.
  - The Delivery Manager calls `factory_request release-main` and then `deploy`. The runner checks:
    - the switch is on;
    - a Decision Record exists for that SHA;
    - `staging` HEAD still equals that SHA;
    - CI is green and all Holdout Scenarios pass on that SHA.
  - Then the runner merges `staging` into `main` with the gate identity, and starts `deploy_command` or `deploy_workflow`, outside every Agent sandbox.
  - A failed deploy becomes an Escalation. The runner never retries a deploy without a new Decision Record.

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| Agent ids | Fixed ids from AD-2. Display names come from the active Term Set, only for display and `SendMessage`. |
| Skills | `factory-po`, `factory-architect`, `factory-delivery-manager`, `factory-review-lead`, `factory-operations-director`, `factory-dev` (wraps `bmad-build-auto`), `factory-validator`. |
| Story ids, branches | Factory Story id per AD-6 (quick: `<spec-slug>.<id>`; project: `<epic>-<story>`), unique across the project; branch `story/<id>-<slug>`; worktree `work/lab-<n>/story-<id>/`. |
| Records in `.factory/` | JSONL, one object per line: `id` (UUIDv7), `time` (ISO-8601 UTC), `agent` (bound fixed id), `kind`, then record fields. Written only by broker tools. |
| Channel files | `.factory/channels/<name>.jsonl`. The header line holds `members` and `visibility` (`public`, `private`). Messages hold `from`, `to`, `topic`, `status` (`open`, `answered`, `closed`), `text`, and optional `refs` (paths or links, only when the message is about a file; file content is never pasted). |
| Help Requests | `topic: help` with `blocked`, `tried`, `looked`, `options`, `recommendation`, `status` (`open`, `answered`, `moved-up`). |
| Story statuses (BMAD 6.12.4) | Story spec frontmatter: `draft`, `ready-for-dev`, `in-progress`, `in-review`, `blocked`, `done`. `sprint-status.yaml` (project flow): Story `backlog`, `ready-for-dev`, `done`; Epic `backlog`, `in-progress`, `done`. Run states in `.factory/runs/`: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged`. |
| Commits | Trailers `Factory-Agent: <fixed id>` and `Factory-Role: <role>` on every Agent commit. |
| PR and issue comments | Start with `**[<display name> · <Role>]**`, posted by the bot through the broker, with a hidden marker `factory-agent=<fixed id>; key=<idempotency key>`. |
| Escalations, reports | GitHub issue assigned to the User. Labels: `factory:escalation` (FR-17 fields), `factory:release`. |
| Agent Profiles | `.factory-runtime/config/profiles/<role>.toml`: `model`, `effort`, `autocompact_window`. |
| Time | ISO-8601 UTC everywhere. |
| Scripts | Python, run with `uv run --no-project` from the locked deploy. JSON on stdout. Non-zero exit on refusal. Subprocesses take argv lists only. |

### Default Agent Profiles [ADOPTED]

| Role | Model | Effort | Compact window |
| --- | --- | --- | --- |
| PO Agent | Opus 5.5 | high | 1M |
| Architect Agent | Opus 5.5 | high | 1M |
| Review Lead | Opus 5.5 | high | 1M (+ fresh reviewer subagent per PR) |
| Operations Director | Opus 5.5 | high | 1M |
| Delivery Manager | Sonnet 5.5 | medium | 500K |
| Dev Agent | Sonnet 5.5 | high | 500K |
| App Validator | Sonnet 5.5 | medium | 1M |
| Helper subagents | Haiku 5.5 | low | 200K |

## Stack

| Name | Version |
| --- | --- |
| Claude Code CLI | 2.1.308 (npm `stable`; pinned in `factory.toml`; smoke test per upgrade, R18) |
| Python | 3.14 |
| uv | >=0.11 (tested on 0.13) |
| tmux | >=3.6b (tested on 3.8) |
| iTerm2 | >=3.6.10 |
| Node.js (installer only) | 26 LTS |
| BMAD-METHOD | 6.12.4 |
| GitHub CLI `gh` | >=2.103 |

## Structural Seed

![Celestia Factory — runtime view](diagrams/runtime-view.svg)

<details>
<summary>Mermaid source</summary>

```mermaid
flowchart LR
  subgraph Mac[User's Mac]
    LD[launchd KeepAlive] --> R[Runner]
    subgraph tmux[tmux server - viewed in iTerm2 tmux -CC]
      L[Delivery Manager] --- S[Review Lead]
      P[PO] --- A[Architect]
      AD[Operations Director]
      subgraph Lab1[Lab 1]
        D1[Dev Agent] --- V1[App Validator]
      end
    end
    B[Broker per session]
    RT[runtime/sha - read-only]
    WK[work clone - worktrees]
    GT[gate clone - state + merges]
  end
  R --> tmux
  tmux -->|works in| WK
  R --> B
  tmux --> B
  B --> GT
  RT -.->|settings, hooks, sandbox| tmux
  R -->|gate identity| GHub[(GitHub + CI)]
  B -->|bot identity| GHub
```

</details>

```text
<product repo>/                       # User's checkout — never used by the Factory
  .claude/skills/factory-*/           # Role skills (Protected)
  .factory-runtime/                   # from `npx celestia-factory install` (Protected)
    runner/ broker/ hooks/ settings/ sandbox/
    config/ factory.toml quality.toml profiles/ term-sets/
    VERSION
  .github/workflows/factory-quality.yml   # Quality Contract + tests (Protected)
  .ai-aftifacts/planning-artifacts/   # Blueprint + holdouts/ (Protected, read-blocked by hook), epics.md
  .ai-aftifacts/specs/spec-<slug>/    # SPEC.md, stories.yaml, stories/
~/.celestia/<repo>/                   # outside every Agent write scope unless stated
  runtime/<sha>/                      # locked deploy
  registry/  secrets/  logs/          # runner only
  gate/                               # runner clone: state/ (factory/state) + merge workspace
    state/.factory/  contacts.json budget.json control.json worktrees.json runs/ reviews/ channels/ help/
                     agents/<id>/{diary,memory,handover}/ agents/<id>/sessions.jsonl
                     wikis/<lab-id>/ wiki/ wiki-proposals/ archive/
  work/                               # Agent clone
    staging/  lab-<n>/story-<id>/  po/  architect/  operations-director/
  claude/                             # shared Factory CLAUDE_CONFIG_DIR; projects/<cwd-slug>/ per session
```

## Capability → Architecture Map

| Capability / Area | Lives in | Governed by |
| --- | --- | --- |
| Start, pause, resume, status (FR-1, FR-2) | Factory skill, runner, `control.json` | AD-1, AD-7, AD-12, AD-22 |
| Agent Profiles, Term Sets (FR-3, FR-37) | `config/profiles/`, `config/term-sets/` | AD-1, AD-3, AD-9, AD-17, Profiles table |
| Split, Plan PR, board (FR-4 – FR-6, FR-29) | `factory-po`, `factory-delivery-manager`, `factory_board_status`, `github-sync` | AD-6, AD-11, AD-19, AD-20, AD-23 |
| Lab loop (FR-7, FR-8, FR-30) | `factory-dev`, `factory-validator`, Lab worktrees | AD-1, AD-8, AD-10, AD-20, AD-21 |
| Delivery Manager orchestration, health check (FR-27, FR-31) | `factory-delivery-manager`, runner digest | AD-11, AD-12, AD-16 |
| Handover (FR-35), final save (FR-36) | broker tools, control contract | AD-1, AD-5 |
| Review, cycles, merge, grades (FR-9 – FR-12, FR-32, FR-33) | `factory-review-lead`, CI, runner grade and merge | AD-6, AD-7, AD-14, AD-16, AD-18, AD-21 |
| Release report, feedback (FR-13, FR-14) | `factory-delivery-manager`, GitHub issues via broker | AD-14, AD-16, Conventions |
| Optional merge to `main` and deploy (FR-38) | `factory-delivery-manager`, runner | AD-7, AD-22, AD-24 |
| Communication, help ladder, Escalations (FR-15 – FR-20, FR-28, FR-34) | `SendMessage`, Channel hooks, broker help tools, runner clock | AD-3, AD-5, AD-12, AD-14 |
| Diaries, Memory, Wikis (FR-21, FR-22) | broker tools, `.factory/agents/`, `wikis/`, `wiki/` | AD-4, AD-5, AD-11 |
| Operations Director, Proposals (incl. cost Proposals), Blueprint PRs (FR-23 – FR-26) | `factory-operations-director`, `factory-architect`, Role worktrees, `budget.json`, `factory_session_log` | AD-5, AD-7, AD-8, AD-9, AD-10, AD-13, AD-19, AD-23 |
| Safety, budget, recovery (NFR-2 – NFR-4) | hooks, sandbox, rulesets, broker, runner | AD-2, AD-4, AD-9, AD-13 – AD-17, AD-22 |

## Deferred

- **Wake method for idle sessions** — open until R20 lands (AD-12 states the preference order).
- **Separate macOS user for Agents** — only if the sandbox fails R3, R37 or R47.
- **Docker for Lab apps** — denied by default. A product that needs containers waits for a decided runtime (R47).
- **App Validator tooling per app type** (web, CLI, API) — R8; set per product repo during FR-1 setup.
- **Driver swap to the Claude Agent SDK** — only if always-on sessions fail in v1 (R19).
- **BMAD-METHOD v7 move** — when v7 is stable (addendum M).
- **Auth fallback to an API key** — only if plan limits or plan terms block parallel sessions (R15, R41).
- **Deployment** — the Factory runs only on the User's Mac against one GitHub remote. Production deploy is off by default and runs only through AD-24. Mac sleep handling is R17.
- **Backups** — `factory/state` and all branches are pushed to GitHub. `~/.celestia/<repo>/secrets` is rebuilt from the keychain. No other backup in v1.
