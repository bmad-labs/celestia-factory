# UAT run 2026-11-01-18 — Story 2.5 Active compaction with a checkpoint first

**Cases**: TC-2.5-01 .. TC-2.5-09 PASS, TC-2.5-10 BLOCKED (a live Claude Code compaction).
**Environment**: a scratch home `/tmp/cfuat-25/home` (removed at teardown), served by the real
`runner_app.py` from a scratch copy of the checkout's `runtime/` at `/tmp/cfuat-25/runtime`. The copy's
`config/` holds a filled `factory.toml` and the python preset's `quality.toml`; its `AppTokenOnFirstUse`
answers a stand-in token, so no keychain and no network are touched. A stand-in `claude` at
`/tmp/cfuat-25/tools/claude/2.1.308/claude` answers `--version` and `agents --json` from the registry
(all live pids `idle`, or `busy` when `registry/uat-status.json` names one), so the tick keeps each session
and a wake passes its gate. Each case's shell registers itself with `write-session.py`; `seed-state.py`
writes the compaction step it starts from and `write-meter.py` the status-line reading. One private tmux
window (`tmux -L celestia`) runs `stand-in-session.py`, which prints `❯ ` and records every typed line, so
the gated `send-keys` is observable. TC-2.5-03 adds `socket-listener.py` as the session's messaging socket;
TC-2.5-09 drives the real use case with a clock the script moves.
**Not used**: GitHub, the App key and keychain, the product repo, the User's tmux server and iTerm2, any
launchd job, any real Claude Code turn.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.5-01 the context trigger rings the checkpoint doorbell and starts the wait | PASS | `evidence/tc-2501-bell.txt`, `evidence/tc-2501-state.json`, `evidence/tc-2501-health.json`, `evidence/runner.log` |
| TC-2.5-02 no checkpoint rings once more, then opens a problem and no compaction | PASS | `evidence/tc-2502-seeded.json`, `evidence/tc-2502-bell-after-seconds.txt`, `evidence/tc-2502-bell-after-waits.txt`, `evidence/tc-2502-health.json`, `evidence/tc-2502-state.json` |
| TC-2.5-03 the checkpoint arrives and `/compact` goes through the messaging socket | PASS | `evidence/tc-2503-checkpoint.json`, `evidence/tc-2503-socket-lines.txt`, `evidence/tc-2503-state.json`, `evidence/tc-2503-typed-before.txt`, `evidence/tc-2503-typed-after.txt` |
| TC-2.5-04 with no `PreCompact` in 30 s the focus note is typed through the gates | PASS | `evidence/tc-2504-checkpoint.json`, `evidence/tc-2504-typed-12s.txt`, `evidence/tc-2504-state-12s.json`, `evidence/tc-2504-typed.txt`, `evidence/tc-2504-state-45s.json`, `evidence/tc-2504-pane.txt`, `evidence/tc-2504-health-keys.txt` |
| TC-2.5-05 the restore message, the checkpoint read, and the quiet baseline | PASS | `evidence/tc-2505-checkpoint.json`, `evidence/tc-2505-bell.txt`, `evidence/tc-2505-state-after-message.json`, `evidence/tc-2505-read.json`, `evidence/tc-2505-read-exit.txt`, `evidence/tc-2505-state-after-read.json`, `evidence/tc-2505-state-after-baseline.json` |
| TC-2.5-06 a busy session past the late share is told a checkpoint is due, until it saves one | PASS | `evidence/tc-2506-seeded.json`, `evidence/tc-2506-state-due.json`, `evidence/tc-2506-hook-input.json`, `evidence/tc-2506-hook-note.json`, `evidence/tc-2506-saved.json`, `evidence/tc-2506-state-cleared.json`, `evidence/tc-2506-hook-quiet.txt`, `evidence/tc-2506-hook-quiet-bytes.txt` |
| TC-2.5-07 the idle trigger respects the token minimum and the quiet baseline | PASS | `evidence/tc-2507-seeded-a.json`, `evidence/tc-2507-state-a.json`, `evidence/tc-2507-bell-a.txt`, `evidence/tc-2507-seeded-b.json`, `evidence/tc-2507-state-b.json`, `evidence/tc-2507-bell-b.txt` |
| TC-2.5-08 `PreCompact` counts planned and unplanned, and the restore names the checkpoint | PASS | `evidence/tc-2508-seeded-a.json`, `evidence/tc-2508-counts-a.txt`, `evidence/tc-2508-seeded-b.json`, `evidence/tc-2508-counts-b.txt`, `evidence/tc-2508-start-answer-d.json`, `evidence/tc-2508-state-restore-d.json`, `evidence/tc-2508-bell-d.txt` |
| TC-2.5-09 the restore is sent once more after five minutes, then a health problem | PASS | `evidence/tc-2509-messages.jsonl`, `evidence/tc-2509-report.txt`, `evidence/tc-2509-health.json`, `evidence/tc-2509-exit.txt` |
| TC-2.5-10 a real Claude Code session compacts and restores | BLOCKED | — (the User runs it; no harness for a live session) |

## What each case showed

- **TC-2.5-01**: with `po` idle at 425,000 of 500,000 tokens (85 %), the bell held exactly
  `[factory-wake id=w-1] Your context is near its compaction point. Save a state checkpoint with
  `celestia handover write --scope checkpoint`, then stop. Do not reply to this message.` The state file
  read `phase: checkpoint-requested`, `context_pct: 85.0`, `checkpoint_due: false`, no `last_checkpoint_id`,
  and no health problem was opened.
- **TC-2.5-02**: with `checkpoint_wait_min` 1 and the state 54 s into its wait, the next tick rang once more
  (`w-2`) and a third ring never came. After both waits the health file held `compaction:po`, `po wrote no
  state checkpoint within 2 minutes; the runner did not compact it`, the state stayed
  `checkpoint-requested`, and no `/compact` was sent or typed.
- **TC-2.5-03**: the listener recorded one user turn: `{"type": "user", "message": {"role": "user",
  "content": "/compact Keep the current task, open threads and decisions in progress. The full state is in
  checkpoint 01a1953f-e0cf-7179-80be-737ad3e66545 (celestia records show --record handover --id
  01a1953f-e0cf-7179-80be-737ad3e66545)."}}`; the state moved to `compact-sent` with that id, and the typed
  file kept its size.
- **TC-2.5-04**: with no socket, nothing was typed at 12 s and the exact focus note was in the pane at 45 s,
  written after `❯ ` and recorded by the stand-in session; the state stayed `compact-sent` and no
  `compaction:po` problem existed yet, because the typed line's own 30 s had not passed.
- **TC-2.5-05**: the bell carried the exact restore message naming the checkpoint and `--agent-id po`; the
  real `celestia records show --record handover --id …` answered the record and the state moved to
  `phase: normal`; the next idle tick wrote `quiet_baseline_cost_usd: 4.21`, the meter's `cost_usd`.
- **TC-2.5-06**: `busy` at 460,000 tokens (92 %) with the last checkpoint consumed wrote
  `checkpoint_due: true`; the real `celestia-hook post-tool-use` printed
  `{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "Context is at 92 % of its
  compaction point and no state checkpoint exists yet. The checkpoint command is celestia handover write
  --scope checkpoint."}}`; after the real `handover write --scope checkpoint` the next tick wrote
  `checkpoint_due: false` and the same hook printed nothing.
- **TC-2.5-07**: 90,000 tokens at 45 idle minutes (no baseline) rang nothing, and 150,000 tokens at 90 idle
  minutes with `cost_usd` equal to the baseline 4.21 rang nothing; both state files kept their phase and
  `written_at`, so no step began.
- **TC-2.5-08**: a manual `PreCompact` at `normal` took the counts from `(0, 0)` to `(1, 1)`; a manual one at
  `compact-sent` with a checkpoint id took them to `(2, 1)`; and a `normal` state plus the real
  `SessionStart` `compact` report gave `restore-sent` naming the latest checkpoint, whose restore message the
  bell then carried.
- **TC-2.5-09**: the driver built two identical restore messages five minutes apart, opened `compaction:po`
  with `po read no checkpoint within 5 minutes of two restore messages` only on the third tick, and returned
  the state to `normal`.

## Notes

- The `tick` timer also runs `control.deploy-runtime` and `publishing.loop`; this home has no `origin`, so
  those open `timer:control.deploy-runtime` and `timer:publishing.loop` after three failures. The cases read
  the health file around them.
- Each restore case (TC-2.5-05, TC-2.5-08 part D, TC-2.5-09) starts on a freshly started runner: the
  five-minute restore pacing is kept in runner memory, and the state schema has no field for it. A second
  case on the same runner and session would be waiting inside the first case's window.
- The `Nahida` pane of the private server is reused by every case; `evidence/typed.txt` is emptied before the
  case that types and copied right after it.
- Teardown removed `/tmp/cfuat-25`, the socket listener and the `Nahida` window; the runner was stopped with
  `pkill` on its exact `--home /tmp/cfuat-25/home`. The private tmux server was left running, as Story 1.9's
  view expects it.
