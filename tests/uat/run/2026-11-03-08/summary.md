# UAT run 2026-11-03-08 — Story 4.1 (six cases, rerun)

**Run date**: 2026-11-03
**Guest**: Tart VM `factory-lab` (`192.168.64.50`), macOS 15.7.7 (build 24G720), `arm64`
**Toolchain**: `uv 0.12.22 (Homebrew 2026-10-01 aarch64-apple-darwin)`, `git version 2.39.5 (Apple Git-154)`, `tmux 3.7c`
**Guest checkout**: `/Users/admin/celestia-factory` (synced from the host with `rsync -a --delete`, no `.git`)
**Host SHA at copy time**: `e7c2f7ea12e612dc89ad15752382e121bedeb21d` (`# Apply sprint change proposal`), branch
`feat/4-1-create-and-close-named-labs`. The synced tree is that commit **plus the host working tree**: 45 modified
and 20 untracked files were present, so the guest ran the uncommitted Story 4.1 work, not the committed tree.
That tree holds the fix for the one product defect of run `2026-11-03-07`:
`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:483` now calls
`self._git.fetch(self._home.work, ...)` before `worktree_add_detached` at `:489`.
**Sync point**: after the run, `rsync -an --delete --itemize-changes` of the host tree onto the guest listed only
the six driver scripts written after the sync. Every other file matched, so the guest tree is byte-identical to the
host working tree at `e7c2f7e` + working tree.
**Run folder**: `tests/uat/run/2026-11-03-08/`; guest `RUN_DIR` `/tmp/cfuat-run/2026-11-03-08`. Drivers per case:
`drivers/driver-0N.sh`; one `/bin/sh` shell per case held every `bash` block and every `verify:` command of that
case, in document order, so `SESSION_PID=$$` bound each CLI request to the session that case registered.
**Harness**: `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37/home`. Every case ran `start-harness.sh
fresh` first and its own `## Cleanup` at the end; `stop-harness.sh` printed `home_removed=0` and
`tmux_stopped=0` each time. The harness is stopped: `/tmp/cfuat-37` is gone and `tmux -L celestia` has no
session. The VM is left running.

## Result

| Case | Result | The one observation that decided it | Evidence files |
| --- | --- | --- | --- |
| TC-4.1-01 | PASS (11 of 11) | `celestia request` answered `data.state: accepted`, `data.outcome: Lab lab-1 opened for epic-1`; `lab.created` reads `lab-1 teyvat Liyue Keqing Ganyu 4100`, and the folder, private Channel with three members, `Ganyu` tab and DM `request-outcome` item all exist | `tc-4101-run.log`, `tc-4101-create.json`, `tc-4101-lab-created.jsonl`, `tc-4101-requests.jsonl`, `tc-4101-channel.jsonl`, `tc-4101-sessions.json`, `tc-4101-validator-sessions.jsonl`, `tc-4101-windows.txt`, `tc-4101-dm-inbox.jsonl`, `tc-4101-folder.txt`, `tc-4101-harness.txt` |
| TC-4.1-02 | PASS (7 of 7) | the sixth Lab was refused `CF406` (`data.state: accepted`, `data.code: CF406`); `request.refused` carries `CF406`, `0` `lab-6` lines, no `labs/lab-6/`, `windows-diff-exit=0` | `tc-4102-run.log`, `tc-4102-create.json`, `tc-4102-requests.jsonl`, `tc-4102-lab-6-lines.txt`, `tc-4102-folder.txt`, `tc-4102-windows-diff.txt`, `tc-4102-seeded-labs.jsonl`, `tc-4102-harness.txt` |
| TC-4.1-03 | PASS (8 of 8) | `liyue` against the seeded `Liyue` was refused `CF407`; `0` `lab-2` lines, no `labs/lab-2/`, `0` `Kokomi` tabs | `tc-4103-run.log`, `tc-4103-create.json`, `tc-4103-requests.jsonl`, `tc-4103-lab-2-lines.txt`, `tc-4103-folder.txt`, `tc-4103-kokomi-windows.txt`, `tc-4103-seeded-labs.jsonl`, `tc-4103-harness.txt` |
| TC-4.1-04 | PASS (17 of 17) | `lab-destroy` was refused `CF405` twice — live `runs/1-2/state.jsonl` and the archived copy — with no `lab.destroyed` line, no `stop.json`, and the Validator pid and registry entry intact | `tc-4104-run.log`, `tc-4104-destroy.json`, `tc-4104-destroy-archived.json`, `tc-4104-requests.jsonl`, `tc-4104-registry.txt`, `tc-4104-validator-alive.txt`, `tc-4104-alive-after.txt`, `tc-4104-archive.txt`, `tc-4104-live-state.txt` |
| TC-4.1-05 | PASS (15 of 15) | the destroy answered `Lab lab-1 closed`; `lab.destroyed` names `epic-1`, the folder stays, `stop.json` carried `session` / `lab-destroyed` and was deleted, `session.ended` reads `lab-1-validator lab-destroyed False`, the `Ganyu` tab and registry entry are gone, and the replay answered `CF101` with one `lab.created` | `tc-4105-run.log`, `tc-4105-destroy.json`, `tc-4105-labs.jsonl`, `tc-4105-stop-notice.json`, `tc-4105-validator-sessions.jsonl`, `tc-4105-sessions-after.json`, `tc-4105-windows-after.txt`, `tc-4105-replay.json`, `tc-4105-requests.jsonl` |
| TC-4.1-06 | PASS (8 of 8) | the Channel is the private `lab-1-general` with its three members in the Lab folder, and `work/lab-1/validator` is a detached worktree at `cbeb795c4f00561ca545c0026ca4d51c8046b2d7`, which equals `origin` `staging` and the work clone's `refs/remotes/origin/staging` | `tc-4106-run.log`, `tc-4106-create.json`, `tc-4106-channel.jsonl`, `tc-4106-worktrees.txt`, `tc-4106-worktree-head.txt`, `tc-4106-staging-head.txt`, `tc-4106-work-clone-origin-staging.txt`, `tc-4106-branch.txt`, `tc-4106-dot-git.txt` |

Count: 6 PASS, 0 FAIL, 0 BLOCKED.

## Failures

None. Every assertion of every case held on the first run. No case needed a retry.

## Product defects

None observed. The one defect from run `2026-11-03-07` is gone: the Validator worktree is no longer built from a
stale `origin/staging`. The three heads match in the evidence:

```
tc-4106-worktree-head.txt             cbeb795c4f00561ca545c0026ca4d51c8046b2d7
tc-4106-staging-head.txt              cbeb795c4f00561ca545c0026ca4d51c8046b2d7
tc-4106-work-clone-origin-staging.txt cbeb795c4f00561ca545c0026ca4d51c8046b2d7
```

## Environment notes

- The guest's non-interactive `sh` has no `tmux` on `PATH`; `harness/env.sh` puts `/opt/homebrew/bin` first, which
  is what every case command ran with.
- `PROJECT_ROOT` was exported as `/Users/admin/celestia-factory` because the guest checkout has no `.git`, so
  `env.sh`'s `git rev-parse --show-toplevel` fallback cannot answer.
- A runner for the unrelated scratch product repo `/Users/admin/uat/celestia-factory-test` was already running in
  the guest before this run (pids 424, 639). It is not the harness and was not touched.
- No real `gh`, no keychain, no product repo and no User tmux server was touched. No real Claude Code turn was
  started; the cases' `claude` stand-in answers `--version` and `agents --json` and then sleeps.
