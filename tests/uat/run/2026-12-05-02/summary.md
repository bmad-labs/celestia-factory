# Run 2026-12-05-02 — TC-9.11-01, "The User's words reach the Agent"

Host `factory-lab` (Tart), real court, real Claude Code 2.1.308, real GitHub App. Guest time is
2026-12-04 UTC; the host date is 2026-12-05, and `2026-12-05-01` already holds the Story 9.3 run, so
this folder is `2026-12-05-02`. One case, four Critical scenarios. No product code, design file,
case file or harness file was edited.

| Scenario | Verdict |
| --- | --- |
| 1: a User comment reaches the Agent in `text` | **PASS**, on Escalation issue #56 |
| 2: a pane question is refused `CF208` | **PASS** with the live session's launch env; the case command as written answers `CF202` (case defect) |
| 3: the split question is a draft Plan PR assigned to the User | **PASS** (Plan PR #52) |
| 4: a Silver Escalation quotes each flag's code and recommends | **NOT OBSERVED (BLOCKED)**: no Story PR reached a Silver grade in this court |

Case verdict: **PARTIAL** — scenarios 1, 2 and 3 pass; scenario 4 is blocked by a product defect
outside Story 9.11 (the coverage check reads the wrong number), so this run does not prove it.

## Setup

- Deploy: product `origin/main` `916c64d6cf6972c8d6428c614c297992467f4081`,
  `.factory-runtime` tree `a2f965f3044fa186177e85bfc173dbd83b3f41d8`, `VERSION` `0.1.0`
  (`evidence/tc-91101-deploy.txt`). The commit carries the Story 9.11 runtime and
  `.claude/skills` (six "draft Plan PR" sites in `factory-po`). `origin/staging` tip `c235dee`.
- `always_review = ["**"]` for this run, so a first Story PR carries an `always-review` flag.
  Restored to `[]` after the run (`743b75a`).
- `factory-plan.yaml` removed on `main` and `staging`: the court plans from the Blueprint. This is
  the case's Given, "the PO has a split to approve and no Plan PR exists".
- Court reset: state worktree and `factory/state` branch removed; `work/`, `logs/`, `spool/`,
  `registry/{sessions,stop,write-journal,meter}` and `registry/{locks,doorbell,env}` removed;
  `registry/runtime.json` kept; `registry/health.json` moved aside. `celestia start` launched five
  Agents on the `a2f9` tree; the runner process also ran `a2f9` (`evidence/tc-91101-start-status.txt`,
  `evidence/tc-91101-sessions-start.json`).
- PR #45 and #47 (earlier runs' PRs) were closed with their branches before the court started.

## Scenario 1 — PASS

Given: Escalation issue #56 was open (a `decision` escalation the Delivery Manager opened at
19:05:38Z, `evidence/tc-91101-escalations.jsonl`), and the Delivery Manager had no `user-reply`
item (`evidence/tc-91101-dm-inbox-before-escalation.jsonl`, count 0).

When: the User commented on issue #56 at 19:07:36Z with exactly
`yes, approve the merge; keep the dependency bump`
(`evidence/tc-91101-comment-url.txt`, comment id 7421421756).

Then, in `evidence/tc-91101-dm-inbox-after-comment.jsonl`:

```json
{"time":"2026-12-04T19:07:53.909Z","agent":"runner","kind":"inbox.item",
 "request_id":"runner:user-reply:7421421756","to":"delivery-manager","item":"user-reply",
 "ref":"https://github.com/bmad-labs/celestia-factory-test/issues/56#issuecomment-7421421756",
 "summary":"The User replied on Escalation issue 56. Read the comment, then record the decision.",
 "text":"yes, approve the merge; keep the dependency bump"}
```

- One item for that comment id: the count stayed `1` after ten more minutes (re-reads wrote none).
- The Delivery Manager's own transcript quotes the words without an operator paste:
  "The User answered on issue #56. I'm recording their words exactly... 'Keep the dependency bump'
  doesn't match anything in PR #55" (`evidence/tc-91101-dm-transcript-quote.txt`). It recorded
  Decision Record `01a24274` and posted a copy on the issue.
- No operator pane paste is in this run's log for this leg; the only typed line was the case's
  `Plan the Blueprint.` control for scenario 3.

## Scenario 2 — PASS (with a case defect)

The live PO session's hook is the deployed `celestia-hook` (`b1aaf9bf…`, worktree `work/po`).
`evidence/tc-91102-hook-answer.json`:

```json
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
 "permissionDecisionReason": "CF208 Ask the User on GitHub: the Plan PR for a split, or an Escalation the Delivery Manager raises; a question in your pane reaches nobody"}}
```

The deny wrote no `guard.alert`: `evidence/tc-91102-alerts-after.jsonl` has no `CF208` or
`pane-question` row. The one row for that session is a real Agent `holdout-read` at 18:28:13Z,
before the test.

Case defect: the case command sets only `FACTORY_HOME`. A hook run without `FACTORY_ROLE` and
`FACTORY_AGENT_ID` answers `CF202`, because `hook_io.answer` turns the `SESSION_NOT_FACTORY`
raise into `guarding_module.refused("pre-tool-use")` = `PROTECTED_PATH`
(`evidence/tc-91102-hook-answer-case-as-written.json`). The case needs the Agent's launch env,
which `$FACTORY_HOME/settings/po.json` holds. It also names `$FACTORY_HOME/factory/spool/hooks.jsonl`;
the spool is `$FACTORY_HOME/spool/hooks.jsonl`.

## Scenario 3 — PASS

The PO opened Plan PR #52 at 18:32:58Z (`evidence/tc-91103-plan-pr.json`):
`isDraft: true`, `assignees: [thuantan2060]`. The body starts `**What I understood**`, then
`**Gaps**` with `**The question**`, then names work unit `spec-todo-cli`, its
`path: .ai-aftifacts/specs/spec-todo-cli/SPEC.md`, `bmad-spec` from
`.claude/skills/bmad-spec/`, and both Stories (`todo-cli.setup-gitignore`, `todo-cli.1`).
No second Plan PR existed while the question waited (`evidence/tc-91103-prs-open-all.json`).

The User answered at 18:33:35Z; the plan item `runner:user-reply:7420593868` carried
`text: "yes, approve the split; build both Stories"` (`evidence/tc-91101-po-inbox-after-plan-answer.jsonl`),
the PO recorded Decision `01a24255-c12f-76fb-a3d4-4b8fac40a1a3` (18:34:03Z), and PR #52 merged at
18:34:25Z with the plan's `approved_by:` stamped (`evidence/tc-91103-plan-after-merge.yaml`).
The pane held no split question (`evidence/tc-91103-po-pane.txt`); the boot turn did end with
"Say 'go' and I'll write it and open the draft Plan PR", a pane ask that is not the split question
(a finding for J6, not a failed clause).

Case defect: `gh pr list --head "plan/*"` is not a glob and answers `[]` even when a plan PR exists
(`evidence/tc-91103-plans-open.txt`); a pass on that command would be vacuous. This run used the
full open-PR list instead.

## Scenario 4 — NOT OBSERVED (BLOCKED)

No Story PR reached a Silver grade in this court, so no `silver-review` Escalation opened and there
is no body to judge. What blocked it:

- `todo-cli.1` PR #54 (opened 18:44Z, head `655a5e9`) was validated green by the App Validator.
  The Review Lead found the `factory-quality/coverage-changed-lines` check red and could not read
  its text; it identified the known checker bug and the unmerged fix
  (`proposal/quality-value-from-stdout`, `8e0ad4c`): `quality_app.py:223` joins stdout before
  stderr, so a uv warning's digits replace the percentage
  (`evidence/tc-91104-review-lead-last.txt`). A red check makes the grade Bronze, never Silver.
- The `.gitignore` setup PR #55 targets `main`, where the checks cannot pass at all; the Delivery
  Manager escalated a decision (issue #56) instead of a Silver ask.
- `grades/` holds no `grade.pr` log at the end of the run, and `gh issue list` holds no Silver
  issue: `evidence/tc-91104-pr54.json`, `evidence/tc-91104-pr55.json`,
  `evidence/cleanup-prs.txt`.

The unit tests named in the Story spec are the only proof of the scenario-4 text in this build.
This is a product finding for the leader: the live Silver leg cannot run until the coverage checker
is fixed or the proposal branch is merged.

## Setup fault and workaround

The deploy commit `916c64d` added 673 tracked `.pyc` files: the guest Factory checkout held
`__pycache__`, and `git add .factory-runtime/celestia` staged them. The court saw it: the Dev asked
a scope question, the PO amended the `.gitignore` Story in Plan PR #53 (merged 18:50Z), and the DM
parked that Story. Cleanup `743b75a` drops the 673 `.pyc` files and restores `always_review = []`;
`origin/main` now has `PYC=0`, tree `d770501e678fc9e6fbf9f54d6c01ca2511c6110b`.

One workaround was logged in `log.md`: at 19:03:28Z the Review Lead's pane was typed
`Review PR 55 and PR 54 at their current heads and record your verdict.` because the Delivery
Manager said it waited for verdicts but no `verdict` item reached the Review Lead's inbox and its
session was idle. This did not change any 9.11 text; the review then found the checker bug.

## Cleanup

- `celestia stop`: "Stopped. No Agent runs." PR #54 and #55 closed with their branches; issue #56
  (the DM's escalation, now with the User's answer and the decision) left open for the next run's
  reset. `tests/uat/run/2026-12-05-02/` copied to the host.
- `tart-box stop`; `tart-box status` says `tart-box: factory-lab is off`.
- `always_review` restored to `[]`; the `.pyc` removed; `factory-plan.yaml` stays deleted on
  `main` and `staging` as the case's setup, for the next run to reset.
