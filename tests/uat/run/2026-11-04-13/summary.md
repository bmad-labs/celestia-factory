# UAT run 2026-11-04-13 — Story 4.10 rerun

Rerun of the four Story 4.10 cases after the corrections to TC-4.10-01 and TC-4.10-03.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab`, `Manageds-Virtual-Machine.local`, user `admin`, macOS 15.7.7 |
| Mode | headless (`tart-box start`; no guest window, no `cua-vm` desktop step) |
| Checkout in guest | `/Users/admin/celestia-factory` (no `.git`: the sync excludes it) |
| Host SHA | `cf7c950b404d555416cc8515c5554340689c48ce`, working tree with the Story 4.10 changes uncommitted |
| Sync point | rsync of the host tree before the run; checked by `shasum` equality on `refresh_worktrees_usecase.py` (`b1ff447f…`), `list_worktrees_usecase.py` (`c7baf10f…`) and `render_settings.py` (`4196df2c…`) |
| `PROJECT_ROOT` | `/Users/admin/celestia-factory` |
| `RUN_DIR` | `/tmp/cfuat-run/2026-11-04-13` |
| Harness | `$PROJECT_ROOT/tests/uat/harness/story-3-7/` |
| Real Claude Code turn | none: the harness `claude` stand-in recorded every launch |

## Result

| Case | Result | Checks | Evidence |
| --- | --- | --- | --- |
| TC-4.10-01 | PASS | 6/6 | `evidence/tc-4101-*.txt`, `-seeded.json`, `-worktrees.json`, `-quiet.json`, `-archive-*.txt` |
| TC-4.10-02 | PASS | 7/7 | `evidence/tc-4102-po.json`, `-dev.json`, `-seeded.json`, `-harness.txt` |
| TC-4.10-03 | PASS | 6/6 | `evidence/tc-4103-argv.jsonl`, `-po-settings.json`, `-live-argv.txt`, `-pane.txt` |
| TC-4.10-04 | PASS | 5/5 | `evidence/tc-4104-skills.txt`, `-sections.txt`, `-lab-only-names.txt` |

4 of 4 cases PASS, 24 of 24 checks hold. No product defect found.

## Failures

None.

## Notes

- Harness artifact, not a product defect: the first TC-4.10-02 `When` attempt was fed to the guest over an
  SSH heredoc, so `celestia worktree list` read the rest of the script from stdin and answered
  `{"status": "invalid", "code": "CF101", "message": "The worktree list input is not JSON"}` with
  `exit=2`. `agent_command.py:55-68` reads stdin when it is not a terminal. The block was re-run from a
  guest file with stdin at `/dev/null`, which is what the case's interactive shell gives. That run is the
  evidence above; `tc-4102-po.json` was overwritten with the passing answer.
- TC-4.10-01 waited one full `loop` interval (70 s) after the write, so the second refresh pass ran and
  wrote no second version (`archive-diff=0`, `quiet.json` equal to `worktrees.json`).
- Cleanup ran after every case: `stop-harness.sh` removed the scratch home and killed the private tmux
  server. After the last case: no `runner_app.py`, no `claude-stand-in.py`, no tmux server, no
  `/tmp/cfuat-37`. The VM stays running.
