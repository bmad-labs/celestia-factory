# UAT run 2026-11-10-05 — Story 8.4 stop progress

Guest: `factory-lab` (VM left running), Factory checkout `/Users/admin/celestia-factory`, branch
`story/8.4-stop-progress`, commit `cc5d7d6` (guest tree has no `.git`; the commit is the synced head).
`PROJECT_ROOT` = that checkout. `RUN_DIR` = `$PROJECT_ROOT/tests/uat/run/2026-11-10-05`.
Every guest command ran from a login shell (`zsh -lic`). Each case's `bash` blocks were extracted
verbatim from the case file and sourced unchanged.

| Case | Verdict |
| --- | --- |
| TC-8.4-01 — a stop says who is still saving | **NOT RUN** (its own Given step failed; no stop was started) |
| TC-8.4-03 — an empty stop prints the stopped summary | **PASS** |
| TC-8.4-02 | not run, BLOCKED by design |

---

## TC-8.4-01 — NOT RUN

Failure is inside the case's own Given block, before any `celestia stop`. Evidence:
`evidence/tc-8401-setup-failure.txt`, `evidence/tc-8401-panes.txt`,
`evidence/tc-8401-runner-logs/`.

### Where it stopped

Block 1 of the Given, this step:

```bash
tmux -L celestia list-panes -t uat84 -F '#{window_name} #{pane_pid} #{window_id}' \
  > "$RUN_DIR/evidence/tc-8401-panes.txt"
```

`list-panes` with a **session** target lists the panes of the *current window* only. The five
`new-window -d` calls above it leave `po` as the current window, so the file held one line:

```
po 1189 @0
```

The `python3` step that registers the five Agents then raised:

```
Traceback (most recent call last):
  File "<stdin>", line 18, in <module>
KeyError: 'architect'
```

### What the same tmux shows with `-s`

```
$ tmux -L celestia list-panes -s -t uat84 -F '#{window_name} #{pane_pid} #{window_id}'
po 1189 @0
architect 1191 @1
delivery-manager 1193 @2
review-lead 1198 @3
operations-director 1207 @4
```

tmux is `3.7c`; the 5 case windows plus `po` exist. So the panes exist and the session is sound —
only the `-t`/`-s` flag is wrong. This is a case defect, not a product defect. Not repaired, per
the run rules; fix is the leader's call (add `-s`).

### Assertions of the Given

| Assertion | Expected | Observed | Verdict |
| --- | --- | --- | --- |
| runner answers, five Agent ids in `registry/sessions.json` | five ids | file never written; `python3` raised `KeyError: 'architect'` | FAIL |
| no stop recorded yet (`test ! -f …/stop.json`) | exit 0 | `no` stop.json present, exit 0 | PASS |

### Assertions of the When/Then

Not attempted. No `celestia stop` ran, so headline count, gaps, counts, drop, summary and exit
have no observation. The case is **NOT RUN**, not FAIL on product behaviour.

### State left (FAIL, not cleaned)

- tmux session `uat84` on the Factory's private server `-L celestia`, 5 windows (`po`, `architect`,
  `delivery-manager`, `review-lead`, `operations-director`). One extra duplicate `architect` window
  that this run created while probing the flag was closed again; the session now holds the case's
  own five windows only.
- `$RUN_DIR/home` and `$RUN_DIR/product` were removed afterwards by TC-8.4-03's own prescribed
  cleanup (the two cases share one scratch home). Their content is preserved first:
  `evidence/tc-8401-runner-logs/{runner.out.log,runner.err.log,runner.plist}`. The logs show a
  healthy runner: `runner for cfuat/uat84 serving …/registry/runner.sock`, and only the expected
  "config is invalid, nothing is published" warnings from the deliberately empty `factory.toml`.
- launchd label `dev.celestia.cfuat-uat84.runner`: gone (booted out by the stop in TC-8.4-03).

---

## TC-8.4-03 — PASS

`launchctl bootstrap` printed one line and then the case continued:

```
Bootstrap failed: 5: Input/output error
```

Reason: the label `dev.celestia.cfuat-uat84.runner` was still loaded from TC-8.4-01's Given, which
uses the same `$RUN_DIR/home` and the same label. The runner already running was the one this case
asks for — same `--home`, same `--repo cfuat/uat84`, byte-identical plist. So the case's own
precondition (a live runner on this scratch home) held, and every assertion below was observed
against it. Recorded here so the leader can judge; no command was changed.

### Given

| Assertion | Expected | Observed | Verdict |
| --- | --- | --- | --- |
| `celestia status` exits 0 | exit 0 | `Running. No Agent runs yet.` / `Budget used today: 0 %. 1 health problem.` / `No question for you.`, exit 0 | PASS |
| no session registered | `[]` | `[]` | PASS |
| no stop recorded yet | exit 0 | exit 0 | PASS |

Evidence: `evidence/tc-8403-given-checks.txt`.

### When — `celestia stop` with nothing saving

stdout (`evidence/tc-8403-stop-out.txt`):

```
Stopped. No Agent runs.
Budget used today: 0 %. 1 health problem.
No question for you.
```

stderr: 0 bytes (`evidence/tc-8403-stop-err.txt`). Exit: `exit=0` (`evidence/tc-8403-exit.txt`).
Progress probe (`evidence/tc-8403-progress-count.txt`):

```
…/tc-8403-stop-err.txt:0
…/tc-8403-stop-out.txt:0
grep=1
```

Probe printed `PROGRESS-NONE`. `grep=1` is "no match", not a missing file, so the probe is valid.

### Then

| Assertion | Expected | Observed | Verdict |
| --- | --- | --- | --- |
| first stdout line | `Stopped. No Agent runs.` | `Stopped. No Agent runs.` | PASS |
| exit code | `exit=0` | `exit=0` | PASS |
| no headline, no progress line | `PROGRESS-NONE`, both counts `0`, `grep=1` | `PROGRESS-NONE`, `…:0` / `…:0`, `grep=1` | PASS |
| launchd job gone | `Could not find service` | `Bad request.` / `Could not find service "dev.celestia.cfuat-uat84.runner" in domain for user gui: 501`, `print-exit=113` | PASS |

Record read after the stop (`$RUN_DIR/home/registry/stop.json`, before cleanup):

```json
{
  "stopping": false,
  "mode": "stop",
  "started_at": "2026-11-10T16:57:25Z",
  "sessions": [],
  "finished_at": "2026-11-10T16:57:25Z"
}
```

No session record, `stopping: false`, `finished_at` set — matches the design ref
`modules/control/usecases/stop_factory_usecase.py`.

Evidence: `evidence/tc-8403-then-checks.txt`.

### Cleanup

Ran the case's own cleanup: `launchctl bootout …` (already gone), `rm -rf "$RUN_DIR/home"
"$RUN_DIR/product"`. Exit 0.

---

## Left behind

| Thing | State |
| --- | --- |
| tmux session `uat84` on `-L celestia` | still up, 5 windows — TC-8.4-01's FAIL state, kept for inspection |
| launchd label `dev.celestia.cfuat-uat84.runner` | gone |
| `$RUN_DIR/home`, `$RUN_DIR/product` | removed by TC-8.4-03's cleanup |
| runner for the guest's own Factory home (`bmad-labs-celestia-factory-test`) | running, pids 433 and 629 — pre-existing before this run, not started by either case |
| VM `factory-lab` | running, not stopped by this run |

## Findings

1. **Case defect, TC-8.4-01 Given**: `tmux list-panes -t uat84` must be `list-panes -s -t uat84`
   to list the panes of every window in the session. Without `-s` the registration step raises
   `KeyError: 'architect'` and the case cannot reach the stop. Confirmed on tmux 3.7c with both
   forms in `evidence/tc-8401-setup-failure.txt`.
2. **Case sequencing**: TC-8.4-01 and TC-8.4-03 share one scratch home and one launchd label, so
   running 03 after 01's Given prints `Bootstrap failed: 5`. TC-8.4-03 still ran against the
   equivalent runner; the leader may want a per-case label or an explicit bootout between cases.
