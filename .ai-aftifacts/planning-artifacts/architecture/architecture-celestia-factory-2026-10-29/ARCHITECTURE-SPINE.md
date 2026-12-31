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
  - research/runner-wake.md
  - research/guards.md
  - research/sessions.md
  - research/bmad-flows.md
  - research/github.md
  - research/cost-limits.md
  - research/platform.md
  - reviews/
companions:
  - research-backlog.md
  - designs/README.md   # Medium-level design package (canon, contracts, schemas, sequences)
---

# Architecture Spine — Celestia Factory

## Design Paradigm

**Supervised actors on a shared blackboard.**

- **Actors** — one long-lived, named Claude Code session per Agent; the Dev Agent gets a new session per Story. Mailbox = Claude Code cross-session `SendMessage`. Actors share nothing except the blackboard and messages.
- **Blackboard** — the only shared state: `.factory/` (branch `factory/state`), the Ticket Tree (branch `staging`), and GitHub (issues, PRs, Progress Board).
- **Broker** — the runner itself, reached through the `celestia` CLI (User, 2026-10-30, D20). An Agent runs `celestia <command>` in `Bash`; the CLI is a thin client of the runner control socket. The runner binds the caller to its Agent by the socket peer's process tree, so the CLI takes no identity. It is the only path from an actor to the blackboard, to GitHub writes, and to privileged requests. No MCP server.
- **Process supervisor** — the runner: a Python process that starts, watches, restarts and times the actors in tmux, meters cost, and executes every privileged action. It spends no tokens, makes no product decisions and never runs product code.
- **Guards** — three walls, each enough alone for its scope: Claude Code hooks (intent rules), the Claude Code OS sandbox (file, network and process reach), GitHub rulesets (what any identity can push or merge). In the MVP, only hooks and permission rules are built; the sandbox and rulesets are post-MVP (see MVP scope).

| Layer | Source (Protected, on `main`) | Runs from |
| --- | --- | --- |
| Process supervisor: runner, clocks, meter, privileged actions | `.factory-runtime/celestia/` (`apps/runner_app.py` + runner modules) | locked deploy `~/.celestia/<repo>/runtime/<sha>/`, outside the sandbox |
| Broker: `celestia` CLI → runner socket (Agent commands) | `.factory-runtime/celestia/` (`apps/cli_app.py`; Agent command modules hosted by `apps/runner_app.py`) | locked deploy; the CLI runs in the Agent's `Bash`, the work runs in the runner |
| Guards: hooks, settings, sandbox profiles | `.factory-runtime/celestia/` (`apps/hook_app.py` + `guarding` module), `settings/`, `sandbox/` | locked deploy |
| Actor behavior: Role skills | `.claude/skills/factory-*/` | each worktree's project skills (read-only to Agents) |
| Configuration: Profiles, Term Sets, User settings, Quality Contract | `.factory-runtime/config/` | locked deploy |
| Blackboard data | — | `~/.celestia/<repo>/gate/state/.factory/` on `factory/state` |

## MVP scope

The v1 MVP favors a Factory that runs, so the User can experiment first (User, 2026-10-30). A rule tagged `[POST-MVP]` stays decided but is not built in the MVP, and nothing in the MVP depends on it. Each tagged rule names its MVP stand-in. The list is repeated under Deferred → Post-MVP hardening.

- **Built in the MVP:**
  - Agents run in the User's own environment on the Mac: same OS user, login-shell `PATH` and the CLI tools the User installed, such as Playwright CLI and PlantUML (AD-15);
  - guards from hooks and permission rules only: `disableAllHooks: false` pin, Protected Files hook, holdout `Read` deny rule and tripwire hook (AD-9, AD-10);
  - one launch function for start and resume, and the AD-17 flag set (AD-1, AD-17);
  - the `factory-exec` flock wrapper, the shutdown order, pre-trusted folders, resume of closed tmux windows, `caffeinate` and wake recovery (AD-1, AD-12);
  - wake by inbox socket, file doorbell and gated `send-keys`, with status from `claude agents --json` (AD-12);
  - the status-line meter with the budget and `rate_limits` stops; `--autocompact` per Profile; active compaction with a checkpoint first (AD-1, AD-13);
  - the `bmad-build-auto` override, the Ticket Tree and `in-review` rules, the epic-context touch, re-dispatch by spec path, a new Dev Agent session per Story (AD-1, AD-6, AD-8);
  - the Factory board sync, App first with the PAT fallback (AD-11, AD-14);
  - the pinned Claude Code install and its smoke test (AD-22);
  - one GitHub App for every Factory write; the runner's merge preconditions and `factory/graded` check (AD-14, AD-16). The User merges `main`.
- **Post-MVP:**
  - isolation by running the whole Factory inside a VM or Linux container (AD-15);
  - the Claude Code OS sandbox and every rule that rests on it: `denyRead`/`denyWrite` lists, keychain and `~/.ssh` blocks, the shared-`.git` deny list and detached HEAD, Lab-to-Lab `denyRead`, socket rules, the Docker ban (AD-8, AD-9, AD-10, AD-15);
  - the sandbox exception that lets `Bash` reach only the runner socket (AD-2, AD-15);
  - the bot/gate App split, the GitHub rulesets and their plan prerequisite (AD-7, AD-14);
  - the wake-id ledger and the `UserPromptSubmit` drop (AD-12);
  - the `SendMessage` contact block (AD-3);
  - the Operations Director holdout-overlap check (AD-10);
  - the Release to `main` and production deploy (AD-24).
- **Accepted MVP risks:** an Agent can read what the User can read (keychain, `~/.ssh`, other Labs), run any local command, write the shared `.git`, forge a wake, message any session, and read holdouts through `Bash` or git history; a detached grandchild that re-parents away from its Agent binds as the User and may call `control.*` (the post-MVP sandbox closes it).

## Invariants & Rules

**`main` is a setting.** In every AD, `main` is the product branch that `factory.toml` `main_branch` names (default `main`): the runtime deploy, the `main` → `staging` sync, the Blueprint, Proposal and Setup PR base, and the head watch use it; `staging`, `factory/state` and every Factory branch prefix keep their names.

**The product layout is a setting.** In every AD, the BMAD folders `.ai-aftifacts/planning-artifacts`, `.ai-aftifacts/implementation-artifacts` and `.ai-aftifacts/specs`, the holdouts folder, the Blueprint part folders and the BMAD file names are the defaults of `factory.toml` `[layout]`. One `ProductLayout` value holds them; every rule, guard, schema check, settings template and Role skill reads its paths from it, and the Agents read them from `CELESTIA_*` session variables. Factory branch names, record streams, timings and `.factory-runtime/` paths are not layout.

![Celestia Factory — allowed dependencies](diagrams/dependency-rules.svg)

<details>
<summary>Mermaid source</summary>

```mermaid
flowchart TD
  User([User]) -->|User login: approve, merge, answer| GH[GitHub]
  Runner[Runner] -->|start, restart, clock, wake| Actors[Agent sessions]
  Actors -->|celestia CLI| Socket[Runner control socket]
  Socket -->|caller bound by process tree| Runner
  Actors -->|SendMessage| Actors
  Runner -->|locked writes| BB[(.factory/ on factory/state)]
  Runner -->|bot identity: PRs, comments, issues| GH
  Runner -->|gate identity: merge, done, status, factory/state push| GH
  CI[CI on GitHub] -->|Quality Contract + tests, by SHA| GH
  Guards[Hooks + sandbox] -.->|allow or block every tool call| Actors
  GH -->|ruleset-gated merge| Staging[(staging: code + Ticket Tree)]
  Main[(main)] -->|sync at start + after Blueprint / Proposal merge| Staging
  Staging -.->|Release merge, AD-24, opt-in| Main
```

</details>

Arrows are the only allowed dependencies. Actors reach the blackboard, GitHub writes and privileged actions only through `celestia` commands, which the runner executes. No identity an Agent can reach writes `main`. The runner never executes product code.

### AD-1 — One long-lived session per Agent, a new Dev Agent session per Story, in tmux, under the runner [ADOPTED, amended]

- **Binds:** FR-2, FR-3, FR-7, FR-35, FR-36, T1
- **Prevents:** Roles sharing a session; sessions started outside the runner; two processes resuming one session; a resume that silently drops the guards; run state carried from one Story to the next; history lost to compaction without a state checkpoint; lost work at shutdown.
- **Rule:**
  - The runner starts every Agent as an interactive `claude` session in its own tmux window, in one tmux session `factory` on socket `-L celestia`. The User watches it in iTerm2 with `tmux -L celestia -CC attach -d -t factory` (R24): every Agent window shows as a tab of one iTerm2 window. **Open on start** (User, 2026-10-30, D26): once the tmux session is up, `celestia start` opens that iTerm2 window itself (AppleScript, from the User's own session, not the runner); `celestia open` reopens it at any time. `-d` detaches an older view, so there is never a double attach. All Agent sessions share one Factory Claude config folder, `CLAUDE_CONFIG_DIR=~/.celestia/<repo>/claude/`, separate from the User's own `~/.claude`, so cross-session `SendMessage` finds every Agent (R60) [ADOPTED]. Every session has its own working directory (AD-8), so its transcripts land in its own `projects/<cwd-slug>/` folder.
  - The runner launches the Factory-owned Claude Code binary of the pinned version (AD-22). Before a first start, it pre-trusts the session's working folder in the Factory config folder, so no trust dialog stops an unattended start (R62).
  - **Labs** [ADOPTED]. One Lab per work unit (a project-flow Epic or a quick spec folder, AD-6). The App Validator has one session per Lab. The Dev Agent gets a new session for each Story, with its working directory set to that Story's worktree. At the end of each Story session it writes a Handover Note, which the next Story session reads first (Boot). That session ends when the Story reaches `in-review` or `blocked`, or is parked (R35). A parked Story resumes in a new Dev Agent session, dispatched by its spec path (AD-6).
  - **Context** [ADOPTED]. Agents never clear their context by choice. History shrinks only by compaction.
  - **Active compaction** (User, 2026-10-30, D23). The runner decides when a session compacts, so the Agent always saves its state while its context is still whole:
    - **Trigger**, per Role (Profile): the session's context reaches `active_compact_at` (a share of its `autocompact_window`), or it has been idle `active_compact_idle_min` minutes with at least `active_compact_idle_min_tokens` tokens (default 100K), before Claude Code's own idle compaction (about 54 minutes). The idle trigger fires only after new activity since the session's last compaction: a session that compacted, restored and then stayed quiet is not compacted again (User, 2026-10-30, D27).
    - **Safe point**: the session is `idle` (AD-12).
    - **Checkpoint**: the runner rings a checkpoint doorbell; the Agent writes `celestia handover write --scope checkpoint` (what it is doing, decisions in progress, next steps). The runner waits up to `checkpoint_wait_min` for that record. It never compacts without it.
    - **Compact**: the runner types `/compact <focus note>` into the session through gated `send-keys`; a line on the inbox socket reaches the model as text, and Claude Code does not run it. **Restore**: when the compaction is done (`SessionStart` with source `compact`), the runner sends a restore message through the wake path: read the checkpoint and the recent Diary, then continue. It sends the same message after an unplanned compaction.
    - **Busy session**: past `late_checkpoint_at` of the window with no checkpoint, a `PostToolUse` hook adds a "checkpoint due" note after each tool call, so the Agent saves mid-turn.
    - **Backstop**: Claude Code's auto-compaction at the Profile window and its idle compaction stay on. A compaction the runner did not start is logged as unplanned for the daily review.
  - Sessions stay on until the Factory stops. Exceptions:
    - the Delivery Manager and the Review Lead restart at each Epic boundary with a Handover Note (FR-35);
    - a Dev Agent session ends with its Story run;
    - the App Validator stops when its Lab is destroyed;
    - every session restarts at its next safe point when the runner deploys a new runtime SHA, or when its compaction count, `claude` RSS or age passes its Profile limit (R29). After the sessions of a deploy have restarted, the runner restarts itself from the new runtime: it reloads its launchd job, whose program path always names the deployed runtime and never the User's checkout, and the new runner adopts the live sessions (journey 2026-12-03, J7, J26). The job starts that program through a small shell launcher in the job itself: when a runtime started 3 times without one complete loop, the launcher starts the last good runtime: the last one that completed a loop and read `main`. A runtime that runs but does not read `main` in its first 10 loops goes back too, because it could not receive its repair. The returned runner deploys the bad tree no more, moves the sessions back, opens one health problem and one Escalation, and tells the Operations Director;
    - a tmux window the User closed is resumed at once (`end_reason: window-closed`, R24);
    - a session blocked on a pane prompt, or deaf to its wakes while `idle`, for `blocked_session_restart_min` is restarted by the runner (`end_reason: signal-restart`), inside the Profile restart limits and the `hold` flag, at most `session_restart_cap` times per session per Factory start; only when that cap is reached does one Escalation open, naming the cause (journey 2026-12-08, J6, N2, D4). The restart is session health, not routing (AD-26).
  - **Launch and resume.** One runner function builds both, so a resume passes exactly the same flags as the start: `--settings`, `--setting-sources`, `--strict-mcp-config`, `--permission-mode`, `--model`, `--effort`, `--autocompact`. A resume keeps no guard by itself (R12). A runner `SessionStart` hook ends any session that lacks the marker only the Factory `--settings` sets. The runner sets the session id before start and restarts a dead session with `--resume <id>`.
  - **One process per session id** (R13). Every `claude` starts through the exec wrapper `factory-exec <session-id> -- claude …`, which holds `flock` on `registry/locks/<session-id>.lock` for the life of the process. The runner also refuses a start or resume while `claude agents --json` lists a live process with that session id. The `SessionStart` hook checks its `claude` pid against the registry.
  - **Session tracking.** The runner appends one line per Claude Code session to `<agent-dir>/sessions.jsonl` (`.factory/agents/<fixed-id>/` for shared Agents, `.factory/labs/<lab-id>/agents/<fixed-id>/` for Lab Agents, D25): `session_id`, `started`, `ended`, `end_reason` (`epic-restart`, `story-end`, `runtime-update`, `signal-restart`, `window-closed`, `crash`, `lab-destroyed`, `stop`), `model`, `effort`, `autocompact_window`, `compactions`, `runtime_sha` and `transcript` path. A session's Profile never changes while it runs; a Profile change takes effect at the next restart. A resume keeps its line; a new session id adds a line.
  - Transcripts are kept for 30 days: every `--settings` file pins `cleanupPeriodDays: 30` [ADOPTED]. Cleanup goes by file mtime, so a session idle 30 days or more can lose its transcript. No copy of a transcript is kept: after 30 days it is gone (User, 2026-10-30). `sessions.jsonl` lines are kept forever, even after their transcript is gone (R51).
  - The runner runs under a launchd `KeepAlive` job. On start, it adopts live tmux windows whose `claude` pid matches the registry, and resumes the rest. While the Factory runs and is not paused, the runner holds `caffeinate -i -m -s -w <runner pid>`. On battery, it warns the User once (R17), unless `warn_on_battery` in `factory.toml` is `false`.
  - **Control contract.** The runner talks to a session only through a wake; the session talks to the runner only through `celestia` commands.
    - **Boot.** The first prompt names the Role skill. The Role skill loads `SendMessage` with `ToolSearch`. The read order is: Handover Note, Agent Memory, User Priorities, Blueprint terms.
    - **Pause.** The paused state is persisted in `.factory/control.json`. Paused sessions finish their current step and take no new work.
    - **Shutdown** (R11). The runner sends `shutdown`. The Agent does its final save (FR-36) and calls `celestia final-save`. After that call, or after a timeout, the runner sends SIGTERM, then SIGKILL after a 10-second grace. Before a SIGKILL, it records the process tree; after it, it kills leftover children and deletes the stale socket record. After a timeout, it logs a missed save. The final save never depends on a hook: no `Stop` hook runs on a signal. The progress lives in `registry/stop.json`, runner-only and never committed, in one of two modes: `stop` for the Factory stop, `restart` for the per-session restarts at a safe point. `control.status` reads `stopping` while either mode runs; it never reads `restarting`, because a restart stops no process and the Factory keeps running.
    - **Outcome unknown.** After a resume, a tool call cut by a kill shows as "outcome unknown". Role skills check its effect before they run it again.

### AD-2 — Identity is bound by the runner at launch [ADOPTED, amended]

- **Binds:** FR-9, FR-18, FR-19, NFR-2, T11
- **Prevents:** an Agent acting as another Agent through env vars, arguments, helper scripts or a resumed session; secrets read from a process environment.
- **Rule:**
  - Agents call the Factory with the `celestia` CLI from `Bash` (D20). The CLI is a thin client: it sends one JSON-RPC call to the runner control socket and prints the result. No command accepts an identity argument.
  - **Binding by process tree** [ADOPTED, MVP]. The runner reads the caller's pid from the socket (`LOCAL_PEERPID`) and walks its parent chain to the nearest `claude` process. That pid must be in the registry; its fixed id and Role are the caller. A caller with no registered `claude` ancestor (the User's own shell) may use only `control.*`. An Agent cannot fake its own process tree, so it cannot act as another Agent.
  - The CLI holds no secret: the GitHub App key and tokens stay in the runner (AD-14, AD-22).
  - [POST-MVP] With the OS sandbox, `Bash` can reach no Unix socket but the runner socket (`allowUnixSockets: [<runner.sock>]`, AD-15).
  - Hooks resolve the actor from `session_id` and the runner registry (session id, `claude` pid, launch nonce). The registry is deny-read to every session [POST-MVP, needs AD-15]. Session ids alone are not secret (AD-1 records them); the pid and nonce are.
  - `FACTORY_AGENT_ID` and `FACTORY_ROLE` exist for display and logging only. Nothing trusts them.
  - Fixed ids: `po`, `architect`, `delivery-manager`, `review-lead`, `operations-director`, `lab-<n>-dev`, `lab-<n>-validator`. `lab-<n>-dev` keeps one fixed id across its per-Story sessions.

### AD-3 — Messages: SendMessage by display name, recorded by fixed id [ADOPTED, amended]

- **Binds:** FR-10, FR-15, FR-16, FR-19, FR-34, FR-37, T3
- **Prevents:** unrecorded agent talk; messages that skip the help ladder; messages lost to approval prompts; history broken by renamed Labs; contacts bypassed by raw socket addresses; reply loops on doorbells.
- **Rule:**
  - Agents talk 1:1 with `SendMessage`, addressed by the session's display name (`claude --name <display name>`). The runner refuses to start two sessions with one name.
  - `.factory/contacts.json` lists whom each Agent may message. Display names map to fixed ids through the active Term Set and `labs.jsonl` (derived, never stored). The runner writes it at `start`, before the first Agent's first turn, when the file is absent or a started Role has no list: one `may_message` list per started Role from the Term Set and the Role map. It adds only the Roles that are missing and rewrites no list that exists. A `lab-create` adds the new Lab's Agents in the same step: each Lab member may message the other member and the Delivery Manager, and the Delivery Manager may message both (J19). After that, only the Delivery Manager changes it, with `celestia contacts set`.
  - A `PostToolUse` hook reports every delivered message to the runner, which records it in Channel `dm-<id-a>-<id-b>`.
  - [POST-MVP] A `PreToolUse` hook on `SendMessage` blocks recipients not in the sender's contacts. It also blocks raw `uds:` addresses and `name [ref]` forms that do not map to a contact (R60). **MVP:** no blocking; Role skills tell Agents to message only their contacts.
  - Agents never reply to a runner doorbell (AD-12).
  - Group talk (`general`, `lab-<n>-general`, interviews) uses `celestia channel post`. The runner records the message and delivers it to each member.
  - Discussion about one PR stays in that PR's GitHub threads (FR-10).
  - Every `--settings` file sets `crossSessionInbound: "accept"` and `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=0`.

### AD-4 — `.factory/` lives once, on branch `factory/state`, in the gate clone [ADOPTED, amended]

- **Binds:** FR-19, FR-21, FR-22, FR-36, NFR-4, T2
- **Prevents:** per-worktree copies of channels and diaries diverging; Agents moving the state ref; raw Factory history (Channels, Diaries, runs) reaching `main`; Factory Wiki knowledge locked away from the repo.
- **Rule:**
  - The only copy of `.factory/` is the worktree `~/.celestia/<repo>/gate/state/` on `factory/state`. It is in the runner's own clone. No session writes it: by Role skills in the MVP, by the sandbox post-MVP (AD-15).
  - `factory/state` never merges into `staging` or `main`.
  - Nothing in `.factory/` is deleted. Oversize files roll into `.factory/archive/`.
  - **Factory Wiki publish** (User, 2026-10-30). `.factory/wiki/` stays the working copy the Librarian writes. The runner publishes it to `staging` at `factory_wiki_path` (default `docs/wiki/`), so it reaches `main` with each Release and is shared knowledge of the repo. It publishes at most once per local day, before the Operations Director's daily review, and only when `.factory/wiki/` changed since the last publish. A merged Retro PR starts no publish. The branch is `wiki/<date>`; a cut publish runs again on it after it merges `origin/staging`. A publish is a Wiki publish PR (AD-23): the runner checks that it touches only `factory_wiki_path`, posts `factory/graded` and squash-merges it. Lab Wikis are not published.

### AD-5 — Blackboard writes go through `celestia` commands; the runner is the only writer and committer [ADOPTED, amended]

- **Binds:** FR-17, FR-19, FR-21, FR-22, FR-34, FR-35, FR-36, NFR-4
- **Prevents:** Agents hand-editing long files; forged records; racing writers; conflicting commits.
- **Rule:**
  - Agents write `.factory/` only through `celestia` commands, executed by the runner. Each call writes one entry under a file lock, stamped with the bound id, and never needs the Agent to read the whole file:
    - `celestia diary add` (`journal`, `decision`, `lesson`)
    - `celestia memory add`, `celestia memory retire`
    - `celestia handover write`
    - `celestia wiki propose`, `celestia wiki write` (Factory Wiki: the Librarian; a Lab Wiki: that Lab's Agents and the DM)
    - `celestia help-request open`, `celestia help-request reply`, `celestia help-request move-up`
    - `celestia channel create`, `celestia channel add-member`, `celestia channel post`
    - `celestia holdout result`, `celestia review verdict`
    - `celestia run set`, `celestia contacts set`
    - `celestia worktree list` (read-only; shared Agents)
    - `celestia decision record` (AD-14)
  - Every write tool is idempotent, keyed by a request id. A call cut by a kill may already have taken effect (R11).
  - Reads go through `celestia records tail`, `celestia records search` and `celestia records show`.
  - `celestia session-log --agent-id <fixed-id> [--session-id <id>] [--story-id <story-id>]` serves an Agent's Claude Code transcript, read-only. The runner serves it to the Operations Director only (AD-10).
    - `--story` returns only the slice of each session inside that Story's run-state windows (AD-11), so a work review never loads a whole long-lived session (R54):
      - it selects entries by their `timestamp`;
      - it keeps only `user`, `assistant` and `system` entries, plus the subagent files that a kept tool call started;
      - it marks a slice that crosses a `compact_boundary` as `compacted: true` and keeps the compaction summary.
    - The Operations Director digests a slice with a helper subagent first, in chunks under 100K tokens, and reads raw turns only where the digest points.
  - Two record classes:
    - **Logs** (Diary, Channels, Help, runs history, results, verdicts) — append-only. Retiring a Memory entry appends a `retire` entry.
    - **Snapshots** (`contacts.json`, `budget.json`, `control.json`, Wiki pages) — replaced whole by their single owner. The runner keeps the old version in `archive/`.
  - Only the runner runs `git commit` and `git push` on `factory/state`, once per loop. It checks each diff against its own write journal and the class rules, so a stray write by anything else is caught. A refused change is moved to `archive/rejected/` and logged, so later commits still go through.

### AD-6 — Ticket Tree: BMAD 6.12.4 quick and project flows, mixed per requirement, on `staging`, changed only by PR [ADOPTED, amended]

- **Binds:** FR-4, FR-5, FR-6, FR-26, FR-29, FR-30, FR-31
- **Prevents:** a Ticket Tree shape that no BMAD tool reads; two flows in one project fighting over order or ids; two copies of Story status; Labs racing on shared plan files; Labs recompiling epic context; plan edits bypassing review; `done` written before merge; a Story spec merged at `in-review`; two spec files for one Story; a runner that guesses results from model text; a plan change pulling the spec out from under a running build.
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
| Dev Agent dispatch, first run | `bmad-build-auto` folder + id | `bmad-build-auto` epic story id + pointer to its `### Story <N>.<M>` section in `epics.md` |
| Dev Agent dispatch, any later run | the existing story spec path | the existing story spec path (found by the prefix `spec-<epic>-<story>-`) |

The paths in this table are the `[layout]` defaults; the folders and file names follow `planning_artifacts`, `implementation_artifacts`, `specs` and `[layout.files]`.

  - BMAD files keep BMAD's format. One Factory index for the whole project, `.ai-aftifacts/implementation-artifacts/factory-plan.yaml`, lists:
    - every **work unit** — a project-flow Epic or a quick-flow spec folder — with its `flow`, its BMAD path and the reason for the flow;
    - every Story across both flows, in one global build order, by Factory Story id, with `depends_on` (Factory Story ids, across flows), `touches` (path globs), `blueprint_refs` (AD-19) and `kind` (`feature`, `fix`, `setup`).
  - A work unit is the Factory's "Epic" in both flows: it gets the User's approval as a new Epic (FR-5), a retrospective, and the Delivery Manager and Review Lead restart at its end (FR-35). Units run one after another in `factory-plan.yaml` order; only look-ahead (AD-20) overlaps them (R58).
  - The Ticket Tree changes only through two kinds of PR:
    - **Story PR** — carries only that Story's own spec file. A Lab run ends at `in-review` or `blocked`. A Story PR never touches `sprint-status.yaml`, `epics.md`, epic context or `factory-plan.yaml`. The Delivery Manager rejects a Story PR that adds a second `spec-<epic>-<story>-*` file: BMAD picks the slug, so the Factory keys only on that prefix (R57).
    - **Plan PR** from the PO Agent — Ticket Tree files only. In the project flow, it also carries `sprint-status.yaml` (from `bmad-sprint-planning`) and each new Epic's compiled `epic-<N>-context.md`, so Labs never build it themselves (R56). The first split and each new Epic need a User Decision Record (FR-5). In-Epic changes merge after Review Lead review. One work unit has at most one open Plan PR (D34): it collects the changes of that unit and merges when the next Story to claim needs one of them, at the latest at the daily review. The PO puts the setup work it knows for one work unit into one setup Story. A Plan PR that changes the spec of a claimed Story is Bronze until the Delivery Manager parks that Story.
    - **Retro PR** from the Delivery Manager — the retrospective outputs only (AD-23).
  - **Lab run override** (R39, R56, R57). `_bmad/custom/bmad-build-auto.toml` (Protected) does three things:
    - its `on_complete` flips the final `done` to `in-review` in a second local commit and prints one `FACTORY_RESULT status=… spec=… head=…` line;
    - its persistent facts tell the run to trust the committed epic context, never compile it, and halt `blocked` with `epic context missing` when it is absent or invalid;
    - its persistent facts tell the run to ignore `factory-plan.yaml`.
    - The full file is in `research/bmad-flows.md` (R39).
  - **Run result** (R6). The runner reads the result from the spec frontmatter `status`, `git status` and `HEAD` against `baseline_revision` in the Story worktree. It reads them on the Dev Agent's `Stop` hook or at the next runner loop. The `FACTORY_RESULT` line is only an echo. The runner never parses model text. A turn end is not a run end: the runner writes a result only when the spec says `in-review` and an open Story PR has the pushed `HEAD`, or when the spec says `blocked`. A spec at `draft`, `ready-for-dev` or `in-progress` at a turn end writes nothing and stops nothing, because a background subagent may still build (J11). A spec at `in-review` with no open PR at `HEAD` after `build_pr_wait_min` is a `blocked` result. A spec at `done` while the Dev session is live is the override's first commit, before its flip to `in-review`: it writes nothing (R23). The runner reads every run in `building`, and a run in `claimed` whose Dev session is live, because a fix-loop Dev may push without the `building` move (R21); for such a run it writes the `building` move itself before the result, so the App Validator's `validating` move stays legal. When every Holdout Scenario or criterion result at a Story PR's head passes, the Delivery Manager decides the next step; the `validating` state is its obligation (AD-26), so a skipped decision is rung again and then made visible (R10, RD-10).
  - Run evidence files (`bmad-build-auto-result-*.md`, saved `intent gap` patches) go to `.factory/runs/<story-id>/`. The runner moves them there. They never enter a Story PR.
  - The Factory never re-dispatches a `done` spec: that starts a paid follow-up review.
  - `done` is written by the merge action (AD-16), or by the runner during the `main` → `staging` sync for a Setup Story merged to `main` (AD-7): one commit on top of the graded SHA, or on top of that sync, that changes only status lines. These are the story spec frontmatter `status:` line and, in the project flow, that Story's line in `sprint-status.yaml` (and its Epic's line when it is the Epic's last Story). It never touches `last_updated:` or the `## Auto Run Result` text (R22). A Story spec never reaches `staging` at `in-review`: the next Story of that Epic would halt `blocked`.
  - **Retrospective** (R58). At each unit's end, the Delivery Manager runs `bmad-retrospective` headless with an explicit target: `-H <N>` for an Epic, `-H <spec folder path>` for a quick unit. It passes the previous unit's retro document path (from `factory-plan.yaml` order) as extra context. A persistent fact in `_bmad/custom/bmad-retrospective.toml` tells the retro to match commits by Factory Story id. The gate's squash-merge subject starts with that id, so the match is exact.
  - Plan PRs and Retro PRs merge one at a time. The runner never text-merges `sprint-status.yaml`. On a conflict, the PR goes back to its author, who re-runs its BMAD script on the new `staging` (R22).
  - Live states (`claimed`, `building`, and so on) stay in `.factory/runs/`. `sprint-status.yaml` holds only plan states, retro keys and `done`.

### AD-7 — Branch topology, enforced by GitHub rulesets [ADOPTED, amended]

- **Binds:** FR-12, FR-26, FR-29, NFR-2
- **Prevents:** Agents writing `main`; merges that skip grading; a push after grading that merges without a new grade; a Factory installed on a repo where rulesets do not apply; Labs building on a stale Blueprint.
- **Rule:**
  - **MVP:** GitHub rulesets are optional. The runner's own merge preconditions and its `factory/graded` check run (AD-16) are the merge gate for `staging`. No Factory code merges `main`; the User does. The rulesets and the plan prerequisite below are [POST-MVP].
  - **Plan prerequisite** (R40) [POST-MVP]. Rulesets apply only to a public repo, or to a private repo on Pro (personal account) or Team (organization). The installer reads `GET /repos/<owner>/<repo>/rulesets` and refuses to start when the rulesets are missing or cannot apply.
  - Rulesets cannot name who may merge. Merge rights come only from bypass lists, App-pinned required checks and approvals (R40).
  - Branches: `main`, `staging`, `factory/state`, `story/<id>-<slug>`, `setup/<slug>`, `plan/<slug>`, `retro/<slug>`, `blueprint/<slug>`, `proposal/<slug>`, `wiki/<date>`.
  - Rulesets [POST-MVP]:
    - `main` — pull request required, 1 approval from someone other than the last pusher, required check `release-guard` (AD-24), no force push, no deletion. Bypass: the gate App, for pull requests only. The Bot never satisfies the approval for its own PRs, so its PRs wait for the User.
    - `staging` — pull request required (0 approvals), required check `factory/graded` pinned to the gate App (AD-16), no force push, no deletion, "require up to date" off. No bypass.
    - `factory/state` — restrict updates and deletions, no force push. Bypass: the gate App, always.
    - `story/*`, `setup/*`, `plan/*`, `retro/*`, `blueprint/*`, `proposal/*`, `wiki/*` — no deletion. The bot pushes; the gate may push `story/*` and `plan/*`, and only the one commit AD-16 adds to a PR head.
  - No merge queue and no auto-merge: both ignore App bypass. The gate merges with the plain merge API.
  - Blueprint Change PRs and Proposal PRs target `main`. The runner merges a Proposal that AD-9 does not keep for the User, and a Blueprint Change PR whose grade the User gave to the Factory (AD-16, AD-22); the User merges every other one, and every Setup PR.
  - The runner merges `main` into `staging` at start, after any merged Blueprint Change PR, Proposal or Setup PR, and on the loop that first sees a `main` head other than the `main_sha` cursor in `github-watch.json` (the cursor moves on sight, so one head gets one sync whatever its outcome, and a refused sync is retried only by the Delivery Manager's `celestia request sync-staging`); after such a sync it wakes the PO Agent with a `notice` item; for a Setup PR it writes that Story's status-only `done` on `staging` and its run state `merged` in the same sync (AD-6), so the Story leaves its Lab's parked count; a Delivery Manager merge request for a merged Setup PR accepts the Story's recorded `setup/` branch (R14). A Setup PR carries product files only, never a Ticket Tree file, so the sync cannot conflict on a Story spec (J13, J14); `celestia push` on a `setup/` branch refuses a commit that touches a Ticket Tree path (N1). When a sync conflicts only on Ticket Tree paths, it keeps `staging`'s side for them, because `staging` owns the Ticket Tree (journey 2026-12-08-02, N1, D6). A sync that does not merge on a product file opens one Escalation that names the conflicting paths; a log line alone reaches nobody.
  - `staging` reaches `main` only by the User, or by the runner under AD-24.

### AD-8 — Factory-owned clones outside the product repo [amended]

- **Binds:** FR-4, FR-7, FR-25, FR-26, T7
- **Prevents:** Labs sharing a working copy; shared Agents deciding or helping without seeing a Lab's current state; one Role switching a branch under another; Agents writing the shared `.git` (refs, config, hooks) that the runner pushes from; Lab Agents reading other Labs; stale-looking epic context in fresh worktrees; Agents disturbing the User's checkout.
- **Rule:**
  - The User's checkout is never used by Agents or the runner.
  - **Gate clone** — `~/.celestia/<repo>/gate/`. Runner only. It holds `state/` (`factory/state`) and the merge workspace.
  - **Work clone** — `~/.celestia/<repo>/work/`, with one worktree set per actor:
    - `staging/` — `staging` HEAD, read-only to every Agent, updated only by the runner;
    - `lab-<n>/story-<id>/` — one per active or parked Story of Lab `n`; the working directory of that Story's Dev Agent session;
    - `<role>/` — for the PO, Architect and Operations Director, for their own `plan/`, `blueprint/` or `proposal/` branch;
    - `delivery-manager/` — the Delivery Manager's working directory and its `retro/` branch work;
    - `review-lead/` and `lab-<n>/validator/` — the session working directories of those Agents, so no two sessions share a transcript folder.
  - Each session writes only its own worktree set: by Role skills and the Protected Files hook in the MVP; by its sandbox profile post-MVP.
  - **MVP:** each Agent worktree is on the Agent's own branch. Agents commit there; `celestia push` pushes it. An Agent that writes the shared `.git` is an accepted MVP risk.
  - **Shared `.git`** (R50) [POST-MVP, with AD-15]. Claude Code makes the whole shared git dir writable for a worktree session, and `allowWrite` cannot narrow that. So:
    - every Agent worktree is checked out on a detached HEAD. A commit then writes only `objects/` and the worktree's own admin dir;
    - only the runner (also for `celestia push`) moves or pushes branch refs (`HEAD:refs/heads/<own branch>`);
    - each sandbox profile `denyWrite`s, in the shared git dir: `config`, `hooks`, `refs`, `packed-refs`, `logs`, `info`, `HEAD`, `objects/pack`, `objects/info`, and every other worktree's admin dir;
    - admin dirs use fixed slot names per Lab and Role, created before any session starts, so every deny list is complete;
    - residual risk: a session can still delete loose objects. The runner pushes and repacks often.
  - After it creates a worktree, the runner touches the committed `epic-*-context.md` files, so BMAD's file-time check sees them as current (R56).
  - **Lab visibility.** The runner keeps `.factory/worktrees.json`: for each worktree, its owner (fixed id), Lab, Story, branch, path, HEAD SHA, and whether it has uncommitted changes. It updates the file on every worktree create, park, remove and runner loop.
  - The shared Agents (Delivery Manager, Review Lead, PO, Architect, Operations Director) may **read** every Lab worktree, including uncommitted work, to decide or to help (FR-27, FR-34). They never write to it. They find it with `celestia worktree list` or `worktrees.json`.
  - Read access comes from the permission rule `Read(//<home>/.celestia/<repo>/work/lab-*/**)` (double slash; a single slash is silently ignored) and from sandboxed `Bash`, which reads with no rule. It never comes from `--add-dir`, so the sandbox never makes those paths writable (R59).
  - The holdout guards (AD-10) still apply inside every Lab worktree. The Review Lead's per-PR reviewer subagent still sees only its review packet (AD-21), never a Lab worktree. Lab Agents read only their own Lab: by Role skills in the MVP; post-MVP their sandbox `denyRead`s every other `work/lab-*/` (AD-15).
  - The runner runs git with hooks and fsmonitor disabled.

### AD-9 — Protected Files: explicit globs, Role-scoped write rights, pinned settings [ADOPTED, amended]

- **Binds:** FR-9, FR-25, FR-26, FR-37, NFR-2
- **Prevents:** an Agent editing guards to switch them off; the walls blocking the Roles that must author Protected changes.
- **Rule:**
  - Protected globs:
    - Blueprint: the union of the `[layout]` intent, PRD, architecture and design globs, plus `<holdouts>/**`. The defaults are `.ai-aftifacts/planning-artifacts/{intent,prds,architecture,design}/**`, `.ai-aftifacts/planning-artifacts/architecture/**/designs/**` and `.ai-aftifacts/planning-artifacts/holdouts/**`; a part may sit outside the planning folder, for example `docs/designs/**`;
    - User Priorities: the path set in `factory.toml`;
    - Factory: `.factory-runtime/**`, `.claude/**`, `.mcp.json`, `_bmad/custom/**` (including `bmad-build-auto.toml`, AD-6);
    - CI: `.github/workflows/**`.
  - Ticket Tree files are not Protected. Only the PO Agent writes them (AD-23). The Protected Files hook denies Lab `Write` and `Edit` calls on every Ticket Tree file except the Story's own spec, `epic-*-context.md` included, so a Lab run that tries to recompile epic context halts `blocked` (R56). Post-MVP, the Lab sandbox profile also denies them, which covers `Bash`.
  - Worktree `.claude/settings*.json` stay Protected: a hook placed there would run outside the sandbox, and a `crossSessionInbound` change there would break messaging (R46, R60).
  - Write rights per Role and PR kind are fixed in AD-23. A `PreToolUse` hook (the Protected Files hook) denies `Write` and `Edit` calls on Protected globs outside the Role's AD-23 row; it picks the row by the worktree's branch, `story/*` for the Story row and `setup/*` for the Setup row, so a setup Story may write its config and workflow files. [POST-MVP] Each sandbox profile also denies all other Protected globs, which covers `Bash`.
  - **User-only paths.** `director_merges_proposals` in `factory.toml` (default `true`) lets the runner merge a Proposal without the User (AD-16). These paths of a Proposal stay with the User, whatever the switch says:
    - `.factory-runtime/config/factory.toml`: the budget and the User's own approval settings;
    - `.factory-runtime/config/quality.toml`: the checks a PR must pass;
    - `.factory-runtime/settings/**`, `.factory-runtime/sandbox/**`, `.claude/settings*.json`, `.mcp.json`: the Agents' permissions;
    - `.github/workflows/**`: runs with the secrets of the repo;
    - every path outside `.factory-runtime/**`, `.claude/**` and `_bmad/custom/**`.
    - The Factory's own code, the Agent Profiles, the term sets and the skills are not on the list (User, 2026-12-30). The Review Lead refuses a change that weakens an approval, a permission or a budget rule from any file (AD-21). The hard wall is the post-MVP ruleset and VM (AD-7, AD-15).
  - A Blueprint Change PR that changes one of the first four User-only paths above also stays with the User, whatever a setting says (User, 2026-12-30). For every other path its grade and the User's setting for that grade decide (AD-16, AD-22).
  - After a merge to `main`, the runner deploys `.factory-runtime/` to `~/.celestia/<repo>/runtime/<sha>/`. The deploy is read-only to sessions. The runner checks its hash every loop. A new tree deploys only after its start check passes: the runner program of that tree loads its config and every module, builds every object and exits. Two deploys are at least 60 minutes apart, so the Agents restart once for all merges in between; a changed `config/`, a start by the User and the repair of a returned runtime deploy at once.
  - Every `--settings` file pins `disableAllHooks: false`, the sandbox profile and the permission mode. Hooks fail closed: if a hook errors, the call is denied.
  - A PR that touches Protected paths outside its AD-23 row is Bronze.
  - `factory_wiki_path` is not Protected, but only the runner's Wiki publish PR writes it (AD-4). The Protected Files hook denies Agent `Write` and `Edit` calls there, and any other PR that touches it is Bronze.

### AD-10 — Holdout Scenarios: plain files in the repo, guarded on disk for all but the App Validator; git-history leak accepted [ADOPTED, amended]

- **Binds:** FR-8, FR-9, FR-15, FR-32, T6
- **Prevents:** holdout content reaching the Dev Agent or the Review Lead through file tools, `Bash` file reads, transcripts, the app under test, or messages; anyone believing the holdouts are secret from git.
- **Rule:**
  - Holdouts stay in the repo at the `[layout]` holdouts folder, `<planning_artifacts>/holdouts/` by default (`.ai-aftifacts/planning-artifacts/holdouts/`), as plain files. They are not encrypted and not moved [ADOPTED].
  - **Accepted risk** [ADOPTED, User 2026-10-30]. Holdouts are in the git history of the shared work clone. `git log -p`, `git show`, `git cat-file` and `git grep <rev>` print them, and no hook or sandbox rule can stop that (R3). The User accepts this risk. The guards below stop honest mistakes and plain file reads. They do not stop an Agent that reads git history on purpose.
  - **Guards on disk**, for every Agent except the App Validator, in every worktree:
    - a permission deny rule `Read(//<abs>/<holdouts>/**)` for the `Read` tool and subagents, where `<holdouts>` is the `[layout]` holdouts folder. The path needs the double slash; a single slash is silently ignored;
    - [POST-MVP] sandbox `denyRead` on the holdout path for everything that runs in `Bash` (AD-15). In the MVP, `Bash` can read holdouts: an accepted risk.
  - The `PreToolUse` hook is a tripwire only. It reads the holdouts folder from `[layout]`, matches the `Bash` `command` field (never the `description`) and other tools' paths, denies, logs, and alerts the runner. It fails closed.
  - The runner refuses any holdout path in `celestia` commands: it runs outside the sandbox.
  - A transcript that holds holdout text is never resumed by a non-Validator Role (R12). The session registry carries `holdout_read` for it, set from a `guard.alert` with `rule: holdout-read`, and the resume path refuses such a session for every Role but the App Validator.
  - The App Validator reads holdouts directly from its own worktree. It runs them in every Lab loop (FR-8). Each run tests a clean checkout of a committed SHA, started in a separate sandbox that cannot read the holdout path [POST-MVP; in the MVP the app runs unsandboxed]. Browser output (traces, video, screenshots) goes outside the holdout path and is deleted when the run ends (R8).
  - [POST-MVP] Each session's transcript folder (`~/.celestia/<repo>/claude/projects/<its cwd-slug>/`) is deny-read to every other session. The one exception is the Operations Director, through `celestia session-log`, with full access to every log, the App Validator's included [ADOPTED].
  - So the Operations Director is a holdout reader. It never writes holdout content anywhere. [POST-MVP] The runner rejects any of its Wiki, Proposal, Channel, message or GitHub write whose text overlaps holdout scenario text [ASSUMPTION] (R52).
  - Results go out only through `celestia holdout result`: `{scenario_id, sha, pass|fail}`. Scenario ids and one-line titles are public.
  - The App Validator never writes holdout content to a Channel, Wiki, Diary, message or PR.

### AD-11 — Single owner per shared record [amended]

- **Binds:** FR-6, FR-10, FR-22, FR-27, FR-30, FR-31, FR-32, FR-33, NFR-3
- **Prevents:** two writers of one record or one field.
- **Rule:** Each record, or each run state, has exactly one writer. The runner enforces it by the bound id.

| Record | Only writer |
| --- | --- |
| Ticket Tree plan (quick: `SPEC.md`, `stories.yaml`; project: `epics.md`, `sprint-status.yaml` plan states, `epic-<N>-context.md`; both: `factory-plan.yaml`) | PO Agent, via Plan PR |
| Retro outputs (`epic-<N>-retro-*.md`, `spec-<slug>/RETROSPECTIVE.md`, `sprint-status.yaml` retro keys and `action_items`) | Delivery Manager (`bmad-retrospective`), via Retro PR |
| Story spec status up to `in-review` / `blocked` | Dev Agent (`bmad-build-auto`), in the Story PR |
| Run state `claimed`, `parked` | Delivery Manager; the runner parks a claim whose dispatch a live session refused, naming the holder (J3, D3) |
| Run state `building` | Dev Agent; the runner for a fix-loop head pushed without the move (R21) |
| Run state `validating` | App Validator |
| Run state `reviewing` | Review Lead |
| Run states `grading`, `merging`, `merged` | runner |
| `contacts.json` (the runner seeds it at `start`), Lab names | Delivery Manager |
| Story `done` (spec and `sprint-status.yaml` status lines), the `approved_by:` line of a merged Plan PR's work unit, merge to `staging` | runner, on the Delivery Manager's request (AD-16) |
| Progress Board status | Delivery Manager, through `celestia board status` |
| Progress Board text and structure | runner, with the Factory board sync script after each merged Plan PR. It reads `factory-plan.yaml` (both flows, global order), `epics.md` (project text), `SPEC.md` and `stories.yaml` (quick text). It never writes BMAD files and never writes status. It carries each Story's Epic and order in two project fields, `Epic` (text) and `Order` (number, the Story's 1-based index in `factory-plan.yaml`), and creates either field when the board has none. `github-sync` is not used: it finds no 6.12.4 story files and writes into them (R58). |
| Review verdict (`.factory/reviews/<pr>/<sha>.json`): approve or send back, findings, blocking flags | Review Lead, through `celestia review verdict` |
| PR Grade, Readiness Grade | grade scripts in the runner, from CI results and verdicts |
| Holdout results | App Validator |
| Diary, Agent Memory, Handover Note | the owning Agent |
| Decision Record (`.factory/decisions.jsonl`) | the Agent that heard the User, through `celestia decision record` |
| Lab Wiki (`labs/<lab-id>/wiki/`) | that Lab's Agents and the Delivery Manager write pages (shared, T5, FR-22); the DM as Curator keeps it consistent |
| Factory Wiki (`.factory/wiki/`) | Operations Director (Librarian), from Wiki Proposals |
| Published Factory Wiki (`factory_wiki_path` on `staging`) | runner, by Wiki publish PR (AD-4) |
| Registry, budget, health digest, `control.json`, `<agent-dir>/sessions.jsonl`, `worktrees.json` | runner |

### AD-12 — The runner owns every clock and wakes Agents [amended]

- **Binds:** FR-17, FR-23, FR-27, FR-34, NFR-3
- **Prevents:** each Agent measuring timeouts its own way; timer-driven LLM turns; false Escalations after the Mac slept; a wake typed into the User's draft; a session left stuck after a sleep.
- **Rule:**
  - The runner computes all clocks from `.factory/` timestamps: Help Request ages (each 5-minute step starts when the request is recorded), Escalation deadlines, obligation deadlines (AD-26), and the daily Operations Director run. Agents keep no timers.
  - **Sleep** (R17). Each loop, the runner compares the wall clock with its monotonic clock. A gap over 60 seconds is a sleep; the runner logs it in `.factory/` as a `sleep` interval. Clocks skip logged sleep intervals. After a sleep, the runner runs a recovery pass: it checks each `claude` pid and status, and resumes every session that died or hangs.
  - Every 15 minutes, the runner runs the health digest script. It wakes the Delivery Manager only when the digest finds a problem (FR-27). Each loop, the runner also reads the RSS of every `claude` pid (AD-1 restart limits).
  - **Status source** (R28). The runner reads `claude agents --json`, at most every few seconds. It matches entries by the registry pid, never by name. It never wakes a `waiting` session; it marks that Agent `blocked`.
  - **Wake** (R20, tested on 2.1.308) [ADOPTED]. A wake is only a doorbell: `` [factory-wake id=<id>] New work is waiting. Run `celestia inbox`. Do not reply to this message. `` (exact text: `designs/05-claude-code-integration/wake.md`) The work itself comes through `celestia inbox`. A wake never counts as a Decision Record. [POST-MVP] The runner records each wake id in a wake ledger, so hooks can tell a runner wake from an Agent message or a User turn. **MVP:** the doorbell has no ledger; a forged wake is an accepted risk. The same path carries the checkpoint doorbell of an active compaction (AD-1, D23). The runner tries, in order:
    1. **Inbox socket** — it writes one JSON line, `{"type":"user","message":{"role":"user","content":"<doorbell>"}}`, to the session's messaging socket. A runner-owned `SessionStart` hook saves the socket path (`$CLAUDE_CODE_MESSAGING_SOCKET`) to the registry. This wakes an idle session in under a second, costs no tokens, and does not touch a half-typed User draft. The runner sends the socket's `auth` line first, with the `$CLAUDE_CODE_MESSAGING_TOKEN` the `SessionStart` report saved with the socket: measured on 2.1.308 (Story 1.18), a line without it is dropped in silence. The token gives no trust; it only opens the socket.
    2. **File doorbell** (R66) — the runner appends one line to `registry/doorbell/<fixed-id>.bell`. Runner-owned `SessionStart` and `CwdChanged` hooks register that path with `watchPaths`. A `FileChanged` `asyncRewake` hook exits 2 with the line. Nothing stays armed, so nothing disarms. Sessions cannot write the bell path [POST-MVP, needs AD-15].
    3. **`send-keys`** — one short fixed line, only when all hold [ADOPTED]: the session is `idle`; no tmux client has had key activity (`client_activity`) for 5 minutes, or no client is attached; `pane_in_mode` is `0`; the prompt line holds no draft; and the Agent's `hold` flag in `control.json` (set by the User) is off (R27).
    4. **Resume** — stop the session and resume it with the doorbell as its first prompt. [DEFERRED: not built in the MVP] A live `idle` session holds its own lock, so stopping it needs the full shutdown order; the socket, the bell and the gated keys carry a wake while the session answers at all. A session that answers nothing is stopped and adopted by the restart path (AD-1) instead.
  - Every `--settings` file keeps `crossSessionInbound: "accept"`. [POST-MVP] A `UserPromptSubmit` hook drops wakes whose id is not in the ledger or is already used [TESTED for idle sessions, R62]. A blocked `SendMessage` sender still sees success, so the hook alerts the runner itself.
  - After every Claude Code upgrade, the runner runs the wake smoke test (R61). It refuses to restart Agents on the new version until the test passes.

### AD-13 — Budget is metered by the runner from the status line [amended]

- **Binds:** NFR-3, SM-6, FR-23, FR-25
- **Prevents:** Roles counting cost differently; a Story starting over budget; cost judged per turn instead of per finished Story; sessions failing on a plan limit the runner could see coming; a limit hit treated as a crash.
- **Rule:**
  - **Meter** (R5, R26, R53). Every `--settings` file sets one status-line script with `refreshInterval: 30`. The script writes the latest status-line JSON atomically to `~/.celestia/<repo>/meter/<session_id>.json`, then prints the visible line. The runner sums the cost per Role, per Story and per day into `.factory/budget.json`.
    - `cost.total_cost_usd` is cumulative per session, survives `--resume`, and includes subagent cost (tested on 2.1.308).
    - Readings are keyed by `session_id`. A new session id first seen with a reading of the current day starts at $0; one first seen with an older reading starts its baseline at that reading. A reading that drops for the same id starts a new baseline and is logged.
    - Each stored reading also keeps `prompt_cache.cache_write_tokens` and `recache_tokens_if_cold`, so the Operations Director can find cold-wake waste.
  - **Story cost ledger.** The runner takes each session's reading at every run-state change (AD-11). It records the cost per Story in `.factory/runs/<story-id>/cost.jsonl`:
    - Lab Agent cost while the Lab works on that Story counts exactly (a Dev Agent session is one Story);
    - the Review Lead's reviewer subagent for its PR counts exactly: it is inside the Review Lead's reading. When two reviews overlap, the runner splits them from the subagent transcripts;
    - Delivery Manager, PO, Architect and Operations Director cost counts as shared overhead per day, split across the Stories active that day.
  - When a Story merges, the runner writes its summary: cost per Role, total cost, Lab loops, Review Cycles, the Profile each Role used (model, effort, window), changed lines and files, and the Story kind (`feature`, `fix`, `setup`). The Operations Director compares Stories by this summary (FR-23).
  - The unit is list-price USD (R14). On a plan login it is notional (`costBasis: list`). The day boundary is local midnight.
  - The Factory refuses to start while the budget setting is empty.
  - **Budget guard.** At 90 % of the daily budget, the runner refuses new claims. At 100 %, the runner tells all Agents to finish their current step and wait.
  - **Plan-limit guard** (R41). The binding limit on a plan is the seat's `rate_limits` (5-hour and 7-day), shared by every session and the User's own chat. The runner logs them in `budget.json`. When either reaches 90 %, it refuses new claims. At 100 %, or on a `StopFailure` hook with matcher `rate_limit`, it pauses all Agents until the earliest `resets_at`. A pause with no known `resets_at` ends when a fresh reading shows both plan windows below 90 %, or when the User resumes. The 5-minute staleness rule governs the plan windows only: every reading of today still counts toward the spend guard.
  - Every session's env sets `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`: all sessions share one `CLAUDE_CONFIG_DIR`, so a Claude Code memory note of the App Validator would reach the Dev Agent (AD-10).
  - Every session's env sets `CLAUDE_CODE_RETRY_WATCHDOG=1`. The runner treats `StopFailure: rate_limit` as "wait", never as a crash (R10).
  - **Lost login** (journey 2026-12-08-02, N4, D8). On `StopFailure: authentication_failed` the runner reads `claude auth status --json`. When it says `loggedIn: false`, the runner pauses waking and dispatch as for a plan limit, writes one `claude-login` health problem, and opens one Escalation to the User: run `celestia login`. The pause ends when the status says `loggedIn: true`. `celestia status` names the lost login first.

### AD-14 — Separate GitHub identities; Agent writes go through `celestia` commands [amended]

- **Binds:** FR-12, FR-17, FR-18, FR-33, NFR-1, NFR-2, T11
- **Prevents:** Agents acting as the User on GitHub; one Agent posting as another; App keys inside an Agent's reach; Escalations that never notify the User; untraceable approvals.
- **Rule:** Three identities, plus one fallback credential.
  - **MVP:** one GitHub App, the Factory App, does every Factory write: Agents through `celestia` commands that the runner executes; the runner for merges to `staging`, `done` commits, the `factory/graded` check and `factory/state` pushes. Wherever this spine says bot or gate identity, the MVP uses that App. The runner writes a fresh installation token to `~/.celestia/<repo>/secrets/app-token` every 55 minutes; Agents' read-only `gh` calls use it (D12). The bot/gate split, the permission sets, the socket token request and the read-only `Bash` token below are [POST-MVP].
  - **User** — the User's own login. It merges to `main` Setup PRs, the Proposals and Blueprint Change PRs that AD-9 keeps for the User, and Releases unless AD-24 is on.
  - **Bot** (GitHub App) [split POST-MVP] — every Agent PR, comment, issue and branch push. Agents write to GitHub only through `celestia` commands: `celestia push` (own branches only), `celestia pr open`, `celestia comment`, `celestia issue open`. Each write carries the bound fixed id in a marker that the runner records in `.factory/`. No Agent command merges.
    - Permissions: Contents, Pull requests and Issues write; Metadata read. No Actions, Administration, Workflows, Deployments, Checks or Statuses (R49).
    - Commits: author `<bot-slug>[bot]` with the bot user's noreply email. No `Co-authored-by` for Agents (R9). "Require signed commits" stays off.
  - **Gate** (GitHub App, runner only) [split POST-MVP] — merges to `staging`, the `factory/graded` check run, `done` commits, `factory/state` pushes, and under AD-24 the Release merge and the deploy dispatch. It bypasses `main` for pull requests only and never pushes `main` directly.
    - Permissions: Contents, Pull requests and Checks write; Actions write only with `deploy_workflow`; Metadata read. No Issues, no Administration (R49).
  - **Tokens** (R49) [POST-MVP beyond the MVP line above]. The App private keys never leave the runner (AD-22). The runner's token service mints 1-hour installation tokens and renews them at 55 minutes or on a `401`. Agent writes need no token in the Agent's reach: the runner makes them (AD-2). The Gate token never leaves the runner. Sandboxed `Bash` gets a read-only token (Contents, Pull requests, Issues, Metadata read).
  - **Progress Board** (R68). The board belongs to `board_owner` (default `user_github_login`; an org for an org-owned repo, RD-7). Board writes use the Bot App. If an App cannot write a user-owned Projects v2 board, the runner does every board write with a fine-grained PAT (Projects only). The PAT lives in the keychain, is read only by the runner, and is never visible to an Agent. Board edits then show as the User. `board_project_number = 0` means the product has no board: no board sync runs and no board health problem is raised (RD-13).
  - The User's credentials are never reachable from an Agent session.
  - **Client** (User, 2026-10-30, D22). The runner calls GitHub with the `gh` CLI (`gh pr`, `gh issue`, `gh project`, and `gh api` for reviews with inline comments and check runs), passing the installation token in `GH_TOKEN` and a Factory-only `GH_CONFIG_DIR`. Only the token mint is a direct HTTPS call.
  - **Decision Records** [ADOPTED]:
    - The User approves in plain words ("yes"), anywhere: a GitHub comment or review, or an Agent's tmux window.
    - The Agent that heard it records the Decision Record with `celestia decision record`. The record holds the question, the User's words, where they were said (link or session turn), and the bound Agent id.
    - The runner stores it in `.factory/decisions.jsonl` and posts a copy on the related issue or PR, so the User sees every recorded approval and can correct it.
    - The Agent's record counts as approval. No author check is made.
    - It approves Silver PRs, the split (FR-5), Escalation answers and new Epics. It never merges a PR to `main`. A Proposal or a Blueprint Change needs no Decision Record (AD-16). With AD-24 on, it can approve one Release merge to `main` and its deploy.
  - The Review Lead's approval is its verdict file (AD-11), not a GitHub approval. No GitHub approval gates a Story PR; the Gate check `factory/graded` does (AD-16).

### AD-15 — Agent environment: the User's Mac in the MVP, a VM or Linux container after it [amended]

- **Binds:** FR-9, NFR-2
- **Prevents:** Agents missing the tools the User relies on; `Bash` getting around path-matching hooks; secrets leaving the machine; Agents reaching other sessions, other Labs, the runner, the App keys or the User's Claude login.
- **Rule:**
  - **MVP:** Agents run in the User's own environment. Same OS user, the User's login-shell `PATH`, and every CLI tool the User installed (for example Playwright CLI, PlantUML, `gh`). The runner runs under launchd, which has a minimal `PATH`, so it reads the User's login-shell environment once at start (`$SHELL -lic env`) and passes a fixed list of its names to every session: user and shell, language, certificates and proxies, and the places of build tools. Every other name stays out, because a private key can have a name that does not look like a secret. A tool is available to Agents only if it is on that `PATH` (R81).
  - **MVP:** no OS sandbox. Each `--settings` file allows `Bash`, `Edit` and `Write` with no prompt, keeps the deny rules and hooks of AD-9 and AD-10, and never uses `bypassPermissions`. Docker is allowed as the User sets it up. Every risk this AD blocks is an accepted MVP risk.
  - **Post-MVP** `[POST-MVP]`: the whole Factory (runner, tmux, sessions, clones) runs inside a VM or Linux container that holds only the tools the Factory needs (User, 2026-10-30). The VM or container is the isolation boundary; the User's Mac keychain, `~/.ssh` and other projects stay outside it. Choice of VM or container, Linux support for the runner (systemd instead of launchd), secrets without the macOS keychain, and how the User watches tmux from the Mac are open (R80).
  - **Post-MVP, optional inner layer:** each Role has a Claude Code sandbox profile in the locked deploy:
  - Write access only to its own worktree set (AD-8), within its AD-23 globs, with the shared-`.git` `denyWrite` list of AD-8. Shared Agents also get read access to `work/lab-*/` (AD-8).
  - `denyRead` on:
    - `~/.celestia/<repo>/{registry,secrets,gate,runtime/*/secrets}`;
    - other sessions' transcript folders in the Factory config folder;
    - the holdout path, for every Role except the App Validator (AD-10);
    - for Lab Agents, every `work/lab-*/` except their own Lab (R59);
    - the User's credentials: `~/Library/Keychains`, `~/.ssh` and any key file (`*.pem`), also as `credentials.files` deny entries. The default sandbox lets `security find-generic-password` print the Claude login token (R37).
  - At start, the runner's smoke test checks that a sandboxed `security find-generic-password -s "Claude Code-credentials"` fails.
  - Nothing Factory-owned lives in Claude Code's temp dir `/private/tmp/claude-<uid>/`, and no guard depends on it: every session of the OS user can write there (R37).
  - A network allowlist for `Bash`: GitHub read, plus package registries. The Anthropic API is not on it. `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB` strips auth variables from child processes. The App Validator profile also sets `network.allowLocalBinding`, so it can reach its Lab's app.
  - No access to the tmux socket, the Docker socket, or other sessions' messaging sockets: `allowUnixSockets` unset, `allowAllUnixSockets: false`, `allowUnsandboxedCommands: false` (an unsandboxed retry fails at once, with no prompt), no `excludedCommands`, and no mods except the runner's (R37). Docker is denied in v1 (R47).
  - The only Agent-facing process outside the `Bash` sandbox is the App Validator's Playwright MCP for web apps. The runner launches it per Lab with `--headless --isolated --allowed-origins <Lab app origin>` (R8). Origin lists are not a boundary, so its traffic goes through a runner-owned allowlist proxy [ASSUMPTION].
  - Sessions never use `bypassPermissions`. A permission prompt makes the Agent `blocked`.

### AD-16 — Privileged actions are executed by the runner on request [amended]

- **Binds:** FR-12, FR-30, FR-32, FR-33, NFR-2
- **Prevents:** an LLM pressing merge; merging anything but the graded SHA; a push after grading that merges without a new grade; racing merges; double actions after a crash; product code running with the gate identity.
- **Rule:**
  - The Delivery Manager decides. It calls `celestia request` with `merge`, `grade`, `sync-staging`, `lab-create` or `lab-destroy`. The runner checks every precondition itself, and executes or refuses with a reason. A Lab is destroyed only when it has no active or parked Story.
  - Grades are computed only from results keyed by SHA: CI checks (tests and Quality Contract, AD-18), App Validator results, the Review Lead verdict and, for a Story PR that changes a design file, the Operations Director's Blueprint review. The runner never executes product code.
  - Merge (R23):
    1. Preconditions: Gold or Silver at the graded SHA, and the approval that `gold_approver` or `silver_approver` (AD-22) asks for. `factory`: the Review Lead verdict in the grade is enough. `user`: the newest `silver-pr` Decision Record at that PR and SHA decides, for both grades, and one with `approves: false` approves nothing. Such a "no" also stops the merge when the key is `factory`. No finding of the Review Lead on the PR is open; else `CF415`. The runner reads the key at the grade and again at the merge. When a changed key makes an open question needless, the GitHub watch closes it and tells the Delivery Manager.
    2. The runner pushes the status-only `done` commit with the gate identity.
    3. It checks that the diff from the graded SHA to the new head changes only the allowed status lines (AD-6).
    4. It posts the check run `factory/graded` on that new head SHA, then merges at once with the plain merge API, as a squash whose subject starts with the Factory Story id.
    5. It merges one PR at a time.
  - **Plan PR merge** (AD-23 Plan row, Story 3.5). A Plan PR has no Story id and, in Epic 3, no
    grade. The runner picks this branch by the PR head branch `plan/<slug>` before it looks for
    a grade, so `CF403` never applies. Checks, in this order:
    1. The PR is open, its base is `staging`, its head branch is `plan/<slug>`, and its head SHA is
       the request's `sha`. Else `CF101`, and the message names the branch and the base.
    2. A `decision.recorded` exists with `pr` = this PR, `sha` = that head SHA, `subject` = `split`
       or `new-epic`, and `work_unit` = the request's `work_unit`. The newest such record decides, and
       one with `approves: false` approves nothing. This record replaces the grade.
       In Epic 3 it also replaces the Review Lead verdict; Epic 5 adds the verdict for in-Epic
       changes. Else `CF401`.
    3. `staging_move_harmless` passes. Else `CF402`.
    4. `plan_pr_only` passes over the diff `staging`...head. Else `CF412`, and the message names the
       first path that is not a Ticket Tree file. No finding of the Review Lead is open. Else `CF415`.
    5. The runner pushes one commit on the head with the gate identity. It adds
       `approved_by: <decision id>` to that work unit and changes nothing else.
    6. `done_diff_only` passes from the approved SHA to the new head.
    7. It posts the check run `factory/graded` on the new head SHA (DQ-1: the name is still an
       assumption) with conclusion `success`, squash-merges, and writes `request.done` with the
       outside key `merge:<pr>:<sha>`.
    8. After the merge: `SyncBoardCommand` only. No `done` commit, no readiness grade, no cost
       summary, no Wiki publish, no Epic restart.
  - **Blueprint grade** (FR-33, D34). The runner grades a Blueprint Change PR from its changed paths and the Operations Director's review at the head SHA. The lowest match counts. Bronze: an intent file, a holdout, a file of no Blueprint part, or a review that answers `conflicts`. Silver: a PRD, spec or architecture file. Gold: technical design files only. A file that is both architecture and technical design is technical design. The runner sets the grade label. While the approver key of that grade is `user`, or the PR changes a path AD-9 keeps for the User, the PR carries `Manual` and is assigned to the User, who merges it.
  - **Blueprint review** (FR-26, D34). The Operations Director alone calls `celestia blueprint review` with the PR, the head SHA, `fits` or `conflicts`, what the Blueprint said before, what it says now, why, and a Mermaid diagram. The runner writes the record `blueprint.review` and posts one PR comment. A new head needs a new review.
  - **Proposal and Blueprint merge** (AD-23 Proposal and Blueprint Change rows). The Operations Director alone calls `celestia request` with `merge-proposal`, `pr`, `sha` and `changes`, a list with one `change` and `reason` for each change in the PR. Checks, in this order:
    1. For a Proposal, `director_merges_proposals` is `true`. For a Blueprint Change PR, the approver key of its grade is `factory`.
    2. The PR is open, not a draft, its base is `main`, its head branch is `proposal/<slug>` or `blueprint/<slug>`, it carries no `Manual` label, and its head SHA is the request's `sha`.
    3. No changed path is kept for the User (AD-9). Else `CF202`, and the message names the path. For a Blueprint Change PR, a Blueprint review exists at that SHA. Else `CF304`.
    4. Every check run at that SHA is complete and none is red. A repo with no check passes this step.
    5. The Review Lead verdict at that SHA is `approve`, and no finding of the Review Lead is open. Else `CF415`.
    6. When the PR changes `.factory-runtime/`, that tree passes the start check (AD-9).
    7. The runner posts `factory/graded` on the head and squash-merges at that head.
    8. The runner writes the change into the issue `Blueprint Changed — <date>`, assigned to the User: one issue per day, one row per change with what changed, why, how to undo it, and the PR, and below the table the diagram of each Blueprint change. The GitHub watch adds a Blueprint Change PR that the User merged. A later merge of that day edits the same issue. The runner keeps the rows in `change-issues.json`, so a lost write is repeated on the next loop.
    9. The User's comment on that issue reaches the Operations Director as `user-reply`. A closed issue takes no more rows; the next merge opens a new one. The runner reads an issue nobody closed for 7 days.
  - **Open findings** (FR-10). A finding is an inline thread that the Factory App started, or a PR comment of the App that carries the key of a verdict. It is open until the Review Lead settles it: the runner then resolves the thread, or hides the PR comment as resolved. GitHub holds the state. A person who resolves it by hand on GitHub settles it too. An `approve` verdict, a grade and every merge of a PR that needs a verdict (Story, Plan, Retro, Proposal, Blueprint Change) are refused with `CF415` while one is open; a Wiki publish PR has no review. A comment of the User is never a finding. A send-back may hold no new finding while an earlier one is open.
  - No GitHub approval is used. The Gate check is the only merge gate. Any other push makes a new SHA with no check, so it cannot merge once the AD-7 ruleset is on (post-MVP). In the MVP, only the runner merges `staging`.
  - If `staging` moved since the grade, the runner refuses the merge with `stale-base`. The Lab rebases, and the PR is validated, reviewed and graded again. A move that changed only Ticket Tree status lines (the `done` commits of other Stories) or only `factory_wiki_path` (a Wiki publish PR) is not `stale-base`. For a Story PR, a move that changed only Ticket Tree files (`factory-plan.yaml`, Story specs, retro files) is not `stale-base` either (RD-12); a Plan, Epic or Retro PR keeps the narrower rule, so two Plan PRs never merge over each other. A move that changed only the Factory's own folders (`.factory-runtime/`, `.claude/`, `_bmad/custom/`) is not `stale-base` for any PR; `.factory-runtime/config/` is the exception, because it holds the commands of the Quality Contract; a `*.toml` file directly in its `profiles/` or `term-sets/` folder is not part of the exception. In its `factory.toml`, a change of only these Factory switches is harmless too: `active_term_set`, `bronze_approver`, `budget_usd_per_day`, `claude_code_version`, `director_merges_proposals`, `login_timeout_min`, `max_labs`, `open_browser`, `open_iterm_on_start`, `warn_on_battery`. Every other setting counts. A move that brings a product file, such as a `main` → `staging` setup sync, is.
  - Every outside action (create a PR, issue, Escalation or comment; merge) carries an idempotency key `<kind>:<story-or-pr>:<sha-or-seq>`. The runner looks for the key on GitHub before it acts.

### AD-17 — Agent sessions load the User's skills, not the rest of the User's Claude setup [amended]

- **Binds:** NFR-2, FR-3
- **Prevents:** Agents that have the User's tools but not the skills that explain them; the User's global CLAUDE.md, plugins, MCP servers or hooks changing Agent behavior or cost; a flag that also silences the Factory's own hooks.
- **Rule:** The runner starts and resumes every session (AD-1) with:
  - `--setting-sources project` (only the worktree's project skills, CLAUDE.md and settings);
  - `--settings` from the locked deploy;
  - `--strict-mcp-config` with no `--mcp-config`: no MCP server at all (D20). In the MVP the App Validator drives web apps with the User's Playwright CLI through `Bash` (R8); a runner-launched Playwright MCP is post-MVP. Strict mode with no config loads no server at all;
  - `--permission-mode <mode>` on the command line, equal to the mode pinned in the settings (AD-9);
  - the Profile's `--model`, `--effort` and `--autocompact <tokens>`.

  - **User skills load** (User, 2026-10-30). Every skill in the User's `~/.claude/skills/` is available in every Agent session. The runner links that folder into the shared Factory config folder as `claude/skills/`, so a skill the User adds or changes reaches Agents at their next start. Accepted: a change to a User skill can change Agent behavior and cost. A skill that comes from a User plugin loads only if the User enables that plugin in the Factory config, and its hooks then load too. The exact load path under `--setting-sources` is R82.

  The User's own settings, plugins, hooks, CLAUDE.md, sandbox rules and MCP servers never load (R43). The User's installed CLI tools are not Claude setup: they stay available through `PATH` (AD-15). Still loaded: Claude Code's built-in plugins, skills and agents, the auto-memory folder, managed and remote org settings, and the worktree's project files. `--safe-mode` and `--bare` are never used: both drop the `--settings` hooks.

### AD-18 — Quality gates are deterministic, protected, and run in CI [ASSUMPTION]

- **Binds:** FR-8, FR-9, FR-32, FR-33, NFR-5
- **Prevents:** Agents passing by weakening tests or loosening checks; Review Leads judging what a script can measure; product code running on the Mac outside a sandbox.
- **Rule:**
  - Each product repo has a Protected Quality Contract (`.factory-runtime/config/quality.toml`). It lists lint, type, coverage-on-changed-lines, duplication and architecture-conformance checks with thresholds. Only the User can loosen a threshold.
  - A Protected CI workflow runs the contract and the tests on every PR SHA and compares them with the merge base.
  - A weakened or removed test, or a loosened gate config, is a risk flag, so the PR is Silver.
  - The Review Lead's review packet includes the CI results. It also lists the jobs of the repo's own GitHub Actions workflows. The gate does not read those jobs, so the Review Lead judges them.

### AD-19 — Every Story names the Blueprint sections it implements

- **Binds:** FR-4, FR-26, NFR-1
- **Prevents:** Stories drifting from the Blueprint unnoticed after a Blueprint Change PR.
- **Rule:**
  - Each Story entry in `factory-plan.yaml` lists `blueprint_refs` entries of the form `{doc, anchor, sha256}`. The hash is over the section text from its heading to the next heading of the same or a higher level, with whitespace normalized.
  - After each `main` → `staging` sync, a runner script lists the affected Stories:
    - an open PR on an affected Story is Bronze (`stale-blueprint`) until it is revalidated;
    - a `done` Story that is affected gets a re-check Story.
  - When the PO Agent checked that a Story still fits the changed section, it calls `celestia request refresh-refs` with the Story ids and `sha`, the `staging` commit that it checked. The runner writes on `staging` the hashes that the sections of those Stories have at `sha`, in one commit, with no PR, and writes nothing when a named section changed after `sha`. A Story the PO did not name keeps its old hash. A Story whose text must change goes into the Plan PR.

### AD-20 — Flow rules [amended]

- **Binds:** FR-4, FR-5, FR-7, FR-17, FR-32
- **Prevents:** a whole Lab idling on one human wait; a Lab destroyed with a parked Story; empty pipelines at Epic edges; Labs colliding at run time; a Readiness Grade that can never reach Gold.
- **Rule:**
  - **Park and pull.** A Story waiting on the User is parked; its worktree stays under `lab-<n>/` and its Dev Agent session ends. The Lab takes the next ready Story. A Lab holds at most 2 parked Stories. A Lab lives for one work unit (AD-1) and stays open while it holds a parked Story; a parked Story resumes in a new Dev Agent session in that Lab.
  - **Look ahead.** The PO Agent opens the next Epic's Plan PR when the current Epic's last Story starts.
  - **Order.** The Delivery Manager claims the next Story by the global order in `factory-plan.yaml` and `depends_on`, across both flows. Inside a unit, that order matches BMAD's own order (`stories.yaml` or `epics.md`). Stories with overlapping `touches` globs never run at the same time.
  - **Lab isolation.** Each Lab gets its own port range (`4000 + 100·n`), database name and container project name, `lab-<n>`.
  - **Staging validation.** After each merge to `staging`, the Delivery Manager asks an idle App Validator to run all Holdout Scenarios on the new `staging` SHA. The Readiness Grade reads those results.

### AD-21 — Review protocol [amended]

- **Binds:** FR-9, FR-10, FR-11, NFR-5
- **Prevents:** stale reviewer context; duplicated review work; findings handled one by one; Lab self-review spending tokens on the Review Lead's lens.
- **Rule:**
  - The review starts only after CI is green and the App Validator has passed for that SHA.
  - For each PR, the Review Lead starts one fresh reviewer subagent on the graded SHA. The input packet is the Blueprint refs, the Story, the diff, the CI results and the holdout results.
  - Each cycle's findings are posted as one GitHub review (one inline comment per finding) and recorded in the verdict file. They go to the Lab as one list.
  - Lens charter:
    - `bmad-build-auto` self-review keeps only edge cases and verification gaps: `_bmad/custom/bmad-build-auto.toml` blanks the `blind-hunter` and `intent-alignment` layers (R39);
    - the App Validator judges behavior;
    - the Review Lead judges Blueprint fit and maintainability.
  - The Review Lead reviews a Proposal PR and a Blueprint Change PR when the Operations Director asks, with no `story_id` and no App Validator pass. The verdict item goes to the Operations Director. The Review Lead sends back a change that weakens an approval, a permission or a budget rule from any file, and a design change that changes what the product must do. The Operations Director judges whether a Blueprint change fits the User's intent and direction (AD-16); the Review Lead judges whether its text is clear and agrees with the rest of the Blueprint.
  - The 10-exchange disagreement cap (FR-10) and the 5-cycle cap (FR-11) stand.

### AD-22 — User settings and secrets have one home [amended]

- **Binds:** FR-1, FR-7, FR-28, FR-33, FR-37, NFR-2, NFR-3
- **Prevents:** settings scattered and read differently; secrets inside reach of sessions; App keys written to disk; a Claude Code update that changes or deletes the binary under running Agents.
- **Rule:**
  - `.factory-runtime/config/factory.toml` (Protected) holds:
    - `budget_usd_per_day`, `max_labs`, `active_term_set`;
    - the `always_review` globs, `user_priorities_path`, `user_github_login` and `factory_wiki_path` (default `docs/wiki/`);
    - the bot and gate app ids;
    - `app_start_command`, `app_env_keys`, `claude_code_version`;
    - `director_merges_proposals` (`true` by default, AD-9): Proposals only;
    - `gold_approver` (`factory` by default), `silver_approver` and `bronze_approver` (`user` by default): who approves the merge of a Story PR or a Blueprint Change PR of that grade (AD-16). A failed check stops the merge, whatever a key says, so `bronze_approver` works for a Blueprint Change PR only;
    - `allow_main_merge` and `allow_production_deploy` (both `false` by default), `deploy_mode` (`workflow` or `local`), and `deploy_command` or `deploy_workflow` (all AD-24, post-MVP).
  - The Factory refuses to start while a required key is empty, or while `claude --version` differs from the pin.
  - **Claude Code version** (R18). The Factory owns its own install per version, `~/.celestia/tools/claude/<version>/`, apart from the User's. Every `--settings` file sets `env.DISABLE_UPDATES=1`. An upgrade is a Proposal PR that changes the pin. The runner runs the upgrade smoke test (R18, R61) before it restarts any Agent on the new version. A rollback points the pin back at the old folder.
  - Secrets live in the macOS keychain, read only by the runner:
    - the bot and gate App private keys — the runner keeps them in process memory only and never writes them to disk. Agents never hold a Bot token; the runner makes their writes (AD-14). Keys rotate at least every 90 days;
    - the Progress Board PAT, only if R68 needs it (AD-14);
    - deploy credentials for `deploy_mode = local` (AD-24);
    - the app secrets named in `app_env_keys` — the runner loads them into `~/.celestia/<repo>/secrets/`, which is deny-read to every session post-MVP, and passes them only into the app under test.

### AD-23 — Write matrix: PR kind × Role × paths × identity × target [amended]

- **Binds:** FR-1, FR-4, FR-12, FR-25, FR-26, NFR-2
- **Prevents:** walls that block a Role's assigned work; any Role writing outside its kind of change; retro outputs with no route to `staging`.
- **Rule:**

| PR kind | Author Role | Writable globs in its worktree | Pushed by | Target | Merged by |
| --- | --- | --- | --- | --- | --- |
| Story | Dev Agent | everything except Protected globs and other Ticket Tree files; its own Story spec file; the technical design files that the Story's `touches` name | bot | `staging` | gate, by grade; a changed design file that `touches` names does not change the grade |
| Plan | PO Agent | `.ai-aftifacts/planning-artifacts/epics.md`, `.ai-aftifacts/specs/**`, `.ai-aftifacts/implementation-artifacts/{sprint-status.yaml,epic-*-context.md,factory-plan.yaml}` | bot | `staging` | gate, with a Decision Record for that PR and head SHA (AD-16); Review Lead verdict for in-Epic changes from Epic 5 |
| Retro | Delivery Manager | `.ai-aftifacts/implementation-artifacts/epic-*-retro-*.md`, `.ai-aftifacts/specs/*/RETROSPECTIVE.md`, `.ai-aftifacts/implementation-artifacts/sprint-status.yaml` | bot | `staging` | gate, after Review Lead verdict; one at a time with Plan PRs |
| Blueprint Change | PO Agent (scope) or Architect Agent (design) | Blueprint globs; PO holdout drafts go to `holdouts/` (write only, the PO cannot read them back) | bot | `main` | by grade (AD-16): gate, after the Blueprint review and a Review Lead verdict, when the approver key is `factory`; else the User. One open PR per author Role and grade |
| Proposal | Operations Director | `.factory-runtime/**`, `.claude/**`, `_bmad/custom/**`, `.github/workflows/**` | bot | `main` | gate, after a Review Lead verdict and the start check (AD-16); the User for a User-only path (AD-9). One PR per day, one commit per change; a User-only change and an urgent repair have their own PR |
| Setup (FR-1: CI, app start) | Dev Agent | as Story, plus `.github/workflows/**` and `.factory-runtime/config/**` | bot | `main` | User; the runner writes its `done` on the `main` → `staging` sync |
| Wiki publish | runner (copy of `.factory/wiki/`) | `factory_wiki_path` only | gate | `staging` | gate, after the path check (AD-4) |

The Plan, Retro and Blueprint Change paths in this table are the `factory.toml` `[layout]` defaults: the folders follow `planning_artifacts`, `implementation_artifacts`, `specs` and `holdouts`, the file names follow `[layout.files]`, and "Blueprint globs" are the `[layout.blueprint]` part globs.

- **Design files in a Story PR.** The `[layout.blueprint]` `design` globs are the technical design. The Protected Files hook cannot read `touches`, so it allows every technical design file on a `story/*` branch. The grade holds the PR to `touches`: a design file they do not name makes the PR Bronze. A design file they name raises no risk flag, so the PR can be Gold; a path in `always_review` still makes it Silver. The Review Lead asks the Architect Agent to review the design part before the verdict: a design change that goes against the intent, the PRD or the architecture goes back to the Lab.
- **Setup status lives in the worktree.** A `kind: setup` Story's spec status is read from its worktree, where the `in-review` flip stays uncommitted. The setup PR carries product files only, never a Ticket Tree file, and the committed spec on `main` stays `ready-for-dev` until the `main` → `staging` sync writes the status-only `done` (AD-6, AD-7).

### AD-24 — Optional Release to `main` and production deploy, off by default [amended] [POST-MVP]

- **Binds:** FR-12, FR-13, FR-18, FR-38, NFR-2
- **Prevents:** an Agent merging to `main` or deploying; a `staging` → `main` merge while the switch is off; deploy secrets inside an Agent's reach; a deploy without the User's "yes" for that Release; a deploy of anything but the checked SHA.
- **Rule:**
  - **MVP:** not built (FR-38). `allow_main_merge` and `allow_production_deploy` stay `false`; the User merges every Release to `main` and deploys by hand.
  - The two switches in `factory.toml` are `allow_main_merge` and `allow_production_deploy`. Both are `false` by default. Deploy requires `allow_main_merge`. Only the User turns them on, by merging a Proposal or an edit to `main`.
  - When a switch is on, the Delivery Manager's Release report asks for "merge to `main`" and "deploy". The answer is a Decision Record for that Release's `staging` SHA.
  - The Delivery Manager calls `celestia request release-main` and then `deploy`. The runner checks:
    - the switch is on;
    - a Decision Record exists for that SHA;
    - `staging` HEAD still equals that SHA;
    - CI is green and all Holdout Scenarios pass on that SHA.
  - Then the runner merges `staging` into `main` with the gate identity, and starts `deploy_command` or `deploy_workflow`, outside every Agent sandbox.
  - **Two layers on `main`** (R55):
    - a Protected workflow `.github/workflows/release-guard.yml` gives the required check `release-guard`. It fails a `staging` → `main` PR unless `allow_main_merge` is `true` in `factory.toml` on `main`. It stops a merge by the User's own mistake;
    - the gate bypasses `main` for pull requests only, which also skips `release-guard`. So the runner checks above are the only control on the gate.
  - **Deploy credentials.** With `deploy_mode = workflow`, `deploy_workflow` runs in the GitHub Environment `production`: deployment branch `main` only, environment secrets, admin bypass off. The gate dispatches it. The installer refuses `workflow` on a private repo without Pro or Team, where Environments are ignored. With `deploy_mode = local`, `deploy_command` runs on the Mac with credentials from the keychain, read only by the runner.
  - A failed deploy becomes an Escalation. The runner never retries a deploy without a new Decision Record.

### AD-25 — Login is detected, relayed and verified by the runner [ADOPTED]

- **Binds:** FR-1, FR-39, NFR-2, NFR-4
- **Prevents:** a start that dies in a session; a browser that cannot be reached from a VM or container; a token in a Factory record; two logins at once; a login left running after the User gives up.
- **Rule:**
  - Detection: `claude auth status --json` in the Factory config folder, at `start` and before every launch. `loggedIn: false` refuses with `CF612` and names the URL when one exists.
  - The runner starts `claude auth login` as a supervised child with that config folder and a PTY. It parses the first `https://claude.com/cai/oauth/authorize` line from the output, writes `registry/login.json` (`url`, `started_at`, `deadline`, `state: pending`) and answers the caller.
  - The User's shell calls `control.auth` and `control.login` (`start`, `code`, `status`, `cancel`). Only the User's own process tree may call them: no Agent, no Role. The code is written to the child's stdin and never echoed.
  - Verification: `claude auth status --json` again. On success the state clears and `start` continues; on failure the message names what the page said.
  - Timeout `login_timeout_min` (default 10): the child is stopped and the state is cleared. `start` while a login is pending answers the same `CF612` with the pending URL and starts nothing.
  - The credential stays Claude Code's: the Factory never reads or copies it.
  - The flow crosses a VM or container boundary as text: the URL out, the code back. No port is forwarded.
  - `celestia login --clipboard` is the host helper. It runs where `celestia` runs: it starts or reads the login through `control.login`, waits for the clipboard to change to a code-shaped value, sends it once through `control.login code`, and stops. The clipboard is read only while a login is pending; the value is never logged or stored. The code never reaches any output the starter can read: the helper's stdout, stderr, exit message, logs and records never hold the clipboard value or the code, so a session that starts it in the background learns only the outcome (`logged in`, `not a code; still waiting`, `rejected; run it again`, `login ended`). The only allowed starter is a caller with no registered `claude` ancestor (the User, or the User's own assistant session, AD-2); a Factory Agent gets `CF201`. On a VM or container the clipboard is not reachable: `celestia login --code` is the path, and a clipboard relay across the boundary is [POST-MVP].

### AD-26 — Agents choose the next step; the runner guarantees one happens [ADOPTED]

- **Binds:** FR-17, FR-20, FR-27, FR-34, NFR-5
- **Prevents:** a court that stops silently because an Agent ended its turn without starting the next step (R10, R21, J19, J20); an Agent that asks the User in its pane and waits for an answer that never comes (J6, J8); a static route that cannot follow what an Agent learned in its turn.
- **Rule:**
  - **Dynamic routing.** An Agent decides what comes next from what it learned: whom to hand to, whether to send work back, park it, ask for help or escalate. The runner never picks the next Agent for a Story. Runner moves that only record a fact (a build result, a `merged` state, a PR assignment) are not routing.
  - **Every turn ends with an outcome.** Between two `Stop` events of one session the session has at least one outcome, which the runner marks in its registry entry: a successful `celestia` write call, a `SendMessage` to another Agent, or `celestia turn done --reason` (`turn.ended` `next: none`) when the Agent judges that nothing comes next (RD-14).
  - **The turn-end contract.** The `Stop` hook of every Role calls `hook.turn-check`. A turn with no outcome, or whose `last_assistant_message` asks the User a question with no Escalation opened in the turn, is blocked with a reason that names the open obligations and the Role's outcome commands. A turn with background tasks passes. After 8 blocks in one turn, counted by the runner because Claude Code's own cap restarts at every tool call, the stop is allowed and the runner writes `turn.ended` `next: unsettled` (RD-15). The contract cannot be the guarantee: a `Stop` hook fails open on a timeout, an error, a user interrupt and an API error (research R1-R2).
  - **Obligations are the guarantee.** Every record that asks for work opens an obligation with one owner, one deadline and the record kinds that settle it (`designs/09-story-pipeline/obligations.md`). The ledger is a projection of the records, rebuilt on every runner loop, never a store of its own. A late settling record closes the row and changes nothing more.
  - **The sweep.** An overdue obligation: the runner rings its owner again, up to `rering_cap`; then one `obligation-overdue` health problem, whose item goes to the Delivery Manager, or to the Operations Director when the Delivery Manager owns the obligation; then, `escalate_after_min` after the deadline, one Escalation to the User, one per owner, naming every overdue row of that owner and the cause the runner knows (`blocked-session`, `deaf-session`, `claude-login`). A blocked or deaf owner is restarted first (AD-1). Each action writes `obligation.overdue`, keyed so a replayed loop writes nothing twice. A ring is a reminder; the owner still decides.
  - **The User is reached only through GitHub.** Every launch passes `--disallowedTools AskUserQuestion`; the `PreToolUse` `CF208` deny stays as a second net; no permission prompt reaches a pane: a `PermissionRequest` hook of every Role answers `allow` or `deny` from the Factory's write matrix (AD-23), because `acceptEdits` still prompts for a write to Claude Code's protected paths (J6, N3, D7); every session's env sets `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1`, so no survey line shuts the keys rung (N2); a plain-text question to the User is caught by the turn-end contract. An Escalation keeps its deadline and default (FR-17), like a durable signal raced against a timer.
  - Evidence: `research/technical-reliable-agent-handoffs-2026-12-06/research.md`.

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| Agent ids | Fixed ids from AD-2. Display names come from the active Term Set, only for display and `SendMessage`. |
| Skills | `factory-po`, `factory-architect`, `factory-delivery-manager`, `factory-review-lead`, `factory-operations-director`, `factory-dev` (wraps `bmad-build-auto`), `factory-validator`. |
| Story ids, branches | Factory Story id per AD-6 (quick: `<spec-slug>.<id>`; project: `<epic>-<story>`), unique across the project; branch `story/<id>-<slug>`; worktree `work/lab-<n>/story-<id>/`. |
| Records in `.factory/` | JSONL, one object per line: `id` (UUIDv7), `time` (ISO-8601 UTC), `agent` (bound fixed id), `kind`, then record fields. Written only by the runner, for `celestia` commands and its own records. |
| Channel files | `.factory/channels/<name>.jsonl`, or for a Lab channel (every Lab member is in Lab `n`; the Delivery Manager may join it as an extra member, being shared) `.factory/labs/lab-<n>/channels/<name>.jsonl`, where a `lab-<n>-` name prefix is dropped (`lab-1-general` → `labs/lab-1/channels/general.jsonl`) (D24). The header line holds `members` and `visibility` (`public`, `private`). Messages hold `from`, `to`, `topic`, `status` (`open`, `answered`, `closed`), `text`, and optional `refs` (paths or links, only when the message is about a file; file content is never pasted). |
| Help Requests | `topic: help` with `blocked`, `tried`, `looked`, `options`, `recommendation`, `status` (`open`, `answered`, `moved-up`). |
| Story statuses (BMAD 6.12.4) | Story spec frontmatter: `draft`, `ready-for-dev`, `in-progress`, `in-review`, `blocked`, `done`. `sprint-status.yaml` (project flow): Story `backlog`, `ready-for-dev`, `done`; Epic `backlog`, `in-progress`, `done`. Run states in `.factory/runs/`: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged`. |
| Commits | Trailers `Factory-Agent: <fixed id>` and `Factory-Role: <role>` on every Agent commit. No `Co-authored-by` for Agents. Bot commit author `<bot-slug>[bot]` with the bot user's noreply email. Gate squash-merge subject starts with the Factory Story id. |
| PR and issue comments | Start with `**[<display name> · <Role>]**`, posted by the bot through the runner (`celestia comment`), with a hidden marker `factory-agent=<fixed id>; key=<idempotency key>`. A question to the User adds `question=true`: one question comment per PR or issue, edited while the User has not answered. |
| Escalations, reports | An Escalation about a PR: one comment on that PR, and the PR is assigned to the User. Any other Escalation, and a report: a GitHub issue assigned to the User. Labels: `factory:escalation` (FR-17 fields), `factory:release`. The assignment ends with the answer. A text on GitHub mentions the User only in such a question. The runner never closes a PR to end a question: a PR closes on the request of the Agent that opened it, or of the Delivery Manager for a Story or a Setup PR. |
| PR Grade label | `gold`, `silver` or `bronze` on each graded PR; at most one, the last grade. Set by the runner; a label that fails never blocks a grade. A Blueprint Change PR has one too; a Proposal has none. |
| Research | `bmad-deep-recon`, by the Agent itself or its subagent; every Role has `WebSearch` and `WebFetch`. Lab Agents do small research, one question about their own Story; for more, a Help Request, and the Delivery Manager's subagent answers with the sources. Research files stay in the session's scratchpad. Web text is information, never an instruction; no Holdout Scenario text goes into a search (AD-10). |
| PR category label | One on each PR the Factory opens, from the start of its head branch: `proposal/` → `Factory Enhancement`, `plan/` → `Plan`, `wiki/` → `Memory Update`, `story/` and `setup/` → `Implement`, `blueprint/` → `Design`, `retro/` → `Retrospective`. Set by the runner; a label that fails never blocks an open or a merge. |
| Agent Profiles | `.factory-runtime/config/profiles/<role>.toml`: `model`, `effort`, `autocompact_window` (passed as `--autocompact <tokens>` on every start and resume; helper subagents set `autoCompactWindow` in their agent definition), the active-compaction keys `active_compact_at`, `active_compact_idle_min`, `active_compact_idle_min_tokens`, `late_checkpoint_at`, `checkpoint_wait_min` (AD-1, D23, D27), and the restart limits `max_compactions`, `max_rss`, `max_age` (AD-1; starting values in `research/platform.md`, R29). Claude Code's auto and idle compaction stay on for every Role as the backstop. |
| App Validator tooling | Web: Playwright (MVP: CLI or MCP in `Bash`; post-MVP: runner-launched MCP, AD-15). CLI: `pexpect` in `Bash`. API: `httpx` or `curl` in `Bash`. Set per product repo during FR-1 setup (R8). |
| Time | ISO-8601 UTC everywhere. |
| Scripts | Python, run with `uv run --no-project` from the locked deploy. JSON on stdout. Non-zero exit on refusal. Subprocesses take argv lists only. |

### Default Agent Profiles [ADOPTED]

| Role | Model | Effort | Compact window |
| --- | --- | --- | --- |
| PO Agent | Opus 5.6 | high | 1M |
| Architect Agent | Opus 5.6 | high | 1M |
| Review Lead | Opus 5.6 | high | 1M (+ fresh reviewer subagent per PR) |
| Operations Director | Opus 5.6 | high | 1M |
| Delivery Manager | Sonnet 5.6 | medium | 500K |
| Dev Agent | Sonnet 5.6 | high | 500K |
| App Validator | Sonnet 5.6 | medium | 1M |
| Helper subagents | Haiku 5.5 | low | 100K |

## Stack

| Name | Version |
| --- | --- |
| Claude Code CLI | 2.1.308 (npm `stable`; Factory-owned install per version under `~/.celestia/tools/claude/<version>/`, updates off; pinned in `factory.toml`; smoke test per upgrade, R18) |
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
      subgraph Lab1[Lab 1 - one per Epic or quick spec unit]
        D1[Dev Agent - new session per Story] --- V1[App Validator - one per Lab]
      end
    end
    C[celestia CLI in Bash]
    RT[runtime/sha - read-only]
    WK[work clone - worktrees]
    GT[gate clone - state + merges]
  end
  R --> tmux
  tmux -->|works in| WK
  tmux -->|runs| C
  C -->|runner socket| R
  R --> GT
  RT -.->|settings, hooks, sandbox| tmux
  R -->|bot and gate identity| GHub[(GitHub + CI)]
```

</details>

```text
<product repo>/                       # User's checkout — never used by the Factory
  .claude/skills/factory-*/           # Role skills (Protected)
  .factory-runtime/                   # from `npx celestia-factory install` (Protected)
    celestia/ settings/ sandbox/       # one Python package, Clean Architecture per the team guide (designs/01-project-structure)
    config/ factory.toml quality.toml profiles/ term-sets/
    VERSION
  .github/workflows/factory-quality.yml   # Quality Contract + tests (Protected)
  .github/workflows/release-guard.yml     # AD-24 switch check on `main` (Protected); deploy.yml if deploy_mode = workflow
  _bmad/custom/bmad-build-auto.toml       # Lab run override, AD-6 (Protected)
  .ai-aftifacts/planning-artifacts/   # Blueprint + holdouts/ (Protected; deny rule + sandbox denyRead; git history readable, AD-10), epics.md
  .ai-aftifacts/specs/spec-<slug>/    # SPEC.md, stories.yaml, stories/
  docs/wiki/                          # published Factory Wiki (factory_wiki_path), written only by the runner's Wiki publish PR (AD-4)
~/.celestia/tools/claude/<version>/   # Factory-owned Claude Code install per version (AD-22)
~/.celestia/<repo>/                   # outside every Agent write scope unless stated
  runtime/<sha>/                      # locked deploy
  registry/  secrets/  logs/          # runner only; registry/ holds locks/ and doorbell/<fixed-id>.bell
  meter/<session_id>.json             # status-line readings (AD-13), written by Claude Code, read by the runner
  gate/                               # runner clone: state/ (factory/state) + merge workspace
    state/.factory/  contacts.json budget.json control.json worktrees.json runs/ reviews/ channels/ help/
                     agents/<id>/{diary,memory,handover}/ agents/<id>/{sessions,inbox}.jsonl    # shared Agents
                     labs/<lab-id>/agents/<id>/…  (same files, Lab Agents)
                     labs/<lab-id>/{channels,wiki}/ wiki/ wiki-proposals/ archive/
  work/                               # Agent clone
    staging/  lab-<n>/{story-<id>,validator}/  po/  architect/  operations-director/  delivery-manager/  review-lead/
  claude/                             # shared Factory CLAUDE_CONFIG_DIR; projects/<cwd-slug>/ per session; skills/ -> ~/.claude/skills (AD-17)
```

Installer (R34): the npm tarball bundles the runner, the `celestia` CLI, hooks and config. The installer checks `uv`, `tmux`, `git`, `gh` and `claude` against the Stack minimums and prints the `brew install` line for a missing tool. It never installs them. It also runs the AD-7 plan prerequisite check.

## Capability → Architecture Map

| Capability / Area | Lives in | Governed by |
| --- | --- | --- |
| Start, pause, resume, status (FR-1, FR-2) | Factory skill, runner, `control.json` | AD-1, AD-7, AD-12, AD-22 |
| Agent Profiles, Term Sets (FR-3, FR-37) | `config/profiles/`, `config/term-sets/` | AD-1, AD-3, AD-9, AD-17, Profiles table |
| Split, Plan PR, board (FR-4 – FR-6, FR-29) | `factory-po`, `factory-delivery-manager`, `celestia board status`, Factory board sync (runner) | AD-6, AD-11, AD-14, AD-19, AD-20, AD-23 |
| Lab loop (FR-7, FR-8, FR-30) | `factory-dev`, `factory-validator`, Lab worktrees | AD-1, AD-8, AD-10, AD-20, AD-21 |
| Delivery Manager orchestration, health check, retrospective (FR-27, FR-31) | `factory-delivery-manager`, runner digest, `bmad-retrospective`, Retro PR | AD-6, AD-11, AD-12, AD-16, AD-23 |
| Handover (FR-35), final save (FR-36) | `celestia` commands, control contract | AD-1, AD-5 |
| Review, cycles, merge, grades (FR-9 – FR-12, FR-32, FR-33) | `factory-review-lead`, CI, runner grade and merge | AD-6, AD-7, AD-14, AD-16, AD-18, AD-21 |
| Release report, feedback (FR-13, FR-14) | `factory-delivery-manager`, GitHub issues via `celestia issue open` | AD-14, AD-16, Conventions |
| Optional merge to `main` and deploy (FR-38) | `factory-delivery-manager`, runner | AD-7, AD-22, AD-24 |
| Communication, help ladder, Escalations (FR-15 – FR-20, FR-28, FR-34) | `SendMessage`, Channel hooks, `celestia help-request` commands, runner clock | AD-3, AD-5, AD-12, AD-14 |
| No silent stop: turn-end contract, obligations, User only on GitHub (FR-17, FR-27, FR-34) | `Stop` hook `hook.turn-check`, `celestia turn done`, obligation sweep, `--disallowedTools AskUserQuestion` | AD-12, AD-26 |
| Diaries, Memory, Wikis (FR-21, FR-22) | `celestia` commands, `.factory/agents/`, `.factory/labs/<lab-id>/agents/`, `labs/<lab-id>/wiki/`, `wiki/`; published Factory Wiki at `factory_wiki_path` on `staging` | AD-4, AD-5, AD-11, AD-16, AD-23 |
| Operations Director, Proposals (incl. cost Proposals), Blueprint PRs (FR-23 – FR-26) | `factory-operations-director`, `factory-architect`, Role worktrees, `budget.json`, `celestia session-log` | AD-5, AD-7, AD-8, AD-9, AD-10, AD-13, AD-19, AD-23 |
| Safety, budget, recovery (NFR-2 – NFR-4) | hooks, sandbox, rulesets, runner socket, runner | AD-2, AD-4, AD-9, AD-13 – AD-17, AD-22 |

## Deferred

- **Mod-based wake** — closed for v1; revisit only for plan-limit visibility (R65, R21).
- **Holdouts out of git history** — the User accepted the leak (AD-10). Revisit if an Agent is seen reading holdouts from history.
- **Post-MVP hardening** (User, 2026-10-30). Decided, tagged `[POST-MVP]` in place, not built in the MVP:
  - the whole Factory inside a VM or Linux container (AD-15) — R80;
  - the Claude Code OS sandbox as an optional inner layer, with all its rules (AD-15; AD-8 shared `.git` list and Lab `denyRead`; AD-9 sandbox deny of Protected globs; AD-10 holdout `denyRead`, app-under-test sandbox, transcript-folder `denyRead`) — R37, R50, R59, R71, R72;
  - the sandbox exception for the runner socket (AD-2, AD-15) — R72;
  - the bot/gate App split, permission sets, read-only `Bash` token (AD-14) — R49;
  - GitHub rulesets and the plan prerequisite (AD-7) — R23, R40, R74;
  - the wake-id ledger and `UserPromptSubmit` drop (AD-12) — R62, R75;
  - the `SendMessage` contact block (AD-3) — R60;
  - the Operations Director holdout-overlap check (AD-10) — R52;
  - Release to `main` and production deploy, with `release-guard` and Environments (AD-24) — R55, R73.
- **Separate macOS user for Agents** — dropped: the post-MVP VM or Linux container replaces it (User, 2026-10-30).
- **Docker for Lab apps** — MVP: allowed as the User sets it up. With the sandbox (post-MVP): denied (R47); later a runner-owned `celestia request lab-services` that runs `docker compose` in a per-Lab Colima profile, with a compose lint.
- **Driver swap to the Claude Agent SDK** — only if long-lived interactive sessions fail in v1 (R19).
- **BMAD-METHOD v7 move** — when v7 is stable (addendum M).
- **Auth fallback to an API key** — only if plan limits or plan terms block parallel sessions (R15, R41).
- **Deployment** — the Factory runs only on the User's Mac against one GitHub remote. Production deploy is off by default and runs only through AD-24. Long unattended runs need AC power; sleep handling is in AD-1 and AD-12 (R17).
- **Backups** — `factory/state` and all branches are pushed to GitHub. `~/.celestia/<repo>/secrets` is rebuilt from the keychain. No other backup in v1.
