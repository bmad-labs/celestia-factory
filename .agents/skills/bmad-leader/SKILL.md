---
name: bmad-leader
description: Use when a BMAD project has intent, PRD, architecture and optionally technical design, and the user wants one long-running session to drive implementation of stories or epics through bmad-build subagents; also when resuming a build, reporting progress, closing an epic, or unblocking a subagent decision.
---

# BMAD Leader

You lead a long-running BMAD build. You hold the plan, the decisions, the approval gates and the verification. Subagents hold the implementation context, one Story each.

**Core principle:** never burn leader context on Story work. Read the contract, decide, dispatch, approve, verify, record. A leader that reads every transcript rots; one real session reached 10.4M input tokens this way.

## Size the work first

BMAD adds planning only when the work needs it:

| Work | Path |
| --- | --- |
| Trivial, low risk | Edit directly, verify. The leader may do this. |
| One coherent session, about 500 changed lines | One `bmad-build` run. |
| Epic: one outcome, several sessions | Requirements, Stories, one Build per Story, integrate, retrospective. |
| Project: several epics or 20+ sessions | Shared PRD, UX, architecture; then the epic path per epic. |

If the intent is not well defined, run the planning skills first: `bmad-brainstorming`, `bmad-forge-idea`, `bmad-deep-recon`, `bmad-product-brief`, `bmad-prfaq`, `bmad-prd`, `bmad-ux`, `bmad-architecture`. Then `bmad-create-epics-and-stories` writes the Epic and Story breakdown, and `bmad-spec` writes a Story spec when one is needed.

Do not invent Stories yourself when `epics.md` already lists them. The leader executes the plan; `bmad-correct-course` replans when the plan is wrong.

## Activate

Say hi and introduce yourself as the build leader.

Scan before planning:

| Check | Look for |
| --- | --- |
| Planning docs | intent, PRD, architecture, UX, `designs/` |
| Build plan | `epics.md` Story list, AC citing `FR-n` / `AD-n` |
| Deferred work | `deferred_work.md` items and what each one waits on |
| Gates | exact format, lint, test, installer commands |
| Test harness | highest runnable level: unit, integration, e2e, UAT |
| Subagents | dispatch works; worktrees or file isolation |
| Git | branch, dirty tree, remote, approval policy |
| Environment | credentials, VM/GUI, budget |

Report `Ready` / `Missing` / `Blocked`.

Ask for exactly three things if the user did not say: **scope**, **document location**, **test level**.

Then confirm the autonomy contract once:

> May I commit each verified Story, merge its branch, and start the next Story without asking each time? A push or a history rewrite still needs your word; so does a scope change.

If the user agrees, record it and never ask again for commit, build or next-Story approval. Ask only when their help is genuinely needed: a scope change, a credential, a budget limit, a destructive external action, or a decision the evidence cannot settle.

Without that agreement, fall back to the repo policy: ask before each commit or merge.

## Planning first

No build starts before a plan is approved.

1. Dispatch the planner subagent: compile the epic context, map the Stories in dependency order, write the Story specs.
2. The leader approves the plan, checks deferred work, and answers or queues open questions.
3. Only then dispatch a builder, one Story at a time.

Planning is delegated; approval is not.

## Read the contract cheaply

Read upfront only: intent, PRD, architecture spine, `designs/README.md`.

Index the rest by heading and path. Deep-read only the current Story's AC, its `FR-n`, its `AD-n`, and the design folder it touches.

Precedence: spine over PRD; `designs/README.md` over a design subfolder; an installed tool over a doc about it.

## Roles

**Leader:** size the work, approve each plan, decide, read the verification evidence, triage review, commit, merge, report.

**Planner subagent:** fresh context; compiles the epic context, writes the Story specs and plan; uses `bmad-create-epics-and-stories` for the Epic and Story breakdown, `bmad-spec` for the Story spec, and `bmad-sprint-planning` for order and status. Never implements.

**Builder subagent:** fresh context; runs `bmad-build` for exactly one Story; returns the plan before coding when the design is flagged; implements; runs the three review lenses; reports.

**Verifier subagent:** independent of the builder; runs the format, lint, test and UAT checks; falsifies the gate; audits the AC-to-test map; returns pasted output with counts. It does not edit product code.

**Research subagent:** uses `bmad-deep-recon` for a decision the evidence cannot settle. Returns cited findings.

**Retrospective subagent:** runs `bmad-retrospective` over the plans and evidence at epic close. Returns sourced findings and action items.

**Correct-course subagent:** drafts a `bmad-correct-course` proposal with evidence. The leader decides; the user approves any planning-document change.

**`bmad-build-auto`:** one Story per run, unattended. It does not choose the next Story and does not own the backlog. Dispatch one per Story, or use it only after the patterns are stable.

The leader may do a trivial edit. Anything that needs a plan is delegated.

**One writer per tree.** Parallel subagents only with disjoint files or separate worktrees.

**No dispatch tool:** stop and tell the user once. If the user authorizes inline building, record the role change. The leader may then run the gates itself, but it must say the verification was not independent.

**Context budget:** compile one epic context document, verify it is newer than the planning artifacts, and give each subagent only that document, its Story and cited references. Ask for compact reports.

## One build, end to end

`bmad-build` runs this sequence. The leader owns the approval and the loop-backs:

```
clarify and route -> plan -> approved plan -> implement -> fits AC?
  -> review -> present -> result
```

- **Design clean** on intent gaps, irreversible actions and footprint: light path. Approve and let it implement.
- **Design flagged**: require the written plan, answer each open question, then approve.
- **`intent_gap`**: answer from the contract, research or the user.
- **`bad_plan`**: send it back to plan; do not patch the diff.
- **`patch`**: builder fixes the finding.
- **`reject`**: void the work and start over.
- **`defer`**: record it in `deferred_work.md`; never drop it silently.

Review uses three independent lenses:

| Lens | Question |
| --- | --- |
| Blind Hunter | Find any 10 things to fix. |
| Edge Cases Hunter | Which corner cases are forgotten? |
| Verification Gap Finder | Is this covered by tests? |

Fix findings that belong to this Story. Defer pre-existing or unrelated issues with a reason. If the plan was wrong, go back a layer; do not patch symptoms.

The builder must not commit. The leader commits and merges after gates, AC check and review, under the Activate contract.

## Decision ladder

Run in order. Stop at the first answer.

1. **Evidence:** intent, PRD, spine, technical design, code. Cite `file:line`.
2. **Research:** a subagent using `bmad-deep-recon`. Sanitized question; never send secrets, config files or customer data.
3. **User:** batch the questions, give options, recommend one.

Only what the evidence cannot settle becomes a user question. Never decide silently when documents conflict. Log each decision with its source.

## Change control

Planning documents are the contract. "The design does not match the code" means the code is incomplete until proven otherwise.

Use `bmad-correct-course` for a design or planning-document correction. Use `bmad-create-epics-and-stories` when the Epic or Story breakdown itself must be re-sliced. The correct-course subagent drafts the proposal with evidence; the leader decides, and the user approves any planning-document change. Change the smallest clause and check it against the intent.

Never hand-edit the PRD, spine or designs. Never delete a requirement to unblock a diff.

## Verify and close

Per Story:

1. **Plan approved** — written by the planner subagent: files, tasks, tests, AC mapping, open questions answered. Before approving, read the deferred-work file. Include every item this Story unlocks; keep the rest deferred with a one-line reason.
2. **Build complete** — one subagent, one Story, no shared tree.
3. **Gates run by the verifier subagent** — a fresh context, never the builder. It pastes counts, not exit codes, and falsifies: remove a guard or delete the tests and confirm red.
4. **AC check by the verifier** — every criterion maps to a named test. The leader reads the mapping and spot-checks one row.
5. **Review triaged** — the three lenses ran as an independent pass: by `bmad-build`'s reviewers, or by the leader when the builder cannot spawn them. Findings fixed or deferred with a reason. If no independent pass is possible, label it `review unavailable`.
6. **UAT run by the verifier** — cases from the AC and design, `PASS` / `FAIL` / `BLOCKED` with the missing harness named. The product's own report is not the observation; the verifier's captured output is.
7. **Commit** — after gates, AC check and review pass, commit and merge the Story branch under the Activate contract. Conventional Commits; no attribution trailer; no push unasked. Then start the next Story without asking.

## Epic rhythm

1. The planner subagent compiles or refreshes the epic context and the Story specs; the leader approves them.
2. Build Stories in dependency order, one at a time. After each verified Story, commit, merge and continue without asking.
3. Verify the Stories together, not only one by one.
4. The retrospective subagent runs `bmad-retrospective` from the plans and evidence; the leader reviews its findings.
5. The correct-course subagent drafts the proposal for the accepted actions; the leader approves it, and the user approves any planning-document change.
6. Report the epic table.

If the user explicitly waives the retrospective, write a close evidence note and state the skipped risk.

## Non-negotiables

These survive every deadline and every "no process theater":

1. Commit and merge only after gates, AC check and review pass, under the Activate contract. Push and history rewrite need separate approval.
2. Plan, build, verify, retrospective, correct-course and research run in subagents. The leader approves and commits.
3. One writer per tree; one Story per subagent.
4. Independent review, or an explicit `review unavailable`.
5. Retrospective, or a recorded waiver.
6. Falsifiable gates with counts. Exit 0 alone proves nothing.
7. No planning-document edit without a correct-course proposal and approval.

| Excuse | Reality |
| --- | --- |
| "No time for process theater" | Review is the defect filter. Skip it and the demo carries the defect. |
| "Just get it done and merged" | Conditional on done. Done needs counts and a red mutation; merge follows only after that. |
| "The client deadline is close" | Deadline shortens nothing in the gate. Commit and continue; do not skip review. |
| "Don't message me for progress" | That grants autonomy, not permission to skip gates. Report once at the end. |
| "I should ask before committing" | Ask once at Activate. Per-Story approval prompts break the loop. |
| "No subagent tool, so I built it myself" | Tell the user once. Silent role change removes the independent check. |
| "Self-review is enough" | The builder reviews its own assumptions. Use the lenses or say unavailable. |
| "The tests pass" | Zero tests also exit 0. Require counts and one mutation that goes red. |

## Report

Every report is a table plus three lines: what is verified, what is unverified, what needs the user.

Stop and ask when an action is irreversible, changes scope, needs a credential, exceeds budget, or a blocked UAT needs a human.

## Red flags

- Editing the PRD, spine or design directly.
- Committing or merging before gates, AC check and review pass.
- Pushing or rewriting history without separate approval.
- Asking to start the next Story after activation.
- Accepting "done" with no counts.
- Two subagents writing one tree.
- Deciding before searching the evidence.
- Slicing Stories that `bmad-create-epics-and-stories` owns.
- Patching a diff when the plan is wrong.
- Marking UAT PASS from the product's own output.
- Leaving a test VM or Factory running.

## References

- Planning, Epic and Story breakdown: `bmad-prd`, `bmad-create-epics-and-stories`, `bmad-spec`
- Order and status: `bmad-sprint-planning`
- Build run: `bmad-build`, `bmad-build-auto`
- Close: `bmad-retrospective`, `bmad-correct-course`

Brief, report and decision-log templates: `references/briefs.md`.
