# UAT run 2026-11-01-04 — Story 1.15 cost meter and budget guard

Host: this Mac, 2026-11-01 (local `2026-11-01`, UTC `2026-10-31T19:4x`–`19:5x`).
Scratch home `/tmp/cfuat-15/home`, served by the real `runner_app.py` from a scratch copy of `runtime/`
at `/tmp/cfuat-15/runtime` whose `factory.toml` holds `budget_usd_per_day = 10`. No GitHub, no
keychain, no product repo, no real Claude Code turn.

## Verdicts

| Case | Verdict | What the evidence shows |
| --- | --- | --- |
| TC-1.15-01 | PASS | `Albedo · $3.41 · ctx 22 · 5h 37.5` on a real status-line JSON, one `meter/<session_id>.json` with cost, model, context %, `five_hour`, `seven_day` and cache tokens, no temp file left; `not json` printed `—` and wrote nothing; a second refresh replaced the one file. |
| TC-1.15-02 | PASS | `budget.json` `2026-11-01 10.0 9.0 {'dev': 9.0, 'review-lead': 0.0} claims-stopped`, then `10.0 {'dev': 9.0, 'review-lead': 1.0} steps-stopped` with one `budget.json` notice per Agent; after the drop, `1.0 {'dev': 0.0, 'review-lead': 1.0} normal`, the runner log carried one "the meter reading dropped" line, and the six-minute-old 99 % window moved nothing (`normal 37.5`). |
| TC-1.15-03 | PASS | The hook exited 0 with no output; `control.json` `True The plan rate limit was reached; the Factory waits for the reset.`; `budget.json` `rate-limited 2026-10-31T19:54:28Z`; one `notice`; the session stayed registered with no `session.ended`; after the reset the next tick answered `False False` / `normal False` and wrote the resume notice (2 notices). |

## Evidence

- `evidence/tc-1501-line.txt`, `tc-1501-fields.txt`, `tc-1501-bad.txt` — the printed line, the six
  stored fields, the dash on bad input.
- `evidence/tc-1502-step1-budget.txt`, `tc-1502-step2-budget.txt`, `tc-1502-step3-budget.txt`,
  `tc-1502-notice.jsonl`, `tc-1502-drop-count.txt` — the three meter passes and the finish-step notice.
- `evidence/tc-1503-meter.json`, `tc-1503-hook.exit`, `tc-1503-hook.out`, `tc-1503-hook.err`,
  `tc-1503-paused.txt`, `tc-1503-notices-paused.txt`, `tc-1503-sessions.txt`,
  `tc-1503-resumed.txt`, `tc-1503-notices-resumed.txt`, `tc-1503-notices.txt`.
- `evidence/runner.log` — the two runner processes of the run.

## Notes

- The harness wrote `bin/celestia-statusline` through the production writer
  `FileCliShimRepository(…, STATUSLINE_SHIM).install()`: `control.start` itself needs the User's
  Blueprint, git and `claude`, which this run does not have. The command line in the shim is the one
  `control.start` writes.
- `budget.json` `updated_at` is the time of the last *change*, not of the last meter pass: a pass that
  changes nothing writes nothing, so a day does not fill `.factory/archive/budget/` with one file per
  tick (see the spec's decisions and `deferred-work.md`).
- A pause in the same minute as an earlier one writes no second identical notice: the record store
  returns the first record for a repeated request id. The second pause attempt therefore left the
  notice count at 1, which is the intended idempotency, not a missed notice.
- The private tmux server `-L celestia` also held another agent's windows; this run used only its own
  window `uat15` (`@10`) and removed nothing else.
