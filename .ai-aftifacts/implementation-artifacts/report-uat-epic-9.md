# UAT report — Epic 9 full-court sweep

Date: 2026-12-06 (guest 2026-12-05 UTC). Host: `factory-lab` VM, real court, real Claude Code
2.1.308, real GitHub App. Host tree `296a0256` (the four fixes for the defects in run
`2026-12-05-04`). Run folder: `tests/uat/run/2026-12-06-01/`; the `-01`…`-04` folders already exist
for 2026-12-05.

## Result

**Journey: PASS for the feature pipeline, FAIL for the setup leg.** The court ran Plan PR #61 →
User answer → merge → Lab claim → Dev PR #69 → App Validator → Review Lead `approve` → Delivery
Manager `gold` grade → merge, with no wake or state workaround. The setup Story failed 9.4: PR #63
targeted `staging`, not `main`, and its hand merge was accepted through Escalation #65. Two stalls
recovered only via the 30-minute health digest and User decisions: a Help Request handoff deadlock
(~36 min) and a setup-Story deadlock (Escalations #64 and #65).

| Check | Verdict |
| --- | --- |
| Journey: Plan → User answer → Lab → Dev PR → Validator → Review Lead → grade → merge | **PASS** (feature pipeline); setup leg **FAIL** |
| 9.1 stop notice / resumed Role / open-Lab Validator | PASS |
| 9.4 setup Story reaches `main` | **PASS up to the reviewable PR** in the focused re-run `2026-12-06-02`; the User's merge of `main` is BLOCKED. The original sweep was **FAIL** |
| 9.5 silent wait becomes one health row | PASS (silent-wait shape); busy-child shape NOT RUN |
| 9.6 missing named skill refuses `install-check` | PASS (s1, s3); s2 NOT RUN |
| 9.7 Labs tab / budget / status line | PARTIAL — s1 PASS, s2 PASS, s3 NOT RUN, s4 PARTIAL |
| 9.8 every command ends with a sentence | PASS (s1, s2); s3 stale leg NOT RUN; s4 NOT RUN |
| 9.13 the runner runs its deployed code | PASS |
| 9.14 guards judge the command | PASS |

## Setup-leg re-run (run `2026-12-06-02`)

The fixes in `3ef805c7` were deployed as service tree `f4d50dd5` from product `main` `47fe5e6a`.
One court ran `todo-cli.setup-pr-template` from `main`. Result:

| Clause | Verdict | Observation |
| --- | --- | --- |
| Worktree records `kind: setup`, branch `setup/<slug>`, base `main` | **PASS** | `worktrees.json`: `kind: setup`, branch `setup/add-github-pull-request-template-md`, head `47fe5e6a` (main) |
| The plan spec is in the worktree, untracked | **PASS** | `git ls-files --others` lists `.../setup-pr-template-add-pr-template.md`; `git ls-tree HEAD` prints nothing |
| The build result reads the worktree flip | **PASS** | `run.build-result` `in-review`, head `dc6598f`, `dirty: true`, spec path names the untracked file |
| The PR targets `main` with product files only | **PASS** | PR #76 base `main`; one file `.github/pull_request_template.md`; no `.ai-aftifacts/` path |
| The User's squash merge and the `main` → `staging` `done` sync | **BLOCKED (User action)** | PR #76 left open at `dc6598f`; the Factory never merges `main` |
| DM to `validator_name` and to the Lab Term Set title | **PASS** | Both names wrote `dm-delivery-manager-lab-1-validator` and one inbox item to `lab-1-validator`; no `dm-recipient` |
| One Help Request, two helpers answer | **PARTIAL** | The DM's answer was accepted with no `CF302`; the Dev session had ended, so the second helper's answer was NOT RUN |

Run evidence: `tests/uat/run/2026-12-06-02/`. Fixture notes: a `done` Story still in the plan is
claimed by the DM and blocks the queue (dispatch has no worktree); a Story whose file is already on
`main` is parked as delivered; `todo-cli.1` was co-claimed and its dispatch was refused while the
one Dev was live on the setup Story. The fixture reset removed the delivered PR template from product
`main` so the setup Story could build.

## The four fixes

| Fix | Verdict | Evidence |
| --- | --- | --- |
| Keys rung types the line and presses `Enter` as two events | PASS (mechanism); live keys-rung wake NOT RUN | A User answer typed with `send-keys -l` plus a separate `Enter` submitted. Every live session had a messaging socket, so no wake needed the keys rung. |
| A pre-option placeholder is found by the Labs tab's untagged `sleep` | PASS | Placeholder `%5` was killed when the first Lab Agent launched; the Labs tab held one pane per Agent. |
| Every session restarts at a deploy, a Lab Agent included | PASS | Marker tree `b1c17d01`: `lab-1-validator` ended `runtime-update` at 19:17:23Z and resumed the same id at 19:17:24Z; runner pid `2192 → 52217`; plist named the new tree. |
| A direct message writes the recipient's `message` item and rings it | PASS | 7 `message` items to the Delivery Manager; it woke from idle and acted. The first was the PO's Plan-PR approval at 18:01:53Z. |

## Journey records

- Deploy: product `main` `9e11b2d`, `.factory-runtime` tree `187f3a4`, VERSION `0.1.0`, 0 tracked
  `.pyc`; plist named the deployed tree on the first start. All four fix markers are in the
  deployed tree.
- Plan PR **#61**: draft, 5 Stories, first `todo-cli.setup` (setup); User answer
  `yes, approve the plan and all five Stories` at 18:00:40Z; merged 18:02:09Z at `9a66ac6`.
- Lab `lab-1` Liyue Harbor: Dev Xiangling, Validator Keqing, created 18:02:24Z. Placeholder `%5`
  killed; Labs tab held one pane per Agent.
- Setup Story claimed 18:02:51Z on `setup/add-the-toolchain-…`; `worktrees.json` `kind: setup`.
  The Dev could not write its plan into the spec (`CF202`) and opened a Help Request at 18:03:58Z.
- **Help deadlock:** the Validator answered and deferred to the DM; the DM's reply was refused
  `CF302` ("already answered"). The Dev held commit `d64e818` for ~36 min. The `stuck-lab` row
  fired at 18:40 and 18:55; the direct-message fix woke the DM at 18:41–18:43 and the court moved.
- Plan PR **#62** (setup-Story amendment) 18:43:12Z; User answer 18:46:25Z; merged. Setup PR
  **#63** opened 18:48:32Z with base **`staging`**, contrary to the plan; User squash-merged at
  18:49:37Z.
- **Setup deadlock:** on `setup/*` the Dev may not set the spec `status: in-review`, and the
  build-result reader needs it; no in-review item can exist. Escalation #64 (User: `A`) let the
  Validator take the Story at 18:59:13Z; the three criteria passed. Escalation #65 (User: `A`)
  accepted the hand merge; Plan PR #66 merged at 19:06:05Z and set the Story `done`.
- `todo-cli.1` started 19:06; Story PR **#69** opened 19:09:43Z on `staging`. `run.build-result`
  `in-review` 19:10:05Z at `03ba9c1`; Validator `validating` 19:10:27Z; Review Lead `reviewing`
  19:11:01Z; verdict `approve`, 0 findings, 19:12:56Z; `grade.pr` **gold**, no failed check and no
  risk flag, 19:13:07Z; `merging` and `merged` 19:13:12Z; GitHub merged 19:13:19Z at `1cc826c`.
- The branch head moved after the verdict by one spec-only commit (`status: 'in-review'` →
  `'done'`). It is inside the approved unit and AD-16 allows it; GitHub merged `41fcff3` while the
  graded SHA stayed `03ba9c1`.
- 9.13 marker: product `main` `8e09b72`, tree `b1c17d01`; runner reloaded at 19:20:04Z, marker
  present, every live session back with its own id.

## Findings

1. **A setup Story can never reach `in-review`.** The write guard forbade the Dev on `setup/*` to
   flip its spec `status`; the build-result reader needed `in-review`. **Fixed and verified** in run
   `2026-12-06-02`: `in-review` at `dc6598f` from the worktree flip.
2. **The setup Story's PR opened on `staging`.** #63 base was `staging` though the plan and
   `PR_BASES["setup"]` say `main`. **Fixed and verified**: PR #76 base `main`.
3. **Help Request handoff deadlocks.** The Validator's answer deferred to the DM, and the DM's reply
   was refused `CF302`. **Second helper not verified live**: the DM's answer was accepted with no
   `CF302`, but the Dev session had ended before the second helper could answer.
4. **`bmad-build-auto` cannot write its own Story spec on a Lab branch.** Every spec write was
   refused `CF202`. **Fixed**: the Dev wrote the flip on the setup branch in run `2026-12-06-02`.
5. **A Lab title is not a display name.** The DM messaged `Domain 1 App Validator`; no Agent had
   that name, the message was not recorded (`dm-recipient`). **Fixed and verified**: the title
   reached `lab-1-validator` in run `2026-12-06-02`.
6. **Standing:** the Wiki publish loop fails every loop with `CF412` (`factory-plan.yaml` outside
   `docs/wiki/`); the board cache could not find the Story item; the PO missed its compaction
   window; the PO worktree held a commit `origin/staging` lacks.
7. **Budget guard:** claims stopped at 92 % ($90.28) before the run ended.

## Resets and operator actions

- Reset: state worktree and `factory/state` (local and remote), gate worktrees, `work/`, registry
  session/lock/doorbell/env files, `health.json`, runner socket and `runtime.json`; `meter.json`
  and budget history kept. Staging force-pushed to `main` `9e11b2d`.
- Deploy: `main` `9e11b2d` (tree `187f3a4`), then marker `8e09b72` (tree `b1c17d01`). Skills
  unchanged since `29e88def`.
- User actions, all journey steps, no wake or state workaround: the answer typed in the PO pane
  (`type_text` then `Enter`), comments on #61, #62 and #63, answers `A` on #64 and #65, and the
  squash merge of #63. A pre-existing PO draft did not submit with `Enter` or `C-m`; `C-j` cleared
  it and the retyped line submitted.
- No runner process was killed; no Agent state was forced. The 9.7 s4 seed was removed.

## Budget

92 % at stop; guard on, claims stopped.

## Cleanup and VM

- `celestia stop`: `Stopped. No Agent runs.`, exit 0, 194 s; `status --json` → `stopped` `CF000`;
  no runner, no tmux server, launchd job absent.
- PRs #67, #68 and #70 closed; all run branches deleted; issue #72 closed; gate worktrees and the
  `work/` clone removed.
- Run folder copied to the host before the VM stop.
- `tart-box stop`; `tart-box status` says `factory-lab is off`.
