# Run 2026-12-05-04 — Epic 9 full-court sweep

Host `factory-lab` (Tart, GUI), real court, real Claude Code 2.1.308, real GitHub App. Guest time
2026-12-05 UTC. Host tree `29e88def` (all 14 Epic 9 Stories merged) was already synced into
`/Users/admin/celestia-factory`; no host→guest sync was run. The host date is 2026-12-05 and the
folders `-01`, `-02` and `-03` already exist, so this run uses `-04`.

**Journey verdict: FAIL.** The court planned, built, validated and opened a correct PR, but it
stalled at the App Validator → Delivery Manager handoff. The Validator sent its result in a
cross-session `SendMessage`; the Delivery Manager never started a turn, and two more operator
`Enter` presses were needed earlier for the PO wake. The epic's success signal — a full court with
no babysitter — was not met.

## Deploy

| Fact | Value | Evidence |
| --- | --- | --- |
| Product `origin/main` deploy commit | `0550440` | `evidence/deploy-tree.txt` |
| `.factory-runtime` tree | `49d6103` | `evidence/deploy-tree.txt` |
| `VERSION` / tracked `.pyc` | `0.1.0` / `0` | `evidence/deploy-tree.txt` |
| Epic 9 markers in the deployed tree | `reload_after_exit` 1, `print_pane_end` 1, `CF614/SKILL_MISSING` 2 | `evidence/deploy-tree.txt` |
| `always_review` | `[]` (shipped default; never raised) | `evidence/deploy-refs.txt` |
| Staging reset | force-pushed to `main` `0550440`, no `factory-plan.yaml`, no `specs/` | `evidence/deploy-refs.txt` |
| Skills | host `skills/factory-*` copied into `.claude/skills/` on `main` and `staging` | `evidence/deploy-refs.txt` |
| 9.13 marker deploy | `main` `16dba97`, tree `d47cb02`, `MARKER_9_13_UAT` in `runner_app.py` | `evidence/tc-91302-new-tree.txt` |

The kept `registry/runtime.json` named the old tree `a00a65`. The first `celestia start` therefore
launched the old runner; the second `start` reloaded to `49d6103`. Runner SHA, plist and
`status --json` then named `49d6103` (`evidence/start-2.txt`, `evidence/launchd-args2.json`,
`evidence/status-start2.json`). This is setup noise from the kept record, not a case failure.
`evidence/start.txt` and `evidence/launchd-args.json` hold the first, old-tree start.

## Journey

| Time (UTC) | Fact | Evidence |
| --- | --- | --- |
| 15:41 | 5 Agents on `49d6103`; PO Nahida, DM Domain Keeper, Review Lead Neuvillette | `evidence/sessions-start.jsonl` |
| 15:42:47 | Operator types `Plan the Blueprint.` into the PO pane (the case's control) | `evidence/po-directive-time.txt` |
| 15:47 | PO opens Plan PR **#59**, draft, assigned `thuantan2060`, body `**What I understood**` / `**Gaps**` / `**The question**`, unit `spec-todo-cli`, one feature Story `todo-cli.1` | `evidence/tc-91103-plan-pr.json` |
| 15:51:13 | User (PAT `thuantan2060`) answers `yes, approve the plan and all four choices` | `evidence/tc-91103-user-answer.txt` |
| 15:51:43 | PO `user-reply` item, `text` exactly those words, `ref` the comment | `evidence/stall-*`, inbox record |
| 15:55:14 | PO records Decision `01a246ea-b639-77b3-a272-5bb69ebe515c` | `evidence/stall-run-state.jsonl` (see report) |
| 15:55:35 | Plan PR #59 merged at `330bfe0`; staging plan carries `approved_by:` the decision | `evidence/plan-on-staging-head.txt` |
| 15:55:51 | Lab `lab-1` Liyue Harbor: Dev Xiangling, Validator Keqing | `evidence/windows-after-lab.txt`, lab records |
| 16:00:43 | PR **#60** open on `staging`, head `78961c0` | `evidence/tc-9301-pr60.json` |
| 16:01:47 | `run.build-result` `in-review`, head `78961c0`, after the PR opened | `evidence/stall-run-state.jsonl` |
| 16:01:47 | DM item `build-result`, ref = result id, summary `Story todo-cli.1 build result: in-review`; Validator item same ref, summary `…; validate 78961c0dc4c3` | inbox records |
| 16:02:15 | Validator moves the run to `validating` at `78961c0` | `evidence/stall-run-state.jsonl` |
| 16:02:17 | Dev `session.ended`, `end_reason: story-end`, `final_save: true` | `evidence/dev-pane-end-60.txt` |
| 16:02 | Validator: all five criteria and holdouts H-1…H-4 pass | Validator transcript |
| 16:04 | Validator sends the DM one cross-session `SendMessage` | transcript `RESULT: success` |
| 16:05–16:10 | DM stays idle with an input draft; no grade, no Review Lead request, no merge | `evidence/dm-pane-stall.txt` |

Checks at `78961c0` (`evidence/tc-9301-check-runs.json`):

```text
factory-quality/duplication  failure  title "5.40373 > base 5.39982"
factory-quality              failure  failed: factory-quality/duplication
factory-quality/{types,tests,lint,coverage-changed-lines,architecture}  success
quality                      failure
```

The duplication rule failed on the new code (a real Bronze cause). The DM never asked the runner
to grade, so no `grade.pr` record, no Review Lead verdict and no merge occurred.

## Per-check verdicts

| Story / case | Verdict | Observation |
| --- | --- | --- |
| 9.1 stop notice / resumed Role / open-Lab Validator | **PASS** | Each stop notice carries its `session_id` (`po 76caef54`, `dm f98b8105`, `review-lead 0328c9c9`, `validator 18e45ddc`, 16:10:23Z). `celestia start` at 16:14:36 named `Keqing`; the Validator resumed the same id at 16:14:49Z, after the notice. Its notice was acked once (16:10:31Z); no re-ack after the start. `evidence/tc-9101-*`. |
| 9.3 build result waits for the PR and wakes the Validator | **PASS** | PR `createdAt 16:00:43` < result `16:01:47`; result head = PR head; `session.ended story-end final_save true`; DM and Validator items carry the ref (Validator names the SHA); Validator `validating` at the same SHA; no `reviewing` move. |
| 9.4 setup Story reaches `main` | **NOT RUN** | The PO planned no `kind: setup` Story; its Plan PR says `design.md` puts `.gitignore` in the one feature Story. No setup PR existed in the run. |
| 9.5 a silent wait becomes one health problem | **NOT RUN** | The court stalled before a grade; no `stuck-lab`/`blocked-session` manipulation was made, and no User notice was observed. |
| 9.6 missing named skill refuses `install-check` | **PASS** | Scratch product `/private/tmp/uat96` with `bmad-build-auto` and its fallback `bmad-build` removed: `install-check --json` → `CF614`, exit 3, message names both skills, the product path and `npx bmad-method@6.12.4 install`. `evidence/tc-9601-install-check*.json`. Removing only `bmad-build-auto` passes on the fallback; the case/prompt should say remove both. |
| 9.7 Labs tab / budget / status line | **PARTIAL** | s1 **FAIL**: the pre-Lab placeholder pane `%5 sleep` stayed when Lab `lab-1` launched; no pane carried `@celestia-placeholder` (`evidence/tc-9701-s1-panes-after-open.txt`, `evidence/panes-after-lab.txt`), so the Labs tab held placeholder + Dev + Validator. s2 **PASS**: ended Dev pane `%7` kept, last line `session ended story-end at 2026-12-05T16:02:17Z` (`evidence/dev-pane-end-60.txt`). s3 **NOT RUN**: the Story is still active at `validating`; `lab-destroy` would refuse `CF405`. s4 **PARTIAL**: old 104.83 reading settles as `baseline_usd == cost_usd`, day total unchanged at 53.1326 (`evidence/tc-9701-s4-meter.json`, `budget-before/after`); `by_role.dev` 1.4929 equals the Dev meter; status line shows `Domain 1 App Validator · App Validator · claude-sonnet-5-5 medium · 0 sub · $…` — the pane clips before `ctx`/`5h`. `by_role["operations-director"]` is 1.7039 from live spend, so the case's `== 0` clause is not observable in a live court. |
| 9.8 every command ends with a sentence | **PASS** | s1: `celestia stop` printed a progress line at least every 5 s (197 lines over ~200 s) and ended `Stopped. No Agent runs.`, exit 0 (`evidence/tc-9801-s1-*`). s2: `status --json` → `state: stopped`, `code: CF000`, `Stopped. No Agent runs.`, exit 0 (`evidence/tc-9801-s2-*`). s3: with iTerm2 running and the tmux client detached (0 clients), `celestia open` answered `Opened the Factory view in iTerm2 (Factory and Labs tabs).`, exit 0, windows 2→3 and clients 0→1 (`evidence/tc-9801-s3-*`). The stale-client leg was not forced; iTerm restores its tmux client on relaunch. s4 **NOT RUN** (no refused Automation grant). |
| 9.11 the User's words reach the Agent | **PARTIAL** | s1 **PASS** on Plan PR #59: the `user-reply` item carries the comment text and `ref`; no operator paste. s3 **PASS**: draft, assignee, body with read-back/question/unit/Stories, one Plan PR, merged on the User's answer. s2 **NOT RUN** (no `AskUserQuestion` in the run). s4 **NOT RUN** (the PR was Bronze on duplication; no Silver Escalation). |
| 9.13 the runner runs its deployed code | **FAIL (automatic reload) / PASS (mechanism)** | s1: the plist names the deployed tree and no product path (`evidence/launchd-args2.json`). s2: the marker deploy restarted the five shared sessions as `runtime-update` with their own session ids; the Lab Validator is not in `SHARED_ROLES`, so it stayed on the old tree and `RestartRunnerUseCase` refused to reload. The runner stayed on `49d6103` for ~8 min. After its process was killed (logged operator step), the runner reloaded at 16:28:51Z, pid `19971 → 27522`, plist `d47cb02`, and the new code logged `MARKER_9_13_UAT` at 16:28:52Z (`evidence/tc-91302-reload-log.txt`, `plist`, `final-status.json`). |
| 9.14 guards judge the command, not its text | **PASS** | `PreToolUse` with the live PO env answered empty (allow) for `celestia wiki write <<'MD' … The User's board … MD` and for `gh run list --limit 5`; no `CF204` and no `guard.alert` (`evidence/tc-91401-*`). |

## Defects found (for the leader; no product code was edited)

1. **The PO wake never landed.** The first PO session had no `messaging_socket`
   (`evidence/stall-sessions.json`: `messaging_socket: null`), so the wake fell to the keys rung.
   The keys rung typed the doorbell line but its `Enter` did not submit; the runner logged
   `po: wake w-2 reached no rung` every ~5 s (`evidence/wake-po-failures.txt`). One operator
   `Enter` on the runner-typed line was needed at 15:55 (`log.md`).
2. **The Validator's cross-session message does not start the DM.** `SendMessage` answered success,
   but the DM stayed idle with an input draft `celestia inbox`; `Enter`, `C-m` and `select-pane`
   did not submit it (`evidence/dm-pane-stall.txt`, DM transcript). The journey cannot reach the
   grade without an operator nudge. This is the same class as the 9.3/9.11 wake findings.
3. **9.7 s1: the Labs placeholder is never killed.** No pane carries `@celestia-placeholder`; the
   placeholder survives beside the Lab Agents (`evidence/panes-after-lab.txt`).
4. **9.13 s2: an open Lab blocks the runner reload.** `RestartOnSignalUseCase._sessions()` keeps
   only `SHARED_ROLES`; the Lab App Validator stays on the old tree, and
   `RestartRunnerUseCase._live_on_old_tree()` then never lets the runner reload. The epic's
   "Proposal changes the Factory it is about" does not hold while a Lab is open.
5. **Duplication is a real Bronze cause.** `factory-quality/duplication` failed
   `5.40373 > base 5.39982` on `78961c0`; the fix loop was never reached because of defect 2.
6. **The Wiki publish loop fails every minute.** `CF412 the Wiki publish changes
   .ai-aftifacts/implementation-artifacts/factory-plan.yaml, which is outside docs/wiki/`; the log
   counted 26 failures in a row (`evidence/stall-stop.txt`, runner log). It is a standing health
   problem.
7. **Stop waits on the wedged PO.** `stop` took ~200 s; `Nahida` had no `final_save_at` and was
   terminated at 16:13:27 (`evidence/stall-stop.txt`). The `stop` sentence and exit 0 still hold.

## Budget

`spent_usd` 54.97 of 100 (55 %) after the run. A second full journey would not fit the day budget.

## Resets and changes made for the run

- Court reset: state worktree and `factory/state` (local and remote), `work/`, `logs/`, `spool/`,
  registry session/lock/doorbell/env files removed; `registry/runtime.json` kept; old
  `story/*` remote branches deleted; PR #57 and #58 were already closed/merged.
- Staging force-pushed to `main` `0550440`; `factory-plan.yaml` and `specs/` removed for the PO
  plan leg. Plan PR #59 then merged at `330bfe0`.
- `.factory-runtime/celestia` and `VERSION` copied from the host tree `29e88def`;
  `skills/factory-*` copied into `.claude/skills/`.
- 9.7 s4 seed (old meter reading + OD sessions line) removed after the observation.
- 9.13 marker commit `16dba97` stays on `main`; it is a log line only.
- `always_review` was never raised; no config value was lowered.
- Nudges: 15:55 `Enter` on the runner-typed PO doorbell; 16:08 `Enter`/`C-m`/`select-pane` on the
  DM; 16:27 killed the Lab Validator process to let the runner reload. All are in `log.md`.

## Cleanup

- `celestia stop`: `Stopped. No Agent runs.`, exit 0; no runner, no tmux server.
- PR #60 closed and its branch deleted; `plan/todo-cli-2026-12-05` deleted; story worktree removed.
- Open issues left for the next reset: #56, #46, #44.
- Run folder copied to the host. `tart-box stop` then `tart-box status` says `factory-lab is off`.

## Evidence index

`deploy-tree.txt`, `deploy-refs.txt`, `start.txt`, `start-2.txt`, `launchd-args2.json`,
`status-start2.json`, `sessions-start.jsonl`, `po-directive-time.txt`, `tc-91103-plan-pr.json`,
`tc-91103-user-answer.txt`, `plan-on-staging-head.txt`, `tc-9301-pr60.json`,
`tc-9301-check-runs.json`, `stall-run-state.jsonl`, `stall-sessions.json`, `stall-wake-log.txt`,
`wake-po-failures.txt`, `wake-po-pane-draft.txt`, `dm-pane-stall.txt`, `panes-after-lab.txt`,
`tc-9701-s1-panes-after-open.txt`, `dev-pane-end-60.txt`, `tc-9701-s4-*`, `tc-9101-*`,
`tc-91302-*`, `tc-91401-*`, `tc-9301-*`, `tc-9601-*`, `tc-9801-*`, `cleanup-pr60.txt`, `log.md`.
