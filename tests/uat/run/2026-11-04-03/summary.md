# Story 4.5 UAT run 2026-11-04-03

The eight Story 4.5 cases on the Tart VM `factory-lab`, in order, after the corrections that followed run
`2026-11-04-02`. Two cases pass as written. Six fail on one case defect that the corrections did not fix:
the pane line runs after `start-harness.sh fresh` killed the tmux server, so no `factory` session exists.
A probe run of each failed case adds one setup line and nothing else; on that probe every product assertion
holds except one wrong exit code in TC-4.5-08.

No product defect was found. No real Claude Code turn was started. No real GitHub, keychain, product repo
or User tmux server was touched.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab` with the GUI window, `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `9099383124b702304bd3117219346e5c8ec25a1f` (`docs(uat): use the guest desktop when a case needs it`), on `feat/4-5-read-build-result-and-open-story-pr`, 32 modified paths in the working tree |
| Sync point | the host working tree. `shasum -a 256` matched host and guest for `runtime/celestia/shared/domain/rules/build_result.py` (`51420a6e…`), `runtime/celestia/apps/runner_app.py` (`e30c41b6…`), `tests/uat/harness/story-3-7/write-session.py` (`eafc80ce…`), `TC-4.5-01-…md` (`c44301ba…`) and `TC-4.5-08-…md` (`8ad1440b…`) |
| Guest toolchain | `node v26.10.0`, `uv 0.12.22`, `tmux 3.7c`, `python3 3.14.8` |
| Boot | GUI window. No desktop step was needed: every assertion is settled by a record, a file, tmux text or the `gh` stand-in log |
| Run folder | guest `/tmp/cfuat-run/2026-11-04-03` → host `tests/uat/run/2026-11-04-03/evidence` (96 files) |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in each Given, `stop-harness.sh` in each Cleanup |
| VM at the end | running, as told. `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37` process runs, `tmux -L celestia` answers `no server running` |

Deviations, all stated in the case results below:

1. After each verbatim run, one probe ran the same script with one added line after `. "$HARNESS/env.sh"`:
   `tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log`
   This is the line the plan's own Setup block holds (`tests/uat/test-plan.md:128`). Nothing else changed.
   The verbatim result is the verdict; the probe separates a case defect from a product defect.
2. The product runner for `/Users/admin/uat/celestia-factory-test` (pid 477) was already running before this
   run. It is not from these cases and was left alone.

## Result

| Case | Result | The observation that decided it | Checks |
| --- | --- | --- | --- |
| TC-4.5-01 | FAIL — case defect | `tmux -L celestia new-window -t factory` answers `no server running on /private/tmp/tmux-501/celestia`, so no pane, no session, no `Stop` run. Probe: 12/12 checks, one `in-review` result, one DM item, `session.ended story-end` = 1, notice = 1 | 5/12 |
| TC-4.5-02 | FAIL — case defect | Same pane failure. Probe: 11/11, one `blocked`, reason `status stayed in-progress: no flip to in-review`, one DM item | 5/11 |
| TC-4.5-03 | FAIL — case defect | Same pane failure. Probe: 11/11, one `blocked`, reason names `.ai-aftifacts/implementation-artifacts/sprint-status.yaml`, one DM item | 5/11 |
| TC-4.5-04 | FAIL — case defect | Same pane failure. Probe: 11/11, one `blocked`, reason names both spec files, one DM item | 5/11 |
| TC-4.5-05 | PASS | One pass committed the seeded log (`895a486 state: 2026-11-03T18:37:08…`), kept one `run.build-result`, moved no state, opened no window, started no session | 9/9 |
| TC-4.5-06 | PASS | One pass re-dispatched the `claimed` Story: window `Domain 1 Dev Agent` at `/private/tmp/cfuat-37/home/work/lab-1/story-4-5`, one `lab-1-dev` session, no result, still `claimed` | 9/9 |
| TC-4.5-07 | FAIL — case defect | Same pane failure. Probe: 9/9, both files moved to `runs/4-5/`, `evidence` names both, `dirty: false` | 4/9 |
| TC-4.5-08 | FAIL — case defect | Same pane failure, and the "origin lacks branch" check expects `1` while `git rev-parse --verify` exits `128`. Probe: 11/12, the only miss is that exit code; `ok ['base', 'pr', 'url']`, base `staging`, one `pr create`, title `4-5: read the build result`, `Closes #40` | 3/12 |

Counts: 2 PASS, 6 FAIL, 0 BLOCKED. 84 checks ran, 45 PASS, 39 FAIL. Probe runs: 66 checks, 65 PASS.

Two weaknesses, not counted as failures:

- TC-4.5-05 compares `tmux list-windows` before and after. With no server, both files hold the same error
  line, so the diff passes without proving anything. The session count carries that check.
- The pane line of every pane case needs the `factory` session. `start-harness.sh fresh` kills the server
  and never makes it again.

## Failures

### 1. Cases 01, 02, 03, 04, 07, 08: the pane line runs with no tmux server

Command, from the Given of each case:

```bash
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4501)
```

Observed line, from `evidence/tc-4501-run.txt`:

```
no server running on /private/tmp/tmux-501/celestia
```

`start-harness.sh fresh` runs `tmux -L celestia kill-server` (`tests/uat/harness/story-3-7/start-harness.sh:19`)
and nothing makes the `factory` session again until a dispatch calls `ensure_session`
(`runtime/celestia/shared/api/impl/tmux_cli_api.py:42`). So `PANE_ID` is empty, and every later step fails:

```
CHECK session id is one uuid             FAIL  expected=[1] actual=[0]
FileNotFoundError: [Errno 2] No such file or directory: '/tmp/cfuat-37/home/registry/sessions.json'
```

In TC-4.5-08 the empty pid reaches the harness stand-in:

```
File "/Users/admin/celestia-factory/tests/uat/harness/story-3-7/write-session.py", line 13, in <module>
    int(os.environ["SESSION_PID"]),
ValueError: invalid literal for int() with base 10: ''
```

With the one setup line added, every product assertion of cases 01, 02, 03, 04 and 07 holds.

### 2. TC-4.5-08: the "origin lacks branch" check expects exit `1`, git exits `128`

Command, from the Given of TC-4.5-08:

```bash
git --git-dir "$UAT_ORIGIN" rev-parse --verify refs/heads/story/4-5-build > /dev/null; echo $?
```

Observed line, from `evidence/tc-4508-probe-run.txt`:

```
CHECK origin lacks branch                FAIL  expected=[1] actual=[128]
```

The case says this prints `1`. `git rev-parse --verify` exits `128` on a missing ref. Add `--quiet` (then the
exit is `1`) or expect `128`. The product is right: the branch is on the origin only after the push, and
`CHECK origin has branch … actual=[0]` holds.
