# Story 5.1 UAT run 2026-11-04-15

The Quality Contract app. Five cases: four run, one BLOCKED. Each case builds its own scratch git tree with
a base commit and a head commit, runs the real `quality_app.py` over both worktrees, and reads the JSON bodies
it wrote. Cases run in order, cleaned up after each one.

## Environment

| Fact | Value |
| --- | --- |
| Guest | `factory-lab`, macOS 15.7.7 (24G720), arm64, `Manageds-Virtual-Machine.local`, user `admin` |
| Checkout | `/Users/admin/celestia-factory` (rsync copy; `.git` excluded, so the guest holds no SHA) |
| `PROJECT_ROOT` | `/Users/admin/celestia-factory` |
| `RUN_DIR` | `/tmp/cfuat-run/2026-11-04-15` |
| Host SHA | `b7a4b5545589ffe64e2ee4bed907750d6663e75f` |
| Sync point | host working tree **with the uncommitted Story 5.1 changes** (not the bare SHA). `shasum -a 256` matched host and guest before case 01 for `runtime/celestia/apps/quality_app.py` (`5d793a31…2ce304`) and `runtime/celestia/shared/domain/rules/quality_contract.py` (`d7ee031c…72fa38`) |
| Mode | headless. No desktop step: every assertion reads a JSON body, an exit code or a file |
| Toolchain | `git` 2.39.5 (Apple Git-154), `uv` 0.12.22, Python 3.14.8 (Homebrew, on `PATH` as `python3`) |
| Harness | none needed: each case makes its own scratch tree under `$RUN_DIR` and no runner, Factory home or `cua-vm` is used |

## Results

| Case | Result | Checks | Evidence | Notes |
| --- | --- | --- | --- | --- |
| TC-5.1-01 A passing contract posts the gate | PASS | 6/6 | `evidence/tc-5101-*` | `exit=0`; 8 bodies; one head SHA `0f72c5e8…`; gate `success` "every check passed"; carrier `success` "no weakening" |
| TC-5.1-02 A loosened threshold is a risk flag | PASS | 5/5 | `evidence/tc-5102-*` | `exit=0`; carrier `neutral` with the single line `loosened-quality: coverage-changed-lines 80 -> 60`; gate `success` |
| TC-5.1-03 A not-set check fails the gate | PASS | 5/5 | `evidence/tc-5103-*` | `exit=1`; `factory-quality/types` `failure` "not set"; gate `failure` "failed: factory-quality/types" |
| TC-5.1-04 A removed test is a risk flag | PASS | 5/5 | `evidence/tc-5104-*` | `exit=0`; carrier `neutral` with the single line `weakened-test: tests/test_b.py removed`; gate `success` |
| TC-5.1-05 The workflow posts on the PR head | BLOCKED | — | — | GitHub Actions cannot be enabled on the guest's scratch repo, so no real PR run is possible (`AGENTS.md` §15). Static proof only in `tests/workflows/test_factory_quality_workflow.py` |

Counts: 4 cases run, 4 PASS, 0 product defects, 0 case defects, 1 BLOCKED.

## Observed facts

Case 01, `evidence/tc-5101-app.out`:

```
factory-quality/coverage-changed-lines: success
  85 >= 80
factory-quality: success
  every check passed
quality-weakened: success
  no weakening
exit=0
```

`evidence/tc-5101-assert.txt` prints `bodies: 8`, the eight names, and one SHA set:
`['0f72c5e8ae91d90df26a73a3301fd88780ce39f3']`, which equals the head commit in `evidence/tc-5101-shas.txt`.
The bodies are the six `factory-quality/<check>` runs, `factory-quality`, and `quality-weakened`.

Case 02, `evidence/tc-5102-thresholds.txt` shows the two contracts differ: base `threshold = 80`, head
`threshold = 60`. `evidence/tc-5102-assert.txt` prints `carrier neutral`, `lines: ['loosened-quality:
coverage-changed-lines 80 -> 60']` and `gate success`. The check run itself reports `85 >= 60`, so the
loosened value is what ran.

Case 03, `evidence/tc-5103-assert.txt` prints `types failure reason not set` and
`gate failure failed: factory-quality/types`. The app printed `exit=1` twice: the check-run summary line and
the `echo "exit=$?"` line the case appends.

Case 04, `evidence/tc-5104-tests.txt` shows the base tree holding `test_a.py` and `test_b.py` and the head
tree holding `test_a.py` only. `evidence/tc-5104-assert.txt` prints `carrier neutral`,
`lines: ['weakened-test: tests/test_b.py removed']` and `gate success`.

## Failures

No product defect. No case defect.

## State left behind

Every case removed its worktree and its scratch tree: `work_exists=no` for `work-5101`, `work-5102`,
`work-5103` and `work-5104` after cleanup. `$RUN_DIR` holds `evidence/` only. No `quality_app` process
survives (`pgrep -fl "quality_app|work-510"` prints `none`), no tmux server was started by this run, and no
config value was changed. The VM stays running for the next run.
