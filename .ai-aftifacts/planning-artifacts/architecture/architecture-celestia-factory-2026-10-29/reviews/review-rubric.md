# Rubric Review: ARCHITECTURE-SPINE.md (Celestia Factory)

- **Reviewed:** `ARCHITECTURE-SPINE.md` (draft, 2026-10-29), read against `prd.md`, `addendum.md`, `research-backlog.md`, `.memlog.md`
- **Reviewer:** rubric reviewer (read-only)
- **Verdict:** **Not ready to bind epics.** The paradigm, branch topology, single-owner table and identity scheme are sound. But two internal contradictions break core flows (Protected paths vs. plan and Blueprint PRs; GitHub identity vs. approvals). The blackboard contract is also missing: script surface, record schemas, the runner control interface and settings. Separately built epics would choose those incompatibly. The operational envelope (secrets, logging, runner supervision, upgrades, config isolation) is mostly silent.

| Severity | Count |
| --- | --- |
| Critical | 2 |
| High | 11 |
| Medium | 12 |
| Low | 10 |

Mermaid: both diagrams parse (validated: `flowchart`, valid). Meaning issues are in M11.

---

## Checklist summary

| # | Check | Result |
| --- | --- | --- |
| 1 | Real divergence points fixed, none missed | **Fail.** Blackboard schemas, script commands, runner control, settings, identifiers and merge mechanics are unfixed (H1–H4, H8) |
| 2 | Every AD Rule enforceable and prevents its divergence | **Partial.** AD-9 and AD-6 contradict each other (C1). AD-10, AD-3, AD-7 and AD-6's post-review commit are not enforceable as written (H4–H7) |
| 3 | Nothing Deferred lets units diverge | **Fail.** The wake mechanism shapes every Role skill (H2). The app start/use contract also lets units diverge (H3) |
| 4 | Every PRD capability in the Capability map | **Mostly pass.** FR-1–FR-37 all appear. NFR-1, NFR-5, NFR-6 and install have no row (L1, M2) |
| 5 | Every owned dimension decided, deferred or open | **Fail.** Secrets, logging, monitoring, runner self-supervision, upgrades, config isolation and per-Lab runtime isolation are silent (H9–H11) |
| 6 | Decisions not rationale; no bloat; diagrams valid; seed minimal | **Pass with notes.** Terse and decision-shaped. Diagram claims are partly false and the seed has floating nodes (M11) |
| 7 | Internal consistency | **Fail.** Protected `epics.md` vs Plan PR, `.claude/settings` vs `.factory-runtime/settings/`, `help/` vs Help-in-Channel, "exactly one writer" vs two writers (C1, M1, M4, M5) |

---

## Critical

### C1 — Protected-path write block makes Plan PRs, Blueprint Change PRs and Proposals impossible to author
- **Where:** AD-6, AD-8, AD-9, Structural Seed tree.
- **Problem:**
  - The tree marks `.ai-aftifacts/planning-artifacts/` (with `epics.md` in it) as Protected. AD-9 says a `PreToolUse` hook "blocks writes to Protected paths in every worktree", and that any PR touching Protected paths is Bronze unless it targets `main`. AD-6 requires the PO Agent to edit `epics.md` in a **Plan PR to staging**. The hook blocks the edit, and the PR would be graded Bronze anyway.
  - The same block stops the PO and Architect Agents writing Blueprint files for a Blueprint Change PR (FR-26). It also stops the Administrator writing skills or Profiles for a Proposal (FR-25).
  - AD-8 gives no worktree for PRs that target `main`. Every Factory checkout is staging or story-based.
  - The hooks epic and the PO, Administrator and grade-script epics will each resolve this differently.
- **Fix:**
  1. Split the Protected list. Ticket Tree files (`epics.md`, `.ai-aftifacts/specs/**`) are **not** Protected; they are governed by AD-6. The Blueprint documents, `holdouts/`, User Priorities, `.factory-runtime/**`, `.claude/**` and `.github/workflows/**` are Protected.
  2. Add to AD-8 a main-based worktree per change, `.worktrees/main-<kind>-<id>/` on branch `blueprint/<id>-<slug>` or `proposal/<id>-<slug>`.
  3. In AD-9, allow writes to Protected paths only when `FACTORY_ROLE ∈ {po, architect}` (Blueprint paths) or `administrator` (Factory rules, Profiles, skills), and only inside such a worktree.
  4. Publish the enumerated Protected path list once, as one file (for example `.factory-runtime/protected-paths.txt`). The hook and the grade script both read that file.

### C2 — With one User token, GitHub cannot tell a User approval from an Agent action
- **Where:** AD-6, AD-7, AD-11, Conventions (PR comments), Deferred (bot account v2). Relates to R9.
- **Problem:**
  - Every Agent acts through the User's `gh` credentials (T11; the bot account is deferred). Several things then go undefined:
    - The PRD says the Decision Record is "the only thing that counts as User approval" (FR-5, FR-18), but the spine never says how it is recognized. The comment author is always the User, so an Agent comment without the `**[name · Role]**` prefix looks like the User.
    - Silver PR approval (FR-12, FR-33) and Supervisor "approve" (AD-11) have no defined signal. GitHub does not let a PR's author approve it, and the author here is the User's account.
    - The trigger for "Escalation default applied after deadline" is undefined.
  - So the Leader, PO, grade scripts and runner will each detect approval their own way. FR-18 is defeated.
- **Fix:** add an AD, "Approval signals":
  - A Decision Record is a GitHub comment or review by the User's login that carries **no** Factory marker. Every Agent-authored comment, issue, PR body and review must carry a hidden marker `<!-- factory-agent: <fixed id> -->`, which a `PreToolUse` hook on `gh`/`Bash` injects or checks.
  - Supervisor approval = label `factory:approved` plus the approved head SHA, recorded in `.factory/runs/<story-id>`.
  - Silver User approval = a User comment `/approve` without the marker (a true review approval is impossible for own PRs).
  - Escalation answers are User comments without the marker.
  - The reader of all of these is one script, `factory gh decision <ref>`.

---

## High

### H1 — Blackboard contract (script commands and record schemas) is not fixed
- **Where:** AD-5, AD-11, Conventions, tree.
- **Problem:** AD-5 says Agents write `.factory/` "only by calling `.factory-runtime/scripts/` commands", but no command names, arguments or record shapes are fixed. Only Channel lines have a schema. Each of the following is written by one unit and read by another:
  - `runs/` (Leader writes; runner clocks and grade scripts read);
  - `budget.json` (runner writes; Leader reads);
  - `contacts.json` (Leader writes; hooks read);
  - the session registry (runner; it is not even in the tree);
  - holdout results (App Validator writes; Supervisor and grade scripts read);
  - PR and Readiness Grade records (FR-32 needs history);
  - Wiki Proposal files (all Agents write; the Administrator reads);
  - Diary, Agent Memory and Handover Note paths (the runner or a new session must find the Handover Note first, FR-35).
- **Fix:** add a Conventions block, or an AD, that fixes:
  - the script CLI verbs, for example `factory channel create|join|post|status`, `factory run claim|set`, `factory diary write`, `factory memory set`, `factory handover write|read`, `factory wiki propose`, `factory holdout result`, `factory grade record`;
  - one JSON Schema per record under `.factory-runtime/schemas/`;
  - the file paths, for example `agents/<id>/diary/<YYYY-MM-DD>.md`, `agents/<id>/memory.md`, `agents/<id>/handover/<epic>.md`, `wiki-proposals/<UUIDv7>.md` with frontmatter `from`, `category`, `evidence`.

  At minimum, name the owning epic for the schemas and make it build first.

### H2 — Runner ↔ actor control interface is unfixed; the deferred wake mechanism shapes every Role skill
- **Where:** Design Paradigm ("No actor talks to the runner except through `.factory/` records"), AD-1, AD-12, AD-13, Deferred.
- **Problem:** none of these channels has a defined record or protocol:
  - the Factory skill → runner (start, pause, resume, status, FR-1 and FR-2);
  - the Leader → runner (create or destroy a Lab, restart at the Epic boundary, FR-35/FR-37);
  - the runner → actor (first prompt with Role skill, Handover Note and Agent Memory; the 5-minute ladder nudge; the 15-minute health check; the daily Administrator run; the budget stop).

  The wake mechanism is Deferred, but the choice changes how each Role skill is written: Stop-hook inbox, `/loop`, a script calling `SendMessage`, or `send-keys`. So the Lab, Leader, Supervisor and Administrator epics will diverge.
- **Fix:** fix the interface and keep only the transport deferred:
  - `.factory/control/requests.jsonl`: commands from the skill and the Leader, for example `{op: start|pause|resume|lab-create|lab-destroy|restart, ...}`, applied only by the runner.
  - `.factory/inbox/<fixed id>.jsonl`: work items for each actor.
  - Each Role skill's contract: "on any wake, read your inbox via `factory inbox next`". The transport delivers only a fixed nudge token (for example `factory:wake`).
  - The start contract: the runner's first prompt is `/factory-<role>`, and the skill reads the Handover Note, then Agent Memory, then User Priorities.

### H3 — User settings and per-repo contracts have no home or schema
- **Where:** AD-13, Conventions, tree. NFR-3, FR-7, FR-37, FR-33, FR-28, FR-1.
- **Problem:** several things have no location and no schema, so the runner, Leader, grade scripts and installer will each invent one:
  - the daily budget: the amount, the unit (tokens or list USD, R14), the day boundary (UTC or local), and the rule that the Factory refuses to start while it is unset;
  - max Labs (default 5);
  - the active Term Set;
  - the "always review" areas (FR-33 risk flag; the PRD puts them "in the Blueprint", but the spine gives no path or format);
  - the User Priorities path;
  - how an Agent starts and uses the app (Readiness Silver, App Validator; this is Deferred "per product repo" with no contract).
- **Fix:**
  - Add `.factory-runtime/settings/factory.json` (Protected): `budget: {amount, unit: tokens|usd_list, reset: "00:00Z"}` with no default, so the runner refuses to start; `max_labs`; `term_set`.
  - Fix `.ai-aftifacts/planning-artifacts/user-priorities.md` and `.ai-aftifacts/planning-artifacts/always-review.yaml` (globs).
  - Fix an app contract file, for example `factory-app.json` (`start`, `stop`, `health`, `base_url`, `env`). The tooling choice stays per repo, but the file shape is fixed.

### H4 — Merge mechanics are undecided: who merges, strategy, approved version, staging drift
- **Where:** AD-6, AD-7, AD-11. R22 and R23 are open.
- **Problem:**
  - No owner is named for running `gh pr merge` on a Gold PR, or for the main→staging sync ("the Factory").
  - There is no merge strategy (merge, squash or rebase). That choice affects the trailers and the "only reviewed version merges" rule.
  - Nothing says what happens when staging has moved on after approval (another Lab merged first). An update would change the reviewed version, which FR-12 forbids.
  - Nothing enforces "the `done` commit is the only change after review".
- **Fix:**
  - The Leader merges through one script, `factory merge <pr>`. It verifies that `git diff <approved-sha>..HEAD` touches only the `status:` line of `stories/<id>-<slug>.md`, and that the PR Grade is Gold or User-approved Silver. Then it merges with a fixed strategy (state which).
  - If the branch is behind staging: try a clean rebase and re-run CI plus the PR Grade. Any conflict or diff outside the status line counts as a Review Cycle.
  - The main→staging sync is run by the Leader via `factory sync-main`, as a merge commit with trailers. Any conflict raises an Escalation.

### H5 — "No Agent writes `main`" has no enforcement mechanism
- **Where:** AD-7, paradigm diagram note. Relates to NFR-2 ("tool permissions and hooks enforce this").
- **Problem:** AD-7 states the topology but not how it is enforced. With the User's token, any Agent can run `git push origin main`, `gh pr merge` on a Blueprint or Proposal PR, or `gh api` calls. AD-9 covers only Protected paths.
- **Fix:** add to AD-7 or AD-9 a `PreToolUse` Bash hook that denies all of these for every Role:
  - `git push` to any ref other than `story/*`, `plan/*`, `blueprint/*`, `proposal/*` and `factory/state` (`factory/state` for the runner only);
  - `gh pr merge` except through `factory merge`;
  - `gh api` write calls.

  Also require GitHub branch protection on `main` (no direct push), checked by the FR-1 start check.

### H6 — Holdout secrecy rule (AD-10) is not enforceable as written
- **Where:** AD-10, AD-8. R3 and R12 are open, yet AD-10 is tagged [ADOPTED].
- **Problem:**
  - "Deny every tool call that names that path" is a string match. It misses `cat $(ls .ai*/*/hold*)`, `git show staging:…`, `git cat-file`, `find . -type f | xargs cat`, globs, `rg` without a path, and subagents. The holdout files are also physically present in every story worktree, because story branches start from staging.
  - Nothing stops the App Validator leaking holdout content through Lab Channels, the Lab Wiki or its Diary when it helps the Dev Agent (the FR-34 Lab ladder).
  - How holdout failures give the Dev Agent actionable feedback without content is undecided.
- **Fix:**
  - Layer 1: story worktrees use sparse-checkout that excludes `holdouts/`; the App Validator reads holdouts from `.worktrees/staging/` only.
  - Layer 2: the hook denies `git show|cat-file|log -p|archive|grep` for non-validator Roles.
  - Layer 3: the App Validator never quotes holdout text in any Channel, Wiki, Diary or PR. It reports only `{scenario_id, pass|fail, symptom-in-app-terms}`.
  - Keep the AD tag as [ASSUMPTION] until R3 and R12 pass the smoke test.

### H7 — AD-3 messaging rests on unverified `SendMessage` behavior, has no fallback, and is tagged [ADOPTED]
- **Where:** AD-3. R30, R31, R32 and R33 are open.
- **Problem:** the AD depends on four unverified things:
  - whether `SendMessage` works between independent named sessions (R30, R33);
  - whether it wakes idle sessions;
  - whether a `PreToolUse` hook can see and block its recipient (R31);
  - whether names are unique and unforgeable (R32).

  The help ladder, FR-19's written record and the contacts rule all depend on these. If any fails, every Role skill has to be rewritten, and nothing says how.
- **Fix:** tag AD-3 [ASSUMPTION] with R30, R31 and R33. State the invariant independent of transport: "every message is a Channel line written by `factory channel post`; `SendMessage` is only a delivery notification". The fallback is then the inbox and nudge from H2, and no skill changes.

### H8 — Core identifiers are unfixed
- **Where:** AD-2, AD-6, AD-7, Conventions.
- **Problem:** five identifiers are left open:
  - **The Staging Branch's git name** is never given (the runner, grade scripts, Leader and installer all need it).
  - **The Story id format** is undefined, and so is spec-folder scope (`spec-<slug>`: one per Initiative or per Epic?). Ids key branches, worktrees, `runs/`, issues and `epics.md`↔`stories.yaml` matching, and could collide across spec folders.
  - **`FACTORY_ROLE` values** are not enumerated. Only `app-validator` appears, in AD-10, yet the hooks compare these strings and `profiles/<role>.json` is named by them.
  - **Role skill names** (`factory-*`) and the Factory control skill name are not listed.
  - **Plan, Blueprint Change and Proposal branch names** are not given.
- **Fix:** add these to Conventions:
  - staging branch `factory/staging` (or your choice);
  - Story id `<epic>.<n>` (for example `3.2`), unique per Initiative, with one spec folder per Initiative;
  - roles `po | architect | leader | supervisor | administrator | dev | app-validator`;
  - skills `factory` (control), `factory-po`, `factory-leader`, `factory-supervisor`, `factory-app-validator`, `factory-administrator`;
  - branches `plan/<epic>-<n>`, `blueprint/<id>-<slug>`, `proposal/<id>-<slug>`.

### H9 — User-level Claude Code config leaks into every Agent session
- **Where:** AD-1, AD-9 (silent). NFR-2 ("Agents use the User's local tools only inside the project repo"), R16, R36.
- **Problem:** each `claude` session also loads the User's global setup:
  - `~/.claude/CLAUDE.md` (which already forbids some commit trailers);
  - user plugins and hooks;
  - user MCP connectors (Drive, M365, Figma and others);
  - `~/.claude/settings.json`.

  These change Agent behavior, cost (R16) and reach outside the repo, and they differ by machine. Each epic will assume a different baseline.
- **Fix:** add a rule to AD-1 or AD-9. The runner starts sessions with an isolated config: `CLAUDE_CONFIG_DIR=<repo>/.factory-runtime/claude-home` or `--setting-sources project`, plus `--strict-mcp-config --mcp-config <factory mcp.json>` and an explicit plugin allowlist. Verify this in the R18 smoke test.

### H10 — The operational envelope is silent: secrets, logging, monitoring, runner supervision, upgrades
- **Where:** whole spine. Deferred covers only deployment and the CI provider.
- **Problem:** none of these is decided, deferred or listed as open:
  - **Secrets:** where the `gh` token and Claude auth live; how product app secrets (`.env`) reach the App Validator without being in Channels or committed `.factory/`; how NFR-2 "no Agent writes to secrets" is enforced.
  - **Logging:** where runner and hook logs go, their format and rotation. The `status` command (FR-2) and the Administrator (FR-23) both read them.
  - **Monitoring and runner supervision:** who restarts the runner if it dies (launchd?); what health signal it gives; how the User learns it is down (status updates never notify).
  - **Upgrades:**
    - how Claude Code 2.1.308 is pinned (auto-updater disabled?);
    - how a Factory re-install or upgrade flows (direct to `main`, or via PR);
    - how merged Proposals reach live sessions: `--settings` is read at start and runner code needs a restart, while UJ-4 promises "applies from the next Story".
  - **Backups:** the per-loop `factory/state` push covers `.factory/`, but this is not named as the backup decision. Local worktrees with unpushed Story work are not covered.
- **Fix:** add one "Operations" AD:
  - Secrets: `gh` token stays in the macOS keychain via `gh auth`. App secrets live in `.factory-runtime/secrets.env`, which is gitignored, read only by the runner and injected into Lab environments. A hook denies reads of `*.env` and keychain commands.
  - Logs: `.factory/logs/runner-<date>.jsonl`, rolled with the archive.
  - Supervision: a launchd agent keeps the runner alive; a heartbeat lives in `.factory/runner.json`; a stale heartbeat raises an Escalation on the next start.
  - Upgrades: `DISABLE_AUTOUPDATER=1`; the version check runs at start. Re-install = a Proposal PR to `main`. After a sync touches `.factory-runtime/`, the runner restarts affected sessions at the next Story boundary.
  - Backups: the `factory/state` push each loop, plus Story branches pushed at every Lab commit.

### H11 — Parallel Labs share one Mac with no runtime isolation
- **Where:** AD-8 (code isolation only). Relates to FR-7 (v1 runs two Labs) and FR-8 (the App Validator runs the app).
- **Problem:** two App Validators, or Dev Agent test runs, will start the same app on the same port, database, Docker Compose project or cache dir. Each Lab, setup Story and app contract will pick its own scheme.
- **Fix:** the runner gives each Lab environment variables (`FACTORY_LAB_ID`, a port base `FACTORY_PORT_BASE = 40000 + 100·n`, `COMPOSE_PROJECT_NAME=<repo>-lab-<n>`, a temp dir), and the app contract from H3 must honor them.

---

## Medium

### M1 — Channel conventions are under-specified and self-inconsistent
- A Lab `general` and the Factory `general` (FR-34) collide on `.factory/channels/<name>.jsonl`.
- Membership lives in the header line, but "add a member" would rewrite that line, which violates append-only.
- How status changes on an append-only line is undefined: no `re`/parent field, no last-wins rule. The runner's clock ages depend on it.
- Help status values (`moved-up`) differ from Channel status values, and how they combine is not stated.
- The tree has a `help/` dir, but Conventions say Help Requests live in Channels.
- **Fix:**
  - Name Channels `factory-general`, `lab-<n>-general`, and so on.
  - Make membership and status changes appended event lines (`type: message|member-add|status`, `re: <id>`).
  - Use one status enum per `topic`.
  - Drop `help/`, or define it as the derived index.

### M2 — No install AD, though install is in scope and R34 says it blocks one
- The spine does not say:
  - what `npx celestia-factory install` writes;
  - how it ships the Python runtime (bundled or fetched);
  - whether it installs or checks BMAD-METHOD 6.12.4 and `github-sync`. The PRD path is `.agents/skills/github-sync`; the tree shows only `.claude/skills/factory-*`;
  - whether BMAD skills are Protected;
  - whether it adds `.worktrees/` and `.factory-state/` to `.gitignore`;
  - the VERSION semantics.
- **Fix:** add AD-14 "Install". List the files written, the dependency checks (`uv`, `tmux`, `gh`, Claude Code version, BMAD version), the gitignore entries, and that re-install goes through a PR (see H10).

### M3 — Which copy of `.factory-runtime/` runs is unstated
- AD-9 pins `--settings` to the staging worktree, but scripts, hooks and the runner exist in every worktree (story worktrees included), and in the User's checkout. Agents in a story worktree would naturally call `./.factory-runtime/scripts/...`. How a script finds `.factory-state/` is also not stated.
- **Fix:** the runner exports `FACTORY_ROOT=<abs>/.worktrees/staging/.factory-runtime` and `FACTORY_STATE=<abs>/.factory-state/.factory`. All hook, script and skill invocations use `$FACTORY_ROOT`. The runner itself runs from the same copy.

### M4 — Settings location is inconsistent
- The layer table says the guards use "`.claude/settings` files passed by `--settings`". The tree has `.factory-runtime/settings/`. AD-9 says "the copy in `.worktrees/staging/`" without a path.
- **Fix:** pick one path, for example `.factory-runtime/settings/<role>.json`, and use it in the layer table, AD-9 and the tree.

### M5 — AD-11's "exactly one writer" is contradicted, and some records have no owner
- The Board has two writers (the Leader, plus the PO after a Plan PR). The Lab Wiki lists "Lab Agents and Leader".
- These records have no owner:
  - Help Request `moved-up` transitions;
  - applying an Escalation default after its deadline (the runner must not make product decisions, so who?);
  - the main→staging sync;
  - Channel creation;
  - archive rollover;
  - Story issue creation.
- **Fix:**
  - Reword the table header to "owner (sole writer unless listed)", or make the Leader the sole Board writer, with the PO posting a sync request.
  - Add owners: Leader for `moved-up` and expired defaults; runner for the clock events it appends; Leader for `sync-main`; the scripts for rollover; PO via `github-sync` for Story issues.

### M6 — The App Validator's "does not change product code" (FR-7) is not enforced
- **Problem:** both Lab Agents share `.worktrees/story-<id>/` (AD-8), and no rule limits what the App Validator may write there.
- **Fix:** a hook denies `Write`, `Edit` and mutating `Bash` in the story worktree for `FACTORY_ROLE=app-validator`, except for a scratch dir (for example `.worktrees/story-<id>/.validator/`, gitignored).

### M7 — ADs are tagged [ADOPTED] while their enforceability research is open
- AD-2 (R2, R32), AD-6's post-review commit (R22, R23), AD-9 (R36: does `--settings` merge with project settings in the story worktree, or override them?) and AD-10 (R3, R12) all claim enforcement that has not been shown.
- **Fix:** add `Depends on: R#` to each AD, give a one-line fallback, and make the R18 smoke-test list cover them.

### M8 — Display names as machine-wide `SendMessage` addresses
- Two problems with using display names:
  - **Collisions:** two product repos running Factories on one Mac both have "Nahida". tmux session names would collide too.
  - **Format and restarts:** names with spaces or unicode ("Shikanoin Heizou") must work as addresses, and switching the Term Set mid-run renames every session.
- **Fix:**
  - Namespace the names: `--name "<display> · <repo>"`, or address by `<repo>/<fixed id>` with the display name only in the UI.
  - Fix the tmux session name `factory-<repo>`.
  - State that changing the Term Set takes effect at the next restart.

### M9 — GitHub conventions are incomplete
- These are not defined:
  - how the Factory recognizes User feedback issues (FR-14): a label? any User issue without the Factory marker?;
  - the link between a Story issue and its Story id;
  - labels for Plan, Proposal and Blueprint Change PRs, and for PR Grade results;
  - where Readiness Grade history is recorded (FR-32 needs "which merge lowered it, which fix restored it").
- **Fix:**
  - Labels: `factory:feedback`, `factory:story`, `factory:plan`, `factory:proposal`, `factory:blueprint`, `grade:gold|silver|bronze`.
  - The Story issue title starts with `[<story id>]`.
  - Readiness history goes in `.factory/grades/readiness.jsonl`.

### M10 — PRD deviations are not recorded in the spine
- Two choices differ from the PRD:
  - Term Sets live in `.factory-runtime/term-sets/`, while PRD FR-37 says they are "a file in `.factory/`".
  - The Leader owns Board sync, while PRD FR-6 says the PO calls `github-sync`.

  Both appear only in `.memlog.md`, so builders reading the PRD will diverge.
- **Fix:** add a short "PRD deviations" line to the frontmatter or the AD, or update the PRD before the epics are written.

### M11 — Diagram claims do not match the rules
- The Invariants diagram says "Arrows are the only allowed dependencies", but the spine's own rules need flows that have no arrow:
  - Actors reading GitHub (comments, issues) and the Staging worktree (Ticket Tree, Blueprint);
  - Hooks reading `contacts.json`;
  - Actors opening Blueprint Change and Proposal PRs to `main`;
  - the Leader writing control records for the runner.
- In the Structural Seed, `WS`, `WT` and `FS` connect to nothing (`FS` only pushes), and the `---` links between Roles carry no meaning.
- **Fix:**
  - Add arrows: Actors→GH (read, comment), Actors→Staging (read and write via worktrees), Hooks→BB (read contacts), Actors→Main (PR only, User merges), Actors→BB control→Runner.
  - In the seed, connect each tmux group to its worktree (Leader/PO/Architect/Supervisor/Admin→`WS`, Lab→`WT`) and the scripts to `FS`, or drop the floating nodes.

### M12 — No crash-recovery invariant for "no Story lost or done twice" (FR-2)
- AD-1 restarts with `--resume`, but nothing fixes:
  - which record is truth on recovery (`runs/` or GitHub PR state);
  - how a half-done step is detected and re-run idempotently (R11).

  The runner and the Leader will each implement their own reconcile.
- **Fix:** add a rule. On restart, the Leader reconciles each `runs/<id>` against GitHub (PR exists? merged?) and the branch HEAD, using one script `factory run reconcile`. GitHub merge state wins. Each `runs/` transition records the step and the commit or PR it produced.

---

## Low

### L1 — Capability map misses NFR-1, NFR-5, NFR-6 and install
- **Problem:** these are listed in `binds` but have no map row. NFR-1 traceability is partly covered by trailers and markers.
- **Fix:** add the rows: NFR-1 → Conventions (trailers, markers, refs); NFR-5 → Supervisor skill; NFR-6 → all Role skills (understood-before-acting entries); install → AD-14.

### L2 — Stack has unversioned entries and no Python dependency lock
- **Problem:** iTerm2 and `gh` are listed as "current". No Python dependency lock is named for the runner.
- **Fix:** give minimum versions and `.factory-runtime/uv.lock`.

### L3 — Commit trailers are unenforced
- **Problem:** `bmad-build-auto` commits on its own, so the trailers may be missing.
- **Fix:** install a `commit-msg` hook (via `core.hooksPath` in Factory worktrees) that appends `Factory-Agent` and `Factory-Role` from the environment.

### L4 — PR comment prefix uses the display name only
- **Problem:** display names change with the Term Set, so the prefix is not a stable record.
- **Fix:** add the hidden fixed-id marker from C2 alongside the prefix.

### L5 — FR-9 "Supervisor model ≠ Dev Agent model" is not checked
- **Fix:** the runner refuses to start if `profiles/supervisor.json.model == profiles/dev.json.model`.

### L6 — AD-5 says "append atomically", but JSON documents are rewritten
- **Problem:** `contacts.json` and `budget.json` are rewritten, not appended. The runner's commit could also catch a half-written file.
- **Fix:** whole-file records are written to a temp file and then renamed, under the lock. The runner takes the same lock before `git add`.

### L7 — Lab name history is lost
- **Problem:** FR-37 forbids name reuse within a project and wants the names history kept. Rewriting `contacts.json` keeps old names only in git history.
- **Fix:** add an append-only `.factory/lab-names.jsonl` (`lab_id`, `epic`, names, `time`).

### L8 — Archive rollover has no threshold or naming rule
- **Problem:** readers such as the Administrator cannot find rolled files.
- **Fix:** roll over at 1 MB (or your choice) into `archive/<original path>.<n>`, and keep a pointer line in the live file.

### L9 — Factory worktrees nest inside the User's checkout and share its `.git`
- **Problem:** AD-8 says the User's checkout is never used, yet the worktrees sit inside it. `git fetch` and branch creation affect the User's refs.
- **Fix:** state the gitignore entries, or place the worktrees beside the repo (`../<repo>.factory/`).

### L10 — Deferred "CI provider" leaves PR Grade's "CI green" undefined
- **Fix:** CI green means all required checks on the PR pass, per `gh pr checks --required`, whatever the provider.
