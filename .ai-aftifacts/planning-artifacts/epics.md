---
status: final
stepsCompleted: [1, 2, 3, 4]
inputDocuments:
  - .ai-aftifacts/planning-artifacts/prds/prd-celestia-factory-2026-10-29/prd.md
  - .ai-aftifacts/planning-artifacts/prds/prd-celestia-factory-2026-10-29/addendum.md
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/00-c4/README.md
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/README.md
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/README.md
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/07-sequences/README.md
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/09-story-pipeline/README.md
  - tests/uat/run/2026-11-10-04/summary.md
---

# celestia-factory - Epic Breakdown

## Overview

This document provides the complete epic and story breakdown for celestia-factory, decomposing the requirements from the PRD, UX Design if it exists, and Architecture requirements into implementable stories.

Requirement ids keep the PRD numbering (`FR-1` … `FR-38`, `NFR-1` … `NFR-6`) so every story traces back to the PRD. Where the PRD and the architecture disagree, the architecture spine wins (design package "PRD corrections" P1–P5). Scope is the v1 MVP: rules tagged `[POST-MVP]` in the PRD or the spine are listed but not planned as stories.

## Requirements Inventory

### Functional Requirements

**Run on BMAD-METHOD**

- FR-29: The Factory reads and writes planning documents in BMAD-METHOD v6.12.4 formats and folders. It supports both flows mixed in one project: quick flow (`bmad-spec` folder: `SPEC.md`, ordered `stories.yaml`, one story spec per Story) and project flow (`epics.md`, `sprint-status.yaml`, one compiled epic context per Epic, one story spec per Story). The PO Agent picks the flow per requirement and records why. One Factory file (`factory-plan.yaml`) lists every work unit with its flow and every Story in one global build order with Factory fields (dependencies, code areas, Blueprint links, kind). Each work unit counts as an Epic for split approval, retrospective and restart. BMAD files keep BMAD's format and location.
- FR-30: Each Lab builds one Story per run with `bmad-build-auto`. Story status follows BMAD values (`draft`, `ready-for-dev`, `in-progress`, `in-review`, `blocked`, `done`). A Lab run ends at `in-review` or `blocked` and never marks `done`. `done` is set only by one status-only commit on top of the graded version during the merge. A Story `blocked` by an intent gap goes to the Delivery Manager, who routes it to the PO or Architect Agent or raises an Escalation. Deferred work goes to the Delivery Manager, who drops it with a reason or asks the PO Agent to add Stories.
- FR-31: The Delivery Manager picks the next ready Story from the Ticket Tree by build order and dependencies and starts a Lab on it. It honors plan and done checkpoints. At the end of each Epic the Factory runs the BMAD retrospective; the Operations Director uses it. The Ticket Tree is the source of truth; the Progress Board mirrors it.

**Start and control**

- FR-1: The User starts the Factory by asking Claude Code, through the `factory` skill, with a Blueprint path. Missing intent, PRD, architecture or technical design: the Factory says what is missing in plain words and does not start. Missing spec or Holdout Scenarios: one warning. Missing CI or an Agent-usable app start: the PO Agent plans setup Stories first (Readiness Grade below Silver).
- FR-2: The User can pause, resume and ask status in plain words. Pause lets running Stories finish their current step; no new Story starts. After a crash or restart, resume continues from the last recorded state with no Story lost or done twice. The Factory keeps working with Claude Code closed, while the Mac is on.
- FR-3: Model, effort and compaction threshold are set per Role (Agent Profile). Each Agent runs with its Role's Profile; the Diary records which Profile ran. Each Role has its own threshold.
- FR-37: Term Sets in `.factory-runtime/config/term-sets/` (Protected) map Roles and terms to display names and hold the Lab naming prompt. Teyvat (default) and Enterprise ship; the User can add one. The Delivery Manager generates Lab and member names at each Epic start, never reused in a project. Every Agent has a fixed internal id; stored data uses the id, so names change only what is shown.

**Plan and split**

- FR-4: The PO Agent splits the Blueprint into Epics and Stories with checkable acceptance criteria and dependency links. Every Story traces to a Blueprint section. Each Story gets its own branch and working copy; Stories that touch the same code area run one after another.
- FR-5: The PO Agent sends the first split with a plain-words read-back and one list of gaps, including the "always review" areas (or a note that none are named). The User approves once before any code (Decision Record). Changes inside an Epic need no approval; a new Epic does.
- FR-6: Epics, Stories and status stay in sync with the GitHub Progress Board through the Factory's own board sync (not `github-sync`). Every Story has a GitHub issue. After each merged Plan PR the runner runs a full sync from `factory-plan.yaml`, `epics.md`, `SPEC.md`, `stories.yaml`; it never writes BMAD files. The Delivery Manager updates Story status on every change (`celestia board status`, runner executes, P3). Board writes use the Factory App; fallback is a Projects-only PAT in the keychain.

**Lab build loop**

- FR-7: A Lab claims one Story at a time; only its Dev Agent writes code. Two Labs never claim one Story. The App Validator never changes product code. v1 runs one or two Labs; maximum is a User setting (default 5). The Factory keeps a list of every Lab working copy (Story, branch, unsaved work). Shared Agents can read any Lab working copy, never change it.
- FR-8: A Lab loops plan → code → test → self-review → app validation until acceptance criteria, Holdout Scenarios and CI pass, then opens a PR linked to the Story. The Dev Agent writes what it understood before coding. The App Validator uses the app like a user and runs Holdout Scenarios. The PR states what was built, decided and why. After 3 failed loops the Lab reports to the Delivery Manager, who replans once, then raises a rescue Escalation. A lighter loop for small Stories never skips the App Validator or the Review Lead.
- FR-27: Every 15 minutes the Delivery Manager health check covers stuck Labs, claims with no progress, dependencies changed by a Blueprint Change PR, and a failing Staging Branch. It fixes or asks the PO Agent for Stories; it escalates only what it cannot fix.
- FR-35: The Delivery Manager and the Review Lead start a fresh session before each Epic. Before the restart each writes a Handover Note in its Diary (DM: Stories in progress, open Help Requests and Escalations, owed answers, decisions, lessons, risks, next start point; RL: PRs in review with cycle counts, open threads, Silver PRs waiting, repeated findings, agreed Blueprint readings, risks). The restart happens after the last Story is merged or parked, before the first Story of the next Epic. The new session reads its Handover Note first. The DM promotes lasting parts to Lab Wikis and asks the Operations Director to add Factory-wide lessons.

**Review and Review Cycles**

- FR-9: The Review Lead approves or sends back each PR against the Blueprint, the Story criteria and the Holdout Scenario results. It reviews every changed file and line. Each finding is its own inline comment where possible; no bundled points; the overall message is short (verdict and count). Every comment cites its basis. The Dev Agent never sees holdout content (plain files in the repo, guarded by a permission rule; MVP accepts the `Bash` and git-history leak). The App Validator shares only scenario id and pass or fail. The Review Lead uses a different model from the Dev Agent.
- FR-10: The Delivery Manager can ask the Review Lead why, contest a comment as out of scope, or send a fix plan to the Lab. Each exchange stays in that comment's thread. No PR Grade until every thread is agreed. After 10 exchanges, or earlier when talk will not help, the DM raises an Escalation with both views and the code quoted.
- FR-11: After five Review Cycles without approval, the Delivery Manager raises a rescue Escalation showing what was tried and where the Review Lead and the Lab disagree.
- FR-12: A PR merges into the Staging Branch only through its PR Grade: Gold automatically, Silver after the User approves. Only the reviewed version merges (except the status-only `done` commit). No Agent can push to or merge into `main`; the User moves a Release to `main` by hand.
- FR-33: After the review and before any merge, each PR gets a PR Grade by yes/no rules. Gold: CI green, App Validator passed every criterion and Holdout Scenario, Review Lead approved with no open findings, no risk flag. Silver (User reviews): Gold checks pass but a risk flag is raised: "always review" area, unplanned dependency or major upgrade, breaking or unsafe schema or public API change, weakened or removed test or loosened Quality Contract check. Not flags: compatible upgrade, minor safe schema or API change, PR size, cycle count. A planned dependency still raises the flag, because no record holds the plan's dependency list; the DM explains in the PR thread why the dependency is planned. Bronze: any check fails; back to the Lab as one Review Cycle. For Silver, the runner asks the User in one PR comment with the flags and the code quoted. The PR shows its last grade as one label: `gold`, `silver` or `bronze`.
- FR-32: After every merge to the Staging Branch, the repo gets a Readiness Grade by yes/no scripts. Bronze: README, `.gitignore`, Blueprint. Silver: Bronze + CI workflow, PR template, Agent-usable app start. Gold: Silver + CI passing on staging + all Holdout Scenarios passing. A drop makes the DM ask the PO Agent for a fix Story at the front of the order, without asking the User. The Factory records which merge lowered the grade and which fix restored it.

**Release and feedback**

- FR-13: The Delivery Manager reports a finished Feature (MVP or Epic) to the User in plain words as a GitHub issue assigned to the User: what was built, how to try it, what to look at. No internal Factory detail.
- FR-14: Each issue the User files against a Release becomes a Story and runs through the normal loop.
- FR-38: `[POST-MVP]` Optional Factory merge to `main` and production deploy (`allow_main_merge`, `allow_production_deploy`, both off). Not built in the v1 MVP.

**Communication**

- FR-15: Before a question goes up a level, the asker records where it looked and what it found; the receiver rejects a question without it. The searched documents never include Holdout Scenarios.
- FR-16: Lab Agents ask their Lab, then the Delivery Manager; never other Agents or the User. Only the Delivery Manager, the Review Lead and the Operations Director raise Escalations. The PO and Architect Agents reach the User only through Blueprint Change PRs and the split read-back. The DM decides when the team cannot agree; it asks the User only when the choice changes the Blueprint's meaning or is hard to undo.
- FR-34: Help ladder: (1) look it up, (2) ask the Lab `general` Channel, (3) ask the Delivery Manager, (4) the DM escalates to the right higher Agent or to the User. Each step has 5 minutes. A helper answers in 5 minutes or replies "working on it, N min"; silence moves the request up. Triggers: build `blocked`, 3 failed tries, unclear goal, documents disagree, missing tool/access/secret, budget used up, stuck discussion. Every Help Request has blocked, tried, looked, options, recommendation and a status (open, answered, moved up). PO and Architect start at step 3. No step skipped; no stronger-model retry. The Operations Director reads all Help Requests daily.
- FR-17: Each Escalation is one comment on the PR it is about, with the PR assigned to the User, or a GitHub issue assigned to the User when it is about no PR. It holds a plain question, short context, options, recommendation, default, whether the default is safe, and a deadline (24 h unless stated). The User is notified only for decisions and rescues. After the deadline the safe default is used; otherwise the Story waits while other work continues. One open question per PR or issue: edited while the User has not answered, else a new comment.
- FR-18: Only a Decision Record counts as approval. The User may say "yes" on GitHub or in an Agent's session; the Agent that heard it writes the record (question, User's words, where, which Agent). Every record is posted on the related issue or PR. A Decision Record never replaces the User's own merge into `main`.
- FR-19: Every Agent-to-Agent conversation is written to a Channel file, a PR thread or a GitHub issue. PR decisions and questions to the User about a PR go in the PR. An issue is opened per Story, per Escalation about no PR, per User-found problem, and per lasting decision. Agents write Channels only through `celestia channel` commands; the runner checks membership and append-only (P1). Each entry has sender, receiver, time, topic, status; text inline; `refs` only for files.
- FR-20: Every message to the User is clear in under 30 seconds. Code is quoted inline, never a file and line alone. The point comes first: what happened, what is needed, the recommendation. Covers Escalations, Release reports and PRs the User reads (short summary first).
- FR-28: Every Agent reads User Priorities and the Blueprint's terms before work and uses those terms the same way everywhere.

**Memory**

- FR-21: Every Agent writes its own Diary: dated journal, decisions with reasons, lessons.
- FR-22: Each Lab and the Factory have a Wiki with an index, an append-only log and topic pages. Lab Wikis are shared (Lab Agents and the DM write, with a link back). The Factory Wiki has one owner, the Librarian (Operations Director), fed by Wiki Proposal files that it sorts at each wake-up. Curators keep Wikis consistent (index, links, duplicates, lint). A lesson needs evidence (Decision Record, User issue, or a merged PR that passed all checks). The Factory Wiki is published to the Staging Branch so it reaches `main` with each Release; Lab Wikis are not.
- FR-36: Before any session ends (Epic restart, pause, end of Story run, end of daily run), the Agent does a final save. Shared Agents update Diary and Agent Memory and send a Wiki Proposal (the DM also updates Lab Wikis); Lab Agents update Diary and Lab Wiki. A session does not end until its final save is written; a crash skips it and the next session starts from the last saved state.

**Self-improvement**

- FR-23: The Operations Director runs once a day: analyzes efficiency from history, progress, Diaries and metrics; researches best practice; writes a short report. Cost is judged per finished Story across all rounds and Roles. The report shows cost per merged PR and per Story by Role, with rounds and Profiles, and looks for waste (wrong model/effort/window, late compaction, repeated reads, double review, LLM turns a script could do, long help chats, idle sessions). Every Claude Code session id is recorded forever; transcripts are kept 30 days. Agent work review reads only the Story's slice of a session log, when a Story costs much more, hits rescue or the cap, a metric drops, after a merged Proposal, and one sampled Story per Lab per day. Results go to the report, Lessons, Wiki Proposals, interviews or Proposals.
- FR-24: The Operations Director interviews any Agent in a Factory Channel; the daily report has a summary.
- FR-25: The Operations Director opens Proposals (Factory rules, Agent Profiles, skills) as small PRs with evidence and an expected metric effect. For a Blueprint finding it asks the PO or Architect Agent. A cost Proposal states the expected cost per finished Story and quality effect and must not lower SM-2, SM-3, SM-5 or SM-8; a drop after merge triggers a rollback proposal. Proposals are checked on past finished cases first. Only the User merges. The next report shows whether the metric moved; every merged Proposal can be rolled back.
- FR-26: The PO and Architect Agents open a Blueprint Change PR when the Blueprint is unclear, wrong or missing something. Blocked work waits; other work continues. After the User merges, the PO Agent re-checks planned Stories and updates the affected ones.

**Fixes from a live run (2026-11-10)**

- FR-40: The PO stops for the User's split approval before it opens the Plan PR, and records that answer as the Decision Record on that PR. No Plan PR opens without the question, and the User's answer is the only thing that lets it merge.
- FR-41: A fresh court holds `.factory/contacts.json` before any Agent's first turn, filled from the Roles that started, so every Agent can message its contacts from its first minute.
- FR-42: The plan names a spec path the PO can actually write. When BMAD is not installed in the product repo, the plan says so before the User approves it, and the Plan PR head does not change after the approval.
- FR-43: `celestia stop` names the Agent it is waiting for and how long it has waited, at least every 5 s, so the User can tell a slow save from a hung stop.
- FR-44: `celestia auth` answers before a runner exists, so the User can check the Claude Code sign-in before the first `start`.
- FR-45: The two tmux windows open as two tabs on iTerm2 3.7.x, or the CLI names the setting that turns it on, so the User sees the court as one window.

### NonFunctional Requirements

- NFR-1 Traceability: every decision traces from a Story to the Channel, PR or issue where it was made, and to the Blueprint section behind it.
- NFR-2 Safety: no Agent writes to `main` or to secrets. Protected Files change only through a PR the User merges. MVP enforcement: tool permissions and hooks only (OS sandbox and GitHub rulesets are post-MVP). Agents run in the User's Mac environment with the User's tools. Agents act on GitHub with the Factory App identity, never the User's account.
- NFR-3 Cost: a daily money budget is a required setting (no start while empty). At 90 % no new Story starts and the User is told; at 100 % running Stories finish their current step and the Factory waits.
- NFR-4 Recoverability: all state lives in files and GitHub; any session can restart and continue. All of `.factory/` is committed; oversize files roll into an archive; nothing is deleted.
- NFR-5 Maintainability: the Review Lead checks simplicity and maintainability. Each product repo has a Protected Quality Contract of deterministic checks with thresholds, run on every PR; only the User loosens a threshold.
- NFR-6 Clear thinking: every Agent says what it understood before it acts and records why it chose its approach.
- NFR-7 Visible progress: no command leaves the User without a progress line for more than 5 s while it waits.

Success metrics to instrument (PRD §7): SM-1 User interruptions, SM-2 Blueprint accuracy, SM-3 product quality, SM-4 hands-off merges, SM-5 first-pass approval, SM-6 cost per merged PR, SM-7 Proposal impact, SM-8 holdout pass rate, SM-9 planned User work, SM-10 merges that keep Gold; counter-metrics SM-C1 to SM-C3.

### Additional Requirements

From the architecture spine (AD-1 … AD-24) and the design package. Only MVP rules are listed; `[POST-MVP]` rules are in the last group.

**Starter and project shape (affects Epic 1 Story 1)**

- No third-party starter template. Greenfield repo `celestia-factory`, laid out per `designs/01-project-structure/README.md`: npm package (`package.json`, Node 26 installer `npx celestia-factory install`), `runtime/` (one Python 3.14 package `celestia/` in Clean Architecture + Modular style per the team guide, D18), `skills/` (User skill `factory` + 7 Role skills), `bmad-custom/`, `workflows/`, `tests/` (e2e against a scratch repo, smoke tests).
- Python package layout: `modules/<module>/` (one controller, use cases, commands, events, request/response/presenter models), `shared/domain/` (entities, value objects, pure rules, enums, constants, repository and API interfaces; standard library only), `shared/files/`, `shared/api/impl/`, `shared/bus/`, `shared/config/`, `shared/transports/` (rpc, timers, hooks, cli), `utils/`, `apps/` (`runner_app.py`, `hook_app.py`, `statusline_app.py`, `cli_app.py`). Unit tests next to code as `test_<name>.py`. Apps run with `uv run --no-project`, PEP 723 inline deps. Only transports and API impls import third-party code.
- Stack: Claude Code 2.1.308 (Factory-owned install per version, updates off), Python 3.14, uv ≥ 0.11, tmux ≥ 3.6b, iTerm2 ≥ 3.6.10, Node 26 LTS (installer only), BMAD-METHOD 6.12.4, `gh` ≥ 2.103.
- Installer checks `uv`, `tmux`, `git`, `gh`, `claude` against the minimums and prints the `brew install` line for a missing tool; it never installs them (R34).

**Runner, sessions and wake (AD-1, AD-12, AD-17)**

- Runner: one Python process under launchd `KeepAlive` (`dev.celestia.<repo>.runner`); spends no tokens, makes no product decisions, never runs product code. Holds `caffeinate` while running and not paused; warns once on battery.
- One tmux server `-L celestia`, session `factory`, one window per Agent named by display name. `celestia start` opens the iTerm2 view (`tmux -L celestia -CC attach -d -t factory`); `celestia open` reopens it (D26).
- One long-lived session per shared Agent; a new Dev Agent session per Story; one App Validator session per Lab. Shared `CLAUDE_CONFIG_DIR=~/.celestia/<repo>/claude/`. Pre-trust each working folder.
- One launch function for start and resume with the AD-17 flag set: `--settings` (locked deploy), `--setting-sources project`, `--strict-mcp-config` (no MCP server), `--permission-mode`, `--model`, `--effort`, `--autocompact`. User skills linked in as `claude/skills/`; the User's own settings, plugins, hooks, CLAUDE.md and MCP servers never load.
- `factory-exec <session-id>` flock wrapper: one process per session id; `SessionStart` hook ends a session without the Factory settings marker (`CF207`); project guard hook in the product repo's `.claude/settings.json`.
- Shutdown order: `shutdown` notice → final save (`celestia final-save`) or 180 s → SIGTERM → SIGKILL after 10 s; leftover children killed.
- Session tracking: `session.started` / `session.ended` records per Agent folder, with Profile, compactions, runtime SHA, transcript path, end reason. Transcripts kept 30 days (`cleanupPeriodDays: 30`); session ids kept forever.
- Restart triggers: Epic boundary (DM, RL), Story end (Dev Agent), Lab destroyed (App Validator), runtime deploy, compaction count / RSS / age past the Profile limit, window closed by the User, crash.
- Active compaction (D23): runner triggers at `active_compact_at`, or at the idle limit with at least `active_compact_idle_min_tokens` (100K) and new activity since the last compaction (D27), at an idle safe point, after a checkpoint (`celestia handover write --scope checkpoint`); sends `/compact <focus note>`; sends a restore message after. Busy session past `late_checkpoint_at` gets a "checkpoint due" note from the `PostToolUse` hook. Claude Code's own compaction stays on as backstop; unplanned compactions are logged.
- Wake = doorbell only; work comes from `celestia inbox`. Order: inbox socket → file doorbell (`FileChanged` `asyncRewake`) → gated `send-keys` (idle, 5 min no human keys, no scroll mode, no draft, no `hold`) → resume. Re-wake idle Agents with unacked items every tick. Status from `claude agents --json`; `waiting` = `blocked`, never woken.
- Runner owns every clock (help steps, Escalation deadlines, daily run, 15-min health digest). Sleep detection (gap over 60 s) logs a `runner.sleep` interval; clocks skip sleep; recovery pass after sleep.
- Cadences: tick 5 s, loop 60 s, token renewal 55 min, final-save timeout 180 s (D16).
- Wake smoke test after every Claude Code upgrade; no restart on a new version until it passes (`CF606`).

**Broker, identity and records (AD-2, AD-3, AD-5, AD-11)**

- `celestia` CLI is a thin client of the runner control socket (Unix socket `registry/runner.sock`, mode 0600, JSON-RPC 2.0, one object per line, one request per connection). 31 `agent.*`, 6 `control.*`, 6 `hook.*` methods. No MCP server (D20).
- Caller binding by process tree: `LOCAL_PEERPID` → nearest registered `claude` ancestor → fixed id and Role. No command takes an identity. Unregistered tree: `CF207`. `control.*` only from outside any session.
- Each Role skill documents only its Role's commands (22–28 of 31); the runner refuses others with `CF201` (D19).
- Response shape `{status, code, message, data}`; codes `CF<NNN>` per `error-codes.md`; CLI exit codes 0/2/3/1. Every write takes `request_id` (idempotent; `CF104` on a changed repeat).
- Records: JSONL envelope (`id` UUIDv7, `time`, `agent`, `kind`, `request_id`) + kind fields; 39 record kinds per the catalog, schema-validated before append. Snapshots replaced whole with the old version archived. Runner is the only writer and committer of `.factory/`; commits and pushes `factory/state` once per loop, checking diffs against its write journal; refused changes go to `archive/rejected/`.
- Single owner per record and per run state (AD-11 table).
- Messages: `SendMessage` by display name; `PostToolUse` hook reports each to the runner, recorded in `dm-<a>-<b>`. Group talk through `celestia channel post`. `contacts.json` seeded by the runner at `start`, then set by the DM only. Every settings file: `crossSessionInbound: accept`, `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=0`.
- Inbox per Agent (`inbox.item` / `inbox.acked`); long actions answer `accepted` and report through an inbox item.
- Hooks never write `.factory/`; when the runner is down, deny hooks decide locally (fail closed) and report hooks spool to `spool/hooks.jsonl`, drained at start (D9, D13).

**Branches, clones and Ticket Tree (AD-4, AD-6, AD-7, AD-8, AD-19, AD-20, AD-23)**

- `.factory/` lives once, on branch `factory/state`, in the gate clone `~/.celestia/<repo>/gate/state/`; never merges into `staging` or `main`.
- Factory Wiki publish: runner copies `.factory/wiki/` to `factory_wiki_path` (default `docs/wiki/`) on `staging` by a Wiki publish PR, daily before the Operations Director run, only when changed.
- Clones: User checkout never used. Gate clone (runner only). Work clone with `staging/` (read-only), `lab-<n>/story-<id>/`, `lab-<n>/validator/`, and one worktree per shared Role. `worktrees.json` lists every worktree; shared Agents read Lab worktrees via `Read(//<home>/.celestia/<repo>/work/lab-*/**)`.
- Branches: `main`, `staging`, `factory/state`, `story/<id>-<slug>`, `plan/<slug>`, `retro/<slug>`, `blueprint/<slug>`, `proposal/<slug>`, `wiki/<date>`. Runner merges `main` into `staging` at start and after any merged Blueprint Change PR or Proposal.
- Ticket Tree on `staging`, both BMAD flows; Factory index `implementation-artifacts/factory-plan.yaml` (work units with flow and reason, `approved_by`; Stories in global order with `depends_on`, `touches`, `blueprint_refs {doc, anchor, sha256}`, `kind`).
- PR kinds and write matrix (AD-23): Story, Plan, Retro (→ `staging`); Blueprint Change, Proposal, Setup (→ `main`, User merges); Wiki publish (runner). Story PR carries only its own spec file; a second `spec-<epic>-<story>-*` file is rejected. Plan and Retro PRs merge one at a time; conflicts go back to the author to re-run BMAD.
- `_bmad/custom/bmad-build-auto.toml` override: flip final `done` to `in-review` and print `FACTORY_RESULT`; trust committed epic context, halt `blocked` if missing; ignore `factory-plan.yaml`; blank the `blind-hunter` and `intent-alignment` self-review layers. `_bmad/custom/bmad-retrospective.toml`: match commits by Factory Story id.
- Run result read from spec frontmatter, `git status` and `HEAD` vs `baseline_revision` (never model text). Evidence files move to `.factory/runs/<story-id>/`. Never re-dispatch a `done` spec.
- Runner touches committed `epic-*-context.md` after each worktree add.
- Blueprint drift (AD-19): after each `main` → `staging` sync, Stories whose `blueprint_refs` hashes changed: open PR is Bronze (`stale-blueprint`); a `done` Story gets a re-check Story.
- Flow rules (AD-20): park and pull (max 2 parked Stories per Lab; Lab lives one work unit); look-ahead Plan PR when the current Epic's last Story starts; claim by global order and `depends_on`; overlapping `touches` never run together; Lab isolation (ports `4000 + 100·n`, DB and container project `lab-<n>`); after each merge to `staging`, an idle App Validator runs all Holdout Scenarios on the new SHA.

**Guards (AD-9, AD-10, AD-15 MVP)**

- Protected globs: Blueprint (`.ai-aftifacts/planning-artifacts/{intent,prds,architecture,design}/**`, `holdouts/**`), User Priorities path, `.factory-runtime/**`, `.claude/**`, `.mcp.json`, `_bmad/custom/**`, `.github/workflows/**`. `PreToolUse` hook denies `Write`/`Edit`/`MultiEdit`/`NotebookEdit` outside the Role's AD-23 row (`CF202`); Lab writes to Ticket Tree files other than the own spec denied; `factory_wiki_path` denied to every Agent. A PR touching Protected paths outside its row is Bronze.
- Every settings file pins `disableAllHooks: false`, the permission mode (never `bypassPermissions`), the marker; hooks fail closed.
- Locked deploy of `.factory-runtime/` to `~/.celestia/<repo>/runtime/<sha>/` after each merge to `main`; hash checked every loop; sessions restart on a new SHA at a safe point.
- Holdouts: plain files in `holdouts/`; permission deny rule `Read(//<abs>/holdouts/**)` for every Role but the App Validator; `PreToolUse` tripwire on paths and `Bash` command text (`CF203`, alert); runner refuses holdout paths in commands (`CF103`); results only as `{scenario_id, sha, pass|fail}`; non-Validator Roles never resume a transcript with holdout text. App Validator run output goes outside the holdout path and is deleted after the run.
- `gh` write subcommands denied in `Bash` (`CF204`); Agents read GitHub with `gh` and a read token file (D12).
- MVP environment: Agents run as the User on the Mac with the User's login-shell `PATH` (captured once with `$SHELL -lic env`); no OS sandbox; `Bash`, `Edit`, `Write` allowed with no prompt; Docker allowed as the User sets it up.

**GitHub, privileged actions and quality (AD-14, AD-16, AD-18, AD-21, AD-22)**

- One GitHub App does every Factory write in the MVP (bot and gate names kept). App private key in the macOS keychain, runner memory only. Installation token minted by one HTTPS call (RS256 JWT), renewed at 55 min and on `401`; written to `secrets/app-token` for Agents' read-only `gh`.
- Runner calls GitHub with `gh` (`GH_TOKEN`, Factory-only `GH_CONFIG_DIR`, bodies via stdin, 30 s timeout, at most one write per second), per `04-egress-api/github.md`. Every Agent comment starts with `**[<display name> · <Role>]**` and ends with the hidden marker `factory-agent=<id>; key=<outside-action key>`. Idempotency lookup before every write.
- Commits: trailers `Factory-Agent`, `Factory-Role`; bot author `<app-slug>[bot]`; no `Co-authored-by`. Squash-merge subject starts with the Factory Story id.
- Labels `factory:story`, `factory:escalation`, `factory:release` created at start; `gold`, `silver`, `bronze` created when a PR is graded.
- GitHub watch every loop (D21): comments on open Escalations, reviews and comments on waiting Silver PRs and on PRs with an open Escalation, new User issues → `inbox.item` (`user-reply`, `user-review`, `user-issue`); cursor `github-watch.json`.
- Privileged actions only through `celestia request` (DM): `merge`, `grade`, `sync-staging`, `lab-create`, `lab-destroy`, `board-status`; runner checks every precondition and runs one at a time. Merge: Gold or Silver + Decision Record at the graded SHA → `done` commit → `done_diff_only` check → `factory/graded` check run → squash merge with `--match-head-commit`. `stale-base` refusal unless the move was only `done` lines or only `factory_wiki_path`.
- Review protocol: review starts only after CI green and App Validator passed for that SHA (`CF304`); one fresh reviewer subagent per PR on the graded SHA with a packet of Blueprint refs, Story, diff, CI results, holdout results; findings posted as one GitHub review (event `COMMENT`) and recorded in the verdict file; approval is the verdict file, never a GitHub approval.
- Quality Contract `.factory-runtime/config/quality.toml` (lint, types, coverage on changed lines, duplication, architecture rules) run by a Protected CI workflow `.github/workflows/factory-quality.yml` on every PR SHA and on every push to `staging`, compared with the merge base.
- Settings home `.factory-runtime/config/factory.toml` (Protected): `budget_usd_per_day`, `max_labs`, `active_term_set`, `always_review`, `user_priorities_path`, `user_github_login`, `open_iterm_on_start`, `factory_wiki_path`, `github_app_id`, `github_installation_id`, `board_project_number`, `app_start_command`, `app_env_keys`, `claude_code_version`. Start refuses on an empty required key (`CF604`) or a version drift (`CF605`). Secrets in the keychain only.
- Factory-owned Claude Code install per version under `~/.celestia/tools/claude/<version>/`; `DISABLE_UPDATES=1`; upgrade = Proposal PR changing the pin, gated by the smoke test.

**Budget and metering (AD-13)**

- Status-line script per session (`refreshInterval: 30`) writes `meter/<session_id>.json` atomically (cost, model, context tokens, rate limits, cache tokens). Runner sums per Role, Story and day into `budget.json`; Story cost ledger `runs/<story-id>/cost.jsonl` (`cost.reading` at every run-state change, `cost.summary` at merge: cost per Role, loops, cycles, Profiles, size, kind). Shared-Agent cost split per day across active Stories.
- Budget guard: 90 % refuses claims (`CF408`); 100 % finishes steps and waits. Plan-limit guard on `rate_limits` 5-hour and 7-day: 90 % refuses claims (`CF409`); 100 % or `StopFailure: rate_limit` pauses until reset, never a crash. `CLAUDE_CODE_RETRY_WATCHDOG=1`.

**Default Agent Profiles**

- PO, Architect, Review Lead, Operations Director: Opus 5.6, effort high, 1M window. Delivery Manager: Sonnet 5.6, medium, 500K. Dev Agent: Sonnet 5.6, high, 500K. App Validator: Sonnet 5.6, medium, 1M. Helper subagents: Haiku 5.5, low, 100K. Active-compaction and restart-limit keys per `designs/01-project-structure/configuration.md`.

**Role skills and BMAD reuse (addendum L, M)**

- 7 Role skills: `factory-po` (custom; writes `epics.md`/`SPEC.md`/`stories.yaml`/`factory-plan.yaml`; `bmad-correct-course` for re-plans), `factory-architect` (`bmad-architecture`, `bmad-correct-course`), `factory-delivery-manager` (custom orchestrator; `bmad-retrospective`), `factory-dev` (wraps `bmad-build-auto`), `factory-validator` (custom; `bmad-qa-generate-e2e-tests`, `manual-testing`), `factory-review-lead` (custom, after `bmad-code-review` / `bmad-review`), `factory-operations-director` (custom; `bmad-deep-recon`, `bmad-customize`, `to-wiki`). Each documents only its Role's commands and the boot read order (Handover Note, Agent Memory, User Priorities, Blueprint terms).
- User skill `factory`: `start <blueprint path>`, `open`, `status`, `pause`, `resume`, `stop`, `hold <agent>`.

**Open items to resolve during build**

- DQ-1: check-run name `factory/graded` vs `factory-graded` (scratch-repo test R74).
- DQ-2: pre-trust key name in the Factory Claude config (smoke test).
- DQ-3: exact `StopFailure` and `FileChanged` input field names on 2.1.308 (smoke test logs).
- Open research: R67, R68 (App write to a user-owned Projects board; PAT fallback), R69, R76 (long-lived login), R77, R78, R79, R81, R82 (User skills load path under `--setting-sources`).

**`[POST-MVP]` — decided, not planned as stories**

- Whole Factory inside a VM or Linux container (AD-15); Claude Code OS sandbox and every rule on it (shared-`.git` deny list, detached HEAD, Lab `denyRead`, transcript `denyRead`, keychain and `~/.ssh` blocks, app-under-test sandbox, Docker ban); runner-socket sandbox exception; bot/gate App split and read-only `Bash` token; GitHub rulesets and plan prerequisite (AD-7); wake-id ledger and `UserPromptSubmit` drop; `SendMessage` contact block; Operations Director holdout-overlap check; Release to `main` and production deploy (FR-38, AD-24); runner-launched Playwright MCP.

### UX Design Requirements

None. The Factory has no UI of its own: GitHub and Claude Code are the only surfaces (PRD §5). User-facing text rules (FR-17, FR-20, FR-13, plain summary first, 30-second rule, code quoted inline) are covered as functional requirements.

### FR Coverage Map

| FR | Epic | What |
| --- | --- | --- |
| FR-1 | Epic 1, Epic 3 | Start checks (config, Blueprint parts) in Epic 1; setup Stories for missing CI or app start in Epic 3 |
| FR-2 | Epic 1 | Pause, resume, status; runs with chat closed; crash and sleep recovery |
| FR-3 | Epic 1 | Per-Role Agent Profiles |
| FR-4 | Epic 3 | PO split into Epics and Stories with Blueprint links and `touches` |
| FR-5 | Epic 3 | Read-back, gap list, User approval of the split |
| FR-6 | Epic 3 | Board sync and Story issues; Story status updates added in Epic 4 |
| FR-7 | Epic 4 | One Story per Lab, one writer, Lab working-copy list |
| FR-8 | Epic 4 | Lab loop, App Validator, 3-loop cap, lighter loop |
| FR-9 | Epic 4, Epic 5 | Holdout guard and results in Epic 4; Review Lead review in Epic 5 |
| FR-10 | Epic 5 | DM handles review comments in threads; 10-exchange cap |
| FR-11 | Epic 5 | Five Review Cycle cap, rescue Escalation |
| FR-12 | Epic 5 | Merge to `staging` only through the PR Grade; never `main` |
| FR-13 | Epic 6 | Release report |
| FR-14 | Epic 6 | User issues become Stories |
| FR-15 | Epic 2 | Look before asking |
| FR-16 | Epic 2 | Ask up the chain; who may ask the User |
| FR-17 | Epic 2 | Escalations on their PR, or as GitHub issues, with default and deadline |
| FR-18 | Epic 2 | Decision Records |
| FR-19 | Epic 2 | Channels, PR threads, issues; transparent talk |
| FR-20 | Epic 2 | 30-second messages, code quoted inline |
| FR-21 | Epic 2 | Agent Diary |
| FR-22 | Epic 2, Epic 7 | Lab Wikis and Wiki Proposals in Epic 2; Librarian and publish to `staging` in Epic 7 |
| FR-23 | Epic 7 | Daily review, cost per Story, Agent work review |
| FR-24 | Epic 7 | Interviews |
| FR-25 | Epic 7 | Proposals as small PRs |
| FR-26 | Epic 3 | Blueprint Change PRs and re-check of planned Stories |
| FR-27 | Epic 4 | 15-minute health check |
| FR-28 | Epic 2 | User Priorities and shared terms in the boot read order |
| FR-29 | Epic 3 | BMAD quick and project flows, `factory-plan.yaml` |
| FR-30 | Epic 4 | `bmad-build-auto` per Story, `in-review` / `blocked` result; `done` commit in Epic 5 |
| FR-31 | Epic 4, Epic 6 | Dispatch by order in Epic 4; retrospective in Epic 6 |
| FR-32 | Epic 5 | Readiness Grade after every merge |
| FR-33 | Epic 5 | PR Grade before merge |
| FR-34 | Epic 2, Epic 4 | Help ladder in Epic 2; Lab `general` step used by Labs in Epic 4 |
| FR-35 | Epic 6 | DM and Review Lead restart with Handover Note per Epic |
| FR-36 | Epic 2 | Final save before every shutdown |
| FR-37 | Epic 1, Epic 4 | Term Sets and fixed ids in Epic 1; Lab name generation in Epic 4 |
| FR-38 | — | `[POST-MVP]` not planned |

| NFR | Epic |
| --- | --- |
| NFR-1 Traceability | Epic 2 (records, Channels, Decision Records); Epic 3 (`blueprint_refs`) |
| NFR-2 Safety | Epic 1 (hooks, Protected Files, settings pins, App identity); Epic 5 (merge gate) |
| NFR-3 Cost | Epic 1 (meter, budget and plan-limit guards); Epic 7 (cost per Story) |
| NFR-4 Recoverability | Epic 1 (files, `factory/state` commits, resume) |
| NFR-5 Maintainability | Epic 5 (Quality Contract in CI, review lens) |
| NFR-6 Clear thinking | Epic 2 (Diary decisions); Epic 4 (Dev Agent states understanding) |

### FR Coverage Map (Epic 8)

FR-40: Epic 8, Story 8.2 - the split approval comes before the Plan PR
FR-41: Epic 8, Story 8.1 - a fresh court has the contacts list
FR-42: Epic 8, Story 8.3 - the plan names a spec the PO can write
FR-43: Epic 8, Story 8.4 - stop reports the Agent it waits for
FR-44: Epic 8, Story 8.5 - the sign-in can be read before the first start
FR-45: Epic 8, Story 8.6 - the court shows as two tabs
NFR-7: Epic 8, Story 8.4 - a progress line at least every 5 s

### FR Coverage Map (Epic 9)

FR-36: Epic 9, Story 9.1 - a stop notice ends with its session
FR-34: Epic 9, Stories 9.2 and 9.5 - a call that waits on its input and work for an absent Agent
FR-8, FR-30: Epic 9, Story 9.3 - the build-result waits for the PR
FR-1, AD-23: Epic 9, Story 9.4 - a setup Story reaches main
FR-37: Epic 9, Story 9.10 - Agents address each other correctly
FR-5, FR-17, FR-20, FR-33: Epic 9, Story 9.11 - the User's words reach the Agent
FR-9, FR-31, FR-33, NFR-5: Epic 9, Story 9.12 - gates judge the real thing
FR-25, AD-1: Epic 9, Story 9.13 - the runner runs the code it deployed
AD-9, AD-10: Epic 9, Story 9.14 - guards judge the command, not its text
FR-1, FR-42: Epic 9, Story 9.6 - a missing named skill refuses the start
FR-45, NFR-3: Epic 9, Story 9.7 - the Labs tab and the budget total
FR-43, NFR-7: Epic 9, Story 9.8 - every command ends with a sentence
FR-27: Epic 9, Story 9.9 - health rows speak once
FR-8, FR-12, FR-27: Epic 9, Story 9.15 - every handoff has an owner the runner checks
FR-1, FR-13, AD-7: Epic 9, Story 9.16 - a setup Story ends when the User merges it
FR-6, FR-17, FR-20, FR-33: Epic 9, Story 9.17 - every User answer is heard once
FR-9, FR-12, NFR-5, AD-16: Epic 9, Story 9.18 - gates and reviews stay stable
FR-17, FR-20, FR-34, AD-26: Epic 9, Story 9.19 - every turn ends with an outcome
FR-17, FR-27, AD-26: Epic 9, Story 9.20 - every obligation has an owner and a deadline
FR-8, FR-27, AD-6, AD-26: Epic 9, Story 9.21 - a claim ends in a dispatch or a visible refusal
FR-8, FR-12, AD-3: Epic 9, Story 9.22 - the PR an Agent opened is a fact the court can read
FR-17, FR-27, AD-1, AD-26: Epic 9, Story 9.23 - one blocked or deaf session, one restart, one question
FR-1, AD-7, AD-16: Epic 9, Story 9.24 - a Setup merge never voids a graded Story PR
FR-17, FR-20: Epic 9, Story 9.25 - the Silver ask reads in 30 seconds
FR-1, AD-7, AD-23: Epic 9, Story 9.26 - a Setup PR carries product files only
FR-17, AD-23, AD-26: Epic 9, Story 9.27 - no Agent waits on a permission prompt
FR-27, FR-39, AD-13, AD-25: Epic 9, Story 9.28 - a lost Claude login pauses the Factory and asks once
FR-25, FR-27, AD-1, AD-9: Epic 9, Story 9.29 - a broken Factory update returns to the last good one
FR-25, FR-26, NFR-2, AD-9, AD-16, AD-21, AD-23: Epic 9, Story 9.30 - the Operations Director updates the Factory and the design

## Epic List

#### Epic 11: The User sets how much they approve

Each PR that changes the Blueprint gets a grade, and the User sets for Bronze, Silver and Gold who merges it. The Operations Director checks each Blueprint change against the User's direction and shows it as a diagram. Factory improvements merge without the User. Every Agent can research. Work of the same kind shares one PR.
**FRs covered:** FR-5, FR-7, FR-22, FR-25, FR-26, FR-33. **NFRs:** NFR-2.
**Notes:** Build 11.1 to 11.5 in order; 11.1 and 11.2 go out in one release.

## Epic 1: Start, watch and control the Factory

The User installs the Factory, starts it from Claude Code, and watches each Agent as a tab in iTerm2. The User can pause, resume, stop and ask status. The Factory keeps running with the chat closed, after a crash and after the Mac sleeps. Guards (Protected Files, settings pins) and the daily budget and plan-limit guards are on from day one.
**FRs covered:** FR-1 (start checks), FR-2, FR-3, FR-37 (Term Sets, fixed ids). **NFRs:** NFR-2, NFR-3, NFR-4.
**Notes:** Greenfield repo per `designs/01-project-structure`. Installer, runner under launchd, runner socket and `celestia` CLI with caller binding, record and snapshot store on `factory/state`, launch and resume with the AD-17 flags, tmux and iTerm2 view, wake path, hook app with fail-closed guards, status-line meter, sleep recovery, smoke test.

### Epic 2: Agents work as a team and ask the User only when needed

Agents talk in Channels, keep Diaries and Memory, help each other up the help ladder, and save their state before every compaction and shutdown. When the team is stuck, the User gets one clear GitHub issue and answers it there or in an Agent's tab; that answer becomes a Decision Record. Every conversation is readable.
**FRs covered:** FR-15, FR-16, FR-17, FR-18, FR-19, FR-20, FR-21, FR-22 (Lab Wikis, Wiki Proposals), FR-28, FR-34, FR-36. **NFRs:** NFR-1, NFR-6.
**Notes:** Channels, inbox, `SendMessage` recording, Diary, Memory, Handover Note, active compaction, final save, help-ladder clocks, Escalations, Decision Records, GitHub write commands, GitHub watch, record reads.

### Epic 3: Hand over a Blueprint, get an approved plan on GitHub

The User points the Factory at a Blueprint. The PO Agent says back what it understood and the gaps, splits the work into Epics and Stories (plus setup Stories when CI or app start is missing), and the plan shows on the GitHub Progress Board. The User approves once and the plan merges to `staging`. The PO and Architect Agents propose Blueprint changes by PR.
**FRs covered:** FR-1 (setup Stories), FR-4, FR-5, FR-6, FR-26, FR-29.
**Notes:** `factory-po` and `factory-architect` skills, both BMAD flows, `factory-plan.yaml`, Plan PR merged by the runner with the User's Decision Record, Blueprint Change PR, `main` → `staging` sync, board sync, labels. Review Lead review of in-Epic Plan PRs is added in Epic 5.

### Epic 4: Labs build Stories into tested PRs

The Delivery Manager creates named Labs and hands each the next ready Story. The Dev Agent builds it with `bmad-build-auto`; the App Validator uses the app like a user and runs the hidden Holdout Scenarios. The result is a PR with its checks passed. Stuck Labs get help or a rescue request; a Story that waits for the User never stops the others.
**FRs covered:** FR-7, FR-8, FR-9 (holdout guard and results), FR-27, FR-30, FR-31 (dispatch), FR-34 (Lab step), FR-37 (Lab names).
**Notes:** `factory-delivery-manager`, `factory-dev`, `factory-validator` skills; `bmad-build-auto` override; run states; Lab create and destroy; park and pull; Lab isolation; health digest; Story status on the board.

### Epic 5: Review, grade and merge to staging

The Review Lead reviews every PR against the Blueprint, one inline comment per finding. Safe PRs (Gold) merge to `staging` with no User action; risky PRs (Silver) come to the User with the code quoted. After five Review Cycles the User gets a rescue request. The repo grade adds fix Stories when it drops.
**FRs covered:** FR-9 (review), FR-10, FR-11, FR-12, FR-32, FR-33. **NFRs:** NFR-5.
**Notes:** `factory-review-lead` skill, fresh reviewer subagent per PR, verdict file, PR Grade rules, `done` commit, `factory/graded` check, squash merge, Quality Contract CI workflow, Readiness Grade, staging holdout run.

### Epic 6: Finish a Feature and start the next

When a Feature is done, the User gets a plain report: what was built, how to try it, what to check. Problems the User files become new Stories. Each Epic ends with a retrospective, and the Delivery Manager and the Review Lead restart fresh with a Handover Note. Blueprint changes flag the Stories they affect.
**FRs covered:** FR-13, FR-14, FR-31 (retrospective), FR-35.
**Notes:** Release report issue, `user-issue` intake, Retro PR, Epic restart, look-ahead Plan PR, Blueprint drift check.

### Epic 7: The Factory gets better every day

The Operations Director reviews cost per Story, session logs and Help Requests every day, interviews Agents, keeps and publishes the Factory Wiki, and sends the User small change PRs with evidence. The User merges them or not; every merged change can be rolled back.
**FRs covered:** FR-22 (Librarian, publish), FR-23, FR-24, FR-25.
**Notes:** `factory-operations-director` skill, daily clock, Story cost ledger and summary, `celestia session-log` slices, Wiki Librarian, Wiki publish PR, Proposal PRs.

### Epic 8: The court survives a live run

A live end-to-end run on the VM found seven defects that unit tests and headless runs could not see. The court starts with the contacts list every Agent needs, the PO asks before it opens the Plan PR, the plan names a spec the PO can write, `stop` says what it is waiting for, the sign-in can be checked before the first `start`, and the court shows as one window with two tabs.
**FRs covered:** FR-40, FR-41, FR-42, FR-43, FR-44, FR-45. **NFRs:** NFR-7.
**Notes:** Source is `tests/uat/run/2026-11-10-04/summary.md`. FR-44 and FR-45 change design contracts, so a `bmad-correct-course` proposal comes first. Each story carries a UAT case that drives the real path on the VM, because every one of these defects passed the unit suite.

### Epic 9: The court runs without a babysitter

A second live end-to-end run, on 2026-12-03, stalled three times and finished no Story. A stale shutdown
notice froze resumed Agents, a shell that never exited pinned the Delivery Manager for 15 minutes, a
build-result was accepted with no PR, the runner never woke the App Validator, a wait never named a
request, the Labs tab showed a placeholder instead of the run, and the budget total doubled. The 2026-12-06
journey re-run merged the Todo CLI with 3 operator workarounds; Stories 9.15-9.18 close its six blockers.
**FRs covered:** FR-1, FR-6, FR-8, FR-9, FR-12, FR-13, FR-17, FR-20, FR-27, FR-30, FR-33, FR-34, FR-36,
FR-42, FR-43, FR-45. **NFRs:** NFR-3, NFR-4, NFR-5, NFR-7.
**Notes:** Source `demo-issues-2026-12-03.md`; contract `spec-factory-reliability`; design changes
`bmad-correct-course` 2026-12-03. Every Story ships a failing test first and a VM check after, because
every one of these defects passed the unit suite.

## Epic 1: Start, watch and control the Factory

The User installs the Factory, starts it from Claude Code, and watches each Agent as a tab in iTerm2. The User can pause, resume, stop and ask status. The Factory keeps running with the chat closed, after a crash and after the Mac sleeps. Guards and the daily budget are on from day one.

### Story 1.1: Repo scaffold and tool check

As the User,
I want the `celestia-factory` repo laid out as the design says, with a working `celestia install-check`,
So that every later story has one agreed home and I can see at once whether my Mac has the tools the Factory needs.

**Acceptance Criteria:**

**Given** an empty `celestia-factory` repo
**When** the scaffold is created
**Then** the tree matches `designs/01-project-structure/README.md`: `package.json`, `installer/`, `runtime/celestia/{modules,shared/{domain,common,bus,config,files,api/impl,transports,logger},utils,apps}`, `runtime/{settings,sandbox,config}`, `skills/`, `bmad-custom/`, `workflows/`, `tests/{e2e,smoke}`
**And** `shared/domain/` imports only the standard library, checked by a test that fails on any other import
**And** `utils/` holds the response shape (`status`, `code`, `message`, `data`) and every `CF<NNN>` code from `error-codes.md`
**And** `shared/domain/constants/` holds the fixed timings and caps from `configuration.md`
**And** unit tests run next to the code as `test_<name>.py` with one command

**Given** a Mac with `uv`, `tmux`, `git`, `gh` and `claude` installed
**When** the User runs `celestia install-check`
**Then** it prints each tool with its found version and the Stack minimum, and exits 0 when all pass

**Given** a tool is missing or below its minimum
**When** the User runs `celestia install-check`
**Then** it names the tool, prints the `brew install` line for it, never installs anything, and fails with `CF607` (exit 3)

### Story 1.2: Install the Factory into a product repo

As the User,
I want `npx celestia-factory install` to copy the Factory into my product repo with default settings,
So that I can turn any repo into a Factory repo in one step.

**Acceptance Criteria:**

**Given** a product repo with no Factory files
**When** the User runs `npx celestia-factory install` in it
**Then** it runs the tool check from Story 1.1 first and stops on a failure
**And** it copies `runtime/` to `.factory-runtime/` (with `VERSION`), `skills/` to `.claude/skills/`, `bmad-custom/` to `_bmad/custom/`, `workflows/` to `.github/workflows/`
**And** it asks for the stack preset (`node`, `python`, `go` or `other`; `--stack <preset>` skips the question; no terminal means `other`) (D28)
**And** it writes default config: `factory.toml` (required keys present and empty, `app_start_command` from the preset), one `profiles/<role>.toml` per Role with the spine default Profiles, `term-sets/teyvat.toml` and `term-sets/enterprise.toml` with the PRD §3.1 names and naming prompts, and `quality.toml` from the preset; with `other` the stack settings are `""` (not set)
**And** it prints the iTerm2 tmux setting advice once

**Given** the Factory is already installed and the User changed `factory.toml`
**When** the User runs the installer again
**Then** it updates Factory code files and never overwrites the User's config files
**And** it replaces the Factory-owned folders (`.factory-runtime/` except `config/`, and each shipped skill folder), so a file removed in the new version is gone

### Story 1.3: Validated Factory settings

As the User,
I want every Factory setting checked against its schema before anything runs,
So that a wrong or empty setting stops the Factory with a clear message instead of failing later.

**Acceptance Criteria:**

**Given** `factory.toml`, `profiles/*.toml`, `term-sets/*.toml` and `quality.toml` in `.factory-runtime/config/`
**When** `shared/config/` loads them
**Then** each file is validated against its schema in `designs/06-data-modeling/` and returned as a typed, read-only `Config`
**And** a value that breaks its schema, an unknown key, or a missing Profile or active Term Set file fails with `CF608` and a message that names the file and key

**Given** a required key (`budget_usd_per_day`, `user_priorities_path`, `user_github_login`, `github_app_id`, `github_installation_id`, `board_project_number`) is empty: missing or `""`, whatever its schema type
**When** config is loaded for a start
**Then** the load fails with `CF604` and a message that names the key, before any schema type check

**Given** a stack setting is `""`: `app_start_command`, or the `command` of a `quality.toml` check
**When** config is loaded
**Then** the load passes and `Config` marks that setting not set (D28)

**Given** `allow_main_merge` or `allow_production_deploy` is `true`
**When** config is loaded
**Then** the load fails with `CF608` and a message that these are post-MVP

**Given** the active Term Set
**When** a display name is asked for a fixed id (`po`, `architect`, `delivery-manager`, `review-lead`, `operations-director`, `lab-<n>-dev`, `lab-<n>-validator`)
**Then** the Term Set name is returned for display, and every stored record keeps the fixed id (FR-37)

### Story 1.4: Blackboard record and snapshot store

As the User,
I want every Factory record written safely to files with one format,
So that nothing the Agents do is lost, duplicated or half-written, and I can trace it later.

**Acceptance Criteria:**

**Given** a record of a known kind
**When** `JsonlRecordRepository.append` writes it
**Then** the line has the envelope `id` (UUIDv7), `time` (ISO-8601 UTC), `agent`, `kind`, `request_id` plus the kind's fields
**And** it is validated against `<kind>.schema.json` first, refused with `CF101` when invalid
**And** it is written with `O_APPEND`, under `flock`, as one line, then `fsync`

**Given** a write with a `request_id` already used in that file
**When** the fields are the same
**Then** the first record is returned and nothing new is written
**And** when the fields differ the write is refused with `CF104`

**Given** a log file over 5 MB
**When** the next record is appended
**Then** the file moves to `archive/<path>/<time>.jsonl`, a new file starts, and `tail` reads across both; nothing is deleted

**Given** a snapshot (`control.json`, `budget.json`, `contacts.json`, `worktrees.json`)
**When** `JsonSnapshotRepository.replace` writes it
**Then** the old version is copied to `archive/<name>/<time>.json`, the new one is written to a temp file, `fsync`ed and renamed

**Given** the lock cannot be taken in time
**Then** the write fails with `CF301` and is safe to retry with the same `request_id`

### Story 1.5: GitHub App token and the `factory/state` branch

As the User,
I want the Factory to act on GitHub with its own App identity and keep its state on its own branch,
So that my account is never used and the Factory's history is backed up on GitHub.

**Acceptance Criteria:**

**Given** the App private key in the keychain item `celestia.<repo>.app-key`
**When** the runner needs a token
**Then** it signs an RS256 JWT with the standard library, mints an installation token with one HTTPS call, keeps the key only in memory, and writes the token to `~/.celestia/<repo>/secrets/app-token`
**And** it renews the token every 55 minutes and once after a `401`

**Given** the keychain item is missing
**Then** the token mint fails with `CF604` naming the item

**Given** no gate clone exists
**When** the runner prepares state
**Then** it clones the repo to `~/.celestia/<repo>/gate/`, creates or checks out `factory/state` in `gate/state/`, and runs every git command as an argv list with hooks and fsmonitor off and the token passed per call, never stored in git config

**Given** records were written since the last commit
**When** `CommitStateUseCase` runs
**Then** it compares the diff with the runner's own write journal, moves any change the runner did not write to `archive/rejected/` and logs it, commits as `<app-slug>[bot]`, and pushes `factory/state`
**And** a rejected push fetches, rebases its own commit and pushes again

### Story 1.6: Runner, control socket and `celestia` CLI

As the User,
I want a background runner I can talk to with `celestia` commands,
So that the Factory runs without an open chat and I can always ask it what it is doing.

**Acceptance Criteria:**

**Given** the Factory is installed
**When** the User runs `celestia start`
**Then** the CLI writes `~/Library/LaunchAgents/dev.celestia.<repo>.runner.plist` (`KeepAlive`, `RunAtLoad`, logs in `~/.celestia/<repo>/logs/`), bootstraps it, and waits up to 10 s for `registry/runner.sock`

**Given** the runner is up
**Then** it serves JSON-RPC 2.0 on `registry/runner.sock` (mode `0600`), one JSON object per line, one request per connection, every outcome in `result` with the response shape, `error` only for protocol faults
**And** it runs a tick every 5 s and a loop every 60 s; the loop runs `CommitStateUseCase` (Story 1.5)
**And** the runner keeps a health problem list in its registry; later stories add to it and read it

**Given** a call arrives
**When** the runner reads the peer pid (`LOCAL_PEERPID`) and walks its parents
**Then** a caller with no registered `claude` ancestor may use only `control.*`, and gets `CF207` for anything else
**And** a caller inside a registered session is bound to that session's fixed id and Role, and gets `CF201` for `control.*`

**Given** any `celestia` command
**Then** it prints a plain summary by default and the response object with `--json`, and exits 0 ok, 2 invalid, 3 refused, 1 failed

**Given** the runner is not running
**When** the User runs any command except `start`
**Then** the CLI prints "the Factory runner is not running" (`CF601`) and exits 1

### Story 1.7: Start checks before any Agent runs

As the User,
I want the Factory to refuse to start when something is missing, and to tell me what,
So that it never starts half-ready on my Blueprint.

**Acceptance Criteria:**

**Given** the User runs `celestia start <blueprint path>`
**When** intent, PRD, architecture or technical design is missing under that path
**Then** the start is refused and the summary names the missing parts in plain words (FR-1)

**Given** the spec or the Holdout Scenarios are missing
**Then** the Factory warns once and continues

**Given** a required setting is empty (`CF604`; stack settings that are not set do not refuse the start, D28), a setting is invalid (`CF608`), or `~/.celestia/tools/claude/<claude_code_version>/claude --version` differs from the pin (`CF605`)
**Then** the start is refused with that code and the name of what is wrong

**Given** all checks pass
**Then** the runner creates the work clone `~/.celestia/<repo>/work/` with a read-only `staging/` worktree at `staging` HEAD (creating `staging` from `main` when absent) and one worktree per shared Role (`po/`, `architect/`, `delivery-manager/`, `review-lead/`, `operations-director/`)
**And** it merges `main` into `staging` (`SyncStagingCommand`); on a conflict it aborts the merge and refuses the start with `CF609` and a plain message
**And** it never touches the User's own checkout

### Story 1.8: Launch Agent sessions in tmux with their Profiles

As the User,
I want each shared Agent started as its own Claude Code session with its own model, effort and compaction setting,
So that every Role runs with the right strength and cost, separately from my own Claude setup (FR-3).

**Acceptance Criteria:**

**Given** the start checks passed
**When** the runner starts the Factory
**Then** it creates tmux server `-L celestia`, session `factory`, and one window per shared Agent named by its display name
**And** it launches the PO, Architect, Delivery Manager, Review Lead and Operations Director with `factory-exec <session-id> -- <claude> --session-id <id> --name <display name> --settings ~/.celestia/<repo>/settings/<agent-id>.json --setting-sources project --strict-mcp-config --permission-mode <mode> --model <m> --effort <e> --autocompact <window> "<first prompt>"`

**Given** a session is launched
**Then** its env has `CLAUDE_CONFIG_DIR=~/.celestia/<repo>/claude/`, `CLAUDE_CODE_RETRY_WATCHDOG=1`, `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=0`, `DISABLE_UPDATES=1`, `FACTORY_AGENT_ID`, `FACTORY_ROLE`, `FACTORY_HOME`, `GH_CONFIG_DIR`, the `bin/` shim on `PATH`, and the User's login env captured once with `$SHELL -lic env` (secret-looking names dropped)
**And** its `--settings` file is rendered per launch from the Role template in `<runtime>/settings/<role>.json` with `disableAllHooks: false`, `crossSessionInbound: accept`, `cleanupPeriodDays: 30`, the permission mode (never `bypassPermissions`), and a per-launch `FACTORY_SETTINGS_MARKER`
**And** its working folder is pre-trusted in the Factory Claude config before the first start
**And** `~/.claude/skills/` is linked as `claude/skills/`, and no User settings, plugins, hooks, CLAUDE.md or MCP servers load
**And** the first prompt names the Role skill; each Role skill exists as a stub that states the Role and the boot read order (later epics fill it in)

**Given** a session starts
**Then** the runner registers its session id, `claude` pid and fixed id, and appends `session.started` to `<agent-dir>/sessions.jsonl` with model, effort, `autocompact_window`, runtime SHA and transcript path

**Given** `factory-exec` already holds the lock for a session id, or `claude agents --json` lists a live process with it
**Then** the launch is refused with `CF602`; a second live session with the same display name is refused with `CF603`

### Story 1.9: Watch the Factory in iTerm2

As the User,
I want the Factory view to open by itself, one tab per Agent,
So that I can watch any Agent and type to it without setting anything up.

**Acceptance Criteria:**

**Given** `celestia start` succeeded and tmux session `factory` exists
**When** `open_iterm_on_start` is `true`
**Then** the CLI (not the runner) runs `osascript` to open an iTerm2 window with `tmux -L celestia -CC attach -d -t factory`, and each Agent window shows as a tab

**Given** the User runs `celestia open`
**Then** the same view opens; `-d` detaches an older view so there is never a double attach

**Given** iTerm2 is missing or macOS refuses the automation
**Then** the CLI prints `tmux -L celestia -CC attach -d -t factory` and the reason, and still exits 0

### Story 1.10: Guards that keep Agents inside their lane

As the User,
I want hooks that block Agents from changing Protected Files, writing to GitHub around the runner, or running outside Factory settings,
So that no Agent can switch off the rules or change my Blueprint behind my back (NFR-2).

**Acceptance Criteria:**

**Given** an Agent calls `Write`, `Edit`, `MultiEdit` or `NotebookEdit` on a Protected glob (Blueprint, holdouts, User Priorities, `.factory-runtime/**`, `.claude/**`, `.mcp.json`, `_bmad/custom/**`, `.github/workflows/**`) or on `factory_wiki_path`
**When** the path is outside the Role's AD-23 row (`protected_path` rule)
**Then** the `PreToolUse` hook denies it with `CF202` and reports a `guard.alert` to the runner

**Given** a `Bash` command is a `gh` write subcommand or `gh api` with a write method
**Then** the hook denies it with `CF204` and reports it

**Given** the hook crashes or times out (5 s)
**Then** the tool call is denied (fail closed)

**Given** a `claude` session starts in a Factory worktree
**When** `FACTORY_SETTINGS_MARKER` is missing or does not match the registry
**Then** the `SessionStart` hook answers `continue: false` with `CF207`
**And** the product repo's `.claude/settings.json` runs `~/.celestia/bin/celestia-guard session-start`, which allows sessions outside `~/.celestia/*/work/` and ends a Factory-worktree session without the marker

**Given** the runner socket is down
**Then** deny hooks decide from local data, and report hooks append to `~/.celestia/<repo>/spool/hooks.jsonl` under `flock`, which the runner drains at its next start
**And** no hook ever writes `.factory/`

### Story 1.11: Keep sessions alive through crashes and closed tabs

As the User,
I want the runner to bring back any Agent that died or whose tab I closed,
So that the Factory keeps working without me watching it (FR-2, NFR-4).

**Acceptance Criteria:**

**Given** the runner is running
**When** each tick reads `claude agents --json` and matches entries by registry pid
**Then** an `idle` or `busy` session is left alone, and a `waiting` session is marked `blocked` and never woken

**Given** an Agent's tmux window is missing or its pane is dead
**Then** the runner resumes that session at once with `--resume <id>` and the same flags as its start, and writes `session.ended` with `window-closed` or `crash`

**Given** a launched process exits within 10 s
**Then** the runner retries once; a second crash is added to the runner's health problem list

**Given** the runner itself restarts under launchd
**Then** it adopts live windows whose `claude` pid matches the registry, resumes the rest, and loses no record

**Given** `claude agents --json` fails twice in a row
**Then** the last known status is kept for one tick, then a health problem is added to the list

### Story 1.12: Wake an Agent when work waits

As the User,
I want the runner to ring an idle Agent when new work is in its inbox, without disturbing my typing,
So that work never sits unseen and my own drafts in a tab are never overwritten.

**Acceptance Criteria:**

**Given** the runner or an Agent command puts work for an Agent
**Then** it is an `inbox.item` record in `<agent-dir>/inbox.jsonl`, and `celestia inbox` returns the caller's unacked items and writes `inbox.acked`

**Given** an `idle` session has an unacked item
**When** `WakeAgentCommand` runs
**Then** it sends the exact doorbell line ``[factory-wake id=<id>] New work is waiting. Run `celestia inbox`. Do not reply to this message.`` by at most one rung per call, in order: (1) the session's messaging socket saved by the `SessionStart` report, (2) the file doorbell `registry/doorbell/<fixed-id>.bell` with the `FileChanged` `asyncRewake` hook (watch path set by `SessionStart` and `CwdChanged`), (3) `send-keys`; a rung that cannot be sent at all falls through in the same call, and the tick sends the next rung only after `WAKE_PROOF_WINDOW` 10 s without `busy` or an ack (resume moves to Story 1.14)

**Given** step 3 is next
**When** a human key was pressed in the last 5 minutes, `pane_in_mode` is `1`, the prompt line holds a draft, or the Agent's `hold` flag is on
**Then** `send-keys` is skipped

**Given** an idle Agent still has an unacked item older than one tick
**Then** the runner rings it again (lost-wake recovery)

**Given** a stuck draft blocks rung 3
**When** the User runs `celestia hold <agent> --clear-draft`
**Then** the prompt line is cleared, one `hold.draft-cleared` line is recorded with the cleared text, and the Agent is woken again

**Given** the Factory is paused
**Then** only `notice` items wake Agents

### Story 1.13: Survive sleep and stay awake on its own

As the User,
I want the Factory to keep the Mac awake while it works and recover cleanly after a sleep,
So that a closed lid never causes false timeouts or stuck Agents.

**Acceptance Criteria:**

**Given** the Factory is running and not paused
**Then** the runner holds `caffeinate -i -m -s -w <runner pid>`, and releases it when paused or stopped

**Given** the Mac runs on battery
**Then** the User is warned once per battery period

**Given** a loop sees the wall clock jump more than 60 s past the monotonic clock
**Then** the runner writes a `runner.sleep` record with the interval
**And** every Factory clock uses `AwakeDuration`, which skips logged sleep intervals
**And** a recovery pass checks each `claude` pid and status and resumes every session that died or hangs

### Story 1.14: Pause, resume, hold and stop

As the User,
I want to pause, resume and stop the Factory, and hold one Agent, from Claude Code,
So that I control the Factory without watching it (FR-2).

**Acceptance Criteria:**

**Given** the Factory is running
**When** the User runs `celestia pause` (or says "pause the factory" to the `factory` skill)
**Then** `control.json` records `paused`, every Agent gets a `notice` item, no new Story can be claimed (`CF410`), and running work finishes its current step

**Given** the Factory is paused
**When** the User runs `celestia resume`
**Then** `paused` is cleared, Agents get a `notice`, and work continues from the last recorded state

**Given** the User runs `celestia hold <agent id or display name>` (or `--off`)
**Then** that Agent's `hold` flag is set or cleared in `control.json`

**Given** the User runs `celestia stop`
**Then** each session gets a `shutdown` notice in shutdown order, carrying the `session_id` it was written for; after its `celestia final-save` call or 180 s the runner sends SIGTERM, then SIGKILL after 10 s, kills leftover children, removes stale socket records, logs a missed save after a timeout, writes `session.ended` (`stop`), and boots out the launchd job

**Given** the User's `factory` skill
**Then** it maps "start the factory on `<path>`", "open", "status", "pause", "resume", "stop" and "hold `<agent>`" to these CLI commands and shows the plain summary as is

### Story 1.15: Cost meter and budget guard

As the User,
I want every Agent's cost metered and the Factory to stop starting work near my daily budget and plan limits,
So that the Factory never spends more than I allow (NFR-3).

**Acceptance Criteria:**

**Given** a session runs
**Then** its status line runs `celestia-statusline` every 30 s, which writes `meter/<session_id>.json` atomically (cost, model, context tokens, context %, `rate_limits`, cache tokens when present) and prints `<display name> · $<cost> · ctx <%> · 5h <%>`
**And** non-JSON input prints `—` and writes nothing

**Given** meter files exist
**When** each tick sums them
**Then** `budget.json` holds cost per Role and per day in list-price USD, day boundary local midnight; a new session id first seen with a reading of the current day starts at $0, and one first seen with an older reading starts its baseline at that reading; a reading that drops for the same id starts a new baseline and is logged; readings older than 5 minutes are ignored for the plan-limit guards, while the day's spend sums every reading of the day

**Given** a meter file from an earlier day for a session the runner never saw
**Then** the day total is unchanged by it, and the session's Role comes from its `sessions.jsonl` line

**Given** today's cost reaches 90 % of `budget_usd_per_day`, or a 5-hour or 7-day rate limit reaches 90 %
**Then** new claims are refused (`CF408`, `CF409`) and `budget.json` records which guard is on and why

**Given** today's cost reaches 100 %
**Then** every Agent gets a `finish-step` notice and waits for the next day or the User

**Given** a `StopFailure` hook reports `rate_limit`
**Then** the runner pauses all Agents until the earliest `resets_at`, never treats it as a crash, and resumes them after

### Story 1.16: Status in plain words

As the User,
I want to ask "factory status" and get a short plain answer,
So that I know in seconds whether anything needs me.

**Acceptance Criteria:**

**Given** the Factory is running
**When** the User runs `celestia status`
**Then** the summary says running or paused, each Agent's state (working, idle, blocked, held), budget used today in % and any guard that is on, open health problems, and whether any question waits for the User, in under three short lines
**And** `--json` returns the same facts as data

**Given** an Agent is `blocked` on a permission prompt
**Then** the summary names that Agent and says it needs a look in its tab

### Story 1.17: Locked runtime deploy and Profile restart limits

As the User,
I want Agents to run only the Factory version merged on `main`, and to restart fresh when they grow too old or too big,
So that a half-changed Factory never runs and long sessions do not slow down.

**Acceptance Criteria:**

**Given** a new SHA of `.factory-runtime/` on `main`
**When** the runner sees it
**Then** it deploys a read-only copy to `~/.celestia/<repo>/runtime/<sha>/`, renders settings from it, and restarts every session at its next safe point with `end_reason: runtime-update`

**Given** the runtime hash differs from the deployed SHA in a loop
**Then** the runner records health problem `runtime` and redeploys from `main`

**Given** a session passes its Profile `max_compactions`, `max_rss_mb` or `max_age_hours`
**Then** it is restarted at a safe point (`signal-restart`) through the normal shutdown order
**And** `PreCompact` reports are counted per session for this check

**Given** a Profile changes
**Then** a running session keeps its Profile; the new one applies at its next restart

### Story 1.18: Claude Code pin and smoke test

As the User,
I want the Factory to use its own pinned Claude Code and test it before moving Agents to a new version,
So that a Claude Code update can never silently break wakes or guards.

**Acceptance Criteria:**

**Given** `claude_code_version` in `factory.toml`
**Then** the Factory uses `~/.celestia/tools/claude/<version>/claude` only, never the User's install, with updates off

**Given** the User runs `celestia smoke-test`, or the pin changed
**Then** a scratch session proves: a messaging-socket line arrives as a user turn; `FileChanged` with `asyncRewake` wakes an idle session; a `PreToolUse` deny cancels a call; `--settings` hooks run with `disableAllHooks: false`; `claude agents --json` shows `idle`, `busy`, `waiting`; the status line carries cumulative `cost.total_cost_usd`
**And** it logs one real `StopFailure` and `FileChanged` input and the pre-trust key name (DQ-2, DQ-3)

**Given** the smoke test fails on a new version
**Then** the start or upgrade fails with `CF606` and Agents stay on the old version

### Story 1.19: Log in to Claude Code before the Factory starts

As the User,
I want the Factory to tell me when Claude Code is not logged in, and to hand me the login link,
So that start fails with one clear step instead of a dead session, on my Mac or in a VM (FR-39, NFR-2).

**Acceptance Criteria:**

**Given** `celestia start` and Claude Code is not logged in
**Then** no session is launched, the answer is `CF612`, and the message names the authorize URL and `celestia login --code <code>`

**Given** a pending login
**Then** `celestia login` prints the URL and `celestia login --code <code>` feeds the code to the waiting process, checks `claude auth status`, and clears the pending state when it answers logged in

**Given** a VM or container
**Then** the URL travels to the host and the code travels back through `celestia login --code`; no port is forwarded and no token crosses the boundary

**Given** a login that is not finished within the timeout, or `celestia login --cancel`
**Then** the process is stopped, the state is cleared, and `start` still answers `CF612`

**Given** any Factory record, log or `.factory/` file
**Then** it holds no URL, code or token, and `registry/login.json` is denied to every session

### Story 1.20: Shared Role worktrees follow the current staging

As the User,
I want each shared Agent's worktree to carry the current skills and project files at start,
So that a skill or `CLAUDE.md` change reaches the PO, Architect, DM, Review Lead and Operations Director.

**Acceptance Criteria:**

**Given** a shared Role worktree with no uncommitted change and no commit that `origin/staging` lacks
**Then** `celestia start` resets it to `origin/staging`, so its skills and project files match

**Given** a shared Role worktree with an uncommitted change or a commit `origin/staging` lacks
**Then** `celestia start` leaves it alone and opens the health problem `worktree-stale:<role>` naming the worktree

**Given** a shared Role worktree that does not exist
**Then** `celestia start` creates it on `origin/staging`, as today

**Given** a later start after the Agent commits its work
**Then** the worktree resets again and the health problem is removed

### Story 1.21: The host helper completes the login without a file

As the User,
I want the host side of the login to open the page and take the code from my clipboard,
So that I click Copy code once and the Factory continues, with no file to edit.

**Acceptance Criteria:**

**Given** `celestia login --clipboard` and Claude Code is not logged in
**Then** it starts or reads the login, opens the URL once (as `celestia login` does; `open_browser` applies), and waits

**Given** the User clicks Copy code on the page
**Then** the helper reads a new clipboard value once, sends a code-shaped value through `control.login code`, verifies `claude auth status`, and reports logged in

**Given** a clipboard value that is not code-shaped
**Then** the helper sends nothing, keeps waiting, and says so in plain words

**Given** Claude Code rejects the code (`CF612`)
**Then** the helper stops and says: run `celestia login --clipboard` again

**Given** the login ends (state `none` or `verified`)
**Then** the helper stops

**Given** any run of the helper, by the User or by the User's assistant session in the background
**Then** its stdout, stderr, exit message and logs never hold the clipboard value or the code, and the starter learns only the outcome (`logged in`, `not a code; still waiting`, `rejected; run it again`, `login ended`)
**And** a Factory Agent that calls it gets `CF201`

**Given** `--clipboard` is not used, or the Factory runs in a VM or container
**Then** `celestia login --code <code>` works without a clipboard and without a file

## Epic 2: Agents work as a team and ask the User only when needed

Agents talk in Channels, keep Diaries and Memory, help each other up the help ladder, and save their state before every compaction and shutdown. When the team is stuck, the User gets one clear GitHub issue and answers it there or in an Agent's tab; that answer becomes a Decision Record. Every conversation is readable.

### Story 2.1: Each Role sees only its own commands

As the User,
I want each Agent to know exactly which `celestia` commands its Role may use, and nothing more,
So that Agents do not waste tokens on commands they cannot use and cannot act outside their Role.

**Acceptance Criteria:**

**Given** the method list in `designs/03-ingress-api/_api.json`
**When** an Agent runs `celestia <command> --help`
**Then** the CLI prints the command's description, input schema and errors from that same source

**Given** an Agent calls a command not listed for its Role in `agent-commands.md`
**Then** the runner refuses it with `CF201`

**Given** any Agent command input
**Then** it is one JSON object on stdin or flags (`--<field>`, `_` as `-`); with any flag, stdin is not read; with no flag, stdin is read only when input is ready at once, and an open stdin with no data is `{}`; a schema mismatch is refused with `CF101` naming the field
**And** any path or ref under the holdout folder is refused with `CF103`

**Given** a Role skill
**Then** it lists only its Role's commands (D19) and has a boot section that reads User Priorities (`user_priorities_path`) and the Blueprint's terms before any work, and tells the Agent to use those terms the same way everywhere (FR-28)
**And** later stories add their reads to that boot section in the spine order: Handover Note, Agent Memory, User Priorities, Blueprint terms

### Story 2.2: Agent Diary and Memory

As the User,
I want every Agent to keep a dated journal, its decisions with reasons, its lessons and short lasting notes,
So that Agents learn across sessions and I can see why each one acted (FR-21, NFR-6).

**Acceptance Criteria:**

**Given** an Agent runs `celestia diary add` with `entry` `journal`, `decision` or `lesson`
**Then** one `diary.*` record is appended to its own `<agent-dir>/diary/entries.jsonl`, stamped with its bound fixed id
**And** a `decision` without `reason` is refused with `CF101`

**Given** an Agent runs `celestia memory add` or `celestia memory retire`
**Then** a `memory.added` or `memory.retired` record is appended to its own `<agent-dir>/memory/entries.jsonl`; retiring appends, never deletes

**Given** a shared Agent
**Then** `<agent-dir>` is `.factory/agents/<id>/`; for a Lab Agent it is `.factory/labs/<lab-id>/agents/<id>/`

**Given** an Agent starts a session
**Then** its Role skill loads its active Memory (added minus retired) as part of the boot read order

### Story 2.3: Read Factory records

As the User,
I want Agents to look things up in the Factory's records before they ask anyone,
So that questions reach a person only when the answer is not written down (FR-15).

**Acceptance Criteria:**

**Given** an Agent runs `celestia records tail`, `celestia records search` or `celestia records show` with a record name from the canon catalog
**Then** it gets the matching records, paged by `n` or `limit`, with output under 25,000 tokens
**And** an unknown record name is refused with `CF102`

**Given** a log was rolled into `archive/`
**Then** `tail` and `search` read across the archive and the current file

**Given** a read would touch a holdout path
**Then** it is refused with `CF103`

### Story 2.4: Handover Notes

As the User,
I want Agents to write what their next session must carry on,
So that a restart never drops work in progress.

**Acceptance Criteria:**

**Given** an Agent runs `celestia handover write` with `scope` `epic`, `story` or `checkpoint`
**Then** a `handover.written` record is appended to its own `<agent-dir>/handover/notes.jsonl`

**Given** a new session of that Agent starts
**Then** its Role skill reads the latest Handover Note first, before anything else

**Given** `celestia records show --record handover --id <id>`
**Then** the Agent gets that note in full

### Story 2.5: Active compaction with a checkpoint first

As the User,
I want the runner to compact each session at a safe moment, after the Agent saved its state,
So that a long session never loses decisions in progress to an automatic compaction (D23).

**Acceptance Criteria:**

**Given** a session's `context_tokens` reach `active_compact_at` × `autocompact_window`, or it is idle `active_compact_idle_min` minutes with at least `active_compact_idle_min_tokens` tokens and its meter cost is above `quiet_baseline_cost_usd` (or it has no baseline yet)
**When** the session is `idle` and has no checkpoint since its last compaction
**Then** the runner rings the checkpoint doorbell (exact text in `compaction.md`) and waits up to `checkpoint_wait_min` for a `handover.written` record with `scope: checkpoint`

**Given** no checkpoint arrives
**Then** the runner rings once more, then records a health problem and does not compact

**Given** the checkpoint exists and the session is idle
**Then** the runner types `/compact <focus note with the checkpoint id>` through gated `send-keys`; with no finished compaction in 3 minutes it records a health problem, which a finished compaction removes

**Given** the `SessionStart` report with source `compact` arrives
**Then** the runner sends the restore message (read the checkpoint and the last 20 Diary entries, then continue); with no `celestia records show` of that checkpoint in 5 minutes it sends it once more, then records a health problem

**Given** a session finished its restore and then stays idle with no new turn
**Then** the runner saves `quiet_baseline_cost_usd` at its first idle tick after the restore, and the idle trigger does not fire again until the meter cost rises above that baseline, even after `active_compact_idle_min` minutes

**Given** an idle session below `active_compact_idle_min_tokens` tokens
**Then** the idle trigger does not fire

**Given** a busy session passes `late_checkpoint_at` with no checkpoint
**Then** the runner writes `checkpoint_due: true` to `meter/<session_id>.state.json`, and the `PostToolUse` hook adds the "checkpoint due" note after each tool call until it is saved

**Given** a `PreCompact` report with `trigger: auto`, or a compaction with no checkpoint before it
**Then** it is counted as unplanned in the registry, and the restore message still names the latest checkpoint if any

### Story 2.6: Lab Wikis and Wiki Proposals

As the User,
I want Labs to keep a shared wiki and every Agent to propose lessons for the Factory Wiki,
So that what the Factory learns is written once, in one place, with its evidence (FR-22).

**Acceptance Criteria:**

**Given** a Lab Agent or the Delivery Manager runs `celestia wiki write` for `.factory/labs/<lab-id>/wiki/`
**Then** the page is replaced, its old version moves to `archive/`, and one line is appended to that wiki's `log.md`; `index.md` lists every page
**And** any other Role writing a Lab Wiki is refused with `CF201`

**Given** any Agent runs `celestia wiki propose`
**Then** the proposal is written to `.factory/wiki-proposals/<id>.md` and `wiki.proposed` is appended to `wiki-proposals/index.jsonl`
**And** a proposal that refs a holdout path is refused with `CF103`

**Given** a lesson is proposed or written
**Then** it links its evidence: a Decision Record, an issue the User filed, or a merged PR that passed all checks; a lesson with no evidence link is refused with `CF101`

### Story 2.7: Final save before every shutdown

As the User,
I want every Agent to save what it learned before its session ends,
So that nothing learned in a session is lost at a restart, pause or stop (FR-36).

**Acceptance Criteria:**

**Given** an Agent gets a `shutdown` notice (stop, Epic restart, end of a Story run, end of a daily run, runtime update; a pause asks only that the current step finish)
**When** it is a shared Agent (PO, Architect, DM, Review Lead, Operations Director)
**Then** its Role skill updates its Diary and Agent Memory and sends a Wiki Proposal; the DM also updates the Lab Wikis
**And** when it is a Lab Agent it updates its Diary and its Lab Wiki
**And** it then calls `celestia final-save`

**Given** `celestia final-save` is called
**Then** the runner goes on with the shutdown at once

**Given** a session starts after a stop
**When** its inbox holds a shutdown notice whose `session_id` is not its own
**Then** it ignores that notice, logs one line saying so, and takes new work (AD-1, NFR-4)

**Given** no `celestia final-save` within 180 s, or a crash
**Then** the runner logs a missed save and the next session starts from the last saved state

### Story 2.8: Channels

As the User,
I want group conversations between Agents written to Channel files that only members can post to,
So that every team discussion is visible and traceable (FR-19, NFR-1).

**Acceptance Criteria:**

**Given** an Agent runs `celestia channel create` with a name, members and `visibility` (`public` or `private`)
**Then** the first line of `.factory/channels/<name>.jsonl` is `channel.created` with members and visibility; a Channel whose members are all in Lab `n` lives in `.factory/labs/lab-<n>/channels/<name>.jsonl` with the `lab-<n>-` prefix dropped

**Given** `celestia channel add-member`
**Then** the owner may add anyone; any Agent may add itself to a `public` Channel; others are refused with `CF201`

**Given** a member runs `celestia channel post` with `to`, `topic`, `status` (`open`, `answered`, `closed`), `text` and optional `refs`
**Then** one `channel.message` is appended, one `inbox.item` goes to each receiver, and each receiver is woken
**And** a non-member is refused with `CF205`
**And** a ref to a file is a path or link, never pasted content

**Given** the Factory starts the first time
**Then** a public Factory `general` Channel exists with every shared Agent as a member

### Story 2.9: Direct messages recorded

As the User,
I want every 1:1 message between Agents recorded, with each Agent talking only to its contacts,
So that no Agent talk happens off the record (FR-19, AD-3).

**Acceptance Criteria:**

**Given** an Agent sends a `SendMessage` to another session by display name
**Then** the `PostToolUse` hook reports sender, receiver and text to the runner, which maps display names to fixed ids (Term Set and `labs.jsonl`) and appends a `channel.message` to `dm-<id-a>-<id-b>` (ids sorted)

**Given** the Delivery Manager runs `celestia contacts set`
**Then** `.factory/contacts.json` is replaced with the new `may_message` lists; any other Role is refused with `CF201`

**Given** a Role skill
**Then** it tells the Agent to message only its contacts and never to reply to a runner doorbell (MVP: no hook block)

### Story 2.10: Help Requests and the help ladder

As the User,
I want stuck Agents to ask each other for help step by step, with a 5-minute clock on every step,
So that only problems the team truly cannot solve reach me (FR-34, FR-15, FR-16).

**Acceptance Criteria:**

**Given** an Agent runs `celestia help-request open`
**Then** it must give `blocked`, `tried`, `looked` (where it looked and what it found), `options` and `recommendation`, or it is refused with `CF101`
**And** the request opens at the caller's start step: `lab` for Lab Agents (their Lab `general` Channel), `delivery-manager` for the PO and Architect Agents
**And** an `inbox.item` goes to each helper at that step and they are woken

**Given** a helper runs `celestia help-request reply`
**Then** an answer closes the request as `answered`; a wait reply ("working on it, N min") moves the step clock N minutes out

**Given** 5 awake minutes pass with no reply, the wait runs out, or the requester runs `celestia help-request move-up`
**Then** the step closes as `moved-up` and a new `open` request at the next step links back with `parent_id` (clock moves are written by the runner)

**Given** a request reaches step `higher`
**Then** the DM gets it with a choice to route it to the PO (scope), Architect (design), Review Lead (review meaning) or Operations Director (how the Factory works), or to decide itself; a higher Agent that is silent 5 minutes sends it back to the DM

**Given** a Role skill
**Then** it lists when an Agent must ask (build `blocked`, 3 failed tries, unclear goal, documents disagree, missing tool or access, budget used up, stuck discussion), forbids skipping a step, and forbids retrying with a stronger model instead of asking

### Story 2.11: Agents write to GitHub through the runner

As the User,
I want every Agent PR, comment, issue and push to go through the runner under the Factory App, labelled with the Agent that wrote it,
So that I can tell who did what and no Agent ever uses my account.

**Acceptance Criteria:**

**Given** an Agent runs `celestia push`
**Then** the runner pushes `HEAD:refs/heads/<own branch>` from the caller's worktree; another branch is refused with `CF206`; a rejected push returns `CF503`

**Given** `celestia pr open`, `celestia comment` (including a reply in a review thread) or `celestia issue open`
**Then** the runner runs the `gh` command from `04-egress-api/github.md` with the App token and the Factory `GH_CONFIG_DIR`, body through stdin
**And** the body starts with `**[<display name> · <Role>]**` and ends with `<!-- factory-agent=<fixed id>; key=<outside-action key> -->`
**And** before writing it looks up the key, and returns the existing object when found
**And** the PR base comes from the PR kind (AD-23), never from the Agent
**And** GitHub writes go one at a time, at most one per second

**Given** `gh` fails
**Then** `401` renews the token and retries once; rate limits wait up to 60 s, then `CF501`; other refusals return `CF502` with GitHub's message; timeouts return `CF501` and are safe to retry

**Given** an Agent commits in its worktree
**Then** its Role skill adds the trailers `Factory-Agent: <fixed id>` and `Factory-Role: <role>` and no `Co-authored-by`

**Given** the Factory starts
**Then** the labels `factory:story`, `factory:escalation`, `factory:release` exist (`gh label create --force`)

### Story 2.12: Escalations the User understands in 30 seconds

As the User,
I want a question from the Factory to arrive once, assigned to me, on the PR it is about or as one GitHub issue, clear in under 30 seconds, with a default and a deadline,
So that I can answer fast and the Factory keeps going if I do not (FR-17, FR-20, FR-16).

**Acceptance Criteria:**

**Given** the DM, the Review Lead or the Operations Director runs `celestia escalation open`
**Then** the runner writes one comment on the PR it names and assigns that PR to `user_github_login`, or, with no PR, opens a GitHub issue assigned to `user_github_login`, label `factory:escalation`, with: plain question (issue title, ≤ 120 characters), short context, options, recommendation, default, `default_safe`, and a deadline (24 h unless given)
**And** it writes `escalation.opened` after the comment or the issue exists
**And** a merged or closed PR, and a second open question on one PR, are refused with `CF101`
**And** any other Role is refused with `CF201`

**Given** an Escalation is about code
**Then** the body quotes the code inline as a short code block; the Role skills' shared writing rules forbid a file and line alone and put the point first: what happened, what is needed, the recommendation

**Given** the deadline passes in awake time with no answer
**When** `default_safe` is `true`
**Then** the runner writes `escalation.default-used` and wakes the opener
**And** when it is `false` the Escalation stays open

**Given** the opener acted on the answer
**When** it runs `celestia escalation open` with `close: true`
**Then** `escalation.closed` is written and the issue is closed; a question on a PR closes its record only, and the PR stays open

**Given** a status update with no decision or rescue
**Then** no Agent opens an Escalation for it

**Given** the budget guard or a plan-limit guard turns on (Story 1.15)
**Then** the runner gives the DM a `notice` item, and the DM opens one Escalation for that day: raise the budget, or wait (default, safe) (NFR-3)

### Story 2.13: The User's answers become Decision Records

As the User,
I want my "yes" on GitHub or in an Agent's tab to be recorded and shown back to me,
So that only my real answers count as approval and I can correct a wrong record (FR-18).

**Acceptance Criteria:**

**Given** open Escalations
**When** each runner loop polls their comments (`gh issue view --json comments`)
**Then** each new comment by `user_github_login` becomes an `inbox.item` (`user-reply`) for the opener, the opener is woken, and the cursor in `github-watch.json` moves; a lost loop re-reads from the same cursor

**Given** an Agent heard the User answer (on GitHub or typed in its tab)
**When** it runs `celestia decision record` with the question, the User's words and where they were said
**Then** `decision.recorded` is appended to `.factory/decisions.jsonl` with the bound Agent id
**And** the runner posts a copy on the related issue or PR
**And** a linked Escalation gets `escalation.answered`

**Given** a message between Agents says "the User said yes"
**Then** it is not approval; only a `decision.recorded` counts

## Epic 3: Hand over a Blueprint, get an approved plan on GitHub

The User points the Factory at a Blueprint. The PO Agent says back what it understood and the gaps, splits the work into Epics and Stories (plus setup Stories when CI or app start is missing), and the plan shows on the GitHub Progress Board. The User approves once and the plan merges to `staging`. The PO and Architect Agents propose Blueprint changes by PR.

### Story 3.1: One Factory plan index over both BMAD flows

As the User,
I want one file that lists every work unit and every Story in one build order, whatever BMAD flow each uses,
So that the Factory always knows what comes next without changing BMAD's own files (FR-29).

**Acceptance Criteria:**

**Given** `.ai-aftifacts/implementation-artifacts/factory-plan.yaml` on `staging`
**When** `PlanRepository` reads it
**Then** it is validated against `designs/06-data-modeling/factory-plan.schema.json`
**And** each work unit has `flow` (`quick` or `project`), its BMAD path, a one-line reason for the flow, and `approved_by` (Decision Record id, when approved)
**And** each Story has its Factory Story id (quick `<spec-slug>.<id>`, project `<epic>-<story>`), `depends_on`, `touches` globs, `blueprint_refs` (`{doc, anchor, sha256}`) and `kind` (`feature`, `fix`, `setup`), in one global order

**Given** the plan has a duplicate Story id, a `depends_on` that names no Story, or a dependency cycle
**Then** validation fails and names the problem

**Given** a Story id
**Then** `PlanRepository` finds its BMAD story spec by flow (quick `spec-<slug>/stories/<id>-<slug>.md`, project the prefix `spec-<epic>-<story>-`) and never writes any BMAD or plan file

**Given** a `blueprint_refs` entry
**Then** its hash is computed over the section text from its heading to the next heading of the same or higher level, whitespace normalized

### Story 3.2: PO plans a small requirement in the quick flow

As the User,
I want the PO Agent to turn a small, self-contained requirement into a `bmad-spec` folder with ordered Stories,
So that small work gets a light plan that BMAD tools can still open (FR-4, FR-29).

**Acceptance Criteria:**

**Given** the PO Agent picks the quick flow for a requirement
**Then** it writes `.ai-aftifacts/specs/spec-<slug>/SPEC.md` and `stories.yaml` per the `bmad-spec` stories schema, itself (unattended), plus a `factory-plan.yaml` work unit with `flow: quick` and the reason

**Given** each Story it writes
**Then** it has a problem statement, checkable acceptance criteria, its dependencies, and a link to the Blueprint section it comes from (`blueprint_refs`)
**And** Stories whose `touches` overlap are ordered one after another

**Given** the `factory-po` skill
**Then** it writes only the Plan PR globs of AD-23 in its own worktree; the Protected Files hook denies anything else

### Story 3.3: PO plans a large requirement in the project flow

As the User,
I want the PO Agent to turn a larger requirement into BMAD Epics, sprint status and compiled epic context,
So that big work follows BMAD's project flow and Labs never have to compile context themselves (FR-4, FR-29).

**Acceptance Criteria:**

**Given** the PO Agent picks the project flow for a requirement
**Then** it writes `.ai-aftifacts/planning-artifacts/epics.md` in `bmad-create-epics-and-stories` format, runs `bmad-sprint-planning` for `.ai-aftifacts/implementation-artifacts/sprint-status.yaml`, and compiles `epic-<N>-context.md` for each new Epic
**And** it adds `factory-plan.yaml` work units (`flow: project`, reason) and the Stories in global order with the Factory fields

**Given** one project
**Then** quick and project work units can sit side by side in `factory-plan.yaml`, and Story order inside a unit matches BMAD's own order

### Story 3.4: Setup Stories first when the repo is not ready

As the User,
I want the Factory to plan setup work first when my repo has no CI or no way for an Agent to start the app,
So that app validation and hidden checks can work from the first real Story (FR-1).

**Acceptance Criteria:**

**Given** the Factory starts on a repo
**When** the runner runs the readiness checks (`readiness_grade` rule, yes/no scripts): Bronze = README, `.gitignore`, Blueprint present; Silver = Bronze + CI workflow, PR template, `app_start_command` that starts the app
**Then** the grade is recorded as `grade.readiness`

**Given** a stack setting is not set (the `other` preset, D28)
**Then** the PO Agent plans one `kind: setup` Story at the front of the build order: read the product repo and set `app_start_command` and every empty Quality Contract command; its PR targets `main`, so the User merges it

**Given** the grade is below Silver
**Then** the PO Agent plans `kind: setup` Stories for each missing item at the front of the build order, before any feature Story

**Given** a setup Story
**Then** its PR targets `main` (AD-23 Setup row), so the User merges it

### Story 3.5: Read-back, Plan PR and the User's approval

As the User,
I want the PO Agent to tell me in plain words what it understood, then merge the plan only after I say yes,
So that no code is written on a plan I have not approved (FR-5).

**Acceptance Criteria:**

**Given** the PO Agent finished a split
**When** it runs `celestia pr open` for its `plan/<slug>` branch
**Then** the Plan PR targets `staging`, carries only Ticket Tree files, and after the Agent header its body opens with a plain read-back: what it understood, one list of gaps, and the "always review" areas the Blueprint names (or a note that none are named and the User can add some)

**Given** a Plan PR waits for approval
**When** the User comments on it
**Then** the runner's GitHub watch turns the comment into an `inbox.item` (`user-reply`) for the PO, and the PO records the answer with `celestia decision record`

**Given** a Decision Record approves the Plan PR at its head SHA
**When** the DM runs `celestia request merge` for it
**Then** the runner answers `accepted`, writes `request.submitted`, checks the record and that every path is a Plan PR glob, posts the `factory/graded` check on that SHA, squash-merges it, and writes `request.done`; privileged requests run one at a time
**And** it sets `approved_by` on the work unit
**And** without a Decision Record, or with another path changed, it writes `request.refused` with the code

**Given** two Plan PRs
**Then** they merge one at a time; a conflict on `sprint-status.yaml` sends the PR back to the PO, who re-runs its BMAD step on the new `staging`

**Given** this epic
**Then** every Plan PR needs a Decision Record; the lighter rule for in-Epic changes (Review Lead review, no User approval) comes in Epic 5

### Story 3.6: The plan on the GitHub Progress Board

As the User,
I want every Epic and Story to show on my GitHub Project board after each plan merge,
So that I can see the plan without opening the Factory (FR-6).

**Acceptance Criteria:**

**Given** a Plan PR merged
**When** the runner runs `SyncBoardCommand`
**Then** it reads `factory-plan.yaml` (order, both flows), `epics.md` (project text), `SPEC.md` and `stories.yaml` (quick text)
**And** every Story has one GitHub issue (label `factory:story`) added to project `board_project_number`, with its Epic and order
**And** project, field and option ids are cached in `.factory/board.json`
**And** it never writes a BMAD file and never sets a Story status

**Given** the sync runs twice
**Then** no duplicate issue or board item is created

**Given** the App cannot write a user-owned board (`HTTP 403`)
**When** a Projects-only PAT is in the keychain item `celestia.<repo>.board-pat`
**Then** the runner does the board writes with it; else it records a health problem with GitHub's message

### Story 3.7: Blueprint Change PRs from the PO and Architect Agents

As the User,
I want the PO and Architect Agents to propose Blueprint fixes as PRs only I can merge, and the plan to follow my merge,
So that the Blueprint never changes behind my back and the plan stays true to it (FR-26).

**Acceptance Criteria:**

**Given** the PO Agent (scope) or the Architect Agent (design) finds the Blueprint unclear, wrong or missing something
**Then** it uses `bmad-correct-course` in its own worktree, writes only Blueprint globs, and opens a Blueprint Change PR to `main` with a plain summary first
**And** work blocked by that gap waits; other work continues

**Given** the PO Agent drafts Holdout Scenarios for the User
**Then** it writes them under `holdouts/` in a Blueprint Change PR and cannot read them back (deny rule)

**Given** the Architect Agent
**Then** its `factory-architect` skill answers design questions that reach it on the help ladder, from the Blueprint, using `bmad-architecture`

**Given** the User merged a Blueprint Change PR or any change to `main`
**When** the runner sees a new `main` SHA
**Then** it merges `main` into `staging` and wakes the PO Agent, which re-checks the planned Stories and opens a Plan PR for the ones the change affects

### Story 3.8: Clear the deferred items Epic 3 can prove

As the User,
I want the small gaps Epic 3 can close now to be closed,
So that the deferred register holds only work a later Story owns (sprint change proposal 2026-11-02, Group 2).

**Acceptance Criteria:**

**Given** a setup Story works in a `setup/<slug>` worktree
**When** the Protected Files hook checks a write to `.factory-runtime/config/**` or `.github/workflows/**`
**Then** the write is allowed, and the same write from a `story/*` worktree is still refused (`CF202`)

**Given** an Agent sends a message to a socket address (`uds:…/<pid>.sock`)
**Then** the runner maps the pid to its registry session and records the message in that Agent's channel
**And** an unknown pid opens a health problem, as an unknown name does today

**Given** `control.json` holds a `pause_reason`
**When** the User runs `celestia status`
**Then** the reason is shown

**Given** the shipped `factory-plan.schema.json` is missing or corrupt
**Then** the reader answers `CF610` and names the file

**Given** an Agent calls an `agent.*` method no module serves
**Then** the answer carries a named Factory code that says the command is not built yet, never `CF999`

**Given** a Wiki page or snapshot is larger than the records page bound
**Then** `celestia records show --path` answers the head of the file and names the cut in its message

**Given** the two live checks (`claude agents --json`, `celestia stop`)
**Then** each finding is recorded, and is either fixed or deferred with evidence

## Epic 4: Labs build Stories into tested PRs

The Delivery Manager creates named Labs and hands each the next ready Story. The Dev Agent builds it with `bmad-build-auto`; the App Validator uses the app like a user and runs the hidden Holdout Scenarios. The result is a PR with its checks passed. Stuck Labs get help or a rescue request; a Story that waits for the User never stops the others.

### Story 4.1: Create and close named Labs

As the User,
I want the Delivery Manager to open a Lab for each work unit with fresh names from my Term Set,
So that each Lab is easy to tell apart and no name is ever reused in my project (FR-37, FR-7).

**Acceptance Criteria:**

**Given** a work unit is approved and ready to start
**When** the DM generates a Lab name and two member names with the active Term Set's naming prompt and runs `celestia request lab-create`
**Then** the runner checks `max_labs` (`CF406`) and that no name was used before in this project (`lab_name_free`, `CF407`)
**And** it writes `lab.created` with the fixed id `lab-<n>` (n never reused) and the names, creates `.factory/labs/lab-<n>/`, the `lab-<n>/validator/` worktree, the Lab `general` Channel (Dev Agent, App Validator, DM), and launches the App Validator session

**Given** `celestia request lab-destroy`
**When** the Lab still holds an active or parked Story
**Then** it is refused with `CF405`
**And** otherwise the App Validator stops (`lab-destroyed`), its panes and every remaining Lab pane close, `lab.destroyed` is written, and the Lab folder is kept

**Given** v1
**Then** the DM runs one or two Labs until the User has tested the first Feature

### Story 4.2: Claim the next ready Story

As the User,
I want the Delivery Manager to claim Stories in plan order, one Lab per Story, only when it is safe,
So that Labs never collide and never start unapproved, over-budget or blocked work (FR-31, FR-7).

**Acceptance Criteria:**

**Given** the `factory-delivery-manager` skill looks for work
**When** it runs `celestia run set claimed` for a Story and Lab
**Then** the runner applies `can_claim`, in this order: the Story is in `factory-plan.yaml` (`CF411`), its work unit has `approved_by` (`CF413`), every `depends_on` Story is `done` (`CF413`), no running Story has overlapping `touches` (`CF413`), no other Lab holds it (`CF413`), the Factory is not paused (`CF410`), and budget and plan limits are under 90 % (`CF408`, `CF409`)
**And** on success it writes `run.state-changed` (`claimed`) in `.factory/runs/<story-id>/state.jsonl`

**Given** any `celestia run set`
**Then** `Run.move` refuses a move not in the canon Status transitions table (`CF302`) or by a writer that does not own the target state (`CF303`)

**Given** a Story's status changes
**Then** the DM runs `celestia board status`, and the runner sets that Story's status on the Progress Board

### Story 4.3: Dispatch a fresh Dev Agent per Story

As the User,
I want each Story built in its own branch and working copy by a fresh Dev Agent session,
So that no Story inherits another Story's context or files (FR-4, FR-7).

**Acceptance Criteria:**

**Given** a Story moved to `claimed`
**When** the runner runs `DispatchStoryUseCase`
**Then** it creates (or reuses) the worktree `work/lab-<n>/story-<id>/` on branch `story/<id>-<slug>` from `origin/staging`, touches every committed `epic-*-context.md`, and launches `lab-<n>-dev` with that worktree as its working folder
**And** a leftover worktree from a crash with another branch moves to `work/.trash/<time>/`, never deleted

**Given** a first run
**Then** the dispatch prompt names `bmad-build-auto` with the quick folder and id, or the project epic story id and its `### Story <N>.<M>` section
**And** any later run is dispatched by the existing story spec path

**Given** the Dev Agent session boots
**Then** it reads the Story's last Handover Note first and moves the run to `building`

**Given** a `claimed` Story with no live Dev Agent session in a loop
**Then** `ReconcileRunsUseCase` dispatches it again

**Given** a Story spec is `done`
**Then** it is never dispatched again

### Story 4.4: The Dev Agent builds with `bmad-build-auto` and stops at `in-review`

As the User,
I want each Story built by BMAD's unattended build, ending at `in-review` or `blocked`, never `done`,
So that only a reviewed and graded merge can mark a Story done (FR-30, FR-8).

**Acceptance Criteria:**

**Given** `_bmad/custom/bmad-build-auto.toml` (Protected)
**Then** its `on_complete` flips the final `done` to `in-review` in a second local commit and prints one `FACTORY_RESULT status=… spec=… head=…` line
**And** its persistent facts make the run trust the committed epic context and halt `blocked` with `epic context missing` when it is absent or invalid, and ignore `factory-plan.yaml`
**And** it blanks the `blind-hunter` and `intent-alignment` self-review layers

**Given** the `factory-dev` skill
**Then** before coding the Dev Agent writes in the Story what it understood and what it will build (NFR-6), commits with the Factory trailers, and writes a Story Handover Note at the end of the session
**And** the Protected Files hook denies Lab writes to Ticket Tree files other than the Story's own spec, including `epic-*-context.md`

### Story 4.5: Read the build result and open the Story PR

As the User,
I want the runner to read the build result from files, not from what the model says, and the Lab to open a PR linked to the Story,
So that a Story's state is always true and every built Story becomes a reviewable PR (FR-8, FR-30).

**Acceptance Criteria:**

**Given** the Dev Agent session stops, or a runner loop runs
**When** `ReadBuildResultUseCase` reads the spec frontmatter `status`, `git status` and `HEAD` against `baseline_revision` in the Story worktree
**Then** it writes `run.build-result` (`in-review` or `blocked`), wakes the DM, and wakes the App Validator for that SHA when the result is `in-review`
**And** a flip to `in-review` that did not happen counts as `blocked`
**And** run evidence files (`bmad-build-auto-result-*.md`, saved patches) move to `.factory/runs/<story-id>/`

**Given** an `in-review` result
**Then** the branch was pushed and the Story PR opened before the result was written: while the remote branch does not hold `HEAD` or no open Story PR has it, no result is written and the Dev session keeps running, and after `build_pr_wait_min` the result is `blocked` with the reason `no PR at <head>`
**And** the Story PR goes to `staging` whose title starts with the Factory Story id, which links the Story's GitHub issue, and whose body says what was built, what was decided and why, plain summary first

**Given** a Story PR adds a second `spec-<epic>-<story>-*` file or touches `sprint-status.yaml`, `epics.md`, epic context or `factory-plan.yaml`
**Then** the DM rejects it and sends it back

**Given** the Dev Agent session ends at `in-review` or `blocked`
**Then** the runner writes `session.ended` (`story-end`)

### Story 4.6: Hide Holdout Scenarios from everyone but the App Validator

As the User,
I want the hidden checks I write to be readable only by the App Validator,
So that the Dev Agent cannot build just to pass them (FR-9, AD-10).

**Acceptance Criteria:**

**Given** the `--settings` of every Role except the App Validator
**Then** it has the permission deny rule `Read(//<abs>/holdouts/**)` (double slash) for every worktree

**Given** any non-Validator Agent touches a holdout path with a file tool, or a `Bash` command whose `command` text names the holdout path
**Then** the `PreToolUse` hook denies it with `CF203`, writes a `guard.alert` through the runner, and the DM is woken

**Given** a transcript of a session that read holdout text
**Then** it is never resumed by a non-Validator Role

**Given** the accepted MVP risk
**Then** the Role skills and docs state that git history still shows holdouts and that reading it on purpose is forbidden

### Story 4.7: The App Validator checks the app like a user

As the User,
I want a second Agent in each Lab to start the app and use it like a real user, checking the Story's criteria and my hidden checks,
So that each PR already works the way I asked before anyone reviews it (FR-8, FR-9).

**Acceptance Criteria:**

**Given** a Story result is `in-review` at a committed SHA
**When** the App Validator moves the run to `validating`
**Then** it starts the app with `app_start_command` on a clean checkout of that SHA, with `FACTORY_LAB_PORT_BASE` (`4000 + 100·n`), `FACTORY_LAB_DB` and `FACTORY_LAB_PROJECT` (`lab-<n>`), and the secrets the runner loaded from `app_env_keys`
**And** it drives the app with the Playwright CLI, `pexpect` or `curl`, as set for the product
**And** it checks every acceptance criterion and runs every Holdout Scenario

**Given** each Holdout Scenario run
**Then** the App Validator records `celestia holdout result` with `{scenario_id, sha, result}` only, and never writes holdout text to a Channel, Wiki, Diary, message or PR

**Given** a criterion or holdout fails
**Then** it tells the Dev Agent in plain words what failed, without holdout text

**Given** the run ends
**Then** traces, video and screenshots in `work/lab-<n>/validator/.runs/<sha>/` are deleted, and the app and its containers are stopped

**Given** the app does not start
**Then** the App Validator retries once, then opens a Help Request at step `lab` with the start log path

**Given** a port in its Lab range is in use
**Then** it kills only processes in its own range and retries once

### Story 4.8: Lab loops, replan and rescue

As the User,
I want failed builds and validations to go round the Lab loop a few times, then get a replan, then reach me,
So that Labs never loop forever and I hear about a Story only when the team cannot fix it (FR-8, FR-30).

**Acceptance Criteria:**

**Given** a validation failed or a build ended `blocked`
**When** the DM re-dispatches the Story (`claimed`)
**Then** it counts as one Lab loop (`Run.cycles`)

**Given** a build ended `blocked` by an intent gap
**Then** the DM routes it to the PO or Architect Agent on the help ladder, or raises an Escalation

**Given** 3 failed Lab loops
**Then** the DM replans once (a new fix plan to the Lab); if the Story still fails, the DM raises a rescue Escalation that says in plain words what was tried, the options and a recommendation

**Given** deferred work found in a build
**Then** the DM drops it with a reason in its Diary, or asks the PO Agent to add Stories for it

**Given** a small Story or fix
**Then** the DM may send it through a lighter loop that still runs the App Validator and never skips a review step

### Story 4.9: Park a waiting Story and pull the next

As the User,
I want a Story that waits for my answer to step aside while the Lab keeps working,
So that one open question never stops the Factory (FR-17, AD-20).

**Acceptance Criteria:**

**Given** an Escalation opens on a Story in `claimed`, `building` or `validating`
**Then** the DM moves it to `parked`, its worktree stays under `lab-<n>/`, its Dev Agent session ends, and the Lab claims the next ready Story

**Given** a Lab already holds 2 parked Stories
**Then** it claims no more work until one resumes

**Given** the User answered or the gap closed
**Then** the DM moves the Story back to `claimed`, and a new Dev Agent session resumes it by its spec path

**Given** a Lab whose work unit is finished
**Then** it stays open while it holds a parked Story

### Story 4.10: Shared Agents can see Lab work in progress

As the User,
I want the Delivery Manager, Review Lead, PO, Architect and Operations Director to see what each Lab is doing right now, including uncommitted work,
So that they decide and help from the current state, not a stale one (FR-7).

**Acceptance Criteria:**

**Given** a worktree is created, parked or removed, or a loop runs
**Then** the runner updates `.factory/worktrees.json`: owner, Lab, Story, branch, path, HEAD SHA, uncommitted changes

**Given** a shared Agent runs `celestia worktree list`
**Then** it gets that list; Lab Agents are refused with `CF201`

**Given** a shared Agent's `--settings`
**Then** it allows `Read(//<home>/.celestia/<repo>/work/lab-*/**)` and never uses `--add-dir`, and its Role skill forbids writing there

**Given** a Lab Agent
**Then** its Role skill tells it to read only its own Lab

### Story 4.11: Delivery Manager health check every 15 minutes

As the User,
I want a quick script to check all Labs every 15 minutes and wake the Delivery Manager only when something is wrong,
So that stuck work is fixed early without spending tokens when all is fine (FR-27).

**Acceptance Criteria:**

**Given** a loop where 15 awake minutes have passed since the last digest
**When** the runner runs the health digest script
**Then** it writes `health.digest` with: Labs with no progress, claims with no live session, Stories whose dependencies a Blueprint Change PR changed, failing CI on `staging`, and health problems recorded by other stories

**Given** the digest finds a problem
**Then** the DM gets an `inbox.item` and is woken; it fixes what it can or asks the PO Agent for Stories, and opens an Escalation only when it cannot fix the problem itself

**Given** the digest finds nothing
**Then** no Agent is woken

## Epic 5: Review, grade and merge to staging

The Review Lead reviews every PR against the Blueprint, one inline comment per finding. Safe PRs (Gold) merge to `staging` with no User action; risky PRs (Silver) come to the User with the code quoted. After five Review Cycles the User gets a rescue request. The repo grade adds fix Stories when it drops.

### Story 5.1: Quality Contract runs in CI on every PR

As the User,
I want fixed quality checks with thresholds to run on every PR, by script, not by opinion,
So that code stays simple and healthy and no Agent can pass by weakening the checks (NFR-5).

**Acceptance Criteria:**

**Given** `.factory-runtime/config/quality.toml` lists checks (lint, types, coverage on changed lines, duplication, architecture rules), each with `command` and `threshold`
**When** a PR SHA is pushed
**Then** the Protected workflow `.github/workflows/factory-quality.yml` runs the tests and every check, compares them with the merge base, and reports each as a check run on that SHA

**Given** a threshold is loosened, a check removed, or a test weakened or removed in a PR
**Then** the workflow marks it as a `quality-weakened` result that the PR Grade reads as a risk flag

**Given** the workflow is not yet on `main`
**Then** it reaches `main` through a Setup PR the User merges (AD-23)

**Given** a check in `quality.toml` has `command = ""`
**Then** the workflow reports that check as failed with "not set", so no PR is Gold until the setup Story sets it (D28)

**Given** the shipped stack presets `node`, `python` and `go`
**Then** each preset's commands produce the result the workflow reads, and a preset is fixed when they do not

### Story 5.2: The Review Lead reviews each PR with fresh eyes

As the User,
I want a separate, stronger Agent to review every PR against my Blueprint with a clean context each time,
So that each review is fair and catches what the Lab missed (FR-9).

**Acceptance Criteria:**

**Given** a Story PR at a SHA
**When** the Review Lead moves the run to `reviewing`
**Then** the runner refuses it with `CF304` unless CI is green and the App Validator passed every criterion and Holdout Scenario at that SHA

**Given** the review starts
**Then** the `factory-review-lead` skill starts one fresh reviewer subagent for that PR and SHA, with a packet of only: the Blueprint sections in `blueprint_refs`, the Story, the diff, the CI results and the holdout results (ids and pass or fail)
**And** the packet never holds Holdout Scenario text, Lab Diaries or Lab notes

**Given** the reviewer works
**Then** it reviews every changed file and line, judges Blueprint fit and maintainability (not behavior, which the App Validator owns), and does not stop at the first problems

**Given** config is loaded
**Then** a Review Lead Profile with the same model as the Dev Agent Profile is refused

### Story 5.3: One verdict, one inline comment per finding

As the User,
I want each finding posted as its own comment on the line it is about, with its reason, and a short overall verdict,
So that every point can be discussed and fixed on its own (FR-9).

**Acceptance Criteria:**

**Given** the reviewer finished a PR SHA
**When** the Review Lead runs `celestia review verdict` with `verdict` (`approve` or `send-back`), findings and blocking flags
**Then** the runner posts one GitHub review on that SHA with event `COMMENT`, one inline comment per finding on its line (`<n>. [<severity>] <cites>: <text>`), and a body with only the verdict and the finding count
**And** every finding cites a Blueprint section, a Story criterion or a failed holdout id, or the call is refused with `CF101`
**And** a finding with no line becomes its own PR comment
**And** the verdict file `.factory/reviews/<pr>/<sha>.json` is written once

**Given** GitHub refuses an inline comment (`HTTP 422`)
**Then** the runner retries once with that review's inline comments moved to PR comments, one per finding, because GitHub's answer names no comment index

**Given** the call is cut and retried with the same `request_id`
**Then** the outside-action key finds the posted review and nothing is posted twice

**Given** an approval
**Then** it is the verdict file, never a GitHub approval

### Story 5.4: The Delivery Manager settles review comments

As the User,
I want the Delivery Manager to ask why, push back, or send a fix plan for each review finding, in that finding's own thread,
So that I am not pulled into every review (FR-10).

**Acceptance Criteria:**

**Given** a `send-back` verdict
**When** the DM agrees with the findings
**Then** it sends the Lab one fix list with every finding and moves the run to `claimed`, which counts as one Review Cycle

**Given** the DM needs the reason or thinks a finding is out of scope
**Then** it replies in that finding's thread (`celestia comment` with `in_reply_to`), and the Review Lead answers in the same thread

**Given** a PR with any thread not yet agreed
**Then** the DM does not request a grade

**Given** 10 exchanges in one thread without agreement, or both agree that more talk will not help
**Then** the DM raises an Escalation that shows both views with the code quoted inline

### Story 5.5: Rescue after five Review Cycles

As the User,
I want to hear about a PR only when five review rounds could not fix it,
So that I spend my focus only where the team is truly stuck (FR-11).

**Acceptance Criteria:**

**Given** a PR reaches its fifth Review Cycle without approval (counted by `Run.cycles`)
**Then** the DM raises a rescue Escalation that says in plain words what was tried and where the Review Lead and the Lab disagree, with options and a recommendation
**And** the Story is parked while it waits

### Story 5.6: PR Grade before any merge

As the User,
I want each approved PR graded Gold, Silver or Bronze by fixed yes/no rules,
So that safe PRs merge alone and only risky ones come to me, and the same PR always gets the same grade (FR-33).

**Acceptance Criteria:**

**Given** the Review Lead approved and every thread is agreed
**When** the DM runs `celestia request grade` for the PR
**Then** the runner computes `pr_grade` only from results keyed by that SHA (CI checks, App Validator results, verdict) and writes `grade.pr` and the run state `grading`

**Given** CI is green, every criterion and Holdout Scenario passed, the verdict is `approve` with no open findings, and `risk_flags` is empty
**Then** the grade is Gold

**Given** every Gold check passes but `risk_flags` finds one of: a path in `always_review`; a dependency the Blueprint does not plan, or a major-version upgrade; a breaking or unsafe database schema or public API change (from the findings that the verdict marks `breaking`); a `quality-weakened` result
**Then** the grade is Silver and names each flag

**Given** a compatible upgrade, a minor additive schema or API change, the PR size, or the number of Review Cycles used
**Then** it raises no flag

**Given** an added dependency that the Blueprint plans
**Then** `unplanned-dependency` still fires and the grade is Silver, because no record holds the Blueprint's dependency list; the Delivery Manager states in the PR thread why the dependency is planned (User decision, 2026-11-05)

**Given** any check fails, or the PR touches Protected paths outside its AD-23 row
**Then** the grade is Bronze, the PR goes back to the Lab, and it counts as one Review Cycle

**Given** the same inputs at the same SHA
**Then** the grade is the same every time

### Story 5.7: Gold PRs merge to `staging` with no User action

As the User,
I want a Gold PR merged to `staging` by the runner, exactly at the version that was graded, with the Story marked done in the same move,
So that approved work lands safely without me and `main` is never touched (FR-12, FR-30).

**Acceptance Criteria:**

**Given** a Gold grade at SHA X
**When** the DM runs `celestia request merge`
**Then** the runner checks the grade is for X (`CF403`, `CF401`), pushes one commit on top of X that changes only status lines (spec `status: done`; in the project flow that Story's line in `sprint-status.yaml`, and its Epic's line when it is the last), checks it with `done_diff_only` (`CF404`), posts `factory/graded` on the new head, and squash-merges with `--match-head-commit` and the subject `<Factory Story id>: <PR title> (#<n>)`
**And** the run moves `merging` then `merged`, and the board status becomes done

**Given** `staging` moved since the grade
**When** the move changed more than other Stories' `done` lines, `factory_wiki_path` or the Factory's own folders without `.factory-runtime/config/` (`staging_move_harmless`)
**Then** the merge is refused with `CF402`; the Lab rebases and the PR is validated, reviewed and graded again (no Review Cycle)

**Given** a merge is cut by a crash
**Then** `ReconcileRunsUseCase` replays from the last record, and the outside-action keys find work already done

**Given** any merge request
**Then** merges run one at a time, and no Factory code path can push to or merge into `main`

**Given** a merged Story
**Then** its worktree is removed when it has no uncommitted work

### Story 5.8: Silver PRs wait for the User's review

As the User,
I want a risky PR to come to me on GitHub with the grade, the flags and the code each flag is about,
So that I check only what needs a human eye (FR-33, FR-12).

**Acceptance Criteria:**

**Given** a Silver grade
**Then** the DM parks the Story, and the runner opens the `silver-review` Escalation as one comment on the PR with each risk flag and the code each flag is about quoted inline, clear in under 30 seconds
**And** the PR is assigned to the User and shows the label `silver`; the next grade replaces the label

**Given** the User reviews or comments on a waiting Silver PR
**When** the runner's GitHub watch polls it each loop
**Then** each new User review or comment becomes an `inbox.item` (`user-review`) for the DM

**Given** the User approves
**Then** the DM records a Decision Record for the graded SHA and requests `merge`; the runner merges as in Story 5.7

**Given** the User comments with changes
**Then** the DM handles them like Review Lead findings (Story 5.4)

### Story 5.9: Readiness Grade after every merge

As the User,
I want the repo graded after every merge and a fix added first when the grade drops,
So that `staging` never quietly gets worse (FR-32).

**Acceptance Criteria:**

**Given** a merge to `staging`
**Then** the DM asks an idle App Validator to run every Holdout Scenario on the new `staging` SHA; results go to `grades/staging-holdouts.jsonl`

**Given** the staging results and CI on `staging`
**When** the runner runs `readiness_grade`
**Then** it writes `grade.readiness`: Bronze (README, `.gitignore`, Blueprint), Silver (Bronze + CI workflow, PR template, app start), Gold (Silver + CI passing on `staging` + all Holdout Scenarios passing)

**Given** the grade dropped
**Then** the DM is woken and asks the PO Agent for a `fix` Story at the front of the build order, without asking the User
**And** when the fix merges and the grade is back, the record names the merge that lowered it and the fix that restored it

### Story 5.10: Plan changes inside an Epic merge after review

As the User,
I want small plan changes inside an approved Epic to merge after the Review Lead checks them, without my approval,
So that I approve only the first split and each new Epic (FR-5, AD-6).

**Acceptance Criteria:**

**Given** a Plan PR that changes only Stories inside an already approved work unit
**When** the Review Lead's verdict is `approve`
**Then** the DM can request `merge` with no Decision Record

**Given** a Plan PR that adds a new work unit
**Then** it still needs a Decision Record from the User

**Given** a Plan PR that changes the spec of a claimed Story
**Then** it is Bronze until the DM parks that Story

## Epic 6: Finish a Feature and start the next

When a Feature is done, the User gets a plain report: what was built, how to try it, what to check. Problems the User files become new Stories. Each Epic ends with a retrospective, and the Delivery Manager and the Review Lead restart fresh with a Handover Note. Blueprint changes flag the Stories they affect.

### Story 6.1: Release report when a Feature is done

As the User,
I want one plain GitHub issue when a Feature is ready on `staging`,
So that I know when to test and what to look at, without following the details (FR-13).

**Acceptance Criteria:**

**Given** every Story of a work unit is merged to `staging`
**Then** the DM opens one issue assigned to the User, label `factory:release`, that says what was built, how to try it on `staging`, and what to check
**And** it starts with a plain summary, quotes code inline only if needed, and holds no internal Factory detail (no run states, Lab names or record ids)

**Given** a Release report
**Then** it does not count as an interruption in SM-1; it counts as planned User work (SM-9)

### Story 6.2: Problems the User files become Stories

As the User,
I want each problem I file against a Release to come back as a Story and go through the normal loop,
So that I only describe the problem and never drive the fix (FR-14).

**Acceptance Criteria:**

**Given** the User opens a new issue in the repo with no Factory marker
**When** the runner's GitHub watch polls new issues by `user_github_login` each loop
**Then** it becomes an `inbox.item` (`user-issue`) for the DM and the cursor moves

**Given** the DM reads it
**Then** it asks the PO Agent to add a `fix` Story linked to that issue; the PO adds it by Plan PR in the current work unit, and the Story runs through the normal Lab loop

**Given** the fix Story merges
**Then** the DM comments on the User's issue with what changed and how to check it, and leaves closing it to the User

### Story 6.3: Retrospective at the end of each Epic

As the User,
I want BMAD's retrospective run at the end of every work unit and saved where BMAD keeps it,
So that each Epic's lessons feed the next one and the daily review (FR-31).

**Acceptance Criteria:**

**Given** the last Story of a work unit is merged or parked
**When** the DM runs `bmad-retrospective` headless
**Then** it targets `-H <N>` for a project Epic or `-H <spec folder path>` for a quick unit, and passes the previous unit's retro document path from `factory-plan.yaml` order
**And** `_bmad/custom/bmad-retrospective.toml` (Protected) tells it to match commits by Factory Story id

**Given** the retro outputs
**Then** the DM opens a Retro PR to `staging` with only `epic-*-retro-*.md`, `specs/*/RETROSPECTIVE.md` and the retro keys in `sprint-status.yaml`
**And** it merges after the Review Lead's `approve` verdict, one at a time with Plan PRs; a conflict sends it back to the DM to re-run on the new `staging`

### Story 6.4: Delivery Manager and Review Lead restart fresh each Epic

As the User,
I want the Delivery Manager and the Review Lead to start each Epic with a clean session and a written handover,
So that they never carry a full, stale context from Epic to Epic and nothing important is lost (FR-35).

**Acceptance Criteria:**

**Given** a Retro PR merged
**When** the runner runs `EpicRestartCommand`
**Then** the DM and the Review Lead each write a Handover Note (`scope: epic`), do their final save, and stop with `end_reason: epic-restart`; new sessions start and read their own Handover Note first

**Given** the DM's Handover Note
**Then** it covers Stories still in progress and their status, open Help Requests and Escalations, answers owed to or by the User, decisions with reasons, lessons and risks, and where the next Epic starts

**Given** the Review Lead's Handover Note
**Then** it covers PRs in review with their cycle counts, open threads and disagreements, Silver PRs waiting for the User, findings that keep coming back, agreed readings of unclear Blueprint sections, and risks

**Given** the restart
**Then** it happens after the last Story of the Epic is merged or parked and before the DM claims the first Story of the next Epic
**And** after it the DM opens the next unit's Labs with new names (Story 4.1), promotes lasting Handover content to the Lab Wikis, and sends Factory-wide lessons as a Wiki Proposal

### Story 6.5: Next plan ready before the current Epic ends

As the User,
I want the next Epic's plan proposed while the current Epic finishes,
So that Labs do not sit idle at Epic edges (AD-20).

**Acceptance Criteria:**

**Given** the last Story of the current work unit moves to `claimed`
**Then** the DM wakes the PO Agent, which opens the next unit's Plan PR

**Given** the next unit is a new Epic
**Then** its Plan PR still needs the User's Decision Record before any Story in it is claimed

### Story 6.6: Blueprint changes flag the Stories they affect

As the User,
I want every Story built on a Blueprint section I changed to be re-checked,
So that work never drifts from the Blueprint unnoticed (AD-19, FR-26).

**Acceptance Criteria:**

**Given** each `main` → `staging` sync
**When** the runner runs `blueprint_drift` over every Story's `blueprint_refs` hashes
**Then** it lists the Stories whose sections changed

**Given** an open PR on an affected Story
**Then** its PR Grade is Bronze (`stale-blueprint`) until it is validated and reviewed again

**Given** a `done` Story that is affected
**Then** the DM asks the PO Agent for a re-check Story that links the changed section

**Given** a Story whose `depends_on` changed in the new plan
**Then** the health digest reports it to the DM

## Epic 7: The Factory gets better every day

The Operations Director reviews cost per Story, session logs and Help Requests every day, interviews Agents, keeps and publishes the Factory Wiki, and sends the User small change PRs with evidence. The User merges them or not; every merged change can be rolled back.

### Story 7.1: Cost of every finished Story

As the User,
I want the cost of each Story counted across every Role and every round until it merges,
So that I judge settings by what a finished Story costs, not by one turn (FR-23, SM-6).

**Acceptance Criteria:**

**Given** a Story's run state changes
**Then** the runner writes a `cost.reading` for every session working on it to `.factory/runs/<story-id>/cost.jsonl`
**And** Lab Agent cost counts exactly (one Dev Agent session is one Story); the Review Lead's reviewer subagent for that PR counts exactly, split by subagent transcripts when two reviews overlap; DM, PO, Architect and Operations Director cost counts as shared overhead split across the Stories active that day

**Given** a Story merges
**Then** the runner writes `cost.summary`: cost per Role, total cost, Lab loops, Review Cycles, the Profile each Role used (model, effort, window), changed lines and files, and the Story kind
**And** each stored reading keeps `cache_write_tokens` and `recache_tokens_if_cold` when present

### Story 7.2: The Librarian keeps the Factory Wiki

As the User,
I want one Agent to own the Factory Wiki and fold every Wiki Proposal into it,
So that the Factory's memory stays consistent instead of messy (FR-22).

**Acceptance Criteria:**

**Given** the Operations Director wakes
**Then** its `factory-operations-director` skill reads every open Wiki Proposal, sorts them into categories, and writes or updates Factory Wiki pages with `celestia wiki write` (using `to-wiki` style: `index.md`, append-only `log.md`, topic pages)
**And** each folded proposal gets `wiki.proposal-closed` (merged or declined with a reason)
**And** any other Role writing the Factory Wiki is refused with `CF201`

**Given** a lesson without evidence (Decision Record, User issue, or a merged PR that passed all checks)
**Then** the Librarian declines it

**Given** the daily run
**Then** the Librarian lints the Factory Wiki and every Lab Wiki (index, links, duplicates) and fixes the Factory Wiki; Lab Wiki problems go to the DM as Curator

**Given** the Operations Director can read holdout-bearing session logs
**Then** its skill forbids writing any holdout content to a Wiki, Proposal, Channel, message or GitHub text

### Story 7.3: Daily review report

As the User,
I want a short daily report on how the Factory did and where it wasted effort,
So that the Factory improves from evidence, and I can read it when I want without being notified (FR-23).

**Acceptance Criteria:**

**Given** the first loop of a day with no `daily-review` item yet
**Then** the runner puts a `daily-review` item in the Operations Director's inbox and wakes it

**Given** the daily run
**Then** the Operations Director reads the day's records (runs, cost summaries, Help Requests, Escalations, grades, health digests, guard alerts, unplanned compactions), Diaries, Channels and the latest retrospective, and researches best practice with `bmad-deep-recon` when a finding needs it
**And** it writes the report as a Factory Wiki page `reports/<date>.md`: SM-1 to SM-10 with their targets, what went well, what went wrong, cost per merged PR and per Story by Role with rounds and Profiles, compared between Stories of similar size and kind

**Given** the report
**Then** it lists waste found: a model, effort or window that does not fit the work; contexts that grow large before compaction; the same documents read again and again; review work done twice; LLM turns a script could do; long help-ladder chats; idle sessions; cold-wake cache cost

**Given** the report is written
**Then** the User is not notified

### Story 7.4: Agent work review from session logs

As the User,
I want the Operations Director to read what an Agent actually did on a costly or failed Story,
So that the Factory learns why a Story went wrong, not only that it did (FR-23).

**Acceptance Criteria:**

**Given** the Operations Director runs `celestia session-log --agent-id <id> --story-id <story-id>`
**Then** the runner writes slice files of each session inside that Story's run-state windows (by entry `timestamp`; only `user`, `assistant`, `system` entries plus subagent files a kept tool call started; `compacted: true` with the summary when a slice crosses a `compact_boundary`) and returns their paths
**And** any other Role is refused with `CF201`

**Given** a slice to read
**Then** the Operations Director digests it with a Haiku helper subagent in chunks under 100K tokens and reads raw turns only where the digest points

**Given** the daily run
**Then** it reviews: a Story that cost much more or took many more rounds than similar ones; a Story that hit the rescue path or the five-cycle cap; a metric that dropped; the first Stories after a merged Proposal; and one sampled finished Story per Lab
**And** it looks for wasted steps, repeated reads, wrong tools, loops that do not converge, a misread Story or Blueprint, skipped skill steps, help asked too late or too early, and good practice others should copy

**Given** findings
**Then** they go into the report and become Lessons, Wiki Proposals, interview questions or Proposals

**Given** a transcript older than 30 days
**Then** it is gone; `sessions.jsonl` still names the session

### Story 7.5: Interview Agents

As the User,
I want the Operations Director to ask Agents what they needed and did not have,
So that improvements come from the people doing the work (FR-24).

**Acceptance Criteria:**

**Given** the Operations Director has a question for a Role
**Then** it posts it in the Factory `interviews` Channel addressed to that Agent, which gets an `inbox.item`

**Given** an Agent's next session or idle moment
**Then** its Role skill answers open interview questions in the same Channel

**Given** the next daily report
**Then** it has a short summary of the questions and answers

### Story 7.6: Proposals the User approves

As the User,
I want each Factory change proposed as one small PR with its evidence and expected effect, merged only by me and easy to roll back,
So that the Factory never changes itself behind my back and every change earns its place (FR-25).

**Acceptance Criteria:**

**Given** a finding that needs a Factory change (rules, Agent Profiles, skills, `_bmad/custom/`, workflows)
**Then** the Operations Director opens a Proposal PR to `main` from `proposal/<slug>` that holds one small change, links its evidence, and states the metric it should move and by how much, with a plain summary first

**Given** a Blueprint finding
**Then** it asks the PO Agent (scope) or the Architect Agent (design) to open a Blueprint Change PR instead

**Given** a cost Proposal (stronger or cheaper model, effort, window, or a script instead of LLM turns)
**Then** it states the expected cost per finished Story with evidence from past Stories and its expected effect on quality, and it must not expect a drop in SM-2, SM-3, SM-5 or SM-8

**Given** a Proposal before it is opened
**Then** the Operations Director checks it on past finished cases and records the result in the PR

**Given** the User merged a Proposal
**Then** the new runtime applies through the locked deploy (Story 1.17), and the next daily reports show whether the metric moved
**And** when SM-2, SM-3, SM-5 or SM-8 drops after it, the report says so and the Operations Director opens a rollback Proposal

### Story 7.7: Publish the Factory Wiki to `staging`

As the User,
I want the Factory Wiki copied into the product repo regularly,
So that what the Factory learned becomes shared knowledge of the repo and reaches `main` with each Release (FR-22, AD-4).

**Acceptance Criteria:**

**Given** the daily run is about to start, or a Retro PR merged
**When** `.factory/wiki/` changed since the last publish
**Then** the runner copies it to `factory_wiki_path` (default `docs/wiki/`) on branch `wiki/<date>`, opens a Wiki publish PR to `staging`, checks every path is under `factory_wiki_path` (`wiki_publish_only`), posts `factory/graded`, and squash-merges it

**Given** a Wiki publish was cut
**Then** the next trigger finds the open PR by its key `wiki:<date>:<sha>` and finishes it

**Given** Lab Wikis
**Then** they are never published

**Given** any Agent writes `factory_wiki_path`, or another PR touches it
**Then** the write is denied (`CF202`) and that PR is Bronze

## Epic 8: The court survives a live run

A live end-to-end run on the VM found defects that the unit suite and every headless run could not see.
The court now starts with the contacts list every Agent needs, the PO asks before it opens the Plan PR, the
plan names a spec the PO can write, `stop` says what it is waiting for, the sign-in can be checked before
the first `start`, and the court shows as one window with two tabs. Source of truth for the defects:
`tests/uat/run/2026-11-10-04/summary.md`.

### Story 8.1: Every Agent has its contacts from the first minute

As the User,
I want `.factory/contacts.json` to exist before any Agent's first turn,
So that the Agents can message each other instead of reporting a missing file (FR-41).

**Acceptance Criteria:**

**Given** a court with no `.factory/contacts.json`
**When** `start` brings the session up
**Then** the runner writes the file before the first Agent's first turn, with one `may_message` list per started Role taken from the Term Set and the Role map

**Given** that file
**When** an Agent reads it in its first turn
**Then** it finds its own entry and its contacts, and no Agent reports the file missing

**Given** `.factory/contacts.json` already holds lists the Delivery Manager wrote with `celestia contacts set`
**When** the Factory starts again
**Then** the runner keeps the DM's lists, seeds only the Roles that are missing, and writes no change when nothing is missing

**Given** the file changed in a run
**Then** it is committed on `factory/state` like every other `.factory/` record

### Story 8.2: The PO asks before the Plan PR opens

As the User,
I want the split question before anything is pushed,
So that my answer is the thing that lets the plan merge, not an afterthought (FR-40).

**Acceptance Criteria:**

**Given** the PO has finished the split
**When** it is ready to write the plan
**Then** it asks the User one question naming the work units and Stories, and opens no Plan PR

**Given** the User answered in plain words
**Then** one `decision.recorded` is written with `subject: split`, the User's own `user_words`, the `work_unit`, and a `copy_url` naming the Plan PR
**And** the Plan PR opens, or is updated, so its head is the commit the record covers

**Given** the User has not answered
**Then** no Plan PR exists and the PO is idle with its question in its own pane; `celestia status` counts open Escalations, so the question appears there only when the PO opens one

**Given** the PR head moved after the record
**Then** the merge refuses `CF401`, and the PO asks again rather than reusing the old answer

### Story 8.3: The plan names a spec the PO can write

As the User,
I want the plan to name a spec path that exists when I approve it,
So that the head I approve is the head that merges (FR-42).

**Acceptance Criteria:**

**Given** BMAD is not installed in the product repo
**When** the PO plans
**Then** the plan names the work unit `path` it will write and says where `bmad-spec` comes from, before it asks for approval

**Given** the approved plan
**Then** the Plan PR already contains the files the plan names, `SPEC.md` included, and no later commit is needed for the spec alone

**Given** a work unit whose `path` the PO cannot write
**Then** `celestia pr open` refuses `CF101` naming `path`, and the PO corrects the plan instead of asking again

**Given** the User approved a Plan PR head
**Then** the merged commit is that head, and any later commit needs a new answer

### Story 8.4: Stop says which Agent it waits for

As the User,
I want to see who is still saving,
So that I know a slow stop from a hung one (FR-43, NFR-7).

**Acceptance Criteria:**

**Given** five live sessions
**When** `celestia stop` runs
**Then** it prints the headline `Stopping. Each Agent saves its work first.`, which is the standard summary and may carry the health clause after it, then one line at least every 5 s naming how many Agents are still saving and how long it has waited

**Given** one Agent's save finishes
**Then** the next progress line counts one fewer

**Given** the wait passes the shutdown limit
**Then** the message names the Agents still saving and the retry command, and the exit code is unchanged

**Given** no Agent is still saving
**Then** it prints `Stopped. No Agent runs.` and exits 0

### Story 8.5: The sign-in can be read before the first start

As the User,
I want `celestia auth` to answer on a fresh machine,
So that I can fix the sign-in before my first `start` instead of reading a refusal (FR-44).

**Acceptance Criteria:**

**Given** no runner is running
**When** `celestia auth` runs
**Then** it answers the sign-in state from the Factory's own `claude auth status`, exits 0, and never answers `CF601`

**Given** no runner and no sign-in
**Then** it answers `CF612` naming `celestia start` as the next step, which starts the runner and prints the authorize URL; no URL and no `--code` exist before a runner does

**Given** a runner is running
**Then** it answers from `control.auth` as it does today, and the two paths agree on the same machine

**Given** the design change is approved by `bmad-correct-course`
**Then** `designs/01-project-structure/README.md` no longer lists `auth` as a runner-only method

### Story 8.6: The court opens as one window with two tabs

As the User,
I want the Factory and Labs windows in one iTerm2 window as two tabs,
So that the court is one place on my screen (FR-45).

**Acceptance Criteria:**

**Given** iTerm2 3.7.x with the tmux integration
**When** `celestia open` runs
**Then** the session's two windows appear as two tabs in one window, named `Factory` and `Labs`

**Given** iTerm2 cannot be told to do it
**Then** the CLI prints the exact setting path, still opens the view, and exits 0

**Given** a view is already attached
**Then** nothing new opens, and the command says the view is already there

**Given** an iTerm2 version without the feature
**Then** the command still opens the view and names the manual step, and never fails

## Epic 9: The court runs without a babysitter

A second live end-to-end run, on 2026-12-03, stalled three times and finished no Story. The court stops
without saying why, resumes into a shutdown it already finished, accepts a build with no PR, and shows a
placeholder where the run should be. Every Story here makes one of those impossible, with a test that
fails before the fix.

### Story 9.1: A stop notice ends with its session

As the User,
I want a resumed Agent to ignore a shutdown notice written for an earlier session,
So that `stop` then `start` gives me a court that takes work instead of one that thinks it is still ending
(FR-36, NFR-4).

**Acceptance Criteria:**

**Given** `celestia stop` with five live sessions
**Then** each `shutdown` notice carries the `session_id` it was written for, in `inbox.item.session_id`

**Given** a shutdown notice written before a session's latest `session.started`
**When** that session runs `celestia inbox`, fresh or resumed with the same id
**Then** the notice is not returned, the runner acks it, and the next item is returned
**And** an item handed to that Role is accepted within one clock tick

**Given** a shutdown notice written after the session's latest start
**Then** it is returned, and the Agent does its final save and ends

**Given** `labs.jsonl` holds an open Lab whose App Validator has no live session
**When** `celestia start` runs
**Then** the App Validator session is launched again (resumed when its transcript exists) before `start`
answers, and `start` names it

**Given** a Bash command with an exclude pathspec for the holdout folder (`':!…/holdouts'`)
**Then** the tripwire does not deny it, writes no `guard.alert` and sets no `holdout_read` mark

### Story 9.2: A `celestia` call never waits on its own input

As the User,
I want every `celestia` call to end whatever stdin the shell gives it,
So that one call never freezes a Role and hides its inbox (FR-34).

**Acceptance Criteria:**

**Given** a `celestia` call with flags and an open stdin socket that sends nothing
**Then** the call answers within the runner answer timeout and never reads stdin

**Given** a call with no flags and a heredoc
**Then** the heredoc object is the input, as today

**Given** a call with no flags and an open stdin with no data ready
**Then** the call runs with `{}` as its input

**Given** `03-ingress-api/agent-commands.md`
**Then** its Input row states the rule above

### Story 9.3: The build-result waits for the PR and wakes the App Validator

As the User,
I want the Dev session to end only after its PR exists, and the App Validator woken by the runner,
So that review is never asked for a change that does not exist (FR-8, FR-30).

**Acceptance Criteria:**

**Given** a Dev turn ends with the spec at `in-review` and no open PR at the local `HEAD`
**Then** no `run.build-result` is written and the Dev session keeps running

**Given** the remote Story branch holds `HEAD` and an open Story PR has that head
**Then** the result is written with that head, the Dev session ends `story-end`, and the runner wakes the
Delivery Manager and the Lab's App Validator, as `01-claim-and-build.puml:108` shows

**Given** `build_pr_wait_min` passes with no PR at `HEAD`
**Then** the result is `blocked` with the reason `no PR at <head>`

**Given** a Dev turn ends while a background subagent builds and the spec is at `draft`, `ready-for-dev` or
`in-progress`
**Then** no result is written and the session keeps running

**Given** a head that already has a result, and its open Story PR appears later
**Then** the runner rings the Delivery Manager and the App Validator once for that head

**Given** a Dev session that ran `final-save` with no stop in progress
**Then** it ends `story-end`, its record keeps that reason, and the reconcile pass may re-dispatch the Story

**Given** the App Validator starts
**Then** it moves the run to `validating` and the Review Lead's `reviewing` move still refuses `CF304`
until CI and validation pass at that SHA

### Story 9.4: A setup Story reaches `main`

As the User,
I want a setup Story built on its own `setup/` branch from `main`,
So that its config and workflow changes reach me as one PR to merge (FR-1, AD-23).

**Acceptance Criteria:**

**Given** a `kind: setup` Story is claimed
**Then** dispatch creates `work/lab-<n>/story-<id>/` on `setup/<slug>` from `main` and records
`kind: setup` in `worktrees.json`

**Given** that worktree
**Then** the Protected Files hook allows `.factory-runtime/config/**` and `.github/workflows/**`,
`celestia push` accepts the branch, and `celestia pr open` with `kind: setup` targets `main`

**Given** a setup PR
**Then** it carries product files only, no Ticket Tree file, and after the User merges it the runner writes
the Story's `done` on `staging`

**Given** a `main` → `staging` sync that does not merge
**Then** one Escalation names the conflicting paths, and `celestia request sync-staging` retries the sync

**Given** a `feature` or `fix` Story
**Then** dispatch is unchanged

### Story 9.5: No work waits on an Agent that cannot take it

As the User,
I want work addressed to an absent or stuck Agent to become one health problem,
So that a silent wait never looks like a healthy court (FR-27, FR-34).

**Acceptance Criteria:**

**Given** a Story at `building` with an `in-review` result and no live App Validator for its Lab
**Then** one health problem names the Lab and the Story within one loop

**Given** a help request addressed to an Agent with no live session
**Then** one health problem names the Agent and the request

**Given** an Agent `busy` with unacked inbox items and no transcript growth for `busy_no_progress_min`
**Then** one health problem names the Agent, the oldest item and its oldest child command
**And** no process is killed

**Given** an in-Epic Plan PR is open
**Then** the PO asks the Review Lead for its review, and the Delivery Manager requests the merge on the verdict

**Given** `lab-create` succeeds
**Then** `contacts.json` lets each Lab member message the other member and the Delivery Manager, and the
Delivery Manager message both

**Given** an Agent session is `waiting`
**Then** one health problem and one notice to the User name it

### Story 9.6: Start refuses a missing named skill

As the User,
I want `install-check` and `start` to refuse when a skill a Role skill names is missing,
So that no Run begins with a build that cannot start (FR-1, FR-42).

**Acceptance Criteria:**

**Given** a product repo without `bmad-build-auto`
**When** `celestia install-check` runs
**Then** it exits 3 with a `CF` code and one sentence naming the skill and the product path

**Given** the named skill's fallback (`bmad-build`) is also missing
**Then** the message names both, before any Agent starts

**Given** the refusal
**Then** its sentence names the BMAD-METHOD 6.12.4 install command for the product path, and the
Factory installs nothing itself

**Given** both exist
**Then** the check passes and prints one line per checked skill group

### Story 9.7: The Labs tab and the budget tell the truth

As the User,
I want the Labs tab to show the run and the budget total to count each reading once,
So that the screen and `status` match the records (FR-45, NFR-3).

**Acceptance Criteria:**

**Given** `open_view` made the placeholder pane in the CLI process
**When** the runner opens the first Lab Agent window
**Then** the runner finds the placeholder by its pane option and kills it, and the tab shows one pane
per Agent

**Given** a session finishes its work (`story-end`, `epic-restart`)
**Then** its pane closes

**Given** a session ends for another reason, and its Lab is not destroyed
**Then** its pane stays with `session ended <reason> at <time>` as the last line

**Given** a Lab is destroyed
**Then** its sessions end and its panes close

**Given** a meter file from an earlier day for a session the runner never saw
**Then** it adds $0 to today, and its Role comes from its `sessions.jsonl` line

**Given** a new session today
**Then** its whole cost counts today

**Given** any Factory Agent session
**Then** its status line reads `<display name> · <Role> · <model> <effort> · <n> sub · $<cost> · ctx <%> · 5h <%>`,
with `0 sub` shown

### Story 9.8: Every command ends with a sentence

As the User,
I want `stop`, `status` and `open` to end with what happened,
So that a finished command never looks broken (FR-43, NFR-7).

**Acceptance Criteria:**

**Given** `celestia stop` with live Agents
**Then** it prints one progress line at least every 5 s and ends with `Stopped. No Agent runs.` and exit 0

**Given** a stopped Factory
**When** the User runs `celestia status`
**Then** it answers `stopped` with exit 0, not a refusal

**Given** `celestia open` and iTerm2 is closed
**Then** it opens the window even if a stale tmux client exists

**Given** the view cannot open
**Then** the answer carries a `CF` code, one sentence, and no raw AppleScript error

### Story 9.9: Small failures speak once

As the User,
I want a health row, a stuck draft and a terminated Agent to cost me one clear sentence,
So that real problems are visible above the noise (FR-27).

**Acceptance Criteria:**

**Given** a plan merge that changes `depends_on`
**Then** no `depends_on changed from none` row appears; the diff is against the previous plan revision

**Given** a missing ProjectV2 board
**Then** one onboarding item names the board, not one row per sync

**Given** `stop` ends an Agent mid-step
**Then** the summary names every Agent it terminated and why

**Given** a queued draft clears
**Then** the cleared text is in a record, so a destructive line cannot fire later unseen

### Story 9.10: Agents address each other correctly

As the User,
I want every display name to carry its pronouns,
So that Agents refer to each other and to me correctly (FR-37).

**Acceptance Criteria:**

**Given** a shipped Term Set
**Then** every name has a `pronouns` value, and a test fails on a name without one

**Given** a Lab is created
**Then** the naming prompt returns pronouns for both members, and `lab.created` records them

**Given** the User's Term Set entry has no pronouns
**Then** every Agent uses `they/them` for the User and never infers pronouns from a name

### Story 9.11: The User's words reach the Agent

As the User,
I want what I write on GitHub to reach the Agent that acts on it, and every question to reach me on GitHub,
So that no answer is lost and no question waits in a pane (FR-5, FR-17, FR-20, FR-33).

**Acceptance Criteria:**

**Given** the User comments on an Escalation, a Plan PR or a Silver PR, or files an issue
**Then** the inbox item carries the User's words in `text` and the link in `ref`

**Given** an Agent calls `AskUserQuestion`
**Then** the `PreToolUse` hook denies it with `CF208`

**Given** the PO has a split to approve
**Then** it opens the Plan PR as a draft with the read-back and the question at the top, assigned to the User

**Given** a Silver grade
**Then** its Escalation quotes the code of each risk flag and gives a real recommendation

### Story 9.12: Gates judge the real thing

As the User,
I want every gate to decide on the fact it names,
So that no Story is stopped or passed by a mistake in the gate (FR-9, FR-31, FR-33, NFR-5).

**Acceptance Criteria:**

**Given** a Story no Holdout Scenario covers
**When** the App Validator records each proven criterion with `criterion`
**Then** the runner accepts them, and the `reviewing` move passes on them

**Given** a Quality Contract command that prints a number on stderr
**Then** the check's value is the last number on stdout

**Given** a Story whose `dependencies` in `factory-plan.yaml` name a package
**Then** adding that package raises no risk flag, and a package outside the list does

**Given** a quick-flow Retro PR that adds only `RETROSPECTIVE.md`
**Then** it merges on the Review Lead's verdict

**Given** a red CI check
**Then** the `CF304` refusal and the Delivery Manager's inbox item carry the check's summary and the last
lines of its output

### Story 9.13: The runner runs the code it deployed

As the User,
I want a runner fix I merge to take effect without starting the Factory again,
So that a Proposal changes the Factory it is about (FR-25, AD-1).

**Acceptance Criteria:**

**Given** the first `celestia start` after an install
**Then** the launchd job names the deployed runtime, never the User's checkout

**Given** a merge to `main` that changes the runner
**When** the deploy's sessions have restarted
**Then** the runner restarts from the new runtime, adopts the live sessions, and the next request runs the new
code

### Story 9.14: Guards judge the command, not its text

As the User,
I want a guard to refuse what a command does, not words in its data,
So that Agents can write prose and read CI without false refusals (AD-9, AD-10, D12).

**Acceptance Criteria:**

**Given** `celestia wiki write <<'MD'` whose body holds `The User's board`
**Then** the `gh` tripwire allows it

**Given** a command the tripwire cannot parse
**Then** it is refused with its own code and message, not `CF204`

**Given** `gh run list` or `gh run view`
**Then** the tripwire allows it

**Given** a `Write` outside the session's worktree
**Then** the refusal says the path is outside the worktree

### Story 9.15: Every handoff has an owner the runner checks

As the User,
I want the runner to record a fix-loop head and to tell me when a Setup PR is ready,
So that no Story waits on a fact nobody recorded (FR-8, FR-12, FR-27). Who acts next stays the Agents' choice
(AD-26); Story 9.20 makes sure someone does.

**Acceptance Criteria:**

**Given** a re-dispatched Story in `claimed` whose Dev session pushed a new head and opened no `building` move
**Then** the runner writes the `building` move, the build-result reader reads that head, writes the result, and
rings the Delivery Manager

**Given** a setup Story passes validation
**Then** the runner assigns its Setup PR to the User and posts one comment that the PR is validated at its
SHA and ready for the User to merge

### Story 9.16: A setup Story ends when the User merges it

As the User,
I want a setup Story I merged to be finished in every record,
So that it never holds a Lab, a parked slot or a Release (FR-1, FR-13, AD-7, AD-23, RD-11).

**Acceptance Criteria:**

**Given** the `main` → `staging` sync after the User merged a Setup PR
**Then** it writes the Story's status-only `done` and its run state `merged`, and the Story no longer counts
toward the Lab's parked cap

**Given** a Delivery Manager merge request for a merged Setup PR
**Then** the runner accepts the Story's recorded `setup/` branch instead of refusing `CF101`

**Given** a dispatch while the Lab's Dev session is live
**Then** it creates no branch and no worktree; a launch that fails after creating them removes both, and the
next dispatch of that setup Story starts

**Given** a setup worktree
**Then** it holds the unit's `SPEC.md` untracked, beside the Story spec

**Given** every feature and fix Story of a work unit is merged while a setup Story is still open
**Then** the Release report fires, since a setup Story never holds it, and lists the open setup Story and
its PR

### Story 9.17: Every User answer is heard, and each question is asked once

As the User,
I want each of my answers to reach an Agent and each question to come once,
So that I never answer twice or into a void (FR-6, FR-17, FR-20, FR-33, RD-7, RD-8, RD-13).

**Acceptance Criteria:**

**Given** an Escalation the User answered once, on which an Agent then asks a follow-up
**When** the User comments again
**Then** the runner writes a `user-reply` item; it watches the issue until the issue is closed

**Given** a Silver PR graded again at a new SHA
**Then** the runner edits the open Silver question on the PR while the User has not answered, else posts a new comment there; it
closes the Escalation record when the PR merges or closes, and never the PR

**Given** an `unplanned-dependency` flag
**Then** the Silver Escalation names each new package, and its licence when the lock file holds it, and gives a real recommendation, and
the PO skill lists each Story's planned packages in `factory-plan.yaml` `dependencies`

**Given** an Agent about to open an Escalation about a PR
**Then** its skill reads the PR's state first, and it does not ask the User to act on a merged PR

**Given** `board_owner` set to an org
**Then** the board sync reads the org's Projects v2 board; **and given** `board_project_number = 0`, no board
sync runs and no board health problem is raised

### Story 9.18: Gates and reviews stay stable

As the User,
I want the same code to get the same gate and review answer,
So that a Story is never sent round for a file it did not write (FR-9, FR-12, NFR-5, RD-12).

**Acceptance Criteria:**

**Given** the python preset
**Then** its duplication check ignores `.venv`, `.claude`, `.factory-runtime`, `_bmad`, `.ai-aftifacts` and
`report/`, and a product with no duplicate code reads 0

**Given** a graded Story PR and a `staging` that moved only by status-only `done` lines or by Ticket Tree commits
(`factory-plan.yaml`, Story specs, retro files)
**Then** the merge goes on at the graded SHA; a commit that brings a product file still needs the rebase

**Given** a Story PR review
**Then** the Review Lead gives the reviewer subagent the Story's plan entry (`touches`, `dependencies`,
`blueprint_refs`) with the packet

**Given** the spec at `HEAD` reads `done` while the Dev session is live (the override's commit before its flip)
**Then** the build-result reader writes nothing, and reads the `in-review` flip that follows

**Given** a session writes under its own Claude Code scratchpad folder
**Then** the guard allows it

**Given** a product commit by a Factory session
**Then** it carries no `Co-Authored-By` trailer

**Given** a start with no spec and the Plan PR body
**Then** the start warning reads as one correct sentence and the Plan PR has no empty heading

### Story 9.19: Every turn ends with an outcome

As the User,
I want every Agent turn to end with a step the Agent chose, or a visible "nothing comes next",
So that the court never stops silently and never waits for me in a pane (FR-17, FR-20, FR-34, AD-26, RD-14,
RD-15).

**Acceptance Criteria:**

**Given** a turn of any Role that recorded no outcome since the session's last `Stop` and has no background task
**Then** the `Stop` hook blocks it with a reason that names the session's open obligations, the Role's outcome
commands and `celestia turn done`, and the Agent chooses its own next step

**Given** a turn whose `last_assistant_message` asks the User a question and that opened no Escalation
**Then** the `Stop` hook blocks it with "ask the Agent that owns the answer, or open an Escalation"

**Given** a turn blocked 8 times, counted by the runner
**Then** the stop is allowed and the runner writes `turn.ended` `next: unsettled`

**Given** an Agent that judges nothing comes next
**Then** `celestia turn done --reason` writes `turn.ended` `next: none` with that reason and the stop is allowed

**Given** any Agent launch
**Then** its command line holds `--disallowedTools AskUserQuestion`, and the `CF208` deny stays

### Story 9.20: Every obligation has an owner and a deadline

As the User,
I want every open piece of work to have an owner and a deadline the runner watches,
So that a skipped step is rung again and then shown to me, whatever the Agent or the hook did (FR-17, FR-27,
AD-26).

**Acceptance Criteria:**

**Given** the records of a court
**Then** each runner loop derives the open obligations of `designs/09-story-pipeline/obligations.md` (inbox
items and live run states), each with an owner, a deadline and its settling records, and a restart rebuilds the
same rows

**Given** an overdue obligation
**Then** the runner rings its owner again up to `rering_cap`, then raises one `obligation-overdue` health problem
(its item to the Delivery Manager, or to the Operations Director when the DM owns the obligation), then opens one Escalation `escalate_after_min` after the deadline, writing
`obligation.overdue` for each action

**Given** a settling record that arrives after the deadline
**Then** the obligation closes and the runner writes no further ring, problem or Escalation for it

**Given** `turn.ended` `next: unsettled`
**Then** every obligation the session owns is overdue at once

**Given** the R10 evidence of 2026-12-06 (a validation pass and no next step from the Delivery Manager)
**Then** the Delivery Manager is rung again within `review_wait_min` with no operator step

### Story 9.21: A claim ends in a dispatch or a visible refusal

As the User,
I want every claim, every inbox item and the missing plan to have a deadline that can expire,
So that no Story and no plan waits in silence (FR-8, FR-27, AD-6, AD-26; journeys 2026-12-08, J2, J3, J5, N6).

**Acceptance Criteria:**

**Given** a `claimed` run with no `building` move for `claim_wait_min`
**Then** the sweep rings the Delivery Manager and writes `obligation.overdue` `rering`, and a runner restart
rebuilds the same deadline

**Given** a claim whose dispatch a live Dev session refused (`CF602`)
**Then** the runner writes the run `to: parked` with a reason that names the holder and rings the Delivery
Manager, and no Agent writes a made-up `blocked` result

**Given** a `blocked` build result for a Story with no spec file yet
**Then** its `spec_path` is a real path or empty, never a glob

**Given** a `sync-staging` after a Plan merge
**Then** the answer names both the `main` and the `staging` head, and the first claim after the merge is not
refused `CF411`

**Given** a repo with no `factory-plan.yaml` at `staging`'s head and no push to a `plan/` branch since the start
**Then** a `plan:` obligation owned by the PO Agent rings it after `plan_wait_min`

**Given** an inbox item whose owner answered with `pr open`, `comment` or `issue open` after the ack
**Then** the item's obligation closes on the owner's registry outcome mark, and no false ring follows

### Story 9.22: The PR an Agent opened is a fact the court can read

As the User,
I want the Story PR number in the build result and every Agent message delivered,
So that no Agent re-opens a PR that exists (FR-8, FR-12, AD-3; journey 2026-12-08-01, J1, N7).

**Acceptance Criteria:**

**Given** a `run.build-result` with status `in-review`
**Then** the record holds `pr`, the number the runner proved, and the Delivery Manager's item names `PR #<n>`

**Given** a `SendMessage` whose `to` is a display name, an `agent_id`, a `session_id` or a unique prefix of one
**Then** one `channel.message` is written to that Agent when the value matches, and a value that matches nothing keeps one health problem and rings the sender once to resend by display name; the id of a Claude Code subagent (`a` and 16 hex) leaves nothing, because the message went to the sender's own helper

**Given** a PR from a `blueprint/` branch to `main`, opened by any Role
**Then** it is assigned to the User's `user_github_login`

### Story 9.23: One blocked or deaf session, one restart, one question

As the User,
I want a session stuck on a pane prompt or deaf to its wakes to be restarted by the runner, and asked about once,
So that one stuck Agent never freezes the court and my answers lead to an action (FR-17, FR-27, AD-1, AD-26;
journeys 2026-12-08, J6, N2, N5).

**Acceptance Criteria:**

**Given** every Role's settings
**Then** the session env sets `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1`, so no survey line shuts the keys rung

**Given** a wake that stays unproven while its session is `idle` for `deaf_wake_min`
**Then** the runner writes one `deaf-session` health problem that names the session and its last proven wake

**Given** a session in `blocked-session` or `deaf-session` for `blocked_session_restart_min`
**Then** the runner restarts it inside the Profile restart limits and the `hold` flag, and the restarted Agent
reads its inbox and decides its next step

**Given** an owner with several overdue rows, or a restart limit reached
**Then** one Escalation opens for that owner, names every overdue row and the cause the runner knows, and the
User's answer reaches the owner as a `user-reply` item that names the issue

### Story 9.24: A Setup merge never voids a graded Story PR

As the User,
I want a work unit's Setup Stories to land before its feature Stories start,
So that a Setup merge does not void the grade of an open Story PR (FR-1, AD-7, AD-16; journey 2026-12-08-01, J4).

**Acceptance Criteria:**

**Given** a plan with Setup Stories in a work unit
**Then** every feature Story of that unit lists them in `depends_on`, and the Plan PR's gap list says so

**Given** that plan
**Then** a feature Story's build starts only after its Setup Stories are `done`

Built after Story 9.26.

### Story 9.25: The Silver ask reads in 30 seconds

As the User,
I want the Silver Escalation to show each file once and skip the product's own package,
So that I can decide in 30 seconds (FR-17, FR-20; journey 2026-12-08-01, J7).

**Acceptance Criteria:**

**Given** 20 flags on one path
**Then** the ask prints one code block for that path and one line per flag under it

**Given** a manifest that declares the product's own package
**Then** no `unplanned-dependency` flag names it

### Story 9.26: A Setup PR carries product files only

As the User,
I want a Setup PR to hold product files only, and the `main` to `staging` sync to survive a Ticket Tree conflict,
So that one setup Story never freezes the Factory (FR-1, AD-7, AD-23; journey 2026-12-08-02, N1).

**Acceptance Criteria:**

**Given** a `kind: setup` Story
**Then** the Dev skill keeps its Implementation Notes and its status flip uncommitted in the worktree, and the
Story Handover Note carries the notes

**Given** `celestia push` on a `setup/` branch whose `main..HEAD` touches a Ticket Tree path
**Then** the push is refused with a message that names the file and says to drop that commit

**Given** a `main` to `staging` sync that conflicts only on Ticket Tree paths
**Then** the sync keeps `staging`'s side for them, merges, and writes the Setup Story's `done`; a conflict on a
product file still opens one Escalation

**Given** the 2026-12-08-02 evidence (Setup PR #159 merged with its Story spec)
**Then** the sync merges with no User git step

### Story 9.27: No Agent waits on a permission prompt

As the User,
I want every permission question answered by the Factory's own write rules,
So that no Agent stops in its pane waiting for a keypress (FR-17, AD-23, AD-26; journeys 2026-12-08, J6, N3).

**Acceptance Criteria:**

**Given** any Role's tool call that would show a permission prompt
**Then** the `PermissionRequest` hook answers `allow` when the AD-23 write matrix allows the Role's write, and
`deny` with a reason otherwise, and no prompt reaches the pane

**Given** the Operations Director's edit of `.claude/skills/<skill>/SKILL.md` in its worktree
**Then** it is allowed with no prompt

**Given** a Dev Agent's edit of `.claude/settings.json`
**Then** it is denied with a reason, with no prompt

### Story 9.28: A lost Claude login pauses the Factory and asks once

As the User,
I want a lost Claude Code login to pause the Factory and ask me to log in once,
So that turns never fail in silence while the status says "Running" (FR-27, FR-39, AD-13, AD-25; journey
2026-12-08-02, N4).

**Acceptance Criteria:**

**Given** `StopFailure` `authentication_failed` and `claude auth status --json` with `loggedIn: false`
**Then** the runner pauses waking and dispatch, writes one `claude-login` health problem, and opens one
Escalation that says to run `celestia login`

**Given** a lost login
**Then** the first line of `celestia status` names it

**Given** `celestia login --code` that ends with `loggedIn: true`
**Then** the pause ends, the Escalation closes with a comment, and the court resumes with no restart

### Story 9.29: A broken Factory update returns to the last good one

As the User,
I want a Factory update that does not run to be replaced without my help,
So that a wrong change never stops the Factory for long (FR-25, FR-27, AD-1, AD-9).

**Acceptance Criteria:**

**Given** a runtime tree on `main` that does not load
**Then** its start check fails, the tree is not deployed, and the old runtime keeps running

**Given** a new runtime that ends 3 times before its first complete loop
**Then** the launcher starts the last good runtime

**Given** a new runtime that runs but cannot read `main` in its first 10 loops
**Then** the Factory goes back to the last good runtime in the same way

**Given** that return
**Then** the sessions move back to that runtime, the bad tree is not deployed again, one health problem and one
Escalation open, and the Operations Director gets one item

**Given** a new tree on `main` after a return
**Then** it deploys at once, and the health problem closes when it completes one loop

**Given** a deploy less than 60 minutes ago and a new tree with the same `config/`
**Then** the runner deploys it only when the 60 minutes are over; a changed `config/` deploys at once

### Story 9.30: The Operations Director updates the Factory and the design by itself

As the User,
I want safe changes to the Factory and to the design to merge without me, and one issue per day that lists them,
So that I decide only about safety, money, settings and product scope (FR-25, FR-26, NFR-2, AD-9, AD-16, AD-21, AD-23).

**Acceptance Criteria:**

**Given** `director_merges_proposals` is `true`, and a Proposal PR or a design-only Blueprint Change PR with a Review
Lead `approve` at its head, green or absent checks and a passed start check
**When** the Operations Director requests `merge-proposal`
**Then** the runner squash-merges that head to `main`

**Given** a PR that changes a path AD-9 keeps for the User
**Then** the PR gets the label `Manual`, and `merge-proposal` is refused `CF202` with the path named

**Given** the switch is `false`, a head other than `sha`, no `approve`, a red or unfinished check, a failed start check or
the label `Manual`
**Then** `merge-proposal` is refused with the reason, and nothing merges

**Given** any other Role as the caller
**Then** `merge-proposal` is refused `CF201`

**Given** a PR that does not wait for the User
**Then** it is not assigned to the User, so GitHub sends no notice about it

**Given** the first merge of a day
**Then** one issue `Blueprint Changed — <date>` opens, assigned to the User, with what changed, why, how to undo it, and
the PR

**Given** a later merge on that day
**Then** the same issue gets one more row, and no second issue or comment appears

**Given** the User's comment on that issue
**Then** the Operations Director gets one `user-reply` item with the User's words

## Epic 10: Agents finish their own PRs

The User gets a PR only when the User must decide. Contract: `.ai-aftifacts/specs/spec-agents-finish-prs/SPEC.md`.

### Story 10.1: Agents close their own PRs and call the User only with a question

As the User,
I want an Agent to close its own PR and to call me only with a question,
So that each notice from GitHub needs me (FR-8, FR-20, AD-16, AD-23, D33).

**Acceptance Criteria:**

**Given** an open PR of the PO, the Architect, the Operations Director or the Delivery Manager
**When** that Agent calls `celestia pr close` with a reason
**Then** the PR shows the reason, and the PR that replaces it if there is one, and it is closed

**Given** a `story/*` or a `setup/*` PR
**Then** the Delivery Manager can close it

**Given** a PR of the User or of another Agent
**Then** `celestia pr close` is refused `CF303`, and nothing is written

**Given** a PR with a question that the User did not answer
**Then** `celestia pr close` is refused `CF101`

**Given** a comment that is no question, a PR text, an issue, a close reason or a verdict that mentions the User
**Then** it is refused `CF101`, and nothing is written

**Given** the User's answer on a PR that waits for nothing else
**Then** the User is not assigned to it after the next loop

**Given** a repo whose `CODEOWNERS` gives every file to an owner
**When** the Factory is installed
**Then** the install prints one line with the file, the effect and the remedy, and does not change the file

### Story 10.2: The User sets for each grade who approves the merge

As the User,
I want to set for a Gold and for a Silver Story PR who approves the merge,
So that I decide how much I check (FR-12, FR-33, AD-16, AD-22, D33).

**Acceptance Criteria:**

**Given** no key in `factory.toml`
**Then** a Gold PR merges without the User, and a Silver PR asks the User

**Given** `gold_approver = "user"`
**Then** a Gold PR asks the User one question on the PR, and `merge` is refused `CF401` until the User approves that head

**Given** `silver_approver = "factory"`
**Then** a Silver PR asks nothing, and it merges after the Review Lead's `approve`

**Given** another value, or a key for Bronze
**Then** the config is refused `CF608`

**Given** a Bronze PR
**Then** it never merges

### Story 10.3: Each review comment gets an answer and is resolved

As the User,
I want each review comment answered by the owner of the PR and resolved by the Review Lead,
So that an open comment on GitHub is an open problem (FR-9, FR-10, AD-16, D33).

**Acceptance Criteria:**

**Given** a finding of a verdict
**When** the Agent that owns the PR repaired it
**Then** the thread holds `Done in <commit>` from that Agent

**Given** a finding that is not clear or not right
**Then** that Agent writes a question or a reason in the thread

**Given** a reply the Review Lead accepts
**When** the Review Lead comments with `resolves`
**Then** the thread holds that reply and is resolved; a comment at PR level is hidden as resolved

**Given** another Role, or a comment that is no finding
**Then** `resolves` is refused

**Given** an open finding
**Then** an `approve` verdict and each merge of that PR are refused `CF415`, and the message names the comment

**Given** `celestia pr show`
**Then** it lists each open finding and who wrote last in it

## Epic 11: The User sets how much they approve

Contract: `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-12-30-pr-grades-and-blueprint-review.md`. Where they
differ, these Stories replace the Wiki publish times of Epic 7, the User-only paths and the design-only merge of Story 9.30, and the
Bronze criteria of Story 10.2. A Story updates the contract files it builds: the schemas, `_api.json`, `_catalog.json` and
`error-codes.md`.

### Story 11.1: Each Blueprint change gets a grade, and each grade has a setting

As the User,
I want a grade on each Blueprint Change PR and one setting per grade,
So that only the PRs I choose wait for me (FR-26, FR-33, AD-9, AD-16, AD-22, D34).

**Acceptance Criteria:**

**Given** a Blueprint Change PR that changes technical design files only
**Then** it is Gold

**Given** one that changes the PRD, the spec or the architecture
**Then** it is Silver

**Given** one that changes the intent or a holdout, alone or with other files
**Then** it is Bronze

**Given** no key in `factory.toml`
**Then** Gold merges without the User, and Silver and Bronze get the label `Manual`

**Given** `silver_approver` or `bronze_approver` is `factory`
**Then** that Blueprint Change PR gets no `Manual` label and no assignment of the User, and `merge-proposal` merges it

**Given** `bronze_approver = "factory"` and a PR with a failed check
**Then** the merge is refused

**Given** `bronze_approver = "factory"` and a Blueprint Change PR that changes a setting, an Agent permission or a workflow
**Then** it gets the label `Manual`, and the merge is refused `CF202`

**Given** a value that is not `factory` or `user`
**Then** the config is refused `CF608`

### Story 11.2: The Operations Director reviews each Blueprint change and shows it as a picture

As the User,
I want a short summary with a diagram of each Blueprint change,
So that I can see what changed when I want to (FR-26, AD-16, AD-21, D34).

**Acceptance Criteria:**

**Given** a PR that changes a Blueprint file
**When** the Operations Director calls `celestia blueprint review`
**Then** the PR has one comment with before, after, why and a Mermaid diagram

**Given** the result `conflicts`
**Then** the grade is Bronze, and the comment names the part of the intent or the Decision Record

**Given** no review at the head SHA
**Then** the merge of a Blueprint Change PR, and the grade of a Story PR that changes a design file, are refused with a text that names the missing review

**Given** a merged Blueprint Change PR, also one the User merged
**Then** the issue of that day shows its summary and its diagram once

**Given** another Role calls the command
**Then** it is refused, and nothing is written

### Story 11.3: The Operations Director merges PRs that improve the Factory

As the User,
I want Factory improvements to merge without me,
So that I spend my time on the product (FR-25, AD-9, AD-16, D34).

**Acceptance Criteria:**

**Given** a Proposal that changes Factory code, a skill, an Agent Profile or `_bmad/custom/`
**Then** it merges after the Review Lead approval and the start check, with no assignment of the User

**Given** a Proposal that changes a User-only path of AD-9
**Then** it gets the label `Manual`, and `merge-proposal` is refused `CF202` with that path

**Given** a Proposal that weakens an approval, a permission or a budget rule in code
**Then** the Review Lead sends it back

**Given** a new install
**Then** `director_merges_proposals` is `true`. An installed product keeps its own value

### Story 11.4: Every Agent can research

As the User,
I want Agents to look up best practice before they decide,
So that a decision stands on sources (FR-7, FR-24, AD-23, D34).

**Acceptance Criteria:**

**Given** any of the seven Roles
**When** it uses `bmad-deep-recon`, itself or in a subagent
**Then** `WebSearch` and `WebFetch` run with no permission refusal

**Given** a Dev Agent or an App Validator with one small question about its own Story
**Then** it researches the answer itself, with no Help Request

**Given** a Dev Agent or an App Validator that needs bigger research
**Then** it opens a Help Request, the Delivery Manager starts the subagent, and the reply holds the answer and its sources

**Given** the App Validator skill
**Then** it forbids Holdout Scenario text in a search or a web address

**Given** a product without `bmad-deep-recon`
**Then** the install check names the missing skill

### Story 11.5: Work of the same kind shares one PR

As the User,
I want fewer PRs,
So that GitHub shows me what matters (FR-5, FR-22, FR-25, FR-26, AD-4, AD-6, AD-16, AD-19, D34).

**Acceptance Criteria:**

**Given** a Wiki that changes many times in one local day
**Then** at most one Wiki publish PR opens that day, and a merged Retro PR opens none

**Given** a second Factory change on one day
**Then** it is one more commit on the open Proposal PR of that day

**Given** a Factory change that only the User may merge, or a repair of a fault that stops an Agent or a Story
**Then** it has its own PR

**Given** an open Plan PR of a work unit
**When** the PO has one more change for that unit
**Then** it goes into that PR. `celestia pr open` refuses a second one `CF101` and names the open PR

**Given** an open Blueprint Change PR of the same Role and the same grade
**Then** the next change of that grade goes into it, under the same refusal

**Given** a merged PR with several changes
**Then** the daily issue has one row per change, and the User can undo one row

**Given** a design section changed and the PO confirmed that the Story still fits
**When** the PO calls `celestia request refresh-refs`
**Then** the runner writes the new hashes on `staging` in one commit, and no PR opens

**Given** a Story the PO did not confirm
**Then** its hash does not change, and its open PR stays `stale-blueprint`

**Given** setup work that the PO knows when it plans a work unit
**Then** one setup Story holds all of it
