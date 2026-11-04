# Story 4.10 UAT run 2026-11-04-12

Shared Agents see Lab work in progress. Four cases, in order, one harness home per case. Case 04 reads the
checkout and starts nothing.

## Environment

| Fact | Value |
| --- | --- |
| Guest | `factory-lab`, macOS 15.7.7 (24G720), arm64, `Manageds-Virtual-Machine.local`, user `admin` |
| Checkout | `/Users/admin/celestia-factory` (rsync copy; `.git` excluded) |
| `PROJECT_ROOT` | `/Users/admin/celestia-factory` |
| `RUN_DIR` | `/tmp/cfuat-run/2026-11-04-12` |
| Host SHA | `cf7c950b404d555416cc8515c5554340689c48ce` — "merge: Story 4.9, park a waiting Story" |
| Sync point | host working tree **with the uncommitted Story 4.10 changes** (not the bare SHA). `shasum -a 256` matched host and guest for `runtime/celestia/modules/delivery/usecases/refresh_worktrees_usecase.py`, `runtime/celestia/modules/story/usecases/list_worktrees_usecase.py`, `runtime/celestia/shared/domain/rules/render_settings.py`, `tests/uat/harness/story-3-7/env.sh`, `skills/factory-dev/SKILL.md` before case 01 |
| Mode | headless. No desktop step: every assertion reads a record, a file, a tmux list or a CLI answer |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, rebuilt `fresh` for cases 01 to 03 |

## Results

| Case | Result | Checks | Evidence | Notes |
| --- | --- | --- | --- | --- |
| TC-4.10-01 `worktrees.json` follows the worktree | FAIL | 2/6 (2 more pass only because the file is gone) | `evidence/tc-4101-*` | The seeded file was moved to `archive/rejected/` before the refresh read it. Case defect: the journal append cannot reach a running runner |
| TC-4.10-02 A shared Agent lists, a Lab Agent is refused | PASS | 7/7 | `evidence/tc-4102-*` | `ok 2`, `['lab-1'] True`, `[True] [None]`, `CF201` + `exit=3`, no `worktrees` in the refusal |
| TC-4.10-03 Settings allow the Lab read, argv holds no `--add-dir` | FAIL | 3/8 | `evidence/tc-4103-*` | No tick relaunched the PO, so no settings file and no argv row. Case defect: no tmux server, so the tick keeps every status. Diagnostic with a `factory` session passed all five checks |
| TC-4.10-04 The Dev and Validator skills name their own Lab only | PASS | 5/5 | `evidence/tc-4104-*` | Both Lab skills `own=True nothing-else=True another=True cf201=True shared=False`; two `## Your Lab only` sections; five shared skills hold the read rule |

Counts: 4 cases run, 2 PASS, 2 FAIL, 0 BLOCKED, 0 product defects, 2 case defects.

Both failures are case defects. The product kept its documented behaviour in each one: it rejected a
`.factory/` file it did not write (AD-5), and it kept every session status when `tmux list-windows` failed
(AD-1). The Story's own behaviour is proven for case 02 and case 04, and by diagnostic for case 03.
Case 01's behaviour (one loop rewrites `head` and `dirty`) is not proven by this run.

## Failures

### TC-4.10-01 — the seeded `worktrees.json` never reaches the loop

The Given seeds `gate/state/.factory/worktrees.json` and then appends `worktrees.json` to
`registry/write-journal.txt`. The runner had already read that journal into memory, so the append is
invisible to it, and `commit_state` treats the seeded file as a stray. The file was moved to
`archive/rejected/` before the first refresh read it, so every later read answered `No such file or
directory`.

Command (verbatim from the case, the wait for `dirty` and the copy):

```bash
for _ in $(seq 1 40); do
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["worktrees"][0]["dirty"])' \
    "$WORKTREES" 2>/dev/null | grep -qx True && break
  sleep 5
done
cp "$WORKTREES" "$RUN_DIR/evidence/tc-4101-worktrees.json"
```

Observed, twice:

```
cp: /tmp/cfuat-37/home/gate/state/.factory/worktrees.json: No such file or directory
```

The runner's own line (`evidence/tc-4101-runner-reject.txt`, a copy of line 26 of case 01's `runner.log`,
which case 02 and case 03 overwrote):

```
2026-11-04 03:51:46,531 WARNING celestia.modules.publishing.usecases.commit_state_usecase: rejected a change the runner did not write: .factory/worktrees.json (kept as .factory/archive/rejected/20261104T035146530936Z/.factory/worktrees.json)
```

The archived file still holds the seed, `head` `c2637ad…` and `dirty: false`
(`evidence/tc-4101-archive-rejected.json`), so the refresh never rewrote it.

Cause: `FileWriteJournal` reads its path set once and keeps it
(`runtime/celestia/shared/files/repositories/file_write_journal.py:41-51`), and `clear()` replaces that set
with an empty one. An append from outside the runner process is lost at the next commit. The test plan
already records the working shape for the 4.5 cases: stop the runner, seed, add the journal line, start it
again.

Case 02 appends to the same journal and passed, but for the same reason it is racy: its `celestia worktree
list` calls landed before the next tick rejected the file.

### TC-4.10-03 — no tick ends and relaunches the dead-pid PO session

The case registers the PO with a pid that is gone and expects one tick to end it as a closed window and
launch it again. `start-harness.sh fresh` kills the private tmux server and nothing starts one, so
`tmux list-windows` fails and the tick keeps every status.

Command (verbatim from the case):

```bash
for _ in $(seq 1 40); do test -s "$FACTORY_HOME/registry/claude-argv.jsonl" && break; sleep 5; done
cp "$FACTORY_HOME/registry/claude-argv.jsonl" "$RUN_DIR/evidence/tc-4103-argv.jsonl"
cp "$FACTORY_HOME/settings/po.json" "$RUN_DIR/evidence/tc-4103-po-settings.json"
```

Observed after the 200 s wait:

```
cp: /tmp/cfuat-37/home/registry/claude-argv.jsonl: No such file or directory
cp: /tmp/cfuat-37/home/settings/po.json: No such file or directory
error connecting to /private/tmp/tmux-501/celestia (No such file or directory)
```

The runner wrote 56 copies of this line (`evidence/tc-4103-tmux-warnings.txt`, `evidence/runner.log`):

```
2026-11-04 03:54:28,994 WARNING celestia.modules.sessions.usecases.refresh_session_status_usecase: the tmux windows did not read, every session status is kept: tmux list-windows failed: error connecting to /private/tmp/tmux-501/celestia (No such file or directory)
```

`evidence/tc-4103-sessions.json` still holds the one PO entry with pid 4957 and no `session.ended` record
exists.

Cause: `RefreshSessionStatusUseCase.execute` returns `statuses_kept=True` when `self._tmux.windows()`
raises (`runtime/celestia/modules/sessions/usecases/refresh_session_status_usecase.py:129-132`). The test
plan already records the same trap for the 4.5 pane cases, which create the `factory` session first.

Diagnostic, run after the case failed and not part of it: one `tmux -L celestia new-session -d -s factory -n
other 'sleep 600'` made `windows()` answer, and the next tick wrote `session.ended` `window-closed` and
`session.started` for the PO. Then all five case checks held
(`evidence/tc-4103-diagnostic-checks.txt`):

```
D1 rows: 1 settings path in argv: True
D2 allow rule: True ['Read(//tmp/cfuat-37/home/work/lab-*/**)']
D3 shape: True True
D4 --add-dir rows: 0
```
