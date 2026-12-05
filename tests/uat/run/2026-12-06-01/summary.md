# Run 2026-12-06-01 — Epic 9 court-sweep re-run

Host `factory-lab` (Tart), real court, real Claude Code 2.1.308, real GitHub App. Guest time
2026-12-05 UTC (host date 2026-12-06). Host tree `296a0256` (the four court-sweep fixes merged) was
already synced to `/Users/admin/celestia-factory`; no host→guest sync ran. The folders `-01`…`-04`
for 2026-12-05 exist, so this run uses `2026-12-06-01`.

**Journey verdict: PASS for the feature pipeline, FAIL for the setup leg.** The court ran
Plan PR → User answer → merge → Lab claim → Dev PR #69 → App Validator → Review Lead `approve` →
Delivery Manager `gold` grade → merge, with no wake or state workaround. Two long stalls recovered
only through the 30-minute health digest and the User's answers: a Help Request handoff deadlock
(~36 min) and a setup-Story deadlock that needed Escalations #64 and #65. The setup Story's PR #63
targeted `staging`, not `main` (9.4 FAIL), and its hand merge was accepted by the User's answer to
Escalation #65.

## Deploy

| Fact | Value | Evidence |
| --- | --- | --- |
| Product `main` deploy commit | `9e11b2d` | `evidence/deploy-refs.txt` |
| `.factory-runtime` tree | `187f3a4` | `evidence/deploy-refs.txt` |
| `VERSION` / tracked `.pyc` | `0.1.0` / `0` | `evidence/deploy-refs.txt` |
| Fix markers in the deployed tree | `press_enter` 1, `pane_current_command` 2, every-session restart 1, `Direct message from` 1 | `evidence/fix-markers.txt` |
| Deployed SHA / first start | `187f3a4` at 17:52:48Z, 5 Agents | `evidence/runtime.json`, `evidence/start.txt` |
| Plist program | `runtime/187f3a4…/celestia/apps/runner_app.py`, no product path | start answer / plist |

The kept `state` worktree was removed with `factory/state` (local and remote), so the start cloned
fresh and deployed `main` itself. The plist named the deployed tree on the first start.

## The four fixes

| Fix | Verdict | Observation |
| --- | --- | --- |
| 1. `press_enter` — the keys rung types the line and presses Enter as two events | **PASS (mechanism)** | The User's answer typed with `send-keys -l` then a separate `Enter` submitted; the deployed handler calls `type_text` then `press_enter`. A live keys-rung wake was **NOT RUN**: every session had a `messaging_socket`, so every wake used the socket. |
| 2. Latent placeholder find — a pane an older CLI left is found by the Labs tab's untagged `sleep` | **PASS** | At Lab launch `%5` (placeholder option `1`, `sleep`) was gone; the Labs tab held `%6` Validator and `%7` Dev, one per Agent (`tc-9701-s1-*`). |
| 3. Every session restarts at a deploy, a Lab Agent included | **PASS** | Marker deploy `8e09b72` (tree `b1c17d01`): `lab-1-validator` ended `runtime-update` at 19:17:23Z and resumed the same id at 19:17:24Z on `b1c17d01`; runner pid `2192 → 52217`; plist named `b1c17d01` (`tc-91302-*`). |
| 4. A direct message writes the recipient's `message` item and rings it | **PASS** | 7 `message` items to the Delivery Manager (`fix4-message-items.jsonl`); the DM was idle, woke, and acted on them. The first was the PO's Plan-PR approval at 18:01:53Z. |

## Journey

| Time (UTC) | Fact | Evidence |
| --- | --- | --- |
| 17:53 | PO session `675da0d7` starts and begins planning on its own | `sessions-start.txt`, transcript |
| 18:00:14 | PO opens draft Plan PR **#61**, 5 Stories, first is `todo-cli.setup` (setup) | `tc-91103-plan-pr.json` |
| 18:00:40 | User comment: `yes, approve the plan and all five Stories` | `tc-91103-user-answer*` |
| 18:02:09 | Plan PR #61 merged at `9a66ac6` | GitHub |
| 18:02:24 | Lab `lab-1` Liyue Harbor: Dev Xiangling, Validator Keqing | lab record, `tc-9701-s1-*` |
| 18:02:51 | `todo-cli.setup` claimed; branch `setup/add-the-toolchain-…`; `worktrees.json` `kind: setup` | `worktrees.json` |
| 18:03:58 | Dev Help Request: cannot write its plan into the Story spec (`CF202`) | DM inbox |
| 18:40–18:55 | `stuck-lab` row for `todo-cli.setup`; one DM `health` item | `tc-9501-*` |
| 18:41–18:43 | Dev, OD, Architect, PO send the DM direct messages; the DM wakes and acts | `fix4-message-items.jsonl` |
| 18:43:12 | PO opens Plan PR **#62** (Story amendment); User answers 18:46:25 | `tc-9401-*` |
| 18:48:32 | Setup PR **#63** opens — base **`staging`**, not `main` | `tc-9401-pr63.json` |
| 18:49:37 | User squash-merges #63 to `staging` (accepted by Escalation #65 later) | `tc-9401-merge*` |
| 18:56:48 / 19:03:48 | User answers Escalations #64 and #65 with `A` | `tc-9401-escalation*` |
| 18:59:13 | Validator moves `todo-cli.setup` to `validating` under Decision `01a24792`; 3 criteria pass | run log, Validator transcript |
| 19:06:05 | Plan PR #66 (setup Story `done`) merges; `todo-cli.1` starts | `tc-9401-plan66.json` |
| 19:09:43 | Story PR **#69** opens on `staging` | `tc-9301-pr69.json` |
| 19:10:05 | `run.build-result` `in-review` at `03ba9c1` | `tc-9301-run-state.jsonl` |
| 19:10:27 | Validator moves to `validating` at the same SHA | run log |
| 19:11:01 | Review Lead moves to `reviewing`, PR 69 | run log |
| 19:12:56 | Review Lead verdict `approve`, 0 findings | `tc-9301-verdict.json` |
| 19:13:07 | Grade `gold`, no failed check, no risk flag | `tc-9301-grades.jsonl` |
| 19:13:12 | DM moves to `merging` and `merged`; GitHub merged 19:13:19 at `1cc826c` | run log, PR 69 |
| 19:16:44 | Marker runtime `b1c17d01` deploys; all sessions restart; runner reloads | `tc-91302-*` |

PR #69's branch head moved after the verdict by one spec-only commit (`status: 'in-review'` →
`'done'`). That change is inside the approved unit and AD-16 allows it; GitHub merged at `41fcff3`
while the graded SHA stayed `03ba9c1`.

## Per-check verdicts

| Story / case | Verdict | Observation |
| --- | --- | --- |
| 9.1 stop notice / resumed Role / open-Lab Validator | **PASS** | 6 notices at 19:20:34Z, each with the registry `session_id`. After start the Lab Validator `666d0a2c` resumed (`resumed: true`, Keqing, pane `%5`, named in the start answer); `review-lead` started fresh, acked the old notice plus a dispatch item at 19:24:33Z. The torn `labs.jsonl` line produced one `labs` health row naming the readable Lab. s4 Bash exclude pathspec allowed; no `holdout-read` alert, `holdout_read` false. |
| 9.4 setup Story reaches `main` | **FAIL** | PR #63 base `staging` (the plan and `PR_BASES["setup"]` say `main`). The setup run never reached `in-review` (spec `draft` on a `setup/*` branch, which the Dev may not flip), so no build result ever followed. The User accepted the hand merge through Escalation #65, and Plan #66 set the Story `done`; no `main` merge and no `main → staging` sync wrote it. |
| 9.5 a silent wait becomes one health row | **PASS** (silent-wait shape) | `stuck-lab` row `todo-cli.setup` "building in lab-1 with no record for N minutes" at 18:40 and 18:55; one DM `health` item; nothing killed. The busy-child `hung-session` shape was **NOT RUN** (unit tests only). |
| 9.6 missing named skill | **PASS** (s1, s3) | Scratch `/private/tmp/uat96`: with both skills moved out, `install-check --json` → `CF614`, exit 3, message names `bmad-build-auto (fallback bmad-build)`, the path and `npx bmad-method@6.12.4 install`; skills unchanged. With only `bmad-build` back it exits 0 and the Dev line names the fallback (10 group lines). s2 `start` refusal **NOT RUN** (it needs a Factory home and App token). |
| 9.7 Labs tab / budget / status line | **PARTIAL** | s1 **PASS**: placeholder `%5` killed; one pane per Agent. s2 **PASS**: zoomed capture reads `session ended story-end at 2026-12-05T19:10:55Z`. s3 **NOT RUN**: `todo-cli.2` had started, so `lab-destroy` would interrupt a Story; the case's `celestia request` also refuses `CF207` from an SSH shell with no session env. s4 **PARTIAL**: the seeded 104.83 reading has `baseline_usd == cost_usd` and adds $0; the day total moved +1.07 from live spend, not the seed; `by_role["operations-director"]` is 12.06, not 0, because that Role spent live. The status line reads `Asmoday · Operations Director · claude-opus-5-5 high · 0 sub · $0.53 · ctx 6 …`; the 77-column view clips `5h`. |
| 9.8 every command ends with a sentence | **PASS** (s1, s2) / stale leg NOT RUN | s1: `stop` ran 194 s with a progress line at least every 5 s and ended `Stopped. No Agent runs.`, exit 0. s2: `status --json` → `stopped`, `Stopped. No Agent runs.`, `CF000`, exit 0. s3: iTerm2 did not quit; `open` answered `The Factory view is already open in iTerm2, so nothing new was opened.` with 3 live windows, which is correct for a live app; the stale-client leg is **NOT RUN**. s4 **NOT RUN**. |
| 9.13 the runner runs its deployed code | **PASS** | Marker deploy `b1c17d01` installed automatically; every live session restarted `runtime-update` (Lab Validator and Lab Dev included), the runner pid changed `2192 → 52217`, the plist named the new tree, and the deployed `runner_app.py` holds `MARKER_9_13_UAT`. |
| 9.14 guards judge the command | **PASS** | Wiki heredoc with an apostrophe and a `gh pr merge` sentence allowed; unclosed quote `CF209`; `gh run list` and `gh run view 12` allowed; outside `Write` `CF210` naming "outside your worktree"; inside Protected `Write` `CF202`. No `gh-write` alert; two `protected-path` alerts name the outside and inside paths. |

## Defects found (no product code edited)

1. **A setup Story can never reach `in-review`.** The write guard forbids a Dev on `setup/*` to flip
   its spec `status`; the build-result reader needs `in-review`. The run stayed `building` until the
   User answered Escalation #64 (`A`), and the Validator took it by hand.
2. **The setup Story's PR opened on `staging`.** #63 base was `staging` though the plan and
   `PR_BASES["setup"]` say `main`. 9.4 cannot pass on this flow.
3. **Help Request handoff deadlocks.** The Validator answered the Dev and deferred the decision to
   the DM; the DM's reply was refused `CF302` ("already answered"), so the Dev held its commit for
   ~36 min. Only the 30-minute `stuck-lab` digest and the direct-message fix recovered it.
4. **`bmad-build-auto` cannot write its own Story spec.** Every spec write (`status`, Auto Run
   Result, hand-off commit) is refused `CF202`; the Dev built by hand.
5. **A Lab title is not a display name.** The DM messaged `Domain 1 App Validator`; no Agent has
   that name, the message was not recorded (`dm-recipient` health row). This is a 9.10 class defect
   and a lost message.
6. **Standing:** the Wiki publish loop still fails every loop with `CF412` (`factory-plan.yaml`
   outside `docs/wiki/`); the board cache could not find the Story item; the PO missed its
   compaction window; the PO worktree held a commit `origin/staging` lacks.
7. **Budget guard.** Claims stopped at 92 % ($90.28) before the run ended; the court paused.

## Budget, resets and operator actions

- Budget at stop: 92 %, guard on, claims stopped.
- Reset: state worktree and `factory/state` (local and remote), gate worktrees, `work/`, registry
  session/lock/doorbell/env files, `health.json`, runner socket and `runtime.json`; `meter.json`
  and `budget` history kept. Staging force-pushed to `main` `9e11b2d` before the plan leg.
- Deploy: `main` `9e11b2d` (tree `187f3a4`), then the 9.13 marker `8e09b72` (tree `b1c17d01`).
  Skills unchanged since `29e88def`.
- User actions (all journey steps, no wake or state workaround): the answer typed in the PO pane
  (`type_text` then `Enter`), comments on #61, #62 and #63, answers `A` on #64 and #65, and the
  squash merge of #63. A pre-existing draft in the PO pane did not submit with `Enter` or `C-m`;
  `C-j` cleared it and the typed line then submitted.
- No runner process was killed; no Agent state was forced. The 9.7 s4 seed was removed.

## Cleanup

- `celestia stop`: `Stopped. No Agent runs.`, exit 0, 194 s; no runner, no tmux server, launchd job
  absent.
- PRs #67, #68 and #70 closed; branches `plan/todo-cli-1205`, `plan/todo-cli-setup-store`,
  `plan/todo-cli-setup-done`, `setup/add-the-toolchain-…`, `story/todo-cli.1-…`,
  `story/todo-cli.2-…`, `proposal/coverage-no-coverable-lines` and
  `proposal/duplication-product-code` deleted. Issue #72 closed.
- Gate worktrees and the `work/` clone removed. Product `main` keeps the marker commit and the
  runtime deploy; `staging` keeps the plan, setup and `todo-cli.1` merges.
- Run folder copied to the host before the VM stop.
- `tart-box stop`; `tart-box status` says `factory-lab is off`.

## Evidence index

`deploy-refs.txt`, `fix-markers.txt`, `runtime.json`, `start.txt`, `sessions-start.txt`,
`fix4-message-items.jsonl`, `tc-91103-*`, `tc-9301-*`, `tc-9401-*`, `tc-9501-*`, `tc-9601-*`,
`tc-9701-*`, `tc-9101-*`, `tc-9102-*`, `tc-9103-*`, `tc-9104-hook.txt`, `tc-91302-*`,
`tc-91401-*`, `tc-9801-*`, `panes-after-todo-cli1.txt`, `runner-log-tail.txt`, `log.md`.
