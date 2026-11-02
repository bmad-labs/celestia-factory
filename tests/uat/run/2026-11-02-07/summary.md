# UAT run 2026-11-02-07 — Story 3.8 Clear the deferred items Epic 3 can prove

**Cases**: TC-3.8-01 .. TC-3.8-05. Five cases: three pass as written, two fail as written and pass
after the correction named below.
**Environment**: the Tart VM `factory-lab` (macOS 15.7.7, arm64) in the guest
`/Users/admin/celestia-factory`, synced from the host before the run with:

```
rsync -a --delete \
  --exclude .git --exclude _input --exclude __pycache__ \
  --exclude .pytest_cache --exclude .ruff_cache --exclude .factory-runtime \
  -e "ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts" \
  /Users/tannt/Work/GIT/Personal/Sources/celestia-factory/ \
  admin@192.168.64.50:/Users/admin/celestia-factory/
```

**Harness**: TC-3.8-01 uses the installed Factory home
`~/.celestia/bmad-labs-celestia-factory-test` and its `bin/celestia-hook`. TC-3.8-02 to TC-3.8-05 use
the scratch home `/tmp/cfuat-38/home`, served by the real `runner_app.py` from a copy of `runtime/` whose
`config/` loads (the six User keys, the shipped `teyvat` Term Set, the five Profiles, the python preset's
`quality.toml`), with a stand-in `claude` at `/tmp/cfuat-38/tools/claude/2.1.308/claude` that answers
`--version` and `agents --json` from the registry. `setup.py` lays it out; `write-session.py` and
`read-session.py` register and read the case's shell. No GitHub, no keychain, no product repo, no Claude
Code turn, no tmux, no launchd job for the scratch home.
**Not used**: the User's GitHub App key, the User's keychain, the User's own tmux server and iTerm2.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-3.8-01 the hook picks the AD-23 row by branch | PASS | `evidence/tc-3801-verdict.txt`, `evidence/tc-3801-story.json`, `evidence/tc-3801-setup.json`, `evidence/installed-runtime.txt` |
| TC-3.8-02 a socket-addressed `SendMessage` is recorded | FAIL as written, PASS corrected | `evidence/tc-3802-correction.exit`, `evidence/tc-3802-dm.jsonl`, `evidence/tc-3802-unknown.exit`, `evidence/tc-3802-unknown-hook.err` |
| TC-3.8-03 `celestia status` shows the pause reason | PASS with a precondition correction | `evidence/tc-3803-status.txt`, `evidence/tc-3803-status.json`, `evidence/tc-3803-default-reason.txt` |
| TC-3.8-04 an unserved command answers `CF611` | FAIL as written, PASS corrected | `evidence/tc-3804-request.json` (as written), `evidence/tc-3804-corrected.json` (corrected) |
| TC-3.8-05 `records show --path` stops at the bound | PASS | `evidence/tc-3805-show.json`, `evidence/tc-3805-small.json` |

## TC-3.8-01 — steps observed

1. The installed deploy predated Story 3.8 (`runtime.json` named `8eda3c9…`, deployed 2026-11-02T01:57Z),
   so `install-runtime.py` installed the synced tree as a new deploy, `08138816…`, with the installed
   home's own `config/`, `settings/` and `VERSION`, and repointed the shims. The three code files of the
   installed tree hash equal to the host's, so the case ran Story 3.8 code, not the old tree.
2. `setup/ci-workflow` + `Write .github/workflows/ci.yml`: `exit=0`, stdout 0 bytes, stderr 0 bytes.
3. The branch the hook read is `setup/ci-workflow` (`read()` from the worktree's `.git/HEAD`).
4. `story/3-8-row-by-branch` + the same write: one `permissionDecision: "deny"`, one `CF202`.
5. `setup/ci-workflow` + `.factory-runtime/config/factory.toml`: `exit=0`, stdout 0 bytes.
6. The installed runner's own deploy loop re-deployed `8eda3c9…` at 07:11:12, after the case ran at
   07:10:34. The case is one-shot: a re-deploy inside the run would repoint the shim.

## TC-3.8-02 — steps observed

1. As written, the case registers the calling shell as `review-lead` and sends `session_id`
   `1b2c3d4e-…`. The hook answered nothing and its stderr read `the SendMessage report was refused: The
   report names a session this caller is not`; `cp` then failed, because the DM file never appeared. That
   stderr was overwritten by the corrected run; the line is quoted from the session transcript. FAIL.
2. Corrected: the calling shell is `delivery-manager`, a live `sleep` process is the `review-lead`
   session, the address is `uds:/tmp/cc-socks/<review-lead pid>.sock`, and the report carries the
   caller's own session id. Hook `exit=0`, no stdout, no stderr.
3. `channels/dm-delivery-manager-review-lead.jsonl` held one `channel.message`: `from`
   `delivery-manager`, `to` `["review-lead"]`, `via` `send-message`, text `PR 42 is ready at 3f9a1c2`.
4. Unknown pid `99999`: still one line, one `dm-recipient` problem whose message names
   `uds:/tmp/cc-socks/99999.sock`.

## TC-3.8-03 — steps observed

1. `control.json` did not exist: the runner writes it on the first `celestia pause`, and the case has no
   step that creates it. The real `celestia pause` ran first, so the default reason `User asked` was also
   observed before the case's own edit.
2. First line: `Paused. 2 idle. The plan rate limit was reached; the Factory waits for the reset.`
3. `grep -c .` on the output + the `exit=` line: `4`.
4. `status --json`: `paused True`, `rate limit` in `summary`, keys
   `['agents', 'budget_used', 'guard', 'health_problems', 'open_escalations', 'runtime_sha', 'state',
   'summary']`.
5. Default reason `User asked`: first line `Paused. 2 idle.`, no reason.

## TC-3.8-04 — steps observed

1. As written, `celestia request sync-staging --request-id …` answered
   `{"status": "invalid", "code": "CF101", "message": "sync-staging is not a flag of celestia request; run
   celestia request --help"}` and `exit=2`. Verdict FAIL.
2. Corrected to `celestia request --action sync-staging --request-id …` from the same shell, with the
   runner resumed first (TC-3.8-03 left it paused): `{"status": "failed", "code": "CF611", "message":
   "agent.request is not built yet; a later Story adds it, and no Record was changed"}`, `exit=1`, the
   message names `agent.request`, no `CF999` anywhere.
3. This is also the live proof of C5: a bound Delivery Manager session, a real contract method with no
   handler, a named Factory code.

## TC-3.8-05 — steps observed

1. 90,000-character page: `exit=0`, `text` exactly 75,000 characters, `message`
   `Stopped at the 25,000-token cap: returned the first 75,000 characters of wiki/uat-big.md; the rest is
   cut`.
2. A page inside the bound (`short page`): `message` `Done`, `text` `short page\n`.

## Case defects

| File:line | Defect |
| --- | --- |
| `tests/uat/testcases/TC-3.8-02-socket-addressed-message-recorded.md:34-35` | Registers the calling shell as `review-lead`, but the case's own Then (`:57`) expects `from delivery-manager`. The sender is the bound caller (`observing_controller.py:42`), so the receiver must be a second registered session. |
| `tests/uat/testcases/TC-3.8-02-socket-addressed-message-recorded.md:39` | Hardcodes `session_id` `1b2c3d4e-…`, which no registered session has; `observing_controller.py:40` refuses a report whose session id is not the caller's. |
| `tests/uat/testcases/TC-3.8-02-socket-addressed-message-recorded.md:35` | Calls `read-session.py` and uses its answer as the pid. TC-2.9's copy prints the session id; the case needs the pid. |
| `tests/uat/testcases/TC-3.8-03-status-shows-the-pause-reason.md:28` | `json.load` on `control.json`, which does not exist until the first `celestia pause`; no step creates it. |
| `tests/uat/testcases/TC-3.8-04-unserved-command-answers-cf611.md:30` | `celestia request sync-staging` passes the action as a positional; the generated CLI takes `--action sync-staging`. |
| `tests/uat/testcases/TC-3.8-01-hook-picks-the-row-by-branch.md:12-13` | Names the installed shim but not the deploy it must name: on a guest whose runtime predates the Story the case tests old code. |

## Guest and host hashes

Guest hashes are from `/Users/admin/celestia-factory` after the rsync; host hashes from the checkout.

| File | Host | Guest |
| --- | --- | --- |
| `TC-3.8-01-…md` | `474835bf…` | `474835bf…` |
| `TC-3.8-02-…md` | `6ac0d8fa…` | `6ac0d8fa…` |
| `TC-3.8-03-…md` | `9ca97759…` | `9ca97759…` |
| `TC-3.8-04-…md` | `2dcf1a16…` | `2dcf1a16…` |
| `TC-3.8-05-…md` | `37d1b2d3…` | `37d1b2d3…` |
| `runtime/celestia/apps/hook_app.py` | `29f771b9…` | `29f771b9…` |
| `runtime/celestia/shared/domain/rules/protected_path.py` | `967bc0c2…` | `967bc0c2…` |
| `runtime/celestia/shared/transports/hooks/worktree_branch.py` | `682393c3…` | `682393c3…` |
| `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py` | `fe941c8c…` | `fe941c8c…` |
| `runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py` | `a78f4eb8…` | `a78f4eb8…` |
| `runtime/celestia/shared/domain/rules/display_names.py` | `5788c0f9…` | `5788c0f9…` |
| `runtime/celestia/shared/transports/rpc/rpc_server.py` | `92677811…` | `92677811…` |
| `runtime/celestia/utils/error_codes.py` | `b0684eaf…` | `b0684eaf…` |
| installed deploy `08138816…/celestia/apps/hook_app.py` | `29f771b9…` | `29f771b9…` |
| installed deploy `08138816…/…/protected_path.py` | `967bc0c2…` | `967bc0c2…` |
| installed deploy `08138816…/…/worktree_branch.py` | `682393c3…` | `682393c3…` |
| installed deploy `08138816…/…/check_tool_use_usecase.py` | `fe941c8c…` | `fe941c8c…` |

## C7 — `claude agents --json` and the Factory `CLAUDE_CONFIG_DIR`

Evidence: `evidence/c7-agents.txt`.

1. A real Claude Code 2.1.308 session (`--session-id 7c1a2b3d-…`, name `C7probe`) started with
   `CLAUDE_CONFIG_DIR=<installed home>/claude`. While it ran, `claude agents --json` with that folder
   listed it (`pid 2161`, `status idle`).
2. The same command without `CLAUDE_CONFIG_DIR`, while that session still ran, printed `[]`. The list is
   scoped to one config folder; the User's folder cannot see the Factory's session and the reverse.
3. The runner's own API (`ClaudeCliProcessApi.agents`, `claude_cli_process_api.py:57-63`) with no
   `CLAUDE_CONFIG_DIR` in the parent environment answered the same session, so the API sets the folder.
4. Cause of the 2026-11-03 observation: that line was measured by hand outside the Factory with the User's
   `~/.claude` (the note names the User's cwd `~/Work/GIT/client/Sources/labs`), not by the runner. The
   Factory's `claude/projects/` holds the five role folders, so the five sessions did run on that config.
   No code change: the runner's call is right.

## C8 — `celestia stop` with five idle sessions

Evidence: `evidence/c8-elapsed.txt`, `evidence/c8-stop.json`, `evidence/runner.log`.

1. Five `sleep 900` processes registered as the five Roles, a runner serving `/tmp/cfuat-38/home`, and a
   launchd label holding `dev.celestia.bmad-labs-celestia-factory-test.runner`.
2. `celestia stop` took **192 s**. The runner log reads `stopping 5 session(s)` at 07:14:46, five
   `no final save within 180 s before stop` warnings at 07:17:47, five `pid … ends` at 07:17:57, then
   `every session ended; the Factory is stopped`.
3. It is not a hang: 180 s `FINAL_SAVE_TIMEOUT` + 10 s `SHUTDOWN_GRACE` + one tick, and the CLI's own
   `STOP_WAIT` is 205 s (`timings.py:39,19,72`). The 2026-11-02 note "over three minutes and was killed"
   is this window, stopped just before its end.
4. `celestia stop` exited 1 with `CF601 launchd did not unload the Factory runner: Boot-out failed: 3: No
   such process`. That is this run's own doing: the label was booted out of the earlier job, and the
   dummy job that held it did not load. It is not a product defect; the safe-stop wait is the 192 s.

## Restored after the run

- The installed home's deploy is back to `8eda3c9…` with its original digest `2e3339…`; the Story 3.8
  tree `08138816…` was removed. `registry/runtime.json` `deployed_at` reads `2026-11-02T07:11:12Z`
  because the installed runner's own deploy loop rewrote the record at that time.
- The guest's own Factory runner launchd job, which the C8 label handling booted out, is bootstrapped
  again and running (`launchctl print` state `running`).
- `/tmp/cfuat-38`, the C7 tmux server `cf38` and the case repos were removed; the scratch runner was
  stopped.
