# UAT run 2026-11-03-07 — Story 4.1 (six cases)

**Run date**: 2026-11-03
**Guest**: Tart VM `factory-lab` (`192.168.64.50`), macOS 15.7.7 (build 24G720), `arm64`
**Toolchain**: `uv 0.12.22 (Homebrew 2026-10-01 aarch64-apple-darwin)`, `git version 2.39.5 (Apple Git-154)`, `tmux 3.7c`
**Guest checkout**: `/Users/admin/celestia-factory` (synced from the host with `rsync -a --delete`, no `.git`)
**Host SHA at copy time**: `e7c2f7ea12e612dc89ad15752382e121bedeb21d` (`# Apply sprint change proposal`), branch
`feat/4-1-create-and-close-named-labs`. The synced tree is that commit **plus the host working tree**: 43 modified
and 19 untracked files were present and were copied, so the guest ran the uncommitted Story 4.1 work, not the
committed tree.
**Run folder**: `tests/uat/run/2026-11-03-07/`; guest `RUN_DIR` `/tmp/cfuat-run/2026-11-03-07`.
**Harness**: `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37/home`.

## Result

| Case | Result | The one observation that decided it | Evidence files |
| --- | --- | --- | --- |
| TC-4.1-01 | FAIL (7 of 11 checks pass) | `celestia request` answered `{"status": "ok", "code": "CF000", "message": "Done", "data": {"state": "accepted", "outcome": "Lab lab-1 opened for epic-1"}}`; `lab.created` holds `lab-1 teyvat Liyue Keqing Ganyu 4100`, the folder, Channel, `Ganyu` tab and DM inbox item all exist | `tc-4101-run.log`, `tc-4101-create.json`, `tc-4101-lab-created.jsonl`, `tc-4101-channel.jsonl`, `tc-4101-sessions.json`, `tc-4101-dm-inbox.jsonl`, `tc-4101-tree.txt`, `tc-4101-d25-validator-sessions.jsonl`, `tc-4101-windows.txt` |
| TC-4.1-02 | FAIL (5 of 7 checks pass) | the sixth Lab was refused `CF406` and left no Lab: `request.refused` code `CF406`, `0` `lab-6` lines in `labs.jsonl`, no `labs/lab-6/`, `windows-diff-exit=0` | `tc-4102-run.log`, `tc-4102-create.json`, `tc-4102-requests.jsonl`, `tc-4102-lab-6-lines.txt`, `tc-4102-folder.txt`, `tc-4102-windows-diff.txt` |
| TC-4.1-03 | FAIL (5 of 7 checks pass) | `liyue` against the seeded `Liyue` was refused `CF407`; no `lab-2` line, no `labs/lab-2/`, no `Kokomi` tab | `tc-4103-run.log`, `tc-4103-create.json`, `tc-4103-requests.jsonl`, `tc-4103-lab-2-lines.txt`, `tc-4103-kokomi-windows.txt` |
| TC-4.1-04 | FAIL (14 of 17 checks pass) | `lab-destroy` was refused `CF405` both with the live `state.jsonl` and with it moved to `archive/runs/1-2/state/`; the Validator pid stayed alive, no `lab.destroyed` line, no `stop.json` | `tc-4104-run.log`, `tc-4104-destroy.json`, `tc-4104-destroy-archived.json`, `tc-4104-requests.jsonl`, `tc-4104-registry.txt`, `tc-4104-alive-after.txt`, `tc-4104-archive.txt` |
| TC-4.1-05 | FAIL (10 of 15 checks pass) | the destroy was accepted, `lab.destroyed` names `epic-1`, the Lab folder stays, `stop.json` carried `session` / `lab-destroyed` and was deleted, the `Ganyu` tab and the registry entry are gone, and `session.ended` records `lab-destroyed` / `final_save: false` | `tc-4105-run.log`, `tc-4105-destroy.json`, `tc-4105-labs.jsonl`, `tc-4105-stop-notice.json`, `tc-4105-d25-validator-sessions.jsonl`, `tc-4105-sessions-after.json`, `tc-4105-windows-after.txt`, `tc-4105-replay.json` |
| TC-4.1-06 | FAIL (6 of 8 checks pass) | the Lab Channel is the private `lab-1-general` with the three members in the Lab folder, and `work/lab-1/validator` is a detached git worktree — but at `11f1c2f`, while `origin` `staging` is `86bade7` | `tc-4106-run.log`, `tc-4106-channel.jsonl`, `tc-4106-worktrees.txt`, `tc-4106-worktree-head.txt`, `tc-4106-staging-head.txt`, `tc-4106-state-log.txt`, `tc-4106-dot-git.txt` |

Count: 0 PASS, 6 FAIL, 0 BLOCKED.

Every case ran to the end, ran its own `## Cleanup`, and started from a fresh harness home. Between cases the
guest's private tmux server was reset (`tmux -L celestia kill-server`), because `stop-harness.sh` removes the
scratch home but leaves the `Ganyu` window and its `sleep` pane on that server; a second run without the reset
counted two `Ganyu` windows. Runs were executed by a single `/bin/sh` driver per case that held every `bash`
block and every `verify:` command of that case, in document order, in one shell, so `SESSION_PID=$$` in `env.sh`
bound the CLI request to the session the case registered.

## Failures

Eighteen assertions fail. Seventeen are defects in the case text: the case reads a shape the design does not
define. None of them changes what the product did, and each is quoted with the record that shows the product's
real output. One failure (4.1-06) is a product finding.

### 1. `celestia request` reads a top-level `state` / `outcome` / `code` (9 assertions)

Design `designs/01-project-structure/error-codes.md:5-8` and the code (`runtime/celestia/utils/response.py`,
`Response.to_dict`) wrap every CLI answer as `{"status", "code", "message", "data"}`. The cases read the field at
the top level, so each one raises `KeyError`.

| Case line | Command | Expected | Observed |
| --- | --- | --- | --- |
| TC-4.1-01:90 | `python3 -c '... print(d["state"], "\|", d["outcome"])' .../tc-4101-create.json` | `accepted \| Lab lab-1 opened for epic-1` | `KeyError: 'state'` on `{"status": "ok", "code": "CF000", "message": "Done", "data": {"request_record_id": "01a1a035-6e25-...", "state": "accepted", "outcome": "Lab lab-1 opened for epic-1"}}` |
| TC-4.1-02:98 | `python3 -c '... print(d["state"], d["code"])' .../tc-4102-create.json` | `accepted CF406` | `KeyError: 'state'` on `{"status": "ok", "code": "CF000", ..., "data": {"state": "accepted", "code": "CF406"}}` |
| TC-4.1-03:84 | same, `tc-4103-create.json` | `accepted CF407` | `KeyError: 'state'` on `{"status": "ok", "code": "CF000", ..., "data": {"state": "accepted", "code": "CF407"}}` |
| TC-4.1-04:113 | same, `tc-4104-destroy.json` | `accepted CF405` | `KeyError: 'state'` on `{"status": "ok", "code": "CF000", ..., "data": {"state": "accepted", "code": "CF405"}}` |
| TC-4.1-04:150 | same, `tc-4104-destroy-archived.json` | `accepted CF405` | `KeyError: 'state'` on `{"status": "ok", "code": "CF000", ..., "data": {"state": "accepted", "code": "CF405"}}` |
| TC-4.1-05:71 | `python3 -c '... print(d["state"], d["outcome"])' .../tc-4105-create.json` | `accepted Lab lab-1 opened for epic-1` | `KeyError: 'state'` on `data.state` = `accepted`, `data.outcome` = `Lab lab-1 opened for epic-1` |
| TC-4.1-05:108 | `python3 -c '... print(d["state"], "\|", d["outcome"])' .../tc-4105-destroy.json` | `accepted \| Lab lab-1 closed` | `KeyError: 'state'` on `data.state` = `accepted`, `data.outcome` = `Lab lab-1 closed` |
| TC-4.1-05:139 | same, `tc-4105-replay.json` | `accepted CF101` | `KeyError: 'state'` on `{"status": "ok", "code": "CF000", ..., "data": {"state": "accepted", "code": "CF101"}}` |
| TC-4.1-06:79 | `python3 -c '... print(d["state"])' .../tc-4106-create.json` | `accepted` | `KeyError: 'state'` on `data.state` = `accepted` |

Fix: read `d["data"]["state"]`, `d["data"]["code"]`, `d["data"]["outcome"]`.

### 2. The refusal assertion prints two list items but expects one (3 assertions)

The case's own print builds `[r.get("code") for r in rs]` over **both** records. `request.submitted` carries no
`code` field (`designs/02-factory-records/request.submitted.md` lists `action`, `story_id`, `pr`, `sha`,
`lab_id`, `names`, `work_unit`, `board_status`, and no `code`), so the list is `[None, 'CFxxx']`.

| Case line | Command | Expected | Observed |
| --- | --- | --- | --- |
| TC-4.1-02:99 | `python3 -c '... print([r["kind"] for r in rs], [r.get("code") for r in rs])' .../tc-4102-requests.jsonl` | `['request.submitted', 'request.refused'] ['CF406']` | `['request.submitted', 'request.refused'] [None, 'CF406']` |
| TC-4.1-03:85 | same, `tc-4103-requests.jsonl` | `['request.submitted', 'request.refused'] ['CF407']` | `['request.submitted', 'request.refused'] [None, 'CF407']` |
| TC-4.1-04:114 | same, `tc-4104-requests.jsonl` | `['request.submitted', 'request.refused'] ['CF405']` | `['request.submitted', 'request.refused'] [None, 'CF405']` |

### 3. The registry session entry has no `cwd` (1 assertion)

`designs/06-data-modeling/registry-sessions.schema.json` requires `agent_id`, `role`, `session_id`,
`display_name`, `pid`, `window_id`, `marker`, `runtime_sha`, `started_at`, `status`, `compactions`,
`compactions_unplanned`, and sets `additionalProperties: false`; `cwd` is not a field. The `cwd` of a session is
`cwd` on its `session.started` record.

| Case line | Command | Expected | Observed |
| --- | --- | --- | --- |
| TC-4.1-01:95 | `python3 -c '... print(s["display_name"], s["cwd"])' .../tc-4101-sessions.json` | `Ganyu /tmp/cfuat-37/home/work/lab-1/validator` | `KeyError: 'cwd'`; the entry holds `"display_name": "Ganyu"`, `"pid": 1381`, `"status": "starting"` |

### 4. A Lab Agent's records are read from the shared `agents/` folder (2 assertions)

D25 (`runtime/celestia/shared/domain/rules/record_files.py:74-77`, `agent_dir`) puts a Lab Agent under
`labs/<lab>/agents/<id>/`. Both cases read `agents/lab-1-validator/sessions.jsonl`.

| Case line | Command | Expected | Observed |
| --- | --- | --- | --- |
| TC-4.1-01:96 | `python3 -c '... print(r["kind"], r["display_name"], r["cwd"])' .../tc-4101-validator-sessions.jsonl` | `session.started Ganyu /tmp/cfuat-37/home/work/lab-1/validator` | `FileNotFoundError` on `.../.factory/agents/lab-1-validator/sessions.jsonl`; the record is at `.factory/labs/lab-1/agents/lab-1-validator/sessions.jsonl` and reads `session.started Ganyu /tmp/cfuat-37/home/work/lab-1/validator` (`tc-4101-d25-validator-sessions.jsonl`) |
| TC-4.1-05:112 | `python3 -c '... print(r["agent_id"], r["end_reason"], r["final_save"])' .../tc-4105-validator-sessions.jsonl` | `lab-1-validator lab-destroyed False` | the `cp` of the wrong path left no file, so `FileNotFoundError`; `.factory/labs/lab-1/agents/lab-1-validator/sessions.jsonl` holds `{"kind":"session.ended","agent_id":"lab-1-validator","end_reason":"lab-destroyed","compactions":0,"final_save":false}` (`tc-4105-d25-validator-sessions.jsonl:2`) |

### 5. `grep` for a record field expects `": "` (2 assertions)

Records are written with compact separators (`json.dumps` default), so the key and value have no space.

| Case line | Command | Expected | Observed |
| --- | --- | --- | --- |
| TC-4.1-01:98 | `grep -c '"item": "request-outcome"' .../tc-4101-dm-inbox.jsonl` | `1` | `0`; the file holds `{"kind":"inbox.item",...,"item":"request-outcome","ref":"01a1a035-6e68-...","summary":"Lab lab-1 opened for epic-1"}` |
| TC-4.1-05:116 | `grep -c '"outside_key": "lab-destroy:lab-1"' .../tc-4105-requests.jsonl` | `1` | `0`; the file holds `{"kind":"request.done",...,"outcome":"Lab lab-1 closed","outside_key":"lab-destroy:lab-1"}`, and `grep -c '"outside_key":"lab-destroy:lab-1"'` returns `1` |

### 6. TC-4.1-06: the Validator worktree is not at the current `origin/staging` (1 assertion, product finding)

| Case line | Command | Expected | Observed |
| --- | --- | --- | --- |
| TC-4.1-06:86 | `diff "$RUN_DIR/evidence/tc-4106-worktree-head.txt" "$RUN_DIR/evidence/tc-4106-staging-head.txt"; echo $?` | `0` | `1`, with `1c1 < 11f1c2f4bde54063b071efa3c7e89aebe4a220a4 --- > 86bade7f8c713ef89e9358bc863819ea6f6441ec` |

The mechanism, from the second run kept for evidence (`tc-4106-state-log.txt`):

```
--- origin staging/main ---
f3854935361f48ac952c6d5dec999199437e392d      <- origin/staging == origin/main
f3854935361f48ac952c6d5dec999199437e392d
--- work clone refs ---
refs/heads/staging            826f7c53b19003815a8485feecbac92004d3f695
refs/remotes/origin/staging   826f7c53b19003815a8485feecbac92004d3f695
--- gate merge worktree HEAD ---
f3854935361f48ac952c6d5dec999199437e392d
--- validator worktree HEAD ---
826f7c53b19003815a8485feecbac92004d3f695
```

`start` brings `staging` up to `main` (`control/usecases/start_factory_usecase.py:47`, `SyncStagingCommand`), so
`origin/staging` moved to the new head during the harness warm-up; the gate clone followed it (its `merge`
worktree is at `f385493`). The `work` clone never fetched, so its `refs/remotes/origin/staging` stayed at the
earlier commit, and `lab-create` created the Validator worktree from that stale ref:
`delivery/usecases/execute_request_usecase.py:486` calls
`self._git.worktree_add_detached(self._home.work, worktree, REMOTE_STAGING_BRANCH)` with no fetch first. The Lab
therefore validates an older `staging` than the one the rest of the run builds on. The case's expectation matches
AD-7 ("worktree per Lab … detached at `origin/staging`"); the code does not.

## Product defects

One. TC-4.1-06, above: `work/lab-1/validator` is detached at the stale `origin/staging` of the `work` clone, not
at the `origin/staging` head at Lab open. Evidence: `tc-4106-state-log.txt`, `tc-4106-worktree-head.txt` line 1
(`11f1c2f4bde54063b071efa3c7e89aebe4a220a4`), `tc-4106-staging-head.txt` line 1
(`86bade7f8c713ef89e9358bc863819ea6f6441ec`); code line `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:486`.

Every other Story 4.1 behaviour the six cases exercise was observed correct: the `lab.created` record with the
three names, `term_set: teyvat` and `port_base: 4100`; the Lab folder; the private `lab-1-general`
Channel and its three members; the `Ganyu` tmux tab; the DM's `request-outcome` inbox item; `CF406` at
`max_labs` with nothing written; `CF407` for a case-folded used name; `CF405` while a Story holds the Lab, live
record or archived; `CF405` keeping the Validator alive; `lab.destroyed`, the `session` stop order, the
`session.ended` with `end_reason: lab-destroyed` and `final_save: false`, the kept Lab folder, the deleted
`stop.json`, and `CF101` on a create for a closed slot.

## Environment notes

- The guest's non-interactive `PATH` has no `uv` or `tmux`; every command ran with
  `PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin`, which is what `harness/env.sh` sets plus Homebrew.
- `PROJECT_ROOT` was exported as `/Users/admin/celestia-factory` because the guest checkout has no `.git`, so
  `env.sh`'s `git rev-parse --show-toplevel` fallback cannot answer.
- No real `gh`, no keychain, no product repo and no User tmux server was touched. No real Claude Code turn was
  started; the cases' `claude` stand-in answers `--version` and `agents --json` and then sleeps.
