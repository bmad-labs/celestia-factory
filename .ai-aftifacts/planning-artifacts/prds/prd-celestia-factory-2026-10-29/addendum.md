# Addendum: AI Software Factory

This addendum holds detail for architecture and technical design that does not belong in the PRD. The full research, with sources, is in `research-landscape.md`.

Video keys (from `reconcile-videos.md`): **V-FOCUS** ("AI Makes Us WAY Faster but Fries Our Focus"), **V-HARNESS** ("Let Your AI Agent Do ITS OWN Harness Engineering"), **V-DARK** ("My AI Dark Factory Dream Is Dead"), **V-ORG** ("Run Your AI Software Factory Like a Real Engineering Org"), **V-SKILL** ("The Most Valuable Skill to Learn in the Age of AI").

## A. Runtime and orchestration (for architecture)

- Claude Code agent teams are experimental and cannot nest. Limits: one team per session, a fixed lead, no teammates in headless/SDK mode, and no resume of teammates after a restart. So the Delivery Manager → Lab → Review Lead → Operations Director hierarchy needs its own orchestrator. That orchestrator runs separate sessions that talk through files.
- Options to weigh (open, PRD §9 Q2): (1) a Factory skill plus `/loop` or a scheduled routine in an open Claude Code session; (2) a small runner program that starts `claude -p` sessions per Role; (3) an existing workflow engine such as Archon (YAML workflows, "attention items" for humans).
- Factory Missions (Factory.ai) pattern: an orchestrator agent plus a fresh worker per feature. It needs a repo where a script can exercise the app.

## B. BMAD skills to reuse

Section K maps the same Factory parts to the BMAD-METHOD docs.

| Factory step | Candidate skill |
|---|---|
| Split Blueprint | `bmad-agent-po` (Sofia) after the BMAD-METHOD upgrade (see K); until then `bmad-create-epics-and-stories`, `bmad-sprint-planning` |
| Lab build loop | `bmad-build-auto` (details in K, "Lab run") |
| Review Lead review | `bmad-code-review`, `bmad-review` |
| Blueprint changes | `bmad-correct-course` |
| Release retro / Operations Director input | `bmad-retrospective` |
| Progress Board | `.agents/skills/github-sync` (replaced by a Factory board sync, 2026-10-30; spine AD-11) |
| Wikis | `.agents/skills/to-wiki` (Karpathy wiki) |
| Manual release checks | `.agents/skills/manual-testing` |

## C. Channel file format (suggested)

- One markdown or JSONL file per Channel. Each entry has a fixed header: `id`, `from`, `to`, `time`, `topic`, `status` (open / answered / closed), `refs` (paths or links, not pasted content).
- Why `refs`: Anthropic's research system passes references to stored results instead of retelling them. This avoids a "game of telephone".
- Decided by the User (2026-10-30): `refs` is optional. A simple message goes in the entry text; `refs` is used only when the message is about a file.
- Use atomic or locked writes. Lock Story claims so two Labs never take the same Story.
- Known failure: status goes stale when Agents forget to close items. Give each Channel an owner who closes or summarises it.

## D. Wiki design (Karpathy LLM wiki)

- Three layers: raw sources (Diaries, Channels, PRs), never edited; the Wiki, maintained by its Curator; a schema file, owned by the User.
- Every query starts at `index.md`. `log.md` is append-only. The operations are ingest, query and lint.
- The pattern assumes a single maintainer. Multi-agent versions report that consistency is the hard part. Hence one Curator per Wiki, with content promoted from Diaries.
- The Operations Director runs a periodic lint on all Wikis.

## E. Review and escalation details

- Fresh-context reviewer (Cognition): about 2 bugs per PR, ~58 % severe. It works best when it sees only the diff. It needs a reply path so the coding side can reject out-of-scope findings. In the Factory, the Delivery Manager contests such comments (FR-10).
- The Escalation shape follows the BMAD `blocked` state, Archon attention items, and HumanLayer "contact humans with tool calls".
- Agent-relayed approval is untrusted; Claude Code treats inter-agent messages as untrusted. Only a Decision Record counts (FR-18). Changed by the User (2026-10-30): the Agent that hears the User say "yes" records the Decision Record, with no author check; every record is posted on GitHub for the User to see. `main` stays protected by the User's own merge.

## F. Self-improvement details

- LangSmith Engine: improvement proposals are separate PRs and are never auto-merged.
- Cursor Bugbot: promotes rules that get positive feedback and retires rules that get negative feedback (vendor figures, unverified).
- ACE paper: when an LLM keeps rewriting its own instructions, they shrink and lose detail. Keep Proposals small and incremental.
- Held-out check: check each Proposal on held-out past cases before asking the User. These are past finished cases, not Holdout Scenarios, which check the product. V-HARNESS went from 4/14 to 13/14 on held-out tickets. FR-25 holds this as an `[ASSUMPTION]`.
- Keep a rollback path: version the harness like code commits.

## G. Model and cost notes

- Anthropic: agents use about 4x the tokens of chat; multi-agent systems use about 15x. Cost grows linearly with each teammate.
- Video practice: the strongest model (Opus 5.5) for planning and review; a cheaper model (Sonnet 5.5) for picking and simple builds. Matt Pocock runs Opus 5.5 on medium effort. He relies on a strong environment (tests, a browser-runnable app) to raise the floor.
- No published standard exists for tokens per merged PR. The Factory defines its own baseline (SM-6).

## H. Ideas from the videos not taken into v1

- Context lake with business context (ownership, blast radius) to decide when a human is required (Port video). Relevant if the Factory ever serves many repos.
- Repo readiness scorecard (Bronze / Silver / Gold) (V-ORG): **now in v1 as FR-32** (User choice, 2026-10-29). In the video, Port shows the grade on the repo ("Production Readiness: Gold"; Bronze = owning team, README, .gitignore; Silver = PR template, CODEOWNERS, CI workflow; Gold = CI passing on main) and "every single time we have a pull request merged, port is going to grade that merge against the standards". A merge that breaks CI drops Gold to Silver; Port's "Scorecard to fix" workflow asks the owner, then files a GitHub issue. The Factory keeps the mechanism without Port and without the owner approval step: the Delivery Manager adds the fix Story itself. Tiers were adapted for one User (no CODEOWNERS or owning team; Gold also needs Holdout Scenarios passing).
- Agent identity separate from the User's GitHub credentials, so commits show agent vs human.
- Payment-card guardrails for agent spending (sponsor idea in "Fries Our Focus").

## I. Diagram references

- `_input/videos/My AI Dark Factory Dream Is Dead/watch-o9yb_nhf/frames/cue_0004.jpg`, `cue_0006.jpg`, `cue_0015.jpg`, `cue_0017.jpg`, `cue_0018.jpg` — factory overview, plan and split, the loop with hard rules, staging feedback.
- `_input/videos/Run Your AI Software Factory Like a Real Engineering Org/watch-3rmfmdii/frames/cue_0001.jpg`, `cue_0005.jpg` — registry, context lake, standards.
- `_input/videos/Let Your AI Agent Do ITS OWN Harness Engineering/watch-bd25on1r/frames/cue_0000.jpg`, `cue_0001.jpg` — harness primitives, learning loops with human approval.

## J. Notes from the finalize checks (2026-10-29)

- **Simple vs complex route** (V-DARK "Ship Simple" / "Ship"): FR-8 allows a lighter loop for small Stories and fixes. Design it so it never skips the App Validator or the Review Lead.
- **Environment readiness:** see H (readiness scorecard).
- **Trust ladder** (V-SKILL, Lauren Tan): the User may later loosen gates (e.g. skip split approval for bug-fix Features). Not in v1.
- **Lessons only from confirmed fixes** (V-HARNESS): FR-22 sets the evidence rule.
- **Held-out check of Proposals:** see F.
- **Full reviews:** `review-rubric.md`, `reconcile-user-inputs.md` and `reconcile-videos.md` in this folder.

## K. BMAD-METHOD mapping (from docs.bmad-method.org, 2026-10-29)

Sources: `https://docs.bmad-method.org/plan/choose-a-planning-path/`, `https://docs.bmad-method.org/build/build-a-change/`, "Autonomous Development Loops" page, screenshots in `_input/bmad-method/`.

| Factory part | BMAD-METHOD piece |
|---|---|
| Blueprint | Project-sized path: PRD (`bmad-prd`), UX (`bmad-ux`), architecture (`bmad-architecture`), research; each in its `<type>-<slug>/` folder in the active initiative |
| PO Agent | Sofia, `bmad-agent-po`: requirements + ordered `tickets.toml`, epic and story files |
| Ticket Tree | `tickets.toml` + epic/story files, read via `_bmad/method/scripts/tickets.py` (`next`, `mark <ref> done`) |
| Lab run | `bmad-build-auto`: one ticket per run; clarify → plan → implement → review (`quick` lens) → terminal status `built` or `blocked` (with a reason); stops after 5 non-converging review rounds and saves the patch; commits, never pushes, never marks `done` |
| Lab self-review | `bmad-build` review lenses: Blind Hunter, Edge Cases Hunter, Verification Gap Finder; triage outcomes patch / bad_plan / intent_gap / reject / defer |
| Delivery Manager | The orchestrator role (`bmad-loop` contract): picks next ticket from `ready_to_start`, follows `after` ordering, honours `plan_checkpoint` / `done_checkpoint`, marks done |
| Deferred work | `deferred-work.md` in the initiative folder; Delivery Manager triages |
| Epic close | `bmad-retrospective`; Operations Director input |
| Plan statuses | `draft`, `ready-for-dev`, `in-progress`, `in-review`, `built`, `done`, `blocked` |
| Blocking reasons | `unclear intent`, `intent gap`, `no subagents`, `ticket not resolved`, `implementation verification failed`, `blocked plan supplied`, … |

Factory-only additions (not in BMAD-METHOD): Review Lead review against the Blueprint, App Validator with Holdout Scenarios, Staging Branch flow, Channels, Wikis, Operations Director, GitHub Escalations.

Notes:

- BMAD docs: "`bmad-loop` does not dispatch from the ticket tree yet". The Delivery Manager fills that role.
- BMAD docs: use `bmad-build-auto` "only after key implementation decisions are stable" — matches FR-5 split approval and the setup Stories in FR-1.
- BMAD docs: a build unit is about 500 changed lines across a small handful of files — a useful guide for Story size when the PO Agent splits. It is not a PR Grade flag (User decision, 2026-10-29).
- Gap in this repo: the installed BMAD (`_bmad/`) has no `bmad-agent-po`, no `tickets.toml` support and no `_bmad/method/scripts/tickets.py`. BMAD-METHOD needs an upgrade before the Factory is built; the target version is still open (PRD §9 Q5).

## L. Agents and their skills

Decided by the User on 2026-10-29 for the Delivery Manager, App Validator, Review Lead and Operations Director. The other rows are proposals the User did not change. ❌ = not in this repo until the BMAD-METHOD upgrade (see K).

| Agent | Skill | Built on |
|---|---|---|
| PO Agent | `bmad-agent-po` (Sofia) ❌ | `bmad-correct-course` for re-plans; `bmad-create-epics-and-stories` until the upgrade |
| Architect Agent | `bmad-architecture` | `bmad-correct-course` for Blueprint Change PRs |
| Delivery Manager | **Custom skill** (decided) | Fills the `bmad-loop` orchestrator role; uses `tickets.py` (`next`, `mark <ref> done`) ❌ |
| Dev Agent | `bmad-build-auto` | Its built-in review lenses: Blind Hunter, Edge Cases Hunter, Verification Gap Finder |
| App Validator | **Custom skill** (decided) | Uses `bmad-qa-generate-e2e-tests`; uses `.agents/skills/manual-testing` when needed; runs Holdout Scenarios |
| Review Lead | **Custom skill** (decided) | Inspired by `bmad-code-review` and `bmad-review` |
| Operations Director | **Custom skill** (decided) | Uses `bmad-deep-recon` for web research and `bmad-customize` for Proposals that change skill settings; reads the `bmad-retrospective` output from each Epic (FR-31) |

Shared, non-BMAD: `.agents/skills/to-wiki` (Wikis). The Progress Board uses a Factory board sync, not `.agents/skills/github-sync` (spine AD-11).

Four custom skills to build: Delivery Manager, App Validator, Review Lead, Operations Director. They are Protected Files (PRD §3): after first install, changes go through Proposals the User merges.

## M. BMAD-METHOD v6 for now (decided 2026-10-29)

The User chose to stay on BMAD-METHOD **v6.12.4** (the stable npm `latest`). v7 is a preview alpha, installed with `npx skills add bmad-code-org/BMAD-METHOD --skill '*'`; move to it when it is stable. Sections K and L describe v7. In v6 the pieces map like this:

| Factory part | v6.12.4 piece |
|---|---|
| Ticket Tree | A `bmad-spec` spec folder: `SPEC.md`, `stories.yaml` (ordered list; fields `id`, `title`, `description`, `spec_checkpoint`, `done_checkpoint`, `invoke_dev_with`; no `status` field), and one story spec file per Story at `stories/<id>-<slug>.md` that carries the `status` |
| PO Agent | No Sofia in v6. The PO Agent creates the Epics in `epics.md` (`bmad-create-epics-and-stories` format) and writes `SPEC.md` and `stories.yaml` per `.claude/skills/bmad-spec/assets/stories-schema.md`. Note: `bmad-spec` never runs Story Breakdown headless, so an unattended PO Agent must write `stories.yaml` itself (custom PO skill) |
| Dev Agent | `bmad-build-auto` with `{spec_folder}` and `{story_id}`; statuses `draft`, `ready-for-dev`, `in-progress`, `in-review`, `blocked`, `done` in the story spec frontmatter (v6.12.4 has no `built`; it writes `done` itself, so a `_bmad/custom/` override makes a Lab run end at `in-review` — architecture AD-6) |
| Delivery Manager | Dispatches Stories in `stories.yaml` order; honours `spec_checkpoint` (plan review) and `done_checkpoint` (pause after Story); sets `done` in the story spec after merge to the Staging Branch |
| Epic close | `bmad-retrospective` (reads `stories.yaml`) |

Decided (User, 2026-10-29): `.agents/skills/github-sync` parses `epics.md`, not `stories.yaml`. The PO Agent creates `epics.md` and `stories.yaml`, then calls `github-sync` with a custom prompt that uses both: Epic and Story text from `epics.md`, build order, checkpoints and status from `stories.yaml` and the story spec files. Story ids must match in both files. `github-sync` itself is not changed.

Changed in architecture (User, 2026-10-29): the PO Agent runs this full sync only after each merged Plan PR. On every Story status change, the Delivery Manager updates the board status with a script (`gh project item-edit`), not with `github-sync`. Architecture spine AD-11.

Changed in architecture (User, 2026-10-30): the Factory supports **both** BMAD 6.12.4 flows instead of the `epics.md` + `stories.yaml` mix above. Quick flow: `bmad-spec` folder (`SPEC.md`, `stories.yaml`, `stories/<id>-<slug>.md`), Dev Agent dispatched by folder + id. Project flow: `epics.md`, `implementation-artifacts/sprint-status.yaml`, `epic-<N>-context.md` (compiled once by the PO Agent in the Plan PR), story specs `implementation-artifacts/spec-<epic>-<story>-<slug>.md`, Dev Agent dispatched as an epic story. Both flows mix in one project: the PO Agent picks the flow per requirement (User, 2026-10-30). One `implementation-artifacts/factory-plan.yaml` lists every work unit and every Story in one global order, with the Factory-only fields. `bmad-build-auto` does not update `sprint-status.yaml`; the merge action does. Architecture spine AD-6.

Changed in architecture (2026-10-30): `github-sync` is dropped. It finds no BMAD 6.12.4 story files and writes into them. The runner syncs the Progress Board with a Factory script over `factory-plan.yaml`, `epics.md`, `SPEC.md` and `stories.yaml` after each merged Plan PR. Architecture spine AD-11.

Change to section L for v6: PO Agent = custom skill that creates `epics.md` and `stories.yaml`, with `bmad-correct-course` for re-plans (the board sync is a runner script, spine AD-11); Sofia (`bmad-agent-po`) replaces it after the v7 move.

## N. Technical decisions from the tech lead (2026-10-29)

Source: intent `confirm-tech.md` T1–T12 (answers verbatim there).

| T | Decision |
|---|---|
| T1 Runtime | A background runner, started by the Factory skill, runs each Role as its own Claude Code session in **tmux**. Keeps running with the chat closed. |
| T2 State | All Factory state in **`.factory/`** in the product repo. **All of it is committed.** Oversized files roll over into an archive; **never delete**. |
| T3 Channels | One file per Channel in `.factory/`. The file lists member Agents and public/private settings (public = any Agent can join). **Scripts** control the files (create, add member, append). **Claude Code hooks** check each write: member allowed to write, append-only. |
| T4 Profiles | Per-Role model, effort and compaction threshold; the threshold differs per Role to balance efficiency and quality. |
| T5 Wikis | Lab Wikis shared (Lab Agents and Delivery Manager write). Factory Wiki owned by the **Librarian = Operations Director**: at each wake-up it checks all waiting Wiki Proposal files, categorizes them and organizes them into the Factory Wiki. |
| T6 Holdouts | Stay inside the repo; reads are blocked for every Agent except the App Validator. Not encrypted (User, 2026-10-30): plain files. Changed in architecture (User, 2026-10-30): a permission deny rule and (post-MVP) the OS sandbox block file reads; the hook only logs attempts. Git history still shows the files to any Agent with git; the User accepts this risk (spine AD-10). |
| T7 Parallel work | Branch + working copy per Story; same-area Stories run one after another. |
| T8 Review Lead | Session per Epic with Handover Note; each review sees only Blueprint, Story, diff, holdout results; different model from the Dev Agent. |
| T9 Interviews | Operations Director posts questions in a Factory Channel; each Role answers in its next session. |
| T10 BMAD reuse | Per section L/M; e.g. `bmad-deep-recon` for research, `bmad-architecture` for the Architect Agent. |
| T11 Identity | Each commit and PR comment names the Role that wrote it. Changed in architecture (User, 2026-10-29): Agents use their own GitHub bot identity in v1, and a gate identity held only by the runner merges to staging (spine AD-14). In the v1 MVP one GitHub App plays both parts; the split is post-MVP (User, 2026-10-30). |
| T12 Board | Sync on every Story status change and once per runner loop; board shows BMAD statuses (FR-30). |
