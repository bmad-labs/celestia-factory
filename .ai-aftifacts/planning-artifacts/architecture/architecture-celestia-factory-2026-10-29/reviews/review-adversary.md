---
review: adversary
target: ../ARCHITECTURE-SPINE.md
context: ../../../prds/prd-celestia-factory-2026-10-29/prd.md (+ addendum.md)
date: '2026-10-29'
lens: 'Two units built by different agents, each obeying every AD to the letter, that still build incompatibly'
---

# Adversarial Review — Architecture Spine, Celestia Factory

## Verdict

**Not yet a safe build substrate.** The paradigm (supervised actors on a shared blackboard) is sound, but the spine names owners and places without naming *mechanisms of trust, identity of approval, keys for idempotency, and units of concurrency*. Two independently built units can each obey AD-1..AD-13 literally and still: let a Dev Agent spoof the App Validator, let five sessions share one checkout whose branch any of them can switch, make every User approval forgeable, double-create PRs and Escalations after a crash, and have the Leader's `done` commit invalidate the very review it follows. 29 holes found: 5 Critical, 10 High, 10 Medium, 4 Low.

## Ranking

| # | Sev | Hole (pair) | ADs involved |
|---|-----|-------------|--------------|
| H1 | Critical | Scripts trust env identity vs Dev Agent's own Bash env | AD-2, AD-5, AD-10 |
| H2 | Critical | All Agents and the User share one GitHub account: Supervisor approval, User approval and Decision Records are unforgeable only by convention | AD-6, AD-7, AD-11, conventions |
| H3 | Critical | Five Roles share `.worktrees/staging/`; PO / Architect / Administrator must switch branches there; `--settings` and hooks are loaded from that same mutable checkout | AD-8, AD-9 |
| H4 | Critical | Holdout hook matches *names*; Dev Agent scripts, `git show`, globbing, Lab Wiki, Validator messages and result text all carry holdout content around it | AD-10, AD-11, FR-36 |
| H5 | Critical | Leader's `done` commit vs "only the reviewed version merges" vs "done only after merge"; plus Leader cannot check out a branch already checked out in the Lab worktree | AD-6, AD-7, AD-8, FR-12, FR-30 |
| H6 | High | Always-on Lab session (fixed cwd) vs worktree per Story | AD-1, AD-8 |
| H7 | High | Plan PR edits `epics.md` under `planning-artifacts/` which the spine marks Protected → write-blocked and Bronze | AD-6, AD-9, Structural Seed |
| H8 | High | Crash/resume re-executes external side effects (PR create, issue create, merge, Escalation) | AD-1, AD-5, FR-2 |
| H9 | High | `.factory/runs/` single owner (Leader) vs facts only the Lab knows (`building`→`validating`) | AD-11, Conventions |
| H10 | High | Progress Board has two writers (Leader + PO) and is driven by a token-spending skill the token-free runner is supposed to trigger | AD-11, FR-6, T12 |
| H11 | High | App Validator result and Supervisor approval are not bound to a commit SHA | AD-10, AD-11, FR-33 |
| H12 | High | Push/merge authority unowned: no AD says who pushes the Story branch, opens the PR, presses merge, or what refs each id may push | AD-5, AD-7, AD-11 |
| H13 | High | PO in-Epic Plan PR rewrites a Story spec that a Lab is building | AD-6, AD-11 |
| H14 | High | Lab `general` and Factory `general` both map to `.factory/channels/general.jsonl`; "matching Channel" rule undefined | AD-3, Conventions |
| H15 | High | Merge serialization: two Gold PRs graded against the same staging HEAD | AD-7, FR-12, FR-33 |
| H16 | Medium | Help Request status in an append-only file; runner "moves up" vs helper "answers" race | AD-5, AD-12, Conventions |
| H17 | Medium | SendMessage hook records before delivery; resumed session has no inbox cursor | AD-1, AD-3 |
| H18 | Medium | Help Request structure vs free-text SendMessage: double record or unstructured record | AD-3, Conventions |
| H19 | Medium | Lab rename (contacts.json, Leader) vs session display name (`--name`, runner) | AD-1, AD-3, AD-11 |
| H20 | Medium | Lab fixed id reused across Epic incarnations; Lab Wiki and Diary keying ambiguous | AD-2, AD-11, FR-22, FR-37 |
| H21 | Medium | Epic-boundary restart: who triggers, who waits, what happens to clocks while Leader is down | AD-1, AD-12, FR-35 |
| H22 | Medium | Budget 90 % / pause gates are prompt-enforced in the Leader, not in the claim path; "loop step" undefined | AD-13, FR-2 |
| H23 | Medium | Readiness / PR Grade need "every Holdout passed" but the Leader-run grade script cannot see the holdout set | AD-10, AD-11, FR-32 |
| H24 | Medium | Review thread "agreed" state and Review Cycle count have two writers | AD-11, FR-10, FR-11 |
| H25 | Medium | Skill / hook version skew after a Proposal merges: Leader on new protocol, Lab on old | AD-7, AD-9 |
| H26 | Low | `FACTORY_ROLE` vocabulary not enumerated (`app-validator` vs `validator` vs `lab-n-validator`) | AD-2, AD-10, Conventions |
| H27 | Low | Escalation owner and uniqueness unset (Leader, Supervisor, Administrator may all raise the same one) | AD-11, FR-16, FR-17 |
| H28 | Low | "Append atomically" vs files that must be rewritten (`contacts.json`, `budget.json`, channel header `members`) | AD-4, AD-5 |
| H29 | Low | Runner commit reads files mid-append; budget misses subagent transcripts and day boundary is undefined | AD-5, AD-13 |

---

## Critical

### H1 — Script identity is spoofable from the Agent's own shell

**Pair:** `factory-*` channel/result scripts (built by agent A) vs Dev Agent's `bmad-build-auto` Bash usage (agent B).

**Both obey the ADs:** AD-2 says "every hook and script identifies the actor from `FACTORY_AGENT_ID` / `FACTORY_ROLE`". The hook process inherits the env from the `claude` process the runner started, so the hook is trustworthy. A *script* is launched by the Agent through `Bash`, and the Agent controls that subprocess env: `FACTORY_ROLE=app-validator FACTORY_AGENT_ID=lab-1-validator uv run .factory-runtime/scripts/holdout-result.py --pass all`. Script obeys AD-2 literally; Dev Agent never wrote `.factory/` directly (AD-5 satisfied); Gold PR follows with forged holdout passes. Same trick reads holdouts if any script serves content by role, or posts in a private Channel as another member.

**Proposed AD (tighten AD-2):** Scripts never read identity from their own environment; they resolve the caller by walking parent PIDs to a `claude` process recorded in the runner's session registry (or by a one-time nonce the `PreToolUse` hook writes for that exact tool call), and the hook denies any `Bash` command that sets or unsets `FACTORY_*` variables.

### H2 — One GitHub identity for everyone makes approvals unprovable

**Pair:** Supervisor skill (approves a PR) vs grade script (reads "Supervisor approved, no open findings") vs User (Silver approval, Decision Records).

**Both obey the ADs:** v1 uses the User's token for all Roles (T11, bot account deferred). GitHub forbids approving your own PR, so the Supervisor's approval cannot be a GitHub review; one builder records it as a comment `**[Neuvillette · Supervisor]** Approved`, another reads PR review state, and they never agree. Worse, FR-18 says only a Decision Record *written by the User* counts — but any Agent can post a comment without the `**[name · Role]**` prefix through `gh`, and it is byte-identical to a User comment (same author). Split approval (FR-5), Silver approval (FR-33) and Escalation answers (FR-17) are all forgeable by a confused or prompt-injected Agent, and no hook in the spine stops it.

**Proposed AD (new):** All Agent writes to GitHub go through one `factory-gh` script that stamps an HMAC marker (key held by the runner, not in any Agent env) into every comment, review body, label event and issue; a `PreToolUse` hook denies raw `gh`, `git push` to non-allowed refs, and `curl`/HTTP to `api.github.com`; a Decision Record is a User-authored artifact *without* a valid marker, and approvals by Agents live in `.factory/reviews/` records, never in GitHub review state.

### H3 — Shared staging checkout is both five Agents' cwd and the guard source

**Pair:** PO skill (creates a Plan PR branch) / Administrator skill (creates a Proposal branch from `main`) vs Supervisor skill (reads the Blueprint) and every session's `--settings`.

**Both obey the ADs:** AD-8 makes `.worktrees/staging/` the working directory for PO, Architect, Leader, Supervisor and Administrator. To open a Plan PR the PO must `git switch -c plan/...` somewhere; the only checkout it owns is the shared one. The Administrator must branch from `main` for a Proposal — again in the shared checkout. The moment either switches, the Supervisor reviews against an unmerged plan, the Leader's merge-from-main (AD-7) lands on the wrong branch, and — because AD-9 points every session's `--settings` (and hook scripts) at the staging copy — an unmerged Proposal that edits `.factory-runtime/hooks/` becomes the live guard for every session, including Labs. The Protected-paths hook does not fire: the Administrator is *allowed* to edit Protected files on a Proposal branch.

**Proposed AD (replace AD-8 / AD-9 locations):** Each authoring Role (PO, Architect, Administrator) gets its own worktree for its PR branches; `.worktrees/staging/` is read-only and always on `staging` HEAD, updated only by the runner; settings, hooks and scripts are loaded from a runner-owned, read-only install directory (e.g. `.factory-runtime-live/<version>/`) that the runner refreshes only after a merge to `main`, referenced by absolute path, and every hook command in the settings file is an absolute path into it.

### H4 — Holdout secrecy by name-matching leaks through five side doors

**Pair:** holdout hook (agent A) vs Dev Agent / App Validator / Lab Wiki / Supervisor comments (agents B..E).

**Both obey the ADs:** AD-10 denies tool calls "that name" the holdouts path. All of these comply and still leak:

1. Dev Agent writes `scripts/print_docs.py` that globs `**/*.md` and runs it — the command never names the path.
2. `git show staging:.ai-aftifacts/planning-artifacts/hold*` or `git log -p` — path split or not named.
3. Holdouts exist on disk in every story worktree (they are on staging, story branches start from staging).
4. App Validator's FR-36 final save writes its Lab Wiki (shared with the Dev Agent) and Diary; its `SendMessage` to the Dev Agent says *what* failed ("checkout with an expired card returns 500").
5. Supervisor comments must "cite the failed Holdout Scenario result" (FR-9) on the PR, which the Dev Agent reads; the result text in `.factory/` is readable by all.

**Proposed AD (tighten AD-10):** Holdouts are not present in any checkout or reachable ref outside an App-Validator-only location (stored encrypted, or on a ref fetched only into a validator directory, with OS-level read denial as R3/R36 confirm); a holdout result is exactly `{scenario_id, sha, pass|fail}` with a public manifest of ids; the Validator may tell anyone only the id and pass/fail, and a hook blocks Validator writes to Lab Wiki, Channels and PR text that overlap holdout content.

### H5 — The Leader's `done` commit fights review, merge and git itself

**Pair:** Leader skill (adds the final `status: done` commit) vs grade script / GitHub branch rules (FR-12 "only the reviewed version merges") vs `bmad-build-auto` in the Lab worktree.

**Both obey the ADs:** AD-6 says the Leader adds `done` *after* approval and PR Grade, *in the PR*. The PRD (FR-30) and addendum §M say the Leader sets `done` *after merge* to staging. Builder A follows AD-6: the new commit changes the PR head; any review-dismiss or required-up-to-date rule re-opens review, and a grade script that checks "head == graded SHA" now says Bronze — a Review Cycle forever. Builder B follows the addendum: `done` after merge must itself be a PR (AD-6: Ticket Tree changes only by PR), which needs review and grading, whose own status... Separately, the Leader's cwd is staging and `story/<id>` is already checked out in `.worktrees/story-<id>/`; git refuses a second checkout, so the Leader writes in the Lab's working copy (violating FR-7's one-writer rule) while the Lab may still be pushing.

**Proposed AD (replace AD-6 bullet 1):** The grade script grades SHA X and records it; the Leader then pushes exactly one commit Y whose diff vs X is the single `status:` line of that Story's spec, using the remote API (never a local checkout), only after the run is in `grading` and the Lab has released the branch; the merge uses `--match-head-commit Y`, and the grade script accepts Y iff `diff(X,Y)` is exactly that line. Remove the "after merge" wording from FR-30 / addendum §M.

---

## High

### H6 — Always-on Lab session vs a worktree per Story

**Pair:** runner (AD-1: Lab session stays on "Story after Story") vs worktree manager (AD-8: `.worktrees/story-<id>/` is "the working directory for one Lab").

A Claude Code session's cwd, project settings and skills are fixed at start. Builder A keeps the session and `cd`s into each new story worktree (relative paths, project `.claude/` settings, and `bmad-build-auto` paths now disagree with the session root; R35). Builder B restarts the Lab per Story (contradicts AD-1). Both are "compliant".

**Proposed AD:** Either one worktree per Lab slot (`.worktrees/lab-<n>/`) that the runner resets to a fresh `story/<id>-<slug>` branch between Stories, or the runner restarts Lab sessions per Story — pick one; and name who creates and removes story worktrees (runner, on Leader's claim/close record).

### H7 — Plan PR files are Protected by the spine's own Structural Seed

**Pair:** PO skill (writes `epics.md` in a Plan PR to staging) vs Protected-paths hook + grade script (AD-9).

The Structural Seed marks `.ai-aftifacts/planning-artifacts/` (which holds `epics.md`) Protected. AD-9: the hook blocks writes to Protected paths, and any PR touching them is Bronze unless it targets `main`. So the PO cannot write `epics.md`; if it could, the Plan PR is Bronze and never merges. A builder who exempts the PO has broken AD-9; one who doesn't has broken AD-6.

**Proposed AD:** Define Protected paths as an explicit list in one file (`.factory-runtime/protected.txt`) that excludes `epics.md` and `.ai-aftifacts/specs/**`; Plan PRs are a named PR kind with their own gate (Supervisor review + Decision Record when FR-5 applies), not graded by the Story PR Grade rules.

### H8 — Crash/resume double-processes external side effects

**Pair:** runner (`--resume <id>` after a crash) vs any skill that calls GitHub (Lab opens PR, Leader merges, Leader/Supervisor raise Escalations, PO creates issues).

A session dies after `gh pr create` succeeds but before it records the PR; on resume it reasons "PR not opened yet" and opens a second one. Same for Escalation issues (the User is notified twice — SM-1), board issues, and merges. Every unit obeys every AD; FR-2 ("no Story done twice") fails.

**Proposed AD (new):** Every external side effect goes through a script that is idempotent on a deterministic key (`story:<id>:pr`, `esc:<subject>`, `issue:story:<id>`) embedded as a marker in the GitHub object and recorded in `.factory/`; the script looks up by key before it creates, so re-running any step after a crash is a no-op.

### H9 — Live run state has one owner who doesn't know the facts

**Pair:** Leader skill (sole writer of `.factory/runs/`, AD-11) vs Lab skills (only they know `building` → `validating` → done-validating).

Builder A has the Lab tell the Leader by message and the Leader writes the state (lag, lost on Leader restart, extra tokens). Builder B lets the Lab append its own state (violates AD-11). The `reviewing`/`grading` states similarly belong to the Supervisor and the grade script.

**Proposed AD (replace the runs row in AD-11):** `.factory/runs/<story-id>.jsonl` is an append-only event log; each event type has exactly one writer (Leader: `claimed`, `released`, `cycle-start`, `done`; Dev: `building`, `built`, `blocked`; Validator: `validated`; Supervisor: `reviewed`; grade script: `graded`), and the live state is the fold of the log.

### H10 — Board sync has two writers and an impossible trigger

**Pair:** PO's `github-sync` custom prompt (after each merged Plan PR) vs Leader's sync (every status change) vs runner (FR-6/T12 "once per runner loop").

AD-11's single-owner row names two owners. The PO's sync reads status from staging, which is stale for in-flight Stories (their status lives on unmerged story branches and in `runs/`), so it overwrites the Leader's live statuses. Both may find "no issue yet" for a new Story and both create one. And the runner "spends no tokens", yet `github-sync` is an LLM skill.

**Proposed AD:** One deterministic `board-sync` script (no LLM) is the only writer of the Progress Board and Story issues; it reads staging spec files plus `runs/` folds, keys issues by Story id (H8), and is run by the runner each loop; the PO and Leader may only request a sync.

### H11 — Validation and approval are not bound to a SHA

**Pair:** App Validator skill (writes "pass") vs Dev Agent (keeps committing in the same worktree while validation runs, or after a Supervisor thread) vs grade script.

Validator runs at SHA A, Dev pushes B to answer a comment, Supervisor approves B, grade script sees "validator passed" and "approved" → Gold for code nobody validated. The Validator also runs the app from a working tree the Dev Agent is editing.

**Proposed AD (new):** Every validation result, review verdict and CI status consumed by the grade script carries the commit SHA it judged; Gold requires all of them to equal the graded SHA, and the Validator runs against a clean checkout of that SHA, not the Dev Agent's working tree.

### H12 — Push, PR-open and merge authority are unowned

**Pair:** `bmad-build-auto` ("commits, never pushes" — addendum §M) vs Dev Agent skill vs Leader skill vs grade script.

Nobody is named to push the story branch, open the PR, or press merge for a Gold PR. Nothing stops `git push origin HEAD:staging` from any session (User token, likely admin, so branch protection without enforce-admins does not hold). Two builders each assume the other one pushes, or both do.

**Proposed AD (new):** A ref-permission table per fixed id (Dev: `story/<own-id>-*`; PO: `plan/*`, `blueprint/*`; Architect: `blueprint/*`; Administrator: `proposal/*`; Leader: nothing but the H5 done commit; nobody: `staging`, `main`, `factory/state`), enforced by the hook and a git `pre-push` hook from the live install, plus GitHub rulesets with admin enforcement; the Dev Agent skill pushes and opens the PR, and only the grade script merges.

### H13 — Plan PR rewrites a Story that is being built

**Pair:** PO skill (in-Epic Plan PR, auto-merges after Supervisor review) vs Lab building that Story from an older spec.

Both obey AD-6. The Plan PR changes acceptance criteria in `stories/<id>-<slug>.md`; the Story PR also edits that file (status, Dev understanding per FR-8, BMAD task checkboxes) → merge conflict, or the Supervisor reviews the Story PR against the *new* criteria the Lab never saw.

**Proposed AD:** A Plan PR may not touch the spec of a Story whose run is not terminal; changing an in-flight Story requires the Leader to release the run first; the Supervisor reviews a Story PR against the spec at that PR's merge base.

### H14 — Channel name collisions and an undefined routing rule

**Pair:** SendMessage hook ("appends to the matching Channel file") vs channel scripts vs Help-ladder skill.

FR-34 has a Lab `general` Channel per Lab and a Factory `general` Channel; the convention path is `.factory/channels/<name>.jsonl` → all of them are `general.jsonl`. The hook builder maps (from, to) to a channel one way, the skill builder posts another way; history is split or merged across Labs.

**Proposed AD:** Channel names are namespaced (`factory.general`, `lab-<n>.general`, `dm.<idA>.<idB>` with ids sorted) and the hook picks the channel by a fixed rule: explicit `channel` field in the message, else the `dm.*` of the pair; no other mapping is allowed.

### H15 — Concurrent merges of two Gold PRs

**Pair:** Lab 1's Story PR vs Lab 2's Story PR, both graded Gold against staging HEAD S.

Both merge. The merged result S+1+2 was never built, validated or reviewed; FR-12's "only the reviewed version merges" fails. If a builder instead requires "branch up to date", the update merge is "a later change" and re-triggers review — each merge forces a Review Cycle on every other open PR.

**Proposed AD:** Merges to staging are serialized through one queue owned by the grade script; a PR must be up to date with staging HEAD; "reviewed version" means the PR's patch (patch-id vs merge base), so a conflict-free update keeps the Supervisor verdict but requires fresh CI and validation at the new SHA (H11).

---

## Medium

### H16 — Help Request status in an append-only file

Runner "moves up" at 5:00 (AD-12) while the helper answers at 4:59; both append; the Leader receives a moved-up request that is already answered. Nobody is the owner of Help Request status in AD-11.
**Proposed AD:** Help Request status is a fold of appended events; `moved-up` is written only by the runner through a script that does compare-and-set on the last event id under the file lock; `answered` after `moved-up` closes it everywhere.

### H17 — Message recorded but not delivered; no inbox cursor after resume

The `PreToolUse` hook appends before delivery; if the recipient session is dead, the record says "sent", the ladder clock runs, and `--resume` never re-delivers. A resumed session may also re-act on messages it already handled.
**Proposed AD:** The Channel file is the mailbox of record; each Agent has a read cursor in `.factory/agents/<id>/cursor`, advanced only by an `ack` script; on start or resume, a session processes Channel lines after its cursor, exactly once.

### H18 — Help Request fields vs free-text SendMessage

The hook can only record free text; the convention needs `blocked/tried/looked/options/recommendation/status`. Builder A parses text (brittle), builder B adds a script call (two records for one request).
**Proposed AD:** A Help Request is created only by `factory help open` (structured, returns an id); the message that announces it carries `refs: [help:<id>]`, and the hook rejects `topic: help` messages without a valid id.

### H19 — Rename in contacts.json vs `--name` at session start

The Leader renames a Lab in `contacts.json`; the running session still has the old `--name`; SendMessage to the new name fails or goes nowhere.
**Proposed AD:** The Leader owns only a Lab roster record (slot → names); the runner derives `contacts.json` from the roster and the Term Set, and applies a rename only by restarting the affected sessions at a run boundary.

### H20 — Lab fixed id across Epic incarnations

FR-37 recreates Labs with new names each Epic but AD-2 ids are `lab-<n>-*`. Is `wikis/<lab-id>/` the slot's Wiki (FR-22 "A Lab keeps its Wiki") or the incarnation's? Is the Diary of `lab-1-dev` one Agent or seven?
**Proposed AD:** `lab-<n>` is a slot; each incarnation is `lab-<n>@<epic-id>`, recorded in the roster; Diaries and Agent Memory key by incarnation, the Lab Wiki keys by slot.

### H21 — Epic-boundary restart protocol

Who decides the Epic is over (Leader), who restarts (runner), what signals the Supervisor, what happens to 5-minute clocks targeting a Leader that is down? Builders invent different signals.
**Proposed AD:** An Agent asks for its own restart only by a `restart-requested` record written after its final save (FR-36); the Leader writes `epic-closed`; the runner restarts Leader and Supervisor, freezes ladder clocks and Story claims until both new sessions write `ready`, and never restarts a session without that record except after a crash.

### H22 — Budget and pause gates are prompt-only

AD-13 has the Leader *read* `budget.json`; nothing stops a claim at 91 %. "Finish the current step" has no definition, so Labs and Leader disagree on when to stop.
**Proposed AD:** The `claim` script refuses when budget ≥ 90 % or the Factory is paused; a "loop step" is one run-state transition (H9), and every transition goes through a `gate` script that blocks the next transition when budget ≥ 100 % or paused.

### H23 — Grade scripts can't see the holdout set they must count

"App Validator passed every Holdout Scenario" (FR-33, FR-32 Gold) needs the full list; the Leader running the grade script is denied the holdouts path, so it trusts the Validator's own count. Also no Agent is scheduled to run holdouts on staging for the Readiness Grade.
**Proposed AD:** A public holdout manifest (ids + content hash, written by the User) is readable by all; grade scripts compare results against the manifest per SHA; the runner schedules an App Validator run on staging HEAD after each merge for the Readiness Grade.

### H24 — Thread agreement and Review Cycle counting

Anyone with the token can "resolve" a GitHub thread, so the Leader can close a Supervisor finding. Supervisor send-back and Bronze grade both count as a cycle (FR-11, FR-33): two counters, double counting when Bronze follows send-back.
**Proposed AD:** Only the Supervisor marks a finding resolved, in `.factory/reviews/<pr>.jsonl`; the grade script reads that, not GitHub's resolved flag; the Review Cycle count is the number of `cycle-start` events in the run log, written only by the Leader.

### H25 — Protocol version skew after a Proposal merges

A merged Proposal changes the Channel schema and the Leader skill; merge-from-main updates staging; the Leader restarts with the new skill while a Lab on an older story branch keeps the old skill and schema.
**Proposed AD:** Every `.factory/` record carries `schema: <runtime VERSION>`; after a runtime change lands, the runner drains to run boundaries and restarts all sessions on the new version together; scripts reject records from an older schema.

---

## Low

### H26 — Role vocabulary not enumerated
AD-10 checks `FACTORY_ROLE=app-validator`; AD-2 lists ids, not role values; profiles use `<role>.json`. A runner builder writing `validator` locks the Validator out (or a lax hook lets `*validator*` pass).
**Proposed AD:** Enumerate `FACTORY_ROLE` ∈ {`po`, `architect`, `leader`, `supervisor`, `administrator`, `dev`, `app-validator`}; profiles, hooks and scripts use exactly these strings, and an unknown role fails closed.

### H27 — Escalation owner and uniqueness
Leader and Supervisor both escalate the same FR-10 deadlock; User gets two issues.
**Proposed AD:** Escalations are created only by `factory escalate` keyed by subject (`story:<id>:<kind>`), at most one open per key; the creator becomes its owner and the only Agent that applies the default after the deadline.

### H28 — "Append atomically" vs rewritten files
`contacts.json`, `budget.json`, channel header `members` must be rewritten, yet AD-4/AD-5 and the append-only guard say append only.
**Proposed AD:** Classify every `.factory/` file as either append-only log (`*.jsonl`) or a snapshot written by atomic replace (temp + rename) by its single owner; channel membership changes are appended `member-added` events, not header edits.

### H29 — Committer vs mid-write files; budget edges
The runner's `git add` can capture a half-written line unless it takes the same lock; usage from subagent transcripts and resumed sessions with new ids is easy to miss; "daily" has no timezone.
**Proposed AD:** The runner commits only while holding the same `.factory/` lock the scripts use; budget sums all transcripts (including subagents) per fixed id, and the budget day resets at a configured local time stored in settings.

---

## Cross-cutting observation

Most holes share one root: the spine assigns *owners* but trusts *conventions* (env vars, comment prefixes, path names, prompt instructions) to enforce them. The three structural fixes that close the most holes are: (1) identity by process lineage, not env (H1, H26); (2) every side effect and every gate behind an idempotent, deterministic script (H2, H8, H10, H12, H22, H27); (3) every judgment bound to a commit SHA and every mutable record expressed as a single-writer-per-event-type log (H5, H9, H11, H15, H16, H24).
