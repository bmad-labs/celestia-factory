# UAT run 2026-11-11-01 — Story 8.4 stop progress (rerun on fixed case)

Guest: `factory-lab` (VM up, not started or stopped by this run), Factory checkout
`/Users/admin/celestia-factory`, branch `story/8.4-stop-progress`, commit `cc5d7d6`. The guest tree has no
`.git`; the commit is the synced head of the case files.
`PROJECT_ROOT` = that checkout. `RUN_DIR` = `$PROJECT_ROOT/tests/uat/run/2026-11-11-01`.
Every guest command ran from a login shell (`zsh -lic`). Each case's `bash` blocks were extracted
verbatim from the case file and sourced unchanged; nothing in a case was edited.
Run `2026-11-10-05` stays as history.

| Case | Verdict |
| --- | --- |
| TC-8.4-01 — a stop says who is still saving | **PASS** |
| TC-8.4-03 — an empty stop prints the stopped summary | **PASS** |
| TC-8.4-02 | not run, BLOCKED by design |

The `list-panes -s` fix at `TC-8.4-01:104` is present in the guest copy and the case reached the stop.

---

## TC-8.4-01 — PASS

### Preconditions

| Check | Expected | Observed | Verdict |
| --- | --- | --- | --- |
| `runner_app.py` in `PROJECT_ROOT` | `0` | `precond-runner-app=0` | PASS |
| `$RUN_DIR/evidence/` exists | listing | empty at start, created by the case | PASS |
| VM `factory-lab` up | `is on` | `tart-box: factory-lab is running (pid 97992) at 192.168.64.50` | PASS |

### Given

`launchctl bootstrap` printed nothing; the socket wait met on attempt 2 after 1 s; the registration step
printed `registered ['architect', 'delivery-manager', 'operations-director', 'po', 'review-lead']`.
Panes seen with `-s` (`evidence/tc-8401-panes.txt`):

```
po 3405 @0
architect 3408 @1
delivery-manager 3411 @2
review-lead 3418 @3
operations-director 3426 @4
```

| Assertion | Expected | Observed | Verdict |
| --- | --- | --- | --- |
| runner answers, five Agent ids registered | five ids | `['architect', 'delivery-manager', 'operations-director', 'po', 'review-lead']` | PASS |
| no stop recorded yet (`test ! -f …/stop.json`) | exit 0 | `notstop-exit=0` | PASS |

### When

`celestia stop` with five saving Agents; two saves sent after the first progress line.

| Evidence | Observed |
| --- | --- |
| wait for first `Waited` line | met after 3 s |
| wait for a count of 3 or fewer | met after 2 s, right after the two `final-save` sends |
| wait for the CLI to exit | met after 188 s |
| `stop.json` before the saves (`tc-8401-stop-record-notice.json`) | `"stopping": true`, `mode: stop`, `started_at 2026-11-10T17:02:06Z`, five sessions at `phase: notice` |
| `stop.json` after the saves (`tc-8401-stop-record-saved.json`) | `po` and `architect` also hold `final_save_at: 2026-11-10T17:02:09Z`; the other three hold `phase: notice` only |

First stderr line:

```
1794330126.39 Stopping. Each Agent saves its work first. Health problems: factory.toml: required settings are empty: budget_usd_per_day, user_priorities_path, user_github_login, github_app_id, github_installation_id, board_project_number.
```

The health clause follows the headline, which the case allows. Standard output
(`evidence/tc-8401-stop-out.txt`):

```
Stopped. No Agent runs.
Budget used today: 0 %. 1 health problem.
No question for you.
```

`evidence/tc-8401-checks.txt` (95 progress lines, 94 gaps, all `2.0`–`2.18` s):

```
headline True
headline-count 1
lines 95
gap-ok True
count-drops True
saved True
drop-seconds 4.0299999713897705
drop-inside-180 True
summary Stopped. No Agent runs.
exit exit=0
checks-ok True
```

### Then

| Assertion | Expected | Observed | Verdict |
| --- | --- | --- | --- |
| exactly one line begins with the headline, and it is first | `headline True`, `headline-count 1` | `headline True`, `headline-count 1` | PASS |
| no gap above 5 s, from fractional stamps | `gap-ok True`, no gap > 5.0 | `gap-ok True`; largest gap `2.18` | PASS |
| first count is 5, a later count is 3 or fewer, after the two saves | `counts` start `5`, `count-drops True`, `saved True`, `drop-inside-180 True` | `counts [5, 3, 3, …]`; `count-drops True`; `saved True`; drop at `4.03` s | PASS |
| stop answers `Stopped. No Agent runs.`, exit 0 | `summary Stopped. No Agent runs.`, `exit exit=0` | both, exactly | PASS |
| every check holds at once | `checks-ok True` | `checks-ok True` | PASS |

### Cleanup (PASS)

Ran the case's own commands: `launchctl bootout`, `tmux -L celestia kill-session -t uat84`,
`rm -f …/tc-8401-progress.fifo`, `rm -rf "$RUN_DIR/home" "$RUN_DIR/product"`. Exit 0.
The runner logs and plist were copied into `evidence/tc-8401-runner-logs/` before the removal.

---

## TC-8.4-03 — PASS

### Preconditions

| Check | Expected | Observed | Verdict |
| --- | --- | --- | --- |
| `runner_app.py` in `PROJECT_ROOT` | `0` | `precond-runner-app=0` | PASS |
| `$RUN_DIR/evidence/` exists | listing | the 8 TC-8.4-01 files | PASS |
| VM `factory-lab` up | `is on` | same VM as above | PASS |

### Given

`launchctl bootstrap` printed nothing this time; the previous case's bootout left no job, so no
`Bootstrap failed: 5`. Socket wait met on attempt 2 after 1 s.

| Assertion | Expected | Observed | Verdict |
| --- | --- | --- | --- |
| `celestia status` exits 0 | exit 0 | `Running. No Agent runs yet.` / `Budget used today: 0 %. 1 health problem.` / `No question for you.`, `status-exit=0` | PASS |
| no session registered | `[]` | `[]` | PASS |
| no stop recorded yet | exit 0 | `notstop-exit=0` | PASS |

Evidence: `evidence/tc-8403-given-checks.txt`.

### When

`celestia stop` with nothing saving. Stdout (`evidence/tc-8403-stop-out.txt`):

```
Stopped. No Agent runs.
Budget used today: 0 %. 1 health problem.
No question for you.
```

Stderr: `0` bytes (`evidence/tc-8403-stop-err.txt`). Exit: `exit=0`.
Probe (`evidence/tc-8403-progress-count.txt`):

```
…/tc-8403-stop-err.txt:0
…/tc-8403-stop-out.txt:0
grep=1
```

Probe printed `PROGRESS-NONE`; `grep=1` is "no match", not a missing file.

### Then

| Assertion | Expected | Observed | Verdict |
| --- | --- | --- | --- |
| first stdout line | `Stopped. No Agent runs.` | `Stopped. No Agent runs.` | PASS |
| exit code | `exit=0` | `exit=0` | PASS |
| no headline, no progress line | `PROGRESS-NONE`, both counts `0`, `grep=1` | `PROGRESS-NONE`, `…:0` / `…:0`, `grep=1` | PASS |
| launchd job gone | `Could not find service` | `Bad request.` / `Could not find service "dev.celestia.cfuat-uat84.runner" in domain for user gui: 501`, `print-exit=113` | PASS |

Stop record, read before cleanup:

```json
{
  "stopping": false,
  "mode": "stop",
  "started_at": "2026-11-10T17:05:39Z",
  "sessions": [],
  "finished_at": "2026-11-10T17:05:39Z"
}
```

Evidence: `evidence/tc-8403-then-checks.txt`.

### Cleanup (PASS)

Ran the case's own commands: `launchctl bootout` (already gone), `rm -rf "$RUN_DIR/home"
"$RUN_DIR/product"`. Exit 0.

---

## Left behind

| Thing | State |
| --- | --- |
| launchd label `dev.celestia.cfuat-uat84.runner` | gone (`launchctl print` exits 113) |
| tmux session `uat84` on `-L celestia` | gone; `list-sessions` answers `no server running`. A stale socket file stays at `/private/tmp/tmux-501/celestia`, as a stopped tmux server leaves it |
| `$RUN_DIR/home`, `$RUN_DIR/product` | removed by each case's own cleanup |
| `$RUN_DIR/evidence/` | 13 files plus `tc-8401-runner-logs/`, copied to this folder |
| guest runner for `bmad-labs-celestia-factory-test` (pids 433, 629) | running, pre-existing before this run, not started by either case |
| VM `factory-lab` | up; this run did not start or stop it |
