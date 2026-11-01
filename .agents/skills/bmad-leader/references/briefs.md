# Leader Templates

## Subagent brief

Give every subagent this brief. Replace the brackets. One Story per brief.

The Skills block is mandatory. Write "none beyond bmad-build" only after checking the table below.

```markdown
You are building Story <id> from <epics.md path>.

Context:
- Epic context: <path>
- Story and acceptance criteria: <epics.md anchor>
- Cited requirements: <FR-n>, <AD-n>
- Design: <design folder or files>

Deferred work:
- Include <id> — this Story removes its blocker: <blocker>.
- Keep <id> deferred — still blocked by <blocker>.

Skills (load before work):
- bmad-build — the build workflow for this Story.
- <supporting BMAD skill> — <why it applies>.

Goal:
<one paragraph: the user-visible outcome>

Rules:
- Load the listed skills before reading code.
- Read the context, the Story, and the cited references before coding.
- Run `bmad-build`'s sequence: clarify and route, plan, implement, AC check, review.
- If the design has intent gaps, irreversible actions or a broad footprint, return the written plan and wait for approval before implementing.
- Follow <AGENTS.md> and the design package.
- Work only in <worktree or path>. Do not touch files owned by another Story.
- Do not edit intent, PRD, spine, or designs. If the design is wrong, stop and
  report the mismatch with file:line evidence.
- Do not commit, merge, or push.
- Tests: <unit / integration / e2e / UAT level>.

Review:
- Run Blind Hunter, Edge Cases Hunter and Verification Gap Finder.
- Fix findings that belong to this Story.
- Put unrelated findings in `deferred_work.md` with a reason.

Deliver:
- Code and tests for every acceptance criterion.
- A short spec update: tasks done, AC mapping, deviations, open questions.
- Gate output pasted verbatim, with counts.
- Review findings: fixed, deferred, rejected.
- One sentence per open decision, with the options and your recommendation.
```

## Planner brief

```markdown
You are planning Story <id> from <epics.md path>. Do not write product code.

Read: <intent>, <PRD>, <spine>, <designs/README.md>, <epic context>.
Use: bmad-create-epics-and-stories for the Epic and Story list, bmad-spec for the
Story spec, bmad-sprint-planning for order and status.

Deliver:
- Epic context: files, contracts, gates, deferred work, Story order.
- Story spec: files, tasks, tests, AC-to-test map, open questions.
- Deferred items this Story unlocks, with their ids.
- Risks: intent gaps, irreversible actions, footprint.

Return the plan for approval. Do not implement.
```

## Verifier brief

```markdown
You are the verifier for Story <id>. Do not edit product code.

Run, in order:
1. Format and lint gates.
2. The full test suite on the Story branch.
3. Falsification: remove one guard and one test; confirm red; restore.
4. AC audit: each AC maps to a named test at file:line.
5. UAT: run the cases; capture the observed output.

Return:
- Command, full output, counts, and the SHA tested.
- Mutation result: which test went red.
- AC map with file:line.
- UAT: PASS / FAIL / BLOCKED, with missing harness named.
- Verdict: PASS or FAIL, with reasons.

An exit code with no counts is not evidence.
```

## Research brief

```markdown
Use bmad-deep-recon to answer: <one decision question>.

Constraints: <stack, versions, scale, constraints>.
Do not receive or return secrets, config files or customer data.

Return:
- Recommendation in one paragraph.
- Evidence with citations.
- Options considered and why rejected.
- What would change the recommendation.
```

## Retrospective brief

```markdown
Run bmad-retrospective for Epic <n> from the evidence: plans, commits, gate
outputs, UAT results, deferred work, and open decisions.

Return:
- What the evidence shows, with sources.
- What went well and what did not.
- Action items, each with an owner and a check.
- Acceptance verdict for the epic.

Do not fix anything. Do not edit planning documents.
```

## Correct-course brief

```markdown
Draft a bmad-correct-course proposal for: <change or finding>.

Read the intent first. The change must not contradict it.
Use the smallest clause that resolves the issue.

Return:
- Evidence: file:line and the observed failure.
- The exact edit proposed, quoted.
- Impact: which Stories, contracts, tests and docs go stale.
- Alternative: keep the current design, and what that costs.

Do not apply the edit. The leader decides; the user approves any
planning-document change.
```

## Deferred work at Story start

Read the deferred-work file before approving any Story plan.

| Item state | Action |
| --- | --- |
| This Story removes the blocker | Add it to the Story scope and the brief. Say which deferred id it closes. |
| Still blocked | Keep it deferred, with the blocker and one line on why. |
| Unrelated | Leave it untouched. |

A Story that unlocks work and ships without it is a missed close, not a small omission. Name the deferred id in the brief, the plan and the completion report.

## Build run contract

`bmad-build` reports three facts about the settled design: intent gaps, irreversible actions, and footprint.

| Design | Path | Leader does |
| --- | --- | --- |
| Clean on all three | Light: minimal plan, implement, review | Approve and let it run |
| Any fact flagged | Full written plan, open questions answered | Approve the plan before code |

Loop-backs:

- `intent_gap` → answer from evidence, research or the user, then replan.
- `bad_plan` → back to plan. Do not patch the diff.
- `patch` → the builder fixes the finding.
- `reject` → void the work and restart.
- `defer` → `deferred_work.md`, with a reason.

One Story per builder. `bmad-build-auto` is one Story per run and never orchestrates the backlog; the leader dispatches it once per Story.

## Skills to name in a brief

`bmad-build` is always required. Add every supporting skill the Story needs:

| Story needs | Skill |
| --- | --- |
| The build workflow | `bmad-build` |
| Plan or re-slice Stories | `bmad-create-epics-and-stories` |
| Sequence and status | `bmad-sprint-planning` |
| Write a Story spec | `bmad-spec` |
| Retrospective | `bmad-retrospective` |
| Correct-course proposal | `bmad-correct-course` |
| Library, CLI, framework or API docs | `context7-mcp` |
| UAT cases or a manual test plan | `manual-testing` |
| Browser automation | `playwright-cli` |
| Generated API or e2e tests | `bmad-qa-generate-e2e-tests` |
| A change to the design package | `architecture-design` |
| Two failed fixes, cause unknown | `ultrathink-protocol` |
| External research | `bmad-deep-recon` |

## Report contract

A subagent's "done" is a hypothesis until the leader checks it. Require:

```markdown
Story: <id>
Commit state: uncommitted
Skills used: <loaded skills, or "none beyond bmad-build">
Gates: <command> -> <N passed>, <command> -> <N passed>
AC mapping: <AC-1 -> test name>, ...
Deviations: <none | exact deviation and reason>
Deferred closed: <ids from deferred_work.md, or none>
Open decisions: <none | question, options, recommendation>
Deferred: <none | item and reason>
Not verified: <what the harness cannot prove>
```

Reject a report that gives an exit code with no counts, or claims a test ran without pasting the result.

## Decision log

Keep one per epic beside the context document.

```markdown
# Epic <n> decisions

| # | Question | Answer | Source | Date |
| --- | --- | --- | --- | --- |
| 1 | <question> | <decision> | <file:line / research / user> | <date> |
```

Source values, in ladder order:

- `contract:<file>:<line>`
- `research:<subagent report>`
- `user:<quote or summary>`

A decision with no source is a red flag.

## Epic close checklist

- [ ] Every Story has a passing gate run from the verifier subagent.
- [ ] Every AC maps to a test.
- [ ] Every deferred item this epic unlocked is closed or re-homed.
- [ ] UAT cases written; results are `PASS`, `FAIL`, or `BLOCKED` with the missing harness named.
- [ ] Deferrals recorded with a reason.
- [ ] Retrospective written from evidence.
- [ ] Accepted improvements applied through `bmad-correct-course`.
- [ ] Sprint status updated.
- [ ] Working tree state and unpushed commits reported.
