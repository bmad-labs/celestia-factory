# UAT report — Story 9.11, TC-9.11-01

Date: 2026-12-04 UTC (host 2026-12-05). Host: `factory-lab` VM, real court, real Claude Code 2.1.308.
Case: `tests/uat/testcases/TC-9.11-01-the-users-words-reach-the-agent.md`.

| Run | Folder | Verdict | Head |
| --- | --- | --- | --- |
| First | `tests/uat/run/2026-12-05-02/` | PARTIAL: scenarios 1–3 PASS, scenario 4 BLOCKED | product `main` `916c64d`, deploy `a2f965f` |

The case was NOT RUN until now. This run started the court on a product with no plan (so the PO
opens a split Plan PR), with `always_review = ["**"]` so a first Story PR would carry an
`always-review` flag, and used the real GitHub App for the User's comments.

## Result

| Scenario | Verdict | Key evidence |
| --- | --- | --- |
| 1: a User comment reaches the Agent in `text` | PASS | Escalation #56 comment id 7421421756; DM `inbox.item` `user-reply` with `text` exactly, `ref` the comment URL; count 1 after re-reads; DM transcript quotes it and records Decision `01a24274` |
| 2: a pane question is refused `CF208` | PASS (case command defect) | `evidence/tc-91102-hook-answer.json` holds `permissionDecision: deny` and the CF208 message; no `guard.alert` for the deny |
| 3: the split question is a draft Plan PR assigned to the User | PASS | PR #52 `isDraft: true`, assignee `thuantan2060`, body `**What I understood**` / `**Gaps**` / `**The question**` with the unit path and both Stories; no second Plan PR before the answer; merged 18:34:25Z with `approved_by` |
| 4: a Silver Escalation quotes each flag's code and recommends | NOT OBSERVED (BLOCKED) | no `grade.pr` record and no Silver issue: PR #54's `coverage-changed-lines` check is red from the known `quality_app.py:223` stdout/stderr bug (`proposal/quality-value-from-stdout`, `8e0ad4c` unmerged), so the grade stayed Bronze |

Case verdict: **PARTIAL**. Three Critical scenarios pass; scenario 4 is blocked by a product
defect outside Story 9.11 and is not proven live. The Story's unit tests remain the proof of the
Silver text.

## Observed records

| What | Path |
| --- | --- |
| Deploy: main `916c64d`, tree `a2f965f`, `VERSION` `0.1.0`; staging `c235dee` | `evidence/tc-91101-deploy.txt` |
| Five Agents on the `a2f9` tree; court status "No health problem" | `evidence/tc-91101-start-status.txt`, `evidence/tc-91101-sessions-start.json` |
| Plan PR #52 draft, assignee, body; merged with `approved_by` | `evidence/tc-91103-plan-pr.json`, `evidence/tc-91103-plan-pr-merged.json`, `evidence/tc-91103-plan-after-merge.yaml` |
| User's plan answer at 18:33:35Z; PO item `runner:user-reply:7420593868` | `evidence/tc-91103-user-answer.txt`, `evidence/tc-91101-po-inbox-after-plan-answer.jsonl` |
| Hook CF208 answer; no CF208 alert | `evidence/tc-91102-hook-answer.json`, `evidence/tc-91102-alerts-after.jsonl` |
| User comment on issue #56 and the DM item with `text` | `evidence/tc-91101-comment-url.txt`, `evidence/tc-91101-dm-inbox-after-comment.jsonl`, `evidence/tc-91101-dm-transcript-quote.txt` |
| Decision record for the words | `evidence/tc-91101-decisions-final.jsonl` |
| PR #54 and #55 bodies/state; no grade | `evidence/tc-91104-pr54.json`, `evidence/tc-91104-pr55.json`, `evidence/tc-91104-review-lead-last.txt` |

## Findings

1. **The Silver leg cannot run while the coverage checker is broken.** PR #54 was validated green
   by the App Validator (`ruff`, `mypy`, `pytest` 36 passed, lint-imports, the CLI sequence, holdouts
   H-1 to H-4). The Review Lead's `factory-quality/coverage-changed-lines` check is red because
   `quality_app.py:223` returns `stdout` before `stderr` and takes the last number, so a uv warning's
   digits replace the percentage. The fix is branch `proposal/quality-value-from-stdout` (`8e0ad4c`,
   2026-12-03) and is not merged. The grade therefore stays Bronze and no Silver Escalation opens.
   The Story 9.11 text is proven by its unit tests only.
2. **A setup Story that targets `main` cannot be graded.** PR #55 (a one-file `.gitignore`) fails
   every quality check on `main` because `main` has no Python project yet. The DM escalated a
   decision (issue #56, "cannot pass the Factory's checks on main. Do you review and merge it
   yourself?"), not a Silver ask. That is a separate contract gap, not 9.11.
3. **The DM did not reach the Review Lead with a verdict request.** After the build results, the
   Review Lead's inbox was empty and its session idle while the DM said it waited for verdicts. One
   logged nudge (`log.md`, 19:03:28Z) started the review. The review then found the checker bug.
   This matches the 9.3 run's wake-delivery finding.
4. **Setup fault: 673 tracked `.pyc` under `.factory-runtime`.** The guest Factory checkout held
   `__pycache__`, and the deploy `git add` staged them. The court reacted: the Dev asked a scope
   question, the PO amended the `.gitignore` Story in Plan PR #53, and the DM parked that Story.
   Cleanup `743b75a` removes the bytecode and restores `always_review = []`.
5. **Case defects** (report to the case owner, not fixed here):
   - The scenario-2 hook command sets only `FACTORY_HOME`. Without `FACTORY_ROLE` and
     `FACTORY_AGENT_ID` (in `$FACTORY_HOME/settings/<agent>.json`) the hook answers `CF202`, not
     `CF208`, because a raise falls back to `guarded_module.refused("pre-tool-use")`.
   - The same command names `$FACTORY_HOME/factory/spool/hooks.jsonl`; the spool is
     `$FACTORY_HOME/spool/hooks.jsonl`.
   - `gh pr list --head "plan/*"` is not a glob: it prints `[]` even with an open Plan PR, so
     "no second Plan PR" would pass vacuously.
   - `celestia records tail` from a UAT shell answers `CF207` ("not inside a session the runner
     started"); the inbox file is the readable observation.
   - Scenario 4 assumes a Story PR reaches Silver. On this product it cannot until the coverage
     checker is fixed; the case needs a Given that says so, or a product fix first.

## Environment and resets

- VM `tart-box gui`; host tree at `67de6ed` already synced into `/Users/admin/celestia-factory`.
  No host→guest sync was run.
- Deploy commit `916c64d` on product `main`: runtime `a2f965f`, `VERSION` `0.1.0`, Story 9.11
  skills, `always_review = ["**"]`, `factory-plan.yaml` deleted. `origin/staging` `c235dee` holds
  the same plan deletion and skills.
- Court reset per the measured recipe; `registry/runtime.json` kept; `registry/health.json` moved to
  `health.before-uat-2026-12-05.json`. `gate/state` and `factory/state` removed.
- No config value was lowered; `always_review` was raised for the run and is restored.
- Cleanup: PRs #54 and #55 closed with their branches; issue #56 left open for the next run's
  reset; `celestia stop`; `tart-box stop`; `tart-box status` says `factory-lab is off`.

## Elapsed

About 50 minutes: VM start to VM stop; court 18:27Z, plan PR 18:32Z, Story PR #54 18:44Z, the
Review Lead's finding 19:13Z, stop 19:19Z.

## Scenario 4 rerun after Story 9.12 — run `2026-12-05-03`

Verdict: **NOT OBSERVED (BLOCKED)**. No Story PR reached Silver, so no Silver Escalation opened.

- Deploy: `origin/main` `cf498c7`, `.factory-runtime` tree `ad64a7f`, `VERSION` `0.1.0`; the tree
  holds the 9.12 markers ("stdout only", "CF304 and the DM item carry them"); 0 tracked `.pyc`.
- Court `20:22Z`; new Lab `lab-1` (Dev Thoma, Validator Kujou Sara). `todo-cli.1` built to
  `in-review` at `6a282df`; PR #57 against `staging`.
- Check-runs at `6a282df` (`evidence/sc4-pr57-check-runs.json`):
  `factory-quality/coverage-changed-lines` **success**, `factory-quality/duplication` **failure**,
  gate `factory-quality` and `quality` failure. The 9.12 coverage false red is gone; the duplication
  rule `no-new` fails on a real increase: `5.32121 > base 5.30224`.
- The DM's review-block item carries the check's name and both ends of its output
  (`evidence/sc4-dm-review-blocked.json`): the 9.12 CF304/DM detail fix works.
- The grade stayed Bronze. The DM sent the Story back at `20:46:45` (`run set claimed`, lab_loop 1)
  but no Dev session launched; the reconcile loop and one runner restart (`20:57`) did not launch
  one, so the duplication fix loop never ran. There is no `grade.pr` record and no Silver ask.
- The Silver Escalation text remains proven by the unit tests only. This is a product finding: the
  Story re-dispatch after a send-back starts no Dev session; the duplication failure itself is a
  real Lab fix, not a 9.12 regression.
- Cleanup: PR #57 closed with its branch; `always_review` restored to `[]` (`02bdace`); run folder
  copied to the host; `tart-box status` says `factory-lab is off`.
