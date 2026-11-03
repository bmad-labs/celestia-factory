# Story 4.4 UAT run 2026-11-03-13

The six Story 4.4 cases on the Tart VM `factory-lab`. The two cases that need no model turn ran as
written; only `PROJECT_ROOT` and `RUN_DIR` were substituted. One passes, one fails one verification
line, and four stay BLOCKED for a real `bmad-build-auto` run at the User's provider cost.

A real Claude Code turn was never started. No GitHub, keychain, product repo or User tmux server was
touched.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab`, `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `f998607acac4eddd8cc4f424fc47eefe2708a897` (`merge: Story 4.3, dispatch a fresh Dev Agent per Story`), on `feat/4-4-bmad-build-auto-in-review`, 22 modified or untracked paths in the working tree |
| Sync point | the host working tree. `rsync -rcn --delete` host → guest (excluding `.git`, `_input`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, `.factory-runtime`) reported no content difference, only skipped symlinks (`.venv/bin/python*`, `.claude/skills/exa-search`, one run-folder home link) |
| Guest toolchain | `node v26.10.0`, `npm 11.19.1`, `uv 0.12.22`, `tmux 3.7c`, `python3 3.14.8` |
| Run folder | guest `/tmp/cfuat-run/2026-11-03-13` → host `tests/uat/run/2026-11-03-13/evidence` (18 files) |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in TC-4.4-06's Given, `stop-harness.sh` in its Cleanup |
| VM at the end | running, as told. Nothing from this run is left live: `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37` process runs, `tmux -L celestia` reports `no server running`, and `$RUN_DIR/product` is removed. One runner that serves the guest's own scratch install (`--home /Users/admin/.celestia/bmad-labs-celestia-factory-test`) was already running and was left alone |

Deviation, TC-4.4-06 only: the case's Given creates a window with `tmux -L celestia new-window -t factory`
and never creates the `factory` session the plan's Setup commands create. The session was created first
with the plan line `tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia
new-session -d -s factory -n runner-log`. Every case line then ran unchanged.

## Result

| Case | Result | The one observation that decided it | Evidence files |
| --- | --- | --- | --- |
| TC-4.4-01 | BLOCKED | Needs one real `bmad-build-auto` run on the pinned Claude Code 2.1.308, at the provider's cost. No agent may spend that turn; the User runs this case | — |
| TC-4.4-02 | BLOCKED | Same real run: a missing `epic-4-context.md` can only halt a live build | — |
| TC-4.4-03 | BLOCKED | Same real run: trust of a stale-looking context shows only in a live build | — |
| TC-4.4-04 | FAIL | Installer exit `0`, override `cmp` exit `0`, one `read and follow` line, exactly two lenses `Edge Case Hunter` and `Verification Gap Reviewer`, no blanked lens, `FACTORY_RESULT status=` once — but `grep -c 'epic context missing'` printed `2`, not `1` (10/11 checks) | `evidence/tc-4404-checks.txt`, `tc-4404-install.txt`, `tc-4404-render.txt`, `tc-4404-lenses.txt`, `tc-4404-workflow.md`, `tc-4404-override.txt` |
| TC-4.4-05 | BLOCKED | Same real run: the plan in the spec and the first code commit's trailers exist only in a live build | — |
| TC-4.4-06 | PASS | The context write was denied `PreToolUse deny True` with `CF202`, the hook exited `0`, one `guard.alert` read `protected-path lab-1-dev True`, `epic-4-context.md` kept its committed line, and the own spec write exited `0` with an empty JSON body (9/9 checks) | `evidence/tc-4406-checks.txt`, `tc-4406-harness.txt`, `tc-4406-pane.txt`, `tc-4406-session.txt`, `tc-4406-context.json`, `tc-4406-context.exit`, `tc-4406-own.json`, `tc-4406-own.exit`, `tc-4406-*-input.json` |

Counts: 1 PASS, 1 FAIL, 4 BLOCKED. 20 checks ran, 19 PASS, 1 FAIL.

## Failures

### 1. TC-4.4-04 line 66: `grep -c 'epic context missing'` counts two lines, the case expects one

The command and its observed output, from `evidence/tc-4404-checks.txt`:

```
$ grep -c 'epic context missing' "$RUN_DIR/evidence/tc-4404-workflow.md"
2
```

Both matching lines are correct for the rendered workflow, so this is a case check that is too loose,
not a product defect. `evidence/tc-4404-workflow.md` carries the two facts and the hand-off:

- line 94, the persistent fact `bmad-custom/bmad-build-auto.toml:11` renders, ends
  `If it is missing or invalid, HALT `blocked` with `epic context missing`; never compile it.`
- line 49, the `on_complete` text `bmad-custom/bmad-build-auto.toml:18` renders, names the same
  blocking condition on purpose: `... is the same `blocked` outcome with blocking condition `epic
  context missing`, because a Lab run never compiles the epic context ...`

The other ten checks pass, so acceptance criterion 3 holds: two lenses render, both facts land, and
`FACTORY_RESULT status=` appears once. The case needs its check tightened to the fact's own line, for
example `grep -c '^- Celestia Factory Lab run. The epic context is read, never compiled.'` = `1`.
