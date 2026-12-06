# Run 2026-12-06-02 — focused setup-leg re-run

Host `factory-lab` (Tart), real court, real Claude Code 2.1.308, real GitHub App. Host tree
`3ef805c7` (the setup fixes merged) was already synced to `/Users/admin/celestia-factory`; no
host-to-guest sync ran. Guest time 2026-12-06 UTC. Folder `2026-12-06-01` already held the court
sweep, so this run uses `2026-12-06-02`.

**Verdict: PASS for the setup leg up to the reviewable PR. The User's merge of `main` is BLOCKED
(User action).** The Lab claimed `todo-cli.setup-pr-template`, built on `setup/add-github-pull-
request-template-md` from `main`, and opened PR #76 on `main`. The build result is `in-review` at
the PR head. The spec sits untracked in the worktree: `git ls-files --others` lists it and
`git ls-tree HEAD` does not. The PR's committed tree holds one product file and no Ticket Tree
path.

## Deploy and reset

| Fact | Value | Evidence |
| --- | --- | --- |
| Product `main` deploy commit | `47fe5e6a` | `deploy-refs.txt` |
| `.factory-runtime` tree / VERSION | `f4d50dd5` / `0.1.0` | `deploy-refs.txt`, `runtime.json` |
| Deployed and running tree | `f4d50dd5`, recorded 00:51:10Z | `runtime.json`, `runtime-final.json` |
| Fix markers in the deployed tree | `_copy_setup_spec` 2, `_setup_worktree` 2, `_lab_titles` 2, `answered_by` 1, `setup_spec` 5 | runtime grep |
| Product skills | `.claude/skills/factory-dev` carries the setup sentences (6 hits) | guest tree |
| Plan on `staging` | `4f7b41a3`, one open setup Story and `todo-cli.1`; `setup-readme` removed (already `done`) | staging tree |
| Court reset | state worktree and `factory/state` removed (local and remote); `gate/`, `work/`, `logs/`, registry session/lock/doorbell/env files removed; `registry/runtime.json` kept | `reset-state.txt` |

The runtime deployed at 00:48:11Z; the first start recorded a copy that held root-owned
`__pycache__`, so one deploy loop was refused and the runner kept the tree it had. After the
ownership fix the same tree was recorded again at 00:51:10Z and every session ran on it.

## Setup leg

| Time (UTC) | Fact | Evidence |
| --- | --- | --- |
| 01:15:33 | `worktrees.json` records the Dev worktree `kind: setup`, branch `setup/add-github-pull-request-template-md`, head `47fe5e6a` (main) | worktree record (in `run-state-setup.jsonl` context) |
| 01:15:33 | Plan spec copied into the worktree untracked, status `draft`; `ls-files --others` lists it, `ls-tree HEAD` prints nothing | `worktree-untracked-spec.txt` |
| 01:22:13 | Delivery Manager claims `todo-cli.setup-pr-template` at `b054629b` (main after the fixture reset) | `run-state-setup.jsonl` |
| 01:22:29 | Lab `lab-1` Dev moves to `building` | `run-state-setup.jsonl` |
| 01:25:13 | `run.build-result` `in-review`, head `dc6598f`, `dirty: true`, spec path names the untracked file | `run-state-setup.jsonl` |
| 01:25:13 | Spec status flipped to `in-review` in the worktree only; still untracked and not in `HEAD` | `worktree-after-build.txt` |
| 01:25:13 | PR **#76** open, base **`main`**, head `dc6598f`, one file `.github/pull_request_template.md` added | `setup-pr.json`, `setup-pr-commit.txt` |

The PR commit is `fix: wrap template placeholders in code so GitHub renders them`, one product file,
2 added / 2 deleted. `git show --stat` has no `.ai-aftifacts/` path. The PR base is `main`, not
`staging`.

## User merge

**BLOCKED — User action.** The harness must not merge `main` as the Factory. PR #76 stays open at
`dc6598f`. The leg after the User's squash merge (the `main` → `staging` sync that writes the
status-only `done`) is not run.

## The two extra checks

| Check | Verdict | Observation |
| --- | --- | --- |
| DM to a Lab `validator_name` reaches its fixed id | **PASS** | The DM sent `UAT DM check 1` to `Keqing`; `channels/dm-delivery-manager-lab-1-validator.jsonl` holds `from delivery-manager`, `to ["lab-1-validator"]`, and `lab-1-validator` got one `message` inbox item. The Validator answered. No `dm-recipient` problem. |
| DM to the Lab Term Set title reaches the same id | **PASS** | The DM sent `UAT DM check 2` to `Domain 1 App Validator`; the same channel holds the record to `lab-1-validator`, one inbox item, and the Validator answered. This is the defect fixed in `display_names.py`. |
| One Help Request, two helpers answer | **PARTIAL** | The Validator opened `uat-help-check-1`; `help.opened` names helpers `["lab-1-dev","delivery-manager"]`. The DM's answer was accepted (`help.replied`) with no `CF302`. The Dev session had ended at `story-end`, so a second helper's answer was **NOT RUN**. |

## Findings

1. **A done Story still sits in the plan queue.** The DM claimed `todo-cli.setup-readme` although
   its spec read `done`; dispatch returned no worktree and the DM waited for a build result that
   cannot come. Removing the Story from the plan exposed a second shape: the runner keeps retrying
   the claimed id and logs `CF411` every loop. Both cost a restarted court.
2. **A delivered Story is parked, not built.** The first plan's `todo-cli.setup-pr-template` was
   already on `main` by PR #41, so the DM parked it: "Already delivered on main by #41". The
   fixture reset removed the file from `main`, which made the Story buildable.
3. **A second Story is claimed while the one Dev is live.** `todo-cli.1` was claimed in the same
   turn as the setup Story; its dispatch was refused `Another live session is named Xiangling` and
   retried each loop. The setup Story itself was unaffected.
4. **Standing Wiki failure.** The publish loop still fails to merge the Wiki PR (75 was not
   mergeable), and `staging-failing` health rows name every `factory-quality` check.

## Evidence index

`deploy-refs.txt`, `runtime.json`, `runtime-final.json`, `reset-state.txt`, `worktree-untracked-
spec.txt`, `worktree-after-build.txt`, `run-state-setup.jsonl`, `setup-pr.json`, `setup-pr-commit.txt`,
`main-head.txt`, `setup-branch-head.txt`, `dm-checks-channel.jsonl`, `dm-checks-validator-
inbox.jsonl`, `help-check.jsonl`, `validator-pane.txt`, `health-tail.jsonl`, `runner-log-tail.txt`,
`status-start.txt`, `status-before-stop.txt`, `status-stopped.txt`.

## Cleanup

- `celestia stop` printed `Stopped. No Agent runs.`; no runner process, no launchd job, no tmux
  server.
- PR #76 and its branch stay open for the User's merge. Product `main` keeps the runtime deploy and
  the fixture commit that removed the delivered PR template; `staging` keeps the plan.
- Run folder copied to the host before the VM stop.
- `tart-box stop`; `tart-box status` says `factory-lab is off`.
