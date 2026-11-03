# Story 4.3 UAT run 2026-11-03-11

The six Story 4.3 cases, run in order 01 → 06 on the Tart VM `factory-lab`. Every case ran as written;
only `PROJECT_ROOT` and `RUN_DIR` were substituted. Two cases pass, three fail, one is blocked.

Each case ran as one `bash` process in the guest, with the file's code blocks and its `verify:` lines in
document order, so the Given, the When and the Cleanup share the shell that `env.sh` binds
(`SESSION_PID=$$`). Preconditions were checked in the same script before each Given. The console of
each case is kept as `evidence/tc-43NN-console.txt`.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab`, `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, `Model Identifier` `VirtualMac2,1` |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `0c4edc1806ad7388beefecf233edff2f6c3679d2` (`merge: Story 4.2, claim the next ready Story`), 64 modified or untracked paths in the working tree at the end |
| Sync point | the host working tree. `rsync -rcn --delete` host → guest (excluding `.git`, `_input`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, `.factory-runtime`) reported no content difference, only skipped non-regular files (`.venv/bin/python*`, two skill and run-folder symlinks) |
| Guest toolchain | `uv 0.12.22`, `tmux 3.7c`, `python3 3.14.8`, `git 2.39.5` |
| Run folder | guest `/tmp/cfuat-run/2026-11-03-11` → host `tests/uat/run/2026-11-03-11/evidence` (63 files) |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in every Given, `stop-harness.sh` in every Cleanup |
| VM at the end | running, as told. The harness is stopped: `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37` process runs, and `tmux -L celestia` reports `no server running` |

Deviation: TC-4.3-03's Given copies the real pinned `claude` and runs one paid session. The run rule of
this job forbids a real Claude Code turn, so that one line was replaced with the same sleeping stand-in
the other cases write. The case is BLOCKED for that reason; its own text says a stand-in cannot show the
Boot order.

## Result

| Case | Result | The one observation that decided it | Evidence files |
| --- | --- | --- | --- |
| TC-4.3-01 | FAIL | The claim answered `ok` with `to: claimed`, the worktree sat on `story/4-2-claim-the-next-ready-story` at the claim's SHA (10/11 checks), but the window check read `Domain 1 Dev Agent\|/private/tmp/cfuat-37/home/work/lab-1/story-4-2` against `$FACTORY_HOME=/tmp/cfuat-37/home` and returned `0` | `evidence/tc-4301-console.txt`, `tc-4301-claim.json`, `tc-4301-facts.txt`, `tc-4301-windows.txt`, `tc-4301-sessions.json`, `tc-4301-worktrees.json`, `tc-4301-staging-sha.txt`, `tc-4301-harness.txt`, `tc-4301-session.txt` |
| TC-4.3-02 | FAIL | The third claim was refused `CF610` and named both spec files (that check passed), but `ps` on the Dev Agent's pid printed `sleep 3600`, so no prompt was visible; the later claim was refused `CF602` as a live session, so the context mtime stayed `0` (10/15 checks) | `evidence/tc-4302-console.txt`, `tc-4302-first-prompt.txt`, `tc-4302-later-prompt.txt`, `tc-4302-context-mtime.txt`, `tc-4302-claim.json`, `tc-4302-reclaim.json`, `tc-4302-ambiguous.json`, `tc-4302-cf610.txt`, `tc-4302-windows.txt`, `tc-4302-harness.txt` |
| TC-4.3-03 | BLOCKED | With the no-real-turn rule the run stayed `claimed`: `tc-4303-state.jsonl` last row read `None claimed delivery-manager`, and the pane showed no `records tail` command (6/9 checks) | `evidence/tc-4303-console.txt`, `tc-4303-state.jsonl`, `tc-4303-order.txt`, `tc-4303-pane.txt`, `tc-4303-claim.json`, `tc-4303-harness.txt` |
| TC-4.3-04 | FAIL | The loop never re-dispatched: both session ids read `15188092-0b77-4ec0-ad94-32f7f131bdf0`, the session log holds one `session.started` and no `session.ended`, and one window still runs in the worktree (6/10 checks) | `evidence/tc-4304-console.txt`, `tc-4304-first-session-id.txt`, `tc-4304-second-session-id.txt`, `tc-4304-session-records.jsonl`, `tc-4304-windows.txt`, `tc-4304-harness.txt` |
| TC-4.3-05 | PASS | The claim moved the leftover to `work/.trash/20261103T132832Z/story-4-2` as a plain folder, kept `half-done.txt` and the `trash/20261103T132832Z-story-4-2` branch at the leftover's HEAD, and the fresh worktree came up clean on `story/4-2-claim-the-next-ready-story` (12/12 checks) | `evidence/tc-4305-console.txt`, `tc-4305-trash.txt`, `tc-4305-kept.txt`, `tc-4305-plain.txt`, `tc-4305-trash-branch.txt`, `tc-4305-trash-sha.txt`, `tc-4305-old-sha.txt`, `tc-4305-clean.txt`, `tc-4305-branch.txt`, `tc-4305-claim.json` |
| TC-4.3-06 | PASS | The `done` spec claim answered `ok` with `to: claimed`, and no worktree (`worktree-exit=1`), no window, no `lab-1-dev` session and `story-entries 0` followed (9/9 checks) | `evidence/tc-4306-console.txt`, `tc-4306-claim.json`, `tc-4306-facts.txt`, `tc-4306-agents.txt`, `tc-4306-spec-status.txt` |

Counts: 2 PASS, 3 FAIL, 1 BLOCKED. 66 checks ran, 53 PASS, 13 FAIL.

## Failures

### 1. The cases compare tmux's physical path with the logical `/tmp` path

Every failure in 01, 02 and 04 starts here. On macOS `/tmp` is a symlink to `private/tmp`, and tmux
`#{pane_current_path}` prints the physical path. A probe in the guest, outside the case material, shows
both facts:

```
$ tmux -L probe43 new-session -d -s factory -n w1 -c /tmp
$ tmux -L probe43 list-windows -t factory -F '#{window_index}|#{window_name}|#{pane_current_path}'
0|w1|/private/tmp
$ W=$(tmux -L probe43 list-windows -t factory -F '#{window_index}|#{pane_current_path}' \
      | awk -F'|' -v p="/tmp" '$2 == p {print $}')
$ echo "WIN=[$W]"
WIN=[]
$ tmux -L probe43 kill-window -t "factory:"; echo kill_rc=$?
kill_rc=0          # kills the current window, not the Dev window
```

**TC-4.3-01**, the failing line and what it read:

```
$ grep -c '|'"$FACTORY_HOME"'/work/lab-1/story-4-2$' "$RUN_DIR/evidence/tc-4301-windows.txt"
0
$ cat -n "$RUN_DIR/evidence/tc-4301-windows.txt"
     1	runner-log|/Users/admin/celestia-factory
     2	Domain 1 Dev Agent|/private/tmp/cfuat-37/home/work/lab-1/story-4-2
```

The same grep with the physical prefix prints `1`, so the Dev Agent's window does run in the Story's
worktree. The product's own `session.started` record keeps the logical path
(`"cwd":"/tmp/cfuat-37/home/work/lab-1/story-4-2"`), so the product is not at fault.

**TC-4.3-02**, five failing lines:

```
$ grep -c 'bmad-build-auto' "$RUN_DIR/evidence/tc-4302-first-prompt.txt"
0        # same for '### Story 4.2' and the boot-order line
$ cat -n "$RUN_DIR/evidence/tc-4302-first-prompt.txt"
     1	sleep 3600
$ grep -c '.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md' "$RUN_DIR/evidence/tc-4302-later-prompt.txt"
0
$ cat "$RUN_DIR/evidence/tc-4302-context-mtime.txt"
0
```

Two causes. First, the stand-in the case writes ends with `exec sleep 3600`, so the launched process
replaces its own argv and `ps -o command=` cannot show the prompt; the prompt is then not observable by
this method at all. Second, the reclaim block's `WIN` lookup found no window (physical path again), so
`tmux kill-window -t "factory:"` killed the runner-log window and left the Dev Agent's session live; the
dispatch was refused, as the runner log showed:

```
WARNING celestia.modules.delivery.commands.handlers.dispatch_story_handler: 4-2: the dispatch was refused and the next loop retries it: a live Dev Agent session 3cbed7f0-5410-4dd4-90ef-5a46179c8f2f holds Story 4-2
```

**TC-4.3-04**, four failing lines:

```
$ grep -c '|'"$FACTORY_HOME"'/work/lab-1/story-4-2$' "$RUN_DIR/evidence/tc-4304-windows.txt"
0
$ test "$(cat .../tc-4304-first-session-id.txt)" != "$(cat .../tc-4304-second-session-id.txt)"; echo $?
1
$ grep -c '"kind": "session.ended"' "$RUN_DIR/evidence/tc-4304-session-records.jsonl"
0
$ grep -c '"kind": "session.started"' "$RUN_DIR/evidence/tc-4304-session-records.jsonl"
0        # the one record there is compact JSON, so '"kind": "' does not match it
```

The kill missed the Dev window (empty `WIN`), so the session stayed live, `ReconcileRunsUseCase` had
nothing to replace, and the case never exercised acceptance criteria 5 and 6. The last `grep` also
mismatches the record format: the runner writes `{"id":...,"kind":"session.started",...}` with no space
after the colon, so the pattern counts `0` even when records exist.

### 2. TC-4.3-03 is blocked by the no-real-turn rule

Observed after the claim, with the sleeping stand-in in place of the pinned binary:

```
$ python3 -c '...rows[-1]...print(last["from"], last["to"], last["agent"])' "$RUN_DIR/evidence/tc-4303-state.jsonl"
None claimed delivery-manager
$ cat "$RUN_DIR/evidence/tc-4303-order.txt"
note-command False
note-before-build False
```

## What the run does show

- A claim creates the Story worktree at the claim's SHA on `story/<id>-<slug>`, registers `lab-1-dev`
  with that folder, and writes the `worktrees.json` entry with Lab, Story, owner and branch (01).
- A leftover worktree with uncommitted work moves to `work/.trash/<time>/story-<id>/` as a plain folder,
  its history stays on `trash/<time>-story-<id>` at the leftover's HEAD, and the fresh worktree is clean
  (05).
- A `done` spec is never dispatched: the claim record stands, and no worktree, window, session or
  `worktrees.json` entry appears (06).
- A second spec for the same Story is refused `CF610` with both file names in the message (02).

## Cleanup state

Every case ran its Cleanup. `/tmp/cfuat-37` does not exist, no harness runner process runs, and the
private tmux server `celestia` is gone. The VM stays running; the harness is stopped.
