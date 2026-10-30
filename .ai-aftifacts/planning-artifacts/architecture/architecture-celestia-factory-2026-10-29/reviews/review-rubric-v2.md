# Rubric Review v2: ARCHITECTURE-SPINE.md (Celestia Factory)

- **Reviewed:** `ARCHITECTURE-SPINE.md` v2 (AD-1 … AD-22, updated 2026-10-29 23:45). Read against `.memlog.md` (`[USER]` entries are not re-opened), `research-backlog.md` (R1–R45), the six first-round reviews (rubric, reconcile, versions, quality, efficiency, cost) and the PRD (already partly updated: FR-6, FR-30, FR-37, NFR-2, NFR-5, FR-33 now match the spine).
- **Reviewer:** rubric reviewer, round 2 (read-only except this file).
- **Checks run:** both mermaid blocks validated with the Mermaid validator (`flowchart`, valid). Claude Code sandbox, permission and skill-loading behavior checked against current docs at code.claude.com (via Context7, 2026-10-29).

## Verdict

**Much closer. Most of v1's structure problems are fixed, but the spine is not ready to bind epics yet. One critical and ten high findings remain.** v2 closes the identity, `main`-protection, settings-home, merge-executor, budget-source, status-vocabulary and review-protocol gaps. What is still open is mostly in the **guard layer, which v2 added and which now contradicts the flows it guards**:

- The sandbox write scope makes the blackboard write path (AD-5) impossible as written. It also leaves the runner unable to tell which Agent wrote a record or request.
- The shared `.git` lets an Agent move local refs underneath the runner.
- The Protected list cannot be turned into globs, and it still blocks Blueprint Change PRs and Proposals.
- No signal for Supervisor approval can be both machine-checked and impossible to forge.

The operations dimension improved (launchd, version pin), but secrets, runtime cutover and the control contract between the runner and the actors are still undecided.

| Severity | Count |
| --- | --- |
| Critical | 1 |
| High | 10 |
| Medium | 12 |
| Low | 11 |

---

## Checklist summary

| # | Check | Result |
| --- | --- | --- |
| 1 | Real divergence points fixed, none missed | **Partial.** New divergence points: the blackboard write path through the sandbox (C1), skill loading (H3), Ticket Tree extension fields (H9), the Supervisor approval record (H1) and the control verbs between runner and actors (H6) |
| 2 | Every AD Rule enforceable and prevents its divergence | **Partial.** AD-5 and AD-15 contradict each other (C1). AD-9's write block defeats AD-7's Blueprint and Proposal PRs (H2). AD-10 leaves plaintext in the shared Lab worktree (H7). AD-5's "append-only" check contradicts the records it governs (H8). Shared `.git` refs (H10) |
| 3 | Nothing Deferred lets units diverge | **Mostly pass.** The wake transport is open (R20). But the wake *payload and boot contract* is not fixed either, so Role skills still diverge (H6). The app tooling deferral lacks a fixed app contract (M10) |
| 4 | Every PRD capability covered by the map | **Mostly pass.** FR-1 … FR-37 are all present. NFR-1, NFR-5 (AD-18), NFR-6, install and operations have no row (L1, M12) |
| 5 | Every owned dimension decided, deferred or open | **Partial.** Decided: supervision (launchd), the version pin, budget and backup of `.factory/` (push each loop). Undecided: secrets and credentials (H5), runtime and upgrade cutover (H4), log format and readers, alerting, plan-limit stalls (M8), install (M12), crash reconcile (M9) |
| 6 | Decisions not rationale; no bloat; valid mermaid; minimal seed | **Pass with notes.** Terse and decision-shaped. Both diagrams are valid. A few arrow claims are false, and `WS` and `WT` still float (L2). The paradigm reuses the Role name "Supervisor" for the runner (M1) |
| 7 | Internal consistency | **Fail.** The layer table says skills run from the locked deploy "passed by `--settings`", but AD-9 deploys only `.factory-runtime/` (H3). AD-5 says scripts write under a file lock, while AD-15 says the sandbox denies `.factory-state/` (C1). Rulesets omit the gate on `story/*` and bot pushes on `blueprint/*` and `proposal/*` (M5). Help Requests appear in Channels, in `help/` and in `factory help` (M3). "Exactly one writer" coexists with two writers (M2) |

---

## Critical

### C1 — The blackboard write path is blocked by the sandbox, and the only writable shared place cannot attribute writes
- **Where:** AD-2, AD-5, AD-11, AD-15, AD-16; tree `~/.celestia/<repo>/requests/`.
- **Problem:**
  - AD-5 says `factory` helper commands "append one entry, under a file lock", while also saying "The sandbox denies direct writes to `.factory-state/`".
  - The helper commands run as `Bash` subprocesses, and the OS sandbox covers Bash and its child processes (code.claude.com/docs/en/sandboxing). So every `factory diary|memory|help|channel|holdout …` write fails as specified.
  - AD-15 grants writes only to "its own worktree, plus the runtime request area". If the scripts therefore drop requests into `requests/` for the runner to apply, that directory is shared by every Agent. A Dev Agent can write a request file by hand with `agent: leader` or `agent: app-validator`.
  - The runner then has no way to attribute it. The "verified id" from AD-2 is stamped into the script's argv, and the Agent controls the bytes that reach the file.
  - So AD-11's "each record written by its owner" check and AD-16's "Leader decides" both collapse. The scripts unit, the sandbox-profile unit and the runner unit will each resolve this differently: an exclusion list, direct writes, or a queue.
- **Fix:** decide one write path in AD-5 and AD-15:
  1. Agents (and their scripts) never write `.factory-state/`. Each `factory` command writes one JSON request into `~/.celestia/<repo>/requests/<fixed id>/`.
  2. The runner generates the sandbox profile **per Agent**, not per Role. Each profile allows writes only to that Agent's own request directory, and a `denyWrite` covers the rest of `requests/`.
  3. The runner attributes each request **by directory**, never by a field in it. It validates the schema and ownership (AD-11), appends under its own lock, and commits.
  4. The runner accepts `factory request merge|done|grade|sync-staging` only from `requests/leader/`.
  5. Drop the argv-stamping dependency on R38, or keep it for display only.
  6. Reads stay direct, because the sandbox's default read access covers `.factory-state/`.
  7. Also add an `Edit`/`Write` deny rule for `.factory-state/**`. Built-in file tools are governed by permission rules, not by the sandbox (see M7).

---

## High

### H1 — Supervisor approval and "no open findings" have no unforgeable, script-readable signal
- **Where:** AD-11 (the Supervisor approves or sends back), AD-14 (one shared bot identity), AD-16 (Gold precondition), AD-21; FR-33 Gold criterion "Supervisor approved with no open findings".
- **Problem:**
  - The bot authors every Agent PR. GitHub does not let a PR's author submit APPROVE or REQUEST_CHANGES on that PR, so the Supervisor's verdict cannot be a GitHub review state.
  - Every Agent posts as the same bot, and the `**[<display name> · <Role>]**` prefix is plain text any Agent can type.
  - The grade script must decide "Supervisor approved, zero open findings" for a given SHA, but no record for that exists. "Open finding" (an unresolved thread? a finding id?) is not defined either.
  - The grade-script, Supervisor-skill and Leader-skill units will each invent a different signal. This is the part of v1 C2 that is still open.
- **Fix:**
  - Add the record `.factory/reviews/<pr>.jsonl`: `{pr, sha, verdict: approve|send-back, findings: [{id, comment_id, blocking}]}`. It is written by `factory review verdict` and `factory review resolve <finding>` under the Supervisor's attributed id (C1).
  - The grade script reads only this record.
  - Inline GitHub comments are COMMENT-type and exist for humans.
  - A User approval of a Silver PR is a GitHub review with state APPROVED, authored by `user_github_login`, whose `commit_id` equals the graded SHA.

### H2 — The Protected list cannot be turned into globs, and it still blocks the PRs that must change Protected files
- **Where:** AD-9, AD-8, AD-10; the tree comment on `.ai-aftifacts/planning-artifacts/`.
- **Problem:**
  - "Protected Files, by explicit globs" starts with "the Blueprint documents", which is not a glob. The Blueprint documents share `.ai-aftifacts/planning-artifacts/` with `epics.md`, which is not Protected.
  - User Priorities lives at a settings-defined path (`user_priorities_path`).
  - The sandbox-profile generator, the hooks and the grade script will each write their own globs. One natural choice, `planning-artifacts/**`, would make `epics.md` Protected again and break Plan PRs, which was v1 C1.
  - "The sandbox denies writes to Protected globs in every worktree" also covers `.worktrees/po/`, `.worktrees/architect/` and `.worktrees/administrator/`. So the PO and Architect still cannot author a Blueprint Change PR, and the Administrator cannot author a Proposal that touches `.factory-runtime/**` or `.claude/skills/factory-*`.
  - The PO "may draft some" Holdout Scenarios (PRD glossary), but holdouts are encrypted and only the App Validator holds the key.
- **Fix:**
  1. Publish one file, `.factory-runtime/config/protected.toml`, with the enumerated globs. List the Blueprint documents one by one (intent, PRD, spec, architecture and technical design paths), `holdouts/**`, the User Priorities path, `.factory-runtime/**`, `.claude/**`, `.mcp.json`, `_bmad/custom/**` and `.github/workflows/**`. Add an explicit `exclude` for `epics.md`. The generator, the hooks and the grade script read only this file.
  2. Add a per-Role write exception that applies only inside that Role's own worktree, while it is on the matching branch:
     - `po` and `architect`: Blueprint globs, on `blueprint/*`;
     - `administrator`: Factory-rule, Profile, Term Set and `factory-*` skill globs, on `proposal/*`.
  3. Use public-key encryption for holdouts (for example `age`). Any Role may encrypt a draft with the public key; only the App Validator holds the private key (R42).

### H3 — Skill and runtime loading is contradictory and partly impossible as written
- **Where:** the Design Paradigm layer table ("Role skills | `.claude/skills/factory-*/` | locked deploy (passed by `--settings`)"), AD-9 (the deploy covers only `.factory-runtime/`), AD-17 ("only the Factory's setting sources"), the tree.
- **Problem:**
  - `--settings` cannot carry skills. Skills load from the cwd's `.claude/skills/` and from `--add-dir` directories' `.claude/skills/`. Both load through the `project` setting source, so excluding `project` with `--setting-sources` drops them, including `bmad-build-auto` (code.claude.com/docs/en/skills, /permissions).
  - Directories passed with `--add-dir` also become **sandbox-writable** by default.
  - AD-9 deploys only `.factory-runtime/`, so the Role skills never reach the locked deploy at all.
  - The runner unit (launch line), the installer and deploy unit, and the AD-17 isolation unit will each pick a different source: the worktree copy, the deploy, or a plugin dir. A story worktree's skills come from that Story's base on `staging`, not from the deployed `<sha>`.
- **Fix:** add a rule to AD-9 or AD-17:
  - The deploy copies `.claude/skills/factory-*` (and pins the BMAD skills the Roles depend on) into `runtime/<sha>/.claude/skills/`.
  - The runner passes `--add-dir runtime/<sha>` and adds `denyWrite` on that path.
  - AD-17 excludes the `user` source only. `project` stays, because project settings are Protected and the `--settings` pins win.
  - Or package the Factory skills and hooks as one plugin loaded with `--plugin-dir`.
  - Whichever is chosen, verify it in the R43 smoke test, and state which copy of `bmad-build-auto` a Lab runs.

### H4 — Runtime cutover and upgrades are undefined (v1 H10 upgrades, reconcile A8)
- **Where:** AD-1, AD-9 ("deploys … to `runtime/<sha>/` … checks its hash every loop"), Stack (Claude Code pinned), UJ-4 ("applies from the next Story").
- **Problem:**
  - Every session is launched with `--settings` pointing at one `<sha>`, and resumes reuse that launch line.
  - Nothing says when a session moves to a newly deployed `<sha>`, whether the runner restarts itself for new runner code, which hash "every loop" checks, or when an old `<sha>` may be deleted.
  - Nothing says how the Claude Code pin is enforced, since the auto-updater stays on, or how a Factory re-install or upgrade (`npx celestia-factory install`) reaches `main`.
  - So merged Proposals, Profile changes and Term Set changes take effect at a different time for each Role, or never.
- **Fix:** add an "Upgrades" rule:
  - `runtime/current` points to the active `<sha>`.
  - Each session switches at its next boundary by a restart with the new launch line: a Lab at its next claim, the Leader and Supervisor at idle or at the Epic boundary, the others at idle. The final save (FR-36) comes first.
  - The runner restarts itself through launchd after it drains in-flight requests.
  - Keep an old `<sha>` until no session uses it.
  - Set `DISABLE_AUTOUPDATER=1` in every launch environment, and check `claude --version` against `claude_code_version` at start.
  - A Factory upgrade is a PR to `main` that the User merges, like a Proposal.

### H5 — The secrets and credentials flow is undecided
- **Where:** AD-14 (three identities), AD-15 (`denyRead` on the keychain and User credentials), AD-10 (key "in the locked runtime area"), tree `~/.celestia/<repo>/secrets/`.
- **Problem:**
  - Agents must run `gh` and `git push` as the bot, but the sandbox denies the keychain. Neither the place the bot token lives nor the way it reaches sandboxed `gh` and `git` is stated.
  - GitHub App installation tokens expire after an hour, but an env var set at launch cannot be refreshed in a live session.
  - The gate token must sit beside the bot token without being readable by Agents.
  - The holdout key's location ("locked runtime area") is ambiguous: `runtime/<sha>/` is a deploy of repo files and must never hold a secret.
  - App secrets (`.env`) for Dev tests and App Validator runs have no home and no injection rule.
  - The runner, the sandbox profiles, the Role skills and the setup Stories will each choose a scheme.
- **Fix:** add an Operations rule, "Secrets", with this layout:
  - `secrets/gate/`: readable by the runner only, `denyRead` for every profile.
  - `secrets/bot/`: a credential-helper script that the runner refreshes. Expose it to `gh` and `git` through `GH_TOKEN_FILE`-style helper config, and give every profile read access.
  - `secrets/holdout.key`: readable only by App Validator profiles.
  - `secrets/app/<lab>.env`: the runner injects it into the Lab environment. It is never committed or posted.
  - State that the runner is the only writer of `secrets/`.

### H6 — The control contract between runner and actors is still incomplete (v1 H2, reconcile A10)
- **Where:** AD-1, AD-12, AD-13, AD-16, Deferred (wake method).
- **Problem:** AD-16 fixes four request verbs (`merge`, `done`, `grade`, `sync-staging`). Several things are still unfixed:
  - **Factory skill → runner:** start, pause, resume and status (FR-1, FR-2). Where the paused state is persisted, so a launchd restart does not resume a paused Factory.
  - **Leader → runner:** Lab create and destroy (FR-37), the Epic-boundary restart (FR-35). Who detects the boundary.
  - **Final-save handshake (FR-36):** which record the runner waits for before it restarts, pauses or destroys a session, and its timeout.
  - **Boot contract:** the first prompt or skill the runner sends, and the read order (Handover Note first, FR-35; then Agent Memory, then User Priorities, FR-28).
  - **Wake payload:** whatever the transport (R20), what an Agent does on wake. For example, "read your inbox with `factory inbox next`". Otherwise each Role skill is written for a different transport.
  - **Budget stop:** how the "finish your step and wait" notice is recognized.
- **Fix:**
  - Add the verbs `factory request start|pause|resume|status|lab-create|lab-destroy|restart <id>` (allowed callers: the Factory skill through its own directory, and the Leader), plus `factory saved` (any Agent).
  - Keep the runner's own state in `~/.celestia/<repo>/runner.json` (`paused`, `active_epic`, `sha`).
  - Boot = `/factory-<role>`, then the read order above.
  - Every wake is a fixed token, and the skill then reads `.factory/inbox/<id>.jsonl`.
  - The runner kills a session only after `saved` or after N minutes, and logs a missed save.

### H7 — Holdout plaintext has no home, and holdouts on `staging` have no runner (v1 H6, reconcile A4)
- **Where:** AD-8 (both Lab Agents share `.worktrees/story-<id>/`), AD-10, AD-15 (write access to "its own worktree"), AD-11 (Readiness Grade by grade scripts), FR-32 Gold tier, SM-2.
- **Problem:**
  - The App Validator decrypts holdouts but has write access to the story worktree it shares with the Dev Agent. AD-10 forbids leaks into Channels, Wikis, Diaries, messages and PRs, but not into files. A decrypted scenario or a generated test script left in the worktree is readable by the Dev Agent, and may get committed.
  - FR-7 ("the App Validator does not change product code") is not enforced either.
  - Readiness Gold needs "all Holdout Scenarios passing" on `staging` after every merge, and SM-2 needs a Release run on `staging`. The grade scripts cannot decrypt, and no App Validator runs outside a Story.
  - So Readiness can never compute Gold. FR-32 then reads that as a grade drop and keeps adding fix Stories.
- **Fix:**
  - The App Validator profile gets read-only access to the story worktree. Its writes go only to `~/.celestia/<repo>/labs/<n>/validator/`, with `denyRead` for every other profile. Plaintext exists only there.
  - Add an owner for the `staging` run: after each merge, the runner asks one App Validator to run the holdouts on `.worktrees/staging/` at the new HEAD, and the Readiness script reads the `holdout result` records whose `sha` equals `staging` HEAD.

### H8 — AD-5's append-only rule does not fit the editable records it governs (reconcile A9, still open)
- **Where:** AD-4, AD-5 (the runner checks "append-only" before each commit), AD-11, Conventions ("JSONL … written only by `factory` commands"), tree `contacts.json`, `budget.json`, `wikis/`, `wiki/`, `agents/<id>/memory/`.
- **Problem:**
  - `contacts.json` and `budget.json` are rewritten whole.
  - Wiki `index.md` and topic pages are edited and deduplicated by the Curator (FR-22).
  - Agent Memory has a `retire` verb.
  - Lab Wikis are written "directly" in the PRD (FR-22), but no `factory wiki` command exists for Lab Wiki or Factory Wiki pages, only `wiki propose`.
  - So the runner's append-only diff check rejects legitimate commits, or the Curator and Librarian units have no way to write. Every builder will pick a different exception.
- **Fix:** add a per-path write class to AD-5:
  - **Append-only JSONL:** channels, diaries, help, run events, reviews, grades, holdout results, the Lab-name ledger.
  - **Whole-file replace by one owner, through a script, with history kept by git:** `contacts.json`, `budget.json`.
  - **Editable Markdown through `factory wiki write <wiki> <page>`:** Lab Wikis (writers: Lab members and the Leader), the Factory Wiki (writer: the Administrator). The runner checks the owner, not append-only.
  - **Memory as events:** add/retire events, with the current view derived.
  - **Archive rollover** is the only move.
  - State that "never deleted" means history stays in git.

### H9 — The Ticket Tree extension fields have no fixed location or format (reconcile A7, efficiency EF-6)
- **Where:** AD-19 (`blueprint_refs`: document, anchor, hash), AD-20 ("`stories.yaml` order and dependencies", "overlapping `touches` areas").
- **Problem:**
  - The adopted v6 `stories.yaml` has no dependency or `touches` field (addendum M).
  - The spine does not say where `depends_on`, `touches` and `blueprint_refs` live (story frontmatter, `stories.yaml` or a sidecar), what `touches` contains (globs? module names?), or how the section hash is computed: anchor normalization, section span, line endings, algorithm.
  - The PO skill writes these fields. The claim script, the Blueprint-impact script and the grade script read them. A hash mismatch marks every Story `stale-blueprint`, and a format mismatch serializes everything or nothing.
  - Unknown keys may also trip `bmad-build-auto`'s "unrecognized status" HALT if they are placed wrongly.
- **Fix:**
  - Put them in each story spec file's frontmatter under a `factory:` key: `depends_on: [<story id>]`, `touches: [<repo-relative glob>]`, `blueprint_refs: [{doc, anchor, sha256}]`.
  - `anchor` is the GitHub-style heading slug.
  - `sha256` is computed over the section text from its heading to the next heading of the same or higher level, with LF line endings and trimmed whitespace, by one shared command, `factory blueprint hash`.
  - Verify that `bmad-build-auto` 6.12.4 ignores the key (add this to R39).

### H10 — The shared `.git` lets Agents move local refs the runner commits on
- **Where:** AD-4, AD-5, AD-8 (all worktrees, including `.factory-state/` and `.worktrees/staging/`, are linked worktrees of the User's repo), AD-15.
- **Problem:**
  - For linked worktrees, the Claude Code sandbox allows writes to the main repo's shared `.git`, except `hooks/` and `config` (code.claude.com/docs/en/sandboxing). This is what lets the Dev Agent commit.
  - It also lets any Agent run `git commit-tree` plus `git update-ref refs/heads/factory/state` (or `staging`).
  - The runner then commits on top of a forged local HEAD in `.factory-state/` and pushes a fast-forward. The ruleset only blocks force-push, so the forged records reach GitHub past AD-5's diff check, which looks only at the runner's own diff.
  - The same applies to the read-only `.worktrees/staging/` that the runner "updates after a merge".
- **Fix:**
  - The runner keeps `.factory-state/` and the staging checkout in **its own clone**, `~/.celestia/<repo>/git/`, with `denyWrite` for every profile. Agents read them by path.
  - Or, before each commit, the runner verifies that the local ref equals the SHA it last pushed, and rejects and alerts otherwise.
  - The runner always merges and rebases from `origin/*` refs, never from local refs.

---

## Medium

### M1 — The paradigm calls the runner "Supervisor"
- **Problem:** The Design Paradigm bullet and the layer table name the runner "Supervisor", which is also a Role (FR-9; AD-1 "the Leader and the Supervisor restart"; AD-11). Builders reading "the Supervisor … executes every privileged action" may put privileged actions in the Supervisor skill.
- **Fix:** rename the paradigm term ("supervisor process" → "runner") everywhere outside the Roles.

### M2 — The catalog of blackboard records and identifiers is incomplete (v1 H1 and H8 residue, reconcile A13)
- **Problem:** these are all read by one unit and written by another, yet none has a command, a path or a schema:
  - `runs/` (no command; writer `merging`/`grading` vs the runner, see L8);
  - grade records and Readiness history ("which merge lowered it", FR-32);
  - an Escalation mirror with `deadline` and `safe` (AD-12 says the runner computes Escalation deadlines "from `.factory/` timestamps", but Escalations are GitHub issues);
  - the holdout result path;
  - the Lab-name ledger (FR-37 forbids reuse within a project);
  - the `contacts` command name;
  - the key linking a Story to its issue and board item, used by both `github-sync` and `factory board status`;
  - the owners of `deferred-work.md`, the retrospective run, applying an expired-Escalation default, and pushing the story branch and opening the PR (`bmad-build-auto` commits but never pushes).

  The Role enum (`FACTORY_ROLE`, `profiles/<role>.toml`, `.worktrees/<role>/`, the `Factory-Role` trailer), the `factory-*` skill names and the scope of Story ids across `spec-<slug>` folders are also unfixed.
- **Fix:** add these to the tree and Conventions:
  - `escalations.jsonl`, `grades/{pr,readiness}.jsonl`, `holdouts/results.jsonl`, `lab-names.jsonl`, `reviews/`, `inbox/`;
  - a schema home at `.factory-runtime/schemas/`;
  - roles `po|architect|leader|supervisor|administrator|dev|app-validator`;
  - Story ids unique per repo (`<epic>.<n>`);
  - issue title prefix `[<story id>]`;
  - the owner rows listed above, added to AD-11.

### M3 — The Channel and Help conventions contradict each other (v1 M1, reconcile A11)
- **Problem:**
  - Help Requests have three homes: `topic: help` inside Channels (Conventions), a `help/` directory (tree) and their own `factory help` verb group (AD-5).
  - There are two status enums for one field: Channel `open|answered|closed`, Help `open|answered|moved-up`.
  - Append-only lines have no `re`/parent field, so a status change is not representable.
  - There is no "working, needs N minutes" state, which FR-34 requires, so the runner's clock moves a request up wrongly.
  - Header `members` must change on `add-member`, which conflicts with append-only.
  - The order of the ids in `dm-<id-a>-<id-b>` is not stated.
- **Fix:**
  - Pick one home for Help Requests.
  - Use event lines `{type: message|status|member-add, re}`.
  - Use one status enum per topic, and add `working` with `eta`.
  - Sort the two ids in `dm-` names.

### M4 — Display names as machine-wide addresses (v1 M8, versions F1, R32)
- **Problem:**
  - Shipped names contain spaces ("Shikanoin Heizou").
  - Names are not unique, and a same-named subagent wins (R32), but AD-3's hook checks only contacts.
  - `ListAgents` and `SendMessage` reach every session on the Mac, so two product repos collide on names, the tmux session, Lab ports (`4000 + 100·n`), the DB name and the container project `lab-<n>`, and `~/.celestia/<repo>` (keyed by a bare repo name).
- **Fix:**
  - `--name` is a slug of the display name plus a repo slug (`[A-Za-z0-9-]`), and the pretty name is used for display only.
  - The hook rejects any `to` that matches a subagent name.
  - Namespace the tmux session, the container project and the DB name as `<repo-slug>-lab-<n>`.
  - Add a per-repo port offset.

### M5 — Rulesets, identities and worktrees disagree (reconcile A14)
- **Problem:**
  - AD-6 and AD-16 have the runner (gate) push the `done` commit and rebase story branches, but AD-7 lets only the bot push `story/*`, and does not mention force-push for a rebase.
  - The bot must push `blueprint/*` and `proposal/*`, but neither AD-7 nor AD-14 grants it.
  - AD-8 gives no base branch: `plan/*` from `staging`, `blueprint/*` and `proposal/*` from `main`.
  - One `.worktrees/po/` must serve both `plan/` work (based on `staging`) and `blueprint/` work (based on `main`).
- **Fix:**
  - Rulesets: `story/*` may be pushed by the bot and the gate, and force-pushed by the gate only. `blueprint/*`, `plan/*` and `proposal/*` may be pushed by the bot.
  - Worktrees are `.worktrees/<role>-<kind>/`, with the base stated for each kind.

### M6 — Rebase after drift, merge strategy and approval at the graded SHA are ambiguous (v1 H4 residue)
- **Problem:**
  - AD-16 says that after a rebase "the PR is validated and graded again". Who validates, when the Lab has moved on (park and pull)? Does a clean rebase need a new Supervisor review (FR-12: "any later change needs a new review")? What happens on a conflict?
  - The merge strategy is unstated. A squash merge would drop the trailers (NFR-1) and the separate `done` commit.
  - The ruleset's stale-review dismissal interacts with the `done` commit pushed after a User approval.
  - Conflict handling for the `main` → `staging` sync is unstated.
- **Fix:**
  - Use a merge commit (no squash).
  - A clean rebase is followed by re-validation by the Story's Lab (it un-parks the Story) and by a Supervisor *incremental* review of the rebase diff only.
  - A conflict goes back to the Lab and counts as a Review Cycle.
  - Check the User approval at the graded SHA and disable stale-review dismissal for the gate.
  - A sync conflict raises a Leader-owned Escalation.

### M7 — The guard details that each guard builder will set differently
- **Problems:**
  - "The permission mode" is never named, though AD-1, AD-9 and AD-15 all pin it. No detector exists for "a permission prompt makes the Agent `blocked`" (R37).
  - The sandbox covers only Bash. Read, Edit and Write are governed by permission rules (code.claude.com/docs/en/permissions). AD-5's and AD-15's "the sandbox denies" must therefore also be `Read()`/`Edit()` deny rules.
  - Guard hooks without `onFailure: "block"` fail open on a timeout (versions F6).
  - One network allowlist (GitHub, Anthropic, package registries) blocks the Administrator's web research (FR-23), and WebFetch/WebSearch are tools outside the sandbox.
  - Reads outside the repo are not limited (NFR-2: "only inside the project repo"), so set `blockReadsOutsideWorkingDirectories` or justify not setting it.
- **Fix:** name the mode (for example `dontAsk` with a per-Role allow list; verify in R37), and have the runner flag a session waiting on a prompt as `blocked`. Then:
  - pair every sandbox path rule with permission deny rules;
  - set `onFailure: "block"` on every guard;
  - use a per-Role network and WebFetch policy.

### M8 — Logging, monitoring, alerting and backups are still thin (v1 H10 residue, versions F12)
- **Problem:**
  - `logs/` exists in the tree with no format, rotation or reader. FR-2 status and the FR-23 Administrator both need it.
  - Nothing says how the User learns of a runner crash-loop, a stuck session, a plan-limit stall (R10, R41: Team plans have no limit fields in the status line) or Mac sleep (R17). Status never notifies, so these need a rule.
  - Story branches have no push cadence, so unpushed Lab work is lost with the disk.
  - `registry/` is not backed up, so the session ids are gone if it is lost.
  - The User must detach iTerm2, not close tabs (closing kills the tmux window).
- **Fix:**
  - Logs are `logs/<component>-<date>.jsonl` with the record envelope, rolled after N days.
  - A heartbeat goes in `runner.json`.
  - The runner opens a `factory:escalation` issue after K restarts in an hour, or when no session made progress for T minutes.
  - The Lab pushes `story/*` at every commit (bot identity).
  - The registry is rebuildable from `.factory/runs/` plus the deterministic session ids.

### M9 — There is no crash-recovery invariant for "no Story lost or done twice" (v1 M12, still open)
- **Problem:** nothing says which record wins on recovery (GitHub merge state or `runs/`), how a half-executed request is detected, or whether requests are idempotent.
- **Fix:** add these rules:
  - Every request carries a UUIDv7 id. The runner records `received`, `executed` and `refused` for each one and never executes an id twice.
  - On restart, `factory run reconcile` checks `runs/` against PR state and branch HEAD, and GitHub wins.
  - The paused state is persisted (see H6).

### M10 — The app contract and risk-flag inputs are thin (v1 H3/H11 residue, reconcile A15)
- **Problem:**
  - `factory.toml` holds only "the app start command". It has no stop, health or base-URL entry, and no env var names for the Lab's port base, DB name and container project from AD-20. So the setup Story, the App Validator skill and the runner will name them differently.
  - The FR-33 flag "adds a dependency the Blueprint does not plan" has no machine-readable planned-dependency list.
- **Fix:**
  - Add `[app] start, stop, health_url, base_url`.
  - The runner exports `FACTORY_LAB_ID`, `FACTORY_PORT_BASE`, `FACTORY_DB_NAME` and `COMPOSE_PROJECT_NAME`, and the app must honor them.
  - Add `planned_dependencies` (path or inline list) to `factory.toml`, or to a Protected Blueprint file the grade script reads.

### M11 — ADs that depend on open research are tagged [ADOPTED] with no fallback (v1 M7, still open)
- **Problem:** AD-2 rests on R38, AD-6 on R39 and R40, AD-10 on R42, AD-13 on R41, AD-15 on R37 and AD-17 on R43. The tag scheme is also uneven: half the ADs have no tag.
- **Fix:** add `Depends on: R#` and a one-line fallback to each, and list them as the R18 smoke-test gate before the epics bind.

### M12 — There is no install rule (v1 M2, still open)
- **Problem:** `npx celestia-factory install` appears only in the tree. Nothing says what it writes, whether it bundles or fetches the Python files and the `uv.lock`, or what it checks: `uv`, `tmux`, `gh`, `git`, Claude Code version, BMAD version, `github-sync` presence, rulesets (R40). Nothing says it adds `.worktrees/` and `.factory-state/` to `.gitignore`, how it reaches `main` (a direct commit by the User, or a PR), or what `VERSION` means.
- **Fix:** add a short Install rule, or a Conventions row covering all of the above. Point to R34.

---

## Low

### L1 — The capability map has missing rows
- **Problem:** NFR-1 (trailers, refs), NFR-5 (AD-18), NFR-6, install and operations have no row. The FR-2 row cites no rule that governs pause.
- **Fix:** add the rows.

### L2 — The diagram semantics overclaim
- **Problem:** "Actors reach the runner only through privileged requests" is false for the status-line cost report (AD-13). Hooks read the registry and `contacts.json`, but there is no Guards → BB/registry arrow. The seed's `WS` and `WT` float.
- **Fix:** add the arrows or soften the sentence.

### L3 — Commit trailers are unenforced
- **Problem:** `bmad-build-auto` commits on its own, so the trailers may be missing. The runner's `done` commit has no fixed id for `Factory-Agent`.
- **Fix:** add a `commit-msg` hook through `core.hooksPath` in the deploy, and add the id `runner`.

### L4 — The Supervisor's model is not checked against the Dev Agent's model (FR-9)
- **Problem:** nothing checks at start that the Supervisor Profile's model differs from the Dev Agent's. The reviewer subagent's model is not stated, and a subagent inherits the parent's model unless one is set.
- **Fix:** the runner refuses to start when the two models are equal. State that the reviewer subagent uses the Supervisor Profile's model.

### L5 — Some PRD deviations are not in the memlog deviation list
- **Problem:** three deviations are missing from that list:
  - FR-27: the runner digest replaces the Leader's check every 15 minutes;
  - FR-5 and FR-33: the "always review" list lives in `factory.toml`, not in the Blueprint;
  - FR-22: Lab Wiki writes go through helper commands, not directly.
- **Fix:** add them to the list so the parallel PRD update catches them.

### L6 — Cost settings and per-Story attribution are missing (cost K5, K11)
- **Problem:** the session cost defaults are absent: `promptSuggestionEnabled: false`, `awaySummaryEnabled: false`, the cache TTL. There is no per-Story attribution method for long Lab sessions (status-line deltas at claim and done). The Haiku 200K window above the ~100K price step is still open (R44).
- **Fix:** add these defaults and the attribution method. Track the Haiku window under R44.

### L7 — Small open items
- **Problem:** several small items are unstated: the archive rollover threshold and naming; the `~/.celestia/<repo>` key (owner/name); the Python dependency lock; the minimum `git` version; `age` in the Stack if it is adopted.
- **Fix:** state each one.

### L8 — The run states lack terminal states and a clear writer
- **Problem:** the run states have no terminal values (`merged`, `blocked`, `abandoned`). `grading` and `merging` are runner transitions, but AD-11 says the Leader writes `runs/`.
- **Fix:** add the terminal states, and split the writers by transition.

### L9 — The Story PR wording is too narrow (AD-6)
- **Problem:** "carries only that Story's spec file status" rules out the Dev Agent's understanding statement (FR-8) and the plan edits that `bmad-build-auto` writes into the same file.
- **Fix:** say "only that Story's spec file".

### L10 — "CI green" is undefined
- **Problem:** the gate posts its own required check, so "CI green" needs a definition.
- **Fix:** define it as all required checks on the head SHA passing, excluding the gate's own check. The FR-1 start check verifies that the rulesets exist.

### L11 — The `FACTORY_*` env-change block is weak and unnecessary
- **Problem:** AD-2's string-match block on `Bash` commands that set `FACTORY_*` is easy to bypass. It is also unneeded, since identity now comes from the registry and C1's per-directory attribution.
- **Fix:** keep it as display hygiene only, or drop it.

---

## First-round critical and high findings: status in v2

| Source | Finding | v2 status | Where now |
| --- | --- | --- | --- |
| rubric C1 | Protected-path block vs Plan, Blueprint and Proposal PRs | **Partly closed.** The Ticket Tree is unprotected and has Role worktrees. Writes in those worktrees are still blocked, and the list cannot be turned into globs | H2 |
| rubric C2 | One token: no approval signal | **Partly closed.** AD-14's identities and Decision Record-by-login close the User side. The Supervisor approval signal is still open | H1 |
| rubric H1 | Blackboard contract | **Partly closed.** AD-5 verbs, the record envelope and paths are fixed. Records, schemas and write classes are missing | M2, H8, C1 |
| rubric H2 | Runner ↔ actor control | **Partly closed.** The AD-16 request verbs exist. Lifecycle, boot, save and wake-payload contracts do not | H6 |
| rubric H3 | Settings home | **Closed** by AD-22. The app contract is thin | M10 |
| rubric H4 | Merge mechanics | **Mostly closed** by AD-16. Strategy and rebase re-review are open | M6 |
| rubric H5 | Enforcement for `main` | **Closed** by AD-7, AD-14 and AD-15 | — |
| rubric H6 | Holdout secrecy | **Partly closed.** Encryption and results-only output are in. Plaintext location and the `staging` run are open | H7 |
| rubric H7 | SendMessage unverified | **Closed** (versions F3–F5, `crossSessionInbound`, PostToolUse). Name residue remains | M4 |
| rubric H8 | Core identifiers | **Mostly closed.** Branch names, `staging` and fixed ids are fixed. The Role enum, skill names and Story id scope are not | M2 |
| rubric H9 | User config leaks into sessions | **Closed in intent** (AD-17). The mechanism conflicts with skill loading | H3 |
| rubric H10 | Operations envelope | **Partly closed.** launchd and the version pin are in. Secrets, cutover, logs and alerting are not | H4, H5, M8 |
| rubric H11 | Lab runtime isolation | **Closed** by AD-20. Env var names are open | M10 |
| reconcile A1 | One identity breaks approvals and notifications | **Closed** (AD-14) | H1 residue |
| reconcile A2 | Protected list and PRs | **Partly closed** | H2 |
| reconcile A3 | NFR-2 guards | **Closed.** The read-outside-repo limit is open | M7 |
| reconcile A4 | Holdout leak paths, `staging` run | **Partly closed** | H7 |
| reconcile A5 | SendMessage vs PR threads and groups | **Closed** (`factory channel post`, PR threads) | — |
| reconcile A6 | Review isolation, different model | **Closed** (fresh reviewer subagent, Profiles). No start check | L4 |
| reconcile A7 | Dependencies and areas in the v6 tree | **Partly closed.** The rule exists, the fields do not | H9 |
| reconcile A8 | Proposals reaching live sessions | **Open** | H4 |
| reconcile A9 | Append-only vs editable records | **Open** | H8 |
| reconcile A10 | Final-save handshake | **Open** | H6 |
| reconcile A11 | Help ETA state | **Open** | M3 |
| reconcile A12 | Settings home, budget gate | **Closed** (AD-22, AD-13). The 90 % User notice is not restated (NFR-3) | — |
| reconcile A13 | Ownership gaps | **Partly closed** | M2 |
| reconcile A14 | Checkout for PRs to `main` | **Partly closed.** Worktrees exist; the base branch is unstated | M5 |
| reconcile A15 | Risk-flag inputs | **Partly closed.** `always_review` is in; planned dependencies are not | M10 |
| versions V3–V6, V8 | Stale or unpinned versions | **Closed** | — |
| versions F4, F8, F10, F11 | Wrong or fragile rules | **Closed** (`crossSessionInbound`, `disableAllHooks: false`, status-line cost, BMAD statuses) | — |
| versions F6 | `onFailure: "block"` | **Open** | M7 |
| versions F1 | Name charset | **Open** | M4 |
| quality Q1, Q2 | Test integrity, Quality Contract | **Closed** (AD-18, [ASSUMPTION]) | — |
| quality Q3 | Holdouts as a training set | **Closed by `[USER]` decision** (results-only, inner loop kept) | — |
| quality Q4 | Blueprint drift | **Closed in rule** (AD-19). Format open | H9 |
| quality Q5 | Long-context quality | **Closed by `[USER]` decision** plus a fresh reviewer (R45 tracks it) | — |
| quality Q6 | Overlapping lenses | **Closed** (AD-21 lens charter) | — |
| quality Q7 | Findings negotiable by the Leader | **Open** (no blocking/withdrawal rule). Partly covered if H1's `blocking` flag is adopted | H1 |
| quality Q8 | Entropy across Epics | **Partly closed** (Quality Contract duplication and architecture checks). No Epic health gate | — |
| efficiency EF-1, EF-2 | Leader hub, serial Supervisor | **Closed** (AD-16 scripts, AD-12 digest, reviewer subagent per PR) | — |
| efficiency EF-3 | Review hops | **Mostly closed** (AD-21). Incremental re-review is open | M6 |
| efficiency EF-4, EF-5 | Human waits, Epic drain | **Closed** (AD-20 park-and-pull, look-ahead) | — |
| efficiency EF-6 | Coarse parallelism | **Partly closed** | H9 |
| cost K1, K3, K4, K6 | Models, timer turns, duplicate review, user config | **Closed** (Profiles, AD-12/AD-11 board script, AD-21, AD-17) | — |
| cost K2 | Context growth | **Closed by `[USER]` decision** (never clear; windows 500K–1M; R45) | — |
| cost K5, K11 | Session defaults, per-Story metering | **Open** | L6 |

**Tally, by table row (46 rows):**

- **24 closed.** This count includes the "mostly closed" rows and the rows closed by a `[USER]` decision.
- **14 partly closed.**
- **8 open:**
  - reconcile A8, A9, A10 and A11;
  - versions F1 and F6;
  - quality Q7;
  - cost K5/K11.

What remains open or partly closed is now carried by C1, H1–H10 and M2–M10 above.
