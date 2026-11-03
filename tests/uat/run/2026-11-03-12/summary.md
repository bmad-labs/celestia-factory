# Story 4.3 UAT run 2026-11-03-12

The five runnable Story 4.3 cases, run in order 01 → 02 → 04 → 05 → 06 on the Tart VM `factory-lab`.
TC-4.3-03 stays BLOCKED and was not run. Every case ran as written; only `PROJECT_ROOT` and `RUN_DIR` were
substituted. All five cases pass, 48 of 48 checks.

Each case ran as one `bash` process in the guest, with the file's code blocks and its `verify:` lines in
document order, so the Given, the When and the Cleanup share the shell that `env.sh` binds
(`SESSION_PID=$$`). The console of each case is kept as `evidence/tc-43NN-console.txt`, and each
`verify:` line printed a `CHECK <block>.<n> rc=... got=[...] want=[...]` line there.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab`, `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, `hw.model` `VirtualMac2,1` |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `0c4edc1806ad7388beefecf233edff2f6c3679d2` (`merge: Story 4.2, claim the next ready Story`), working tree modified, so the sync point is the tree below |
| Sync point | the host working tree. `rsync -an --delete` host → guest (excluding `.git`, `_input`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, `.factory-runtime`) reported no difference before case 01 |
| Guest toolchain | `uv 0.12.22`, `tmux 3.7c`, `python3 3.14.8`, `git 2.39.5` |
| Run folder | guest `/tmp/cfuat-run/2026-11-03-12` → host `tests/uat/run/2026-11-03-12/evidence` (59 files) |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in every Given, `stop-harness.sh` in every Cleanup |
| VM at the end | running, as told. The harness is stopped: `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37` process runs, and `tmux -L celestia` reports `no server running` |

No real Claude Code turn was spent. Every case that launches `lab-1-dev` wrote the harness stand-in: it
answers `--version` and `agents --json`, records its `argv` in `registry/claude-argv.jsonl`, then sleeps.

## Result

| Case | Result | The one observation that decided it | Evidence files |
| --- | --- | --- | --- |
| TC-4.3-01 | PASS | The claim answered `ok` with `to: claimed`; `work/lab-1/story-4-2` sat on `story/4-2-claim-the-next-ready-story` at the claim's `sha` `8ee2647`; tmux listed `Domain 1 Dev Agent\|/private/tmp/cfuat-37/home/work/lab-1/story-4-2`, which the `$FACTORY_HOME_PHYSICAL` grep read as `1`; the registry held one `lab-1-dev` session; `worktrees.json` read `4-2 lab-1 lab-1-dev story/4-2-claim-the-next-ready-story` (8/8) | `evidence/tc-4301-console.txt`, `tc-4301-claim.json`, `tc-4301-facts.txt`, `tc-4301-windows.txt`, `tc-4301-sessions.json`, `tc-4301-worktrees.json`, `tc-4301-staging-sha.txt`, `tc-4301-harness.txt`, `tc-4301-session.txt` |
| TC-4.3-02 | PASS | The first prompt read `Run \`bmad-build-auto\` for Story \`4-2\`: read the \`### Story 4.2\` section …`; after a seeded `building` the second claim answered `building claimed` and its prompt read `Run \`bmad-build-auto\` on the story spec \`.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md\``, with no `### Story`; the context mtime moved off 0; the third claim kept `ok claimed`, the runner logged `cf610 True True True`, and no window opened (13/13) | `evidence/tc-4302-console.txt`, `tc-4302-first-prompt.txt`, `tc-4302-later-prompt.txt`, `tc-4302-context-mtime.txt`, `tc-4302-claim.json`, `tc-4302-reclaim.json`, `tc-4302-ambiguous.json`, `tc-4302-cf610.txt`, `tc-4302-windows.txt`, `tc-4302-first-argv.jsonl`, `tc-4302-later-argv.jsonl` |
| TC-4.3-03 | BLOCKED | Not run. It needs one real Claude Code 2.1.308 turn, at the provider's cost, which this run may not spend. A sleeping stand-in writes no boot order, so the `records tail` before `bmad-build-auto` cannot be observed. The reason still stands: the skill order is unit-proved by `runtime/celestia/shared/files/repositories/test_dev_skill_boot.py::test_should_move_the_run_after_the_handover_note_when_the_dev_boots` | none this run |
| TC-4.3-04 | PASS | The healthy tick left session `f16b262c-3942-4ec5-94a4-7e4eca8f438a` in place with no `session.ended`; after the window kill the loop registered `c01d7ffb-81ad-4e3c-ad52-27d0ac27217d`, one window ran in the worktree again, the log held one `session.ended` and two `session.started`, and the run stayed `building` (10/10) | `evidence/tc-4304-console.txt`, `tc-4304-first-session-id.txt`, `tc-4304-healthy-session-id.txt`, `tc-4304-healthy-ends.txt`, `tc-4304-second-session-id.txt`, `tc-4304-session-records.jsonl`, `tc-4304-windows.txt` |
| TC-4.3-05 | PASS | The claim moved the leftover to `work/.trash/20261103T134323Z/story-4-2` as a plain folder, kept `half-done.txt`, and held its history on `trash/20261103T134323Z-story-4-2` at the leftover's HEAD; the fresh worktree came up clean on `story/4-2-claim-the-next-ready-story` (10/10) | `evidence/tc-4305-console.txt`, `tc-4305-trash.txt`, `tc-4305-kept.txt`, `tc-4305-plain.txt`, `tc-4305-trash-branch.txt`, `tc-4305-trash-sha.txt`, `tc-4305-old-sha.txt`, `tc-4305-clean.txt`, `tc-4305-branch.txt`, `tc-4305-claim.json` |
| TC-4.3-06 | PASS | The `done` spec claim answered `ok claimed`; `worktree-exit=1`, `story-entries 0`, and the registry held only `['delivery-manager']`; tmux answered `no server running on /private/tmp/tmux-501/celestia`, so no window could run in the Story's folder (7/7) | `evidence/tc-4306-console.txt`, `tc-4306-claim.json`, `tc-4306-facts.txt`, `tc-4306-agents.txt`, `tc-4306-spec-status.txt`, `tc-4306-harness.txt` |

Counts: 5 PASS, 0 FAIL, 1 BLOCKED. 48 checks ran, 48 PASS.

## Failures

None. No case that ran had a failing check, and no product defect was found.

Two observations that are not failures:

- TC-4.3-02 check 3.9 and 4.13, and TC-4.3-06 check 2.5 and 2.6, ran `grep -c` on a file with no match, so
  the shell reported `rc=1` with `got=[0]` against `want=[0]`. The case expects those values, so the checks
  hold.
- TC-4.3-06 reads `no server running on /private/tmp/tmux-501/celestia` from `tmux -L celestia
  list-windows` (`evidence/tc-4306-facts.txt:2`). This is a stronger absence than an empty window list: the
  private server never started in that case, so no window existed at all.

## Case material exercised

The corrections made after run `2026-11-03-11` were exercised and hold:

- Every window and kill comparison used `$FACTORY_HOME_PHYSICAL`, so the `Domain 1 Dev Agent` window was
  found and killed (`evidence/tc-4301-windows.txt:2`); TC-4.3-02 killed it twice and its last window list
  held only `runner-log` (`evidence/tc-4302-windows.txt:1`).
- The `claude` stand-in recorded each launch's `argv`, so the prompt was read from
  `registry/claude-argv.jsonl` (`evidence/tc-4302-first-prompt.txt`, `evidence/tc-4302-later-prompt.txt`).
- Record greps matched compact JSON (`"kind":"session.ended"`), which read `1` and `2` in
  `evidence/tc-4304-session-records.jsonl`.
