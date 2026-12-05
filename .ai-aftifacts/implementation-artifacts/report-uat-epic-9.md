# UAT report — Epic 9 full-court sweep

Date: 2026-12-05 UTC (host and guest). Host: `factory-lab` VM, real court, real Claude Code 2.1.308,
real GitHub App. Host tree `29e88def` (all 14 Epic 9 Stories merged). Run folder:
`tests/uat/run/2026-12-05-04/` (the folders `-01`…`-03` already existed for this date).

## Result

**Journey: FAIL.** The court planned, built, validated and opened a correct Story PR, but it
stalled at the App Validator → Delivery Manager handoff. Two operator `Enter` presses were needed
before that: one for the PO wake and one attempt on the wedged DM pane. The epic's success signal —
a full court with no babysitter — was not met.

| Check | Verdict |
| --- | --- |
| Journey: PO asks → User answers → Plan PR merges → Lab builds → Validator validates → Review Lead reviews → DM merges → restart | **FAIL** at Validator → DM; no grade, no verdict, no merge |
| 9.1 stop notice / resumed Role / open-Lab Validator relaunch | PASS |
| 9.3 build result waits for the PR and wakes the Validator | PASS |
| 9.4 setup Story reaches `main` | NOT RUN — the PO planned no `kind: setup` Story |
| 9.5 silent wait becomes one health problem | NOT RUN — the court stalled before a grade |
| 9.6 missing named skill refuses `install-check` | PASS (`CF614`, exit 3) |
| 9.7 Labs tab / budget / status line | PARTIAL — s1 FAIL, s2 PASS, s3 NOT RUN, s4 PARTIAL |
| 9.8 every command ends with a sentence | PASS (stop, status stopped, open; s4 NOT RUN) |
| 9.11 the User's words reach the Agent | PARTIAL — s1 PASS on the Plan PR, s3 PASS; s2/s4 NOT RUN |
| 9.13 runner runs its deployed code | FAIL (automatic reload); PASS of the reload and marker after the blocker was killed |
| 9.14 guards judge the command, not its text | PASS |

## Journey records

- Deploy: product `main` `0550440`, `.factory-runtime` tree `49d6103`, `VERSION` `0.1.0`, 0 tracked
  `.pyc`. Staging force-pushed to the same commit with no plan. `always_review = []`.
- Plan PR **#59**: draft, assigned `thuantan2060`, body `**What I understood**` / `**Gaps**` /
  `**The question**`, unit `spec-todo-cli`, Story `todo-cli.1` (feature).
- User answer 15:51:13: `yes, approve the plan and all four choices`; the PO `user-reply` item
  carries the text and the comment `ref`; Decision `01a246ea-b639-77b3-a272-5bb69ebe515c`; Plan PR
  merged 15:55:35 at `330bfe0` with `approved_by:`.
- Lab `lab-1` Liyue Harbor: Dev Xiangling, App Validator Keqing. Claim 15:56:11, building 15:56:26.
- Story PR **#60** open 16:00:43 at `78961c0`; `run.build-result` `in-review` 16:01:47 at that head;
  DM item `build-result` (ref + `in-review`), Validator item (ref + `validate 78961c0dc4c3`);
  Validator moved to `validating` 16:02:15 at the same SHA; Dev `session.ended story-end
  final_save true` 16:02:17.
- Checks at `78961c0`: `factory-quality/duplication` **failure** `5.40373 > base 5.39982`, gate
  `factory-quality` and `quality` failure; the other checks success. Bronze.
- The Validator's validation passed (five criteria, holdouts H-1…H-4). It sent the DM one
  cross-session `SendMessage`; the DM stayed idle with a draft and never graded.
- 9.13 marker deploy: `main` `16dba97`, tree `d47cb02`; the five shared sessions restarted
  `runtime-update` with their own ids; the runner reloaded at 16:28:51Z (`pid 19971 → 27522`) and
  logged `MARKER_9_13_UAT` once the Lab Validator process no longer held the old tree.

## Findings (actionable)

1. **Wake delivery is still broken.** The PO session had no `messaging_socket`; the keys rung typed
   the doorbell but its `Enter` did not submit. `po: wake w-2 reached no rung` every ~5 s. One
   operator `Enter` was needed. This is the same class as the 9.3/9.11 findings and blocks the
   Epic 9 success signal.
2. **A cross-session `SendMessage` does not start the DM.** The send answered success; the DM never
   ran a turn and its pane would not accept `Enter`, `C-m` or a pane selection. The court cannot
   reach the grade unassisted.
3. **9.7 s1: the Labs placeholder is never killed.** No pane carries `@celestia-placeholder`; the
   placeholder survives beside the Lab Agents.
4. **9.13 s2: an open Lab blocks the runner reload.** `RestartOnSignalUseCase._sessions()` keeps
   only `SHARED_ROLES`; the Lab Validator stays on the old tree and
   `RestartRunnerUseCase._live_on_old_tree()` refuses to reload. A Proposal merged while a Lab is
   open does not reach the runner.
5. **Duplication is a real Bronze cause** on the built PR. The fix loop was not reached.
6. **The Wiki publish loop fails every minute** with `CF412 … factory-plan.yaml … outside docs/wiki/`
   (26 failures in a row). Standing health problem.
7. **Stop waits on the wedged PO** (~200 s; `Nahida` had no `final_save_at` and was terminated).
   The stop sentence and exit 0 still hold.

## Resets and config

- Court reset (state worktree and `factory/state` local+remote, `work/`, `logs/`, `spool/`, registry
  session files); `registry/runtime.json` kept, so the first start loaded the old tree and the
  second reloaded to `49d6103`.
- Staging force-pushed to `main` `0550440`; plan and specs removed for the PO plan leg.
- Host `skills/factory-*` copied into `.claude/skills/` on `main` and `staging`.
- 9.7 s4 seed removed after the observation. `always_review` never raised; no config lowered.
- Nudges logged in `log.md`: PO `Enter` 15:55, DM `Enter`/`C-m` 16:08, Lab Validator killed 16:27.

## Budget

`spent_usd` 54.97 of 100 (55 %) for the day. A second full journey would not fit.

## Cleanup and VM

- `celestia stop`: `Stopped. No Agent runs.`, exit 0; no runner, no tmux server.
- PR #60 closed, story branch deleted, plan branch deleted, story worktree removed. Issues #56,
  #46, #44 left open for the next reset.
- Run folder copied to the host before the VM stop.
- `tart-box stop`, then `tart-box status` says `factory-lab is off`.
