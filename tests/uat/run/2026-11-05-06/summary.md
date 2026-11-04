# UAT run 2026-11-05-06 — Story 5.4 rerun

Four cases ran, in order. Each case started from its own `start-harness.sh fresh` and ended with
`stop-harness.sh`, run even after a pass. All four PASS. This rerun follows run `2026-11-05-05`, where
three of the four cases failed in the case material, not in the product. That material is corrected:
run 2026-11-05-05's failures do not repeat.

No product code and no case body was edited during this run. Only the case `**Status**` lines and the
test plan §5 rows are updated.

## Environment

| Item | Value |
| --- | --- |
| Guest identity | `Manageds-Virtual-Machine.local`, macOS 15.7.7 (build 24G720), arm64 |
| Guest address | `192.168.64.50`, account `admin` |
| Guest checkout | `/Users/admin/celestia-factory` (`PROJECT_ROOT`), no `.git` |
| Guest toolchain | `uv 0.12.22` (Homebrew), `tmux 3.7c`, `git 2.39.5`, `Python 3.14.8` |
| Guest run folder | `/tmp/cfuat-run/2026-11-05-06` (`RUN_DIR`, `evidence/`) |
| Host checkout | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` |
| Host branch / SHA | `feat/5-4-dm-settles-review-comments` at `8048b0e86359d560c092f109c6b10863e1390962`, plus the uncommitted Story 5.4 working-tree changes |
| Sync point | `rsync -a --delete` of the host **working tree** into the guest before the first case. Checked at run start on three changed product files (`runner_app.py`, `submit_verdict_usecase.py`, `github_gh_api.py`): `md5 -q` listed the same hashes on host and guest. Re-checked after the last case with `rsync -an --delete --itemize-changes` (run folder excluded): the only line was `tests/uat/run/` modification time, so every product file still matched the host byte for byte |
| Mode | Headless (`tart-box start`); no `cua-vm`, no window, no screenshot. Every assertion reads a record, a file or the `gh` stand-in log |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37/home`, real `runner_app.py` |

## Results

| Case | Result | Evidence |
| --- | --- | --- |
| TC-5.4-01 A send-back wakes the DM and spends one Review Cycle | PASS — 11/11 checks | `evidence/tc-5401-*` |
| TC-5.4-02 The fix list reaches the Lab | PASS — 7/7 checks | `evidence/tc-5402-*` |
| TC-5.4-03 A reply lands in the finding's own thread | PASS — 8/8 checks | `evidence/tc-5403-*` |
| TC-5.4-04 A finding with no thread is answered at PR level | PASS — 8/8 checks | `evidence/tc-5404-*` |

Counts for Story 5.4 after this run: 4 PASS, 0 FAIL, 0 BLOCKED. Assertions: 34 of 34.
Each count is the number of `grep -c` assertions in the case `**Then**` and `**And**` lines. The
assertion list and its result per line are in `evidence/tc-540N-asserts.txt`.

## Failures

None. Every assertion in all four cases printed the expected value; the four
`checks_pass=<n> checks_total=<n>` lines hold equal numbers:
`evidence/tc-5401-asserts.txt:12`, `tc-5402-asserts.txt:8`, `tc-5403-asserts.txt:9`,
`tc-5404-asserts.txt:9` (the last line of each file is the `checks_pass` line).

## What each case observed

- **TC-5.4-01.** `socket_exit=0`, `deployed_exit=0`, the `review-lead` shell registered in the same
  shell that sent the verdict. The verdict answered `ok` with
  `verdict_path reviews/42/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345.json`. The DM's inbox held one
  item: `item delivery-manager verdict`, `ref` that same path,
  `summary Review verdict: send-back, 1 finding.`. The doorbell held one wake. The claim moved
  `reviewing → claimed` in `lab-1` with `cycles 1 0` (`evidence/tc-5401-facts.txt`,
  `tc-5401-dm-inbox.jsonl`).
- **TC-5.4-02.** The DM's `celestia handover write` answered `ok` with a record id. The Dev's
  `celestia records tail --record handover --agent-id delivery-manager --n 5` answered `ok CF000`
  with one record: `story 4-2 handover.written`, `scope story`, and both findings named with number,
  file and line (`evidence/tc-5402-facts.txt`).
- **TC-5.4-03.** `celestia comment` with `in_reply_to 1001` answered `ok CF000` and `comment id 3001`.
  The stand-in log holds one `api repos/acme/uat37/pulls/42/comments/1001/replies` call with
  `POST`, no `issue comment` call, and the body starts with `**[Nahida · Delivery Manager]**` then the
  DM's one point (`evidence/tc-5403-facts.txt`, `tc-5403-gh-calls.jsonl`).
- **TC-5.4-04.** The adopted review answered `ok` with `verdict_path` equal to the seeded path.
  The written file holds `first id 1001` and `second id absent`. The DM's comment with no
  `in_reply_to` logged one `issue comment 42` call and no `/replies` call, and its body names
  `Finding 2` and `src/auth/lock.py:7` (`evidence/tc-5404-facts.txt`, `tc-5404-file.json`).

## Method notes

- Each case ran as one script in one SSH shell, so `SESSION_PID=$$` in a case's Given and the write in
  its When share a PID. Run 2026-11-05-05 recorded both this and the empty-stdin rule; both hold here.
  Scripts and their console output are `evidence/tc-540N-console.txt`.
- The `celestia` shim came from `/tmp/cfuat-37/bin`, the first `PATH` entry in `env.sh`.

## Left running

None. `stop-harness.sh` ran after each case. Final check: no `runner_app.py --home /tmp/cfuat-37`
process, no `tmux -L celestia` server, `/tmp/cfuat-37` absent. The VM stays on
(`tart-box: factory-lab is running`), as the run instruction asks.
