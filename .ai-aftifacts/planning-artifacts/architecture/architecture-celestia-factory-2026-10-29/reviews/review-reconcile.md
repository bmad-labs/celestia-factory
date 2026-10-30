# Reconcile Review — ARCHITECTURE-SPINE.md vs inputs

- Spine: `ARCHITECTURE-SPINE.md` (draft, 2026-10-29), AD-1 … AD-13
- Authority on user decisions: `.memlog.md` (read to line 64)
- Inputs read in full: `prd.md`, `addendum.md`, `intent.md`, `confirm-tech.md`, `sources/factory-idea.md`; `research-backlog.md` read for context
- Reviewer: reconcile pass (read-only, report only — no rewrite proposals)

## Verdict

**Not ready to bind.** The spine's structure (actors, blackboard, runner, branches) holds, but 15 requirements are missing or contradicted. The worst: v1 uses one GitHub identity, which breaks approvals and notifications. AD-9's Protected-path write block conflicts with the PRs that must change Protected files. The guards NFR-2 asks for (`main`, secrets, outside the repo) are missing. AD-10 closes only file-path reads of holdouts. AD-3's "SendMessage only" conflicts with the PR-thread and multi-member Channel conversations that FR-10 and FR-19 require.

Counts: **15 holes (a)**, **17 fine for lower levels (b)**, **9 known deviations (c)** that need a PRD update, and 3 tensions inside the PRD itself.

---

## (a) Holes the spine must close

Ranked by impact.

### A1. One GitHub identity breaks Decision Records, approvals and notifications
- **Input:** PRD FR-18 (l.335: only a Decision Record written by the User counts; a relayed "yes" does not), UJ-2 (l.43: "TanNT gets a GitHub notification"), FR-17 (l.328), FR-33 (l.277: "The User approves (the PR merges)"), FR-5 (l.197), FR-14 (l.297); confirm-tech T11 (bot account is v2); backlog R9, R32.
- **Requires:** The Factory can tell the User's own writes from Agent writes. The User gets notified of Escalations and Release reports. The User approves Silver PRs.
- **Spine gap:** The only identity marker is the PR/issue comment prefix `**[<display name> · <Role>]**` (Conventions). Every Agent uses the User's GitHub account, so:
  - GitHub does not notify you about your own activity. An Escalation or Release issue that an Agent creates and assigns to the User does not notify the User, which breaks the Inbox model.
  - A PR author cannot approve their own PR. Agent-opened PRs are authored by the User's account, so neither the User (Silver, FR-33) nor the Supervisor can give a formal GitHub approval. The spine never says what signal counts as "approved".
  - Telling a Decision Record apart from an Agent write depends on a missing prefix. Any Agent can spoof that, which defeats FR-18. The same applies to spotting User-filed feedback issues (FR-14) and Escalation answers.
  - Runner model B (memlog l.40) adds a second way in: the User typing into a tmux pane. Nothing says whether pane input counts as a Decision Record or how it gets recorded (NFR-1).
- **Class:** (a). The spine must name what a Decision Record is, mechanically, and how Escalations reach the User, given one account.

### A2. AD-9's Protected-path block conflicts with the PRs that legitimately change Protected files, and the Protected list is incomplete
- **Input:** PRD §3 Protected Files (l.89), NFR-2 (l.450), FR-25 (l.387), FR-26 (l.394), FR-29 (l.137), glossary Holdout Scenario (l.72: PO may draft some); addendum K (l.96 `deferred-work.md` in the initiative folder).
- **Requires:** Protected Files are the Blueprint, Holdout Scenarios, User Priorities, Factory rules, Agent Profiles, Term Sets, skills, CI workflows, and Claude Code permission and hook settings. They change only through a PR the User merges, which means some Agent must be able to author those PRs.
- **Spine gap:**
  - The Structural Seed marks `.ai-aftifacts/planning-artifacts/` as Protected and puts `epics.md` there. AD-6 says the PO changes `epics.md` through Plan PRs to staging that auto-merge. AD-9 blocks every write to Protected paths and makes any PR that touches them Bronze unless it targets `main`. Plan PRs therefore cannot exist. This is a direct internal contradiction.
  - AD-9 blocks writes to Protected paths "in every worktree", so:
    - the Administrator cannot write a Proposal (skills, Profiles, rules);
    - the PO and Architect cannot write a Blueprint Change PR;
    - the PO cannot draft holdouts (AD-10 also denies that path to everyone but the App Validator);
    - nobody can write retrospectives or `deferred-work.md` if BMAD puts them under planning-artifacts.
  - The Protected list in the Seed covers `.claude/skills/factory-*`, `.factory-runtime/` and planning-artifacts only. It is missing:
    - **CI workflows** (`.github/workflows/`). A Dev Agent could edit CI to get green and earn Gold.
    - **`.claude/settings*.json` in the story worktree** (R36: the project settings load from cwd).
    - **User Priorities**, which the spine never mentions at all (also FR-28, glossary l.51).
    - **Non-factory skills** that Roles depend on: the BMAD skills (`bmad-build-auto`, …) and `.agents/skills/github-sync`, `to-wiki`, `manual-testing`.
  - There is a naming collision. The glossary Blueprint includes the "spec" (User-made, Protected). The spine's Ticket Tree `SPEC.md` is PO-written. It is not stated whether these are the same document.
- **Class:** (a).

### A3. NFR-2 guards are missing: `main`, secrets, and tools outside the repo
- **Input:** NFR-2 (l.450: "No Agent writes to `main` or to secrets … Tool permissions and hooks enforce this, not only instructions. Agents use the User's local tools only inside the project repo."); FR-12 (l.266); memlog l.22 ("enforced by permissions+hooks not only prompts").
- **Spine gap:** The Guards layer lists identity, contacts, Protected Files, holdouts and append-only. It has no guard for:
  - `git push` to `main`, `gh pr merge` on a PR whose base is `main`, or `gh api` merges. GitHub branch protection cannot tell Agents from the User (see A1), so a local guard is the only enforcement.
  - Reading or writing secrets (`.env`, keychain, `~/.config/gh`, tokens).
  - Tool use outside the product repo. The worktrees sit inside the User's checkout, and nothing stops `cd ../..`.
  
  "No actor writes `main`" appears only as prose under the Invariants diagram and in AD-7.
- **Class:** (a).

### A4. AD-10 closes only path-named reads; the main holdout leak paths stay open, and no App Validator runs on staging
- **Input:** FR-9 (l.250), FR-15 (l.306), glossary Holdout (l.72), FR-32 Gold tier (l.282: "all Holdout Scenarios passing"), SM-2 (l.430: App Validator runs every holdout of the Feature on the Staging Branch at Release testing), SM-8; confirm-tech T6; backlog R3, R12.
- **Requires:** The Dev Agent never sees holdout content. The Supervisor sees results only. Holdouts also run against staging.
- **Spine gap:**
  - AD-10 claims to prevent leaks "through any tool", but it filters only tool calls that name the path. Several leak paths remain:
    - The App Validator shares a Lab, a Lab Channel and SendMessage contacts with the Dev Agent.
    - The App Validator writes the Lab Wiki that the Dev Agent reads (FR-36 l.373).
    - Result detail flows from the App Validator to the Supervisor and on into the PR comments that the Dev Agent reads. FR-9 asks comments to cite the failed holdout result.
    
    Nothing limits what the App Validator may say or write in any of these.
  - The holdout files exist physically in every story worktree, because story branches start from staging. Commands such as `grep -r`, globbing scripts or test runners that never name the path bypass the matcher (R3 open, but AD-10 is tagged ADOPTED).
  - AD-8 gives App Validators only story worktrees. No App Validator exists in a Story-free context, so the Readiness Grade Gold check (holdouts on staging after every merge) and the SM-2 Release run have no owner or checkout.
- **Class:** (a).

### A5. AD-3's "SendMessage only" conflicts with PR-thread conversations and multi-member Channels
- **Input:** FR-10 (l.255: each Leader–Supervisor exchange is written in the thread of the comment it is about); FR-19 (l.339: decisions about a PR go in that PR; issues per Story, Escalation, User problem and lasting decision); FR-34 (l.316 Help Request posted in the Lab `general` Channel; l.322 PO and Architect use the Factory `general` Channel); glossary Channel (l.76: public means any Agent can join); FR-24 (interviews in a Factory Channel); IDEA l.35 and l.41 (Lab folder vs Factory folder of channels).
- **Spine gap:**
  - AD-3 says "Agents talk only with `SendMessage`". That forbids or ignores the PR-comment-thread dialogue that FR-10 mandates, and it gives no wake path. When the Leader replies in a PR thread, nothing tells the Supervisor.
  - The mapping from a point-to-point SendMessage to a multi-member Channel is undefined. AD-3 says the hook "appends to the matching Channel file", but it never says how the Channel is chosen or how a post to `general` with many members happens.
  - Two access lists exist side by side and the spine does not say which governs: `contacts.json`, owned by the Leader, and the Channel header's `members`/`visibility` with its join rule.
  - Channels are flat (`.factory/channels/<name>.jsonl`), so every Lab's `general` collides with the Factory `general`. The IDEA wants a Lab-scoped folder.
- **Class:** (a).

### A6. Supervisor review isolation inside a long session, and the "different model" rule, did not land
- **Input:** FR-9 (l.251: Supervisor uses a different model from the Dev Agent); FR-35 (l.235: inside one Epic session each review still sees only Blueprint, Story, diff, holdout results); §4.4 description (l.242: not the Lab's Diary); confirm-tech T8; memlog l.16 (ADOPTED T8 includes both).
- **Spine gap:** AD-1 makes the Supervisor an always-on, per-Epic session that is also on the SendMessage graph and can read `.factory/` (Diaries, Lab Channels, Lab Wikis). No AD or guard limits what the Supervisor reads during a review, and nothing makes each review fresh. The "different model" constraint was adopted in the memlog but appears in no AD, convention or Profile check.
- **Class:** (a). These are adopted constraints the spine dropped.

### A7. Dependencies and same-area serialization have no home in the v6 Ticket Tree
- **Input:** FR-4 (l.192: same-area Stories run one after another), FR-31 (l.148: respects build order **and dependencies**), FR-4 (l.190: dependency links); addendum M (l.134: v6 `stories.yaml` fields are `id`, `title`, `description`, `spec_checkpoint`, `done_checkpoint`, `invoke_dev_with`, with no dependency field); confirm-tech T7; memlog l.15.
- **Spine gap:** The spine adopts the v6 Ticket Tree as is. With one or two Labs running in parallel, the Leader must know which Stories can run at the same time. A plain ordered list cannot say that. No AD or convention records dependencies or "area", so the PO's ordering and the Leader's dispatch cannot agree.
- **Class:** (a).

### A8. A merged Proposal must "apply from the next Story", but always-on sessions never reload
- **Input:** UJ-4 (l.45: "the change applies from the next Story"); FR-25 (l.392: metric shown next day; every merged Proposal can be rolled back); FR-3 (Profiles).
- **Spine gap:**
  - AD-1 keeps sessions on until the Factory stops.
  - AD-7 and AD-9 sync `main` to staging after a merged Proposal, but nothing restarts or reloads the affected sessions. Model, effort, autocompact, `--settings` hooks and skills are all fixed at launch.
  - Skills load from the session cwd, so Labs read them from the story worktree, which can be stale relative to staging.
  
  The same gap applies to Term Set changes and Blueprint Change PRs, since the Architect and PO read the Blueprint mid-session.
- **Class:** (a).

### A9. AD-5's append-only, script-only blackboard does not fit the editable records it governs
- **Input:** FR-22 (l.361–365: Wiki index and topic pages, Curator dedupes and lints); addendum D (l.37–39); glossary Agent Memory (l.78); FR-37 (l.181: Leader records names); addendum B (`to-wiki` skill).
- **Spine gap:** AD-5 says Agents write `.factory/` only through scripts that "append atomically", and a hook blocks direct writes. AD-4 says nothing is deleted. But several records need rewrites or merges, not appends:
  - Wiki topic pages and `index.md`
  - Agent Memory
  - `contacts.json`, which the Leader rewrites
  - `budget.json`
  - `runs/` status
  
  The `to-wiki` skill writes files directly. The spine does not say which files are append-only and which are editable through which script, or what "never delete" means for a deduped Wiki page.
- **Class:** (a).

### A10. No runner–Agent handshake for the final save before a session ends
- **Input:** FR-36 (l.371–374: before any session ends — Epic restart, pause, end of Story run, end of daily run — the Agent saves; "a session does not end until its final save is written").
- **Spine gap:** The runner restarts Leader and Supervisor at Epic boundaries, stops Labs when they are destroyed, and stops everyone on pause and at 100 % budget (AD-1, AD-13). No AD says the runner waits for a saved marker in `.factory/` before it kills or restarts a session. Nothing names who detects the Epic boundary that triggers the FR-35 restart. Under always-on sessions, "end of a Story run" and "end of daily run" are no longer session ends, so the trigger points need redefining.
- **Class:** (a). The runner and the Role skills must agree on this contract.

### A11. The Help Request schema has no "working on it, needs N minutes" state, so the runner clock will move requests up wrongly
- **Input:** FR-34 (l.320: "If it needs more time, it replies within those 5 minutes that it is working on it, with the time it needs, and the request waits for it").
- **Spine gap:** Conventions give Help Request `status` as `open`, `answered`, `moved-up`, with no ETA field. AD-12 makes the runner compute ages from `.factory/` timestamps. A helper that legitimately asks for more time will still be moved up after 5 minutes. The seed also lists a `help/` folder while the convention records Help Requests in Channels, which gives two possible homes.
- **Class:** (a). This is a convention that the runner and the Agents must share.

### A12. User settings have no home and no protection; the budget start gate was dropped
- **Input:**
  - NFR-3 (l.451: budget is a setting with no default; "the Factory does not start until it is set"); memlog l.24 (ADOPTED)
  - FR-7 (l.215: max Labs, default 5)
  - FR-37 (active Term Set choice)
  - FR-5 and FR-33 ("always review" areas)
- **Spine gap:** The spine gives no location, owner or Protected status for the User settings file: budget amount, max Labs, active Term Set. If Agents can write it, they can raise their own budget. AD-13 covers 90 % and 100 % but drops "does not start until set" and the 90 % notice to the User. It also leaves the daily reset boundary undefined: "Time: ISO-8601 UTC everywhere" makes the "day" UTC, maybe not what the User expects.
- **Class:** (a).

### A13. Ownership gaps in AD-11
- **Input:** addendum K (l.93: `bmad-build-auto` "commits, never pushes"); FR-8 (Lab opens the PR); FR-12 and FR-33 (Gold merges automatically; Silver merges after User approval); FR-31 (l.150: the Factory runs the retrospective at Epic end); FR-30 (deferred work goes to the Leader); FR-32 (l.285: record which merge lowered the grade and which fix restored it); FR-13 (Release report); FR-17 (Escalation issue creation); FR-37 (l.180–181: name ledger).
- **Spine gap:** AD-11 claims one writer per record but leaves these unassigned:
  - who pushes the story branch and opens the Story PR;
  - who executes the Gold merge and the post-approval Silver merge;
  - who runs `bmad-retrospective`;
  - who writes `deferred-work.md`;
  - where the Readiness-drop record lives;
  - who keeps the ever-used name ledger. `contacts.json` holds only current names, but FR-37 needs a project-lifetime record to guarantee "no name reused".
- **Class:** (a). Each item is small, but each one is a record or action with no owner.

### A14. No checkout for PRs that target `main`
- **Input:** FR-25 (Proposals), FR-26 (Blueprint Change PRs); spine AD-7 (these PRs target `main`).
- **Spine gap:** AD-8 gives the PO, Architect and Administrator only `.worktrees/staging/`. A PR branch cut from staging and aimed at `main` drags in every unreleased staging commit. The spine names no `main`-based working copy for these authors.
- **Class:** (a).

### A15. PR Grade risk flags need inputs that scripts can read
- **Input:** FR-33 (l.272–278: always-review areas from the Blueprint, dependencies the Blueprint does not plan; "checks and risk flags are written as yes/no rules, so the same PR always gets the same grade"); FR-32 (l.283: scripts, not prompts).
- **Spine gap:** AD-11 says grade scripts are run by the Leader, but the spine gives no location or format for the always-review list or the planned-dependency list. Without them, the risk flags collapse into prompt judgments, which contradicts the yes/no rule.
- **Class:** (a). The format can go lower, but the location and owner must be fixed here.

---

## (b) Fine to leave to lower levels (skill or story detail)

| # | Input | Requirement | Note |
| --- | --- | --- | --- |
| B1 | FR-1 l.159–161 | Start check: intent, PRD, architecture and technical design exist; warn once if spec or holdouts are missing; below Silver, setup Stories come first | Factory skill logic. FR-1 also takes "a path to a Blueprint", while the spine hard-codes `.ai-aftifacts/planning-artifacts/`; confirm at story level. |
| B2 | FR-2 l.163–165 | Pause, resume, status in plain words | The control path from the User's Factory skill (in the User's checkout) to the runner is not drawn ("no actor talks to the runner except through `.factory/`"). Detail it in the runner design, unless the skill writes `.factory/` directly, which would make it a hole. |
| B3 | FR-3 l.171 | The Diary records which Agent Profile ran | Diary script field. |
| B4 | FR-8 l.219–223 | Dev Agent writes its understanding first; PR states what, decided and why; 3-loop cap then one replan then rescue; lighter loop never skips App Validator or Supervisor | Skill and runner detail. Loop and Review Cycle counters need a home in `.factory/runs/`. |
| B5 | FR-9 l.246–249 | Whole-PR review, one finding per inline comment, short verdict, every comment cites its source | Supervisor skill. |
| B6 | FR-10 l.257, FR-11 | 10-exchange cap; 5-cycle cap; Bronze counts as a cycle | Counters (skill or runs). |
| B7 | FR-13 l.294, FR-20 l.343–347, IDEA l.56 | Plain words, point first, quote code inline, no internal detail, PR starts with a summary | Tone rule shared by Leader, Supervisor, Administrator and PO. A shared message template convention could live in the spine, but skills can carry it. The IDEA's "no deep technical terms" was softened in the PRD to "technical terms are fine", which is consistent. |
| B8 | FR-15 l.305 | Receiver rejects a question without a "looked" record | Covered by the `looked` field; enforcement is in the skill. |
| B9 | FR-16 l.309–311 | Only Leader, Supervisor and Administrator raise Escalations | Contacts gate only agent-to-agent traffic. Nothing gates `gh issue create --assignee`. Acceptable at skill level unless A3's guard work covers it. |
| B10 | FR-17 l.330–332 | 24 h deadline, safe default, waiting Story pauses | Runner clock (AD-12) needs a `.factory/` mirror of each Escalation's deadline and safe flag. |
| B11 | FR-21, FR-22 l.366 | Diary layout; a lesson is promoted only with evidence | Skill and Curator rule. |
| B12 | FR-27 l.226 | Health check items (stuck Labs, stale claims, Blueprint-changed dependencies, failing staging) | Leader skill. Also covers polling GitHub for User-filed issues (FR-14) and Escalation answers, which the spine never mentions. |
| B13 | FR-31 l.149, addendum M l.137 | Honour `spec_checkpoint` (plan review) and `done_checkpoint` | Nobody is named as the reviewer at `spec_checkpoint`. If it is the User, it is an interruption missing from SM-1's definition; decide in the Leader skill. |
| B14 | NFR-1 l.449 | Trace from Story to the Channel, PR or issue to the Blueprint section | Channel entries have no `story` key, only `refs`. Probably fine as a `refs` convention. |
| B15 | addendum C l.33 | Each Channel has an owner who closes or summarizes it (stale-status failure) | T3's answer did not address it; the Channel header has no `owner`. |
| B16 | addendum D l.37, l.40 | Wiki schema file owned by the User (so Protected?); Administrator lints all Wikis, while FR-22 says each Curator lints | Curator skill detail. Fix the schema file's Protected status when A2 is closed. |
| B17 | SM-6 l.436, AD-13 | Tokens per merged PR per Role | Metering is per session, but a Lab session spans many Stories. Splitting usage per Story is runner or metrics detail. |

Other minor notes:
- FR-23, Administrator "runs once a day": under always-on it is a daily trigger inside a live session. Fine if AD-12's clock covers it, and it does.
- FR-37, "never use the fixed Role names" for Labs: naming-prompt detail.
- A display name set with `--name` cannot change without a restart. AD-3's "rename" therefore means recreating the Lab, which is consistent with FR-37's new Labs at each Epic.

---

## (c) Known deviations recorded in the memlog (need a PRD update, not a spine fix)

| # | PRD / input says | Spine and memlog decided | Memlog |
| --- | --- | --- | --- |
| C1 | FR-6 l.203: the PO Agent calls `github-sync` | Leader owns board sync; PO syncs once after each merged Plan PR | l.57 |
| C2 | FR-37 l.176: the Term Set file lives in `.factory/` | Term Sets (and Profiles) live in `.factory-runtime/` on `main` | l.63 |
| C3 | FR-12 l.265: "Only the reviewed version merges; any later change needs a new review" | The Leader adds one status-only `done` commit after approval and PR Grade | l.37 (R22, R23 open) |
| C4 | FR-12 and FR-33: every PR merges to staging only through its PR Grade | Plan PRs: in-Epic ones auto-merge after Supervisor review, with no PR Grade. FR-33's Gold criteria (App Validator, CI) do not apply to them, and FR-9 does not cover the Supervisor reviewing plans. | l.38 |
| C5 | FR-19 l.340: Channels are written only through channel scripts | A SendMessage hook writes the Channel record | l.46 |
| C6 | T2 and NFR-4: `.factory/` lives in the product repo, committed | `.factory/` lives on its own branch `factory/state` in its own worktree, never merged, pushed each loop | l.28, l.49 |
| C7 | addendum A and N, T1: runner options; intent l.41: the User "never needs to watch the factory in detail"; T9 l.18: "No long-lived sessions" | Runner model B: always-on interactive tmux sessions that the User watches in iTerm2. Consequence not yet re-decided: T9's "each role answers in its next session" no longer has a "next session" for most Roles (see also A1 on pane input as approval). | l.40, l.50 |
| C8 | PRD is silent on the base branch of Proposal PRs | Proposal PRs target `main`; staging syncs after a merged Proposal or Blueprint Change PR | l.34, l.58, l.63 |
| C9 | addendum L: Leader uses `tickets.py` (v7) | v6.12.4 Ticket Tree; already superseded inside the addendum by section M | l.20 |

---

## Tensions inside the PRD (noticed; not spine defects)

1. **NFR-3 vs FR-17.** At 90 % budget the Factory "tells the User" (NFR-3, l.451), but FR-17 says status updates never notify the User. The PRD needs to say whether this notice is an Escalation or a silent status.
2. **Glossary "spec" vs the v6 `SPEC.md`.** The Blueprint includes a User-made spec, while the PO writes the Ticket Tree `SPEC.md` (see A2).
3. **IDEA vs PRD on the cycle cap and who asks the User.** The IDEA says 3 fix cycles; the PRD says 5. The IDEA lets the PO ask the User; the PRD allows the PO only through Blueprint PRs. Both were resolved upstream (intent C16, C26, Q15), so no action is needed.
