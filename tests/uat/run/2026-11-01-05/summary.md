# UAT run 2026-11-01-05 — Story 1.16 status in plain words

Host: this Mac, 2026-11-01 (local `2026-11-01`, UTC `2026-10-31T20:2x`).
Scratch home `/tmp/cfuat-16/home`, served by the real `runner_app.py` from a scratch copy of `runtime/`
at `/tmp/cfuat-16/runtime` whose `factory.toml` fills the required keys and holds
`budget_usd_per_day = 100`. Five shared Agents are registered; a stand-in
`/tmp/cfuat-16/tools/claude/2.1.308/claude` answers `agents --json` with their pids and states, so the
tick keeps them and opens no `claude-agents` problem. One meter reading of $92.00 is summed by the real
meter pass into `budget.json` with `claims-stopped`. No GitHub, no keychain, no product repo, no real
Claude Code turn.

## Verdicts

| Case | Verdict | What the evidence shows |
| --- | --- | --- |
| TC-1.16-01 | PASS | `celestia status` exited 0 with `Running. 3 working, 1 idle, 1 blocked.` / `Budget used today: 92 %. Guard on: claims stopped. No health problem.` / `Neuvillette is blocked. Look in its tab. No question for you.` — three lines of 38, 69 and 61 characters. |
| TC-1.16-02 | PASS | `celestia hold Zhongli` wrote `holds: ['architect']`; the first line became `Running. 3 working, 1 blocked, 1 held.`, the third line still named `Neuvillette` for its tab, and `--json` carried `('Zhongli', 'idle', True)` while the held Agent's own status stayed `idle`. |
| TC-1.16-03 | PASS | After `celestia pause`, the summary read `Paused. 3 working, 1 blocked, 1 held.` / `… 2 health problems.` / `Neuvillette is blocked. Look in its tab. No question for you.` — three lines; the data read `paused 0.92 claims-stopped 0` with both health problem messages. |

## Evidence

- `evidence/tc-1601-status.txt`, `tc-1601-status.json`, `tc-1601-lines.txt` — the printed summary, the
  response object, the line count and widths.
- `evidence/tc-1602-hold.txt`, `tc-1602-status.txt`, `tc-1602-status.json`, `tc-1602-facts.txt` — the
  hold answer, the summary, the per-Agent entries and the two checked facts.
- `evidence/tc-1603-pause.txt`, `tc-1603-status.txt`, `tc-1603-status.json`, `tc-1603-facts.txt` — the
  pause answer, the paused summary, the data fields and the two health messages.
- `evidence/runner.log` — the one runner process of the run; no failed tick, so the states stayed as
  registered.

## Notes

- The stand-in `claude` is a test double for the CLI binary, not for the Factory code: the runner, the
  meter pass, the socket, the registry and the CLI are the real ones. Without it the missing pin opens
  the `claude-agents` health problem after two ticks and the health count in cases 1 and 3 would not be
  stable.
- The 92 % budget is real data: one `meter/<session_id>.json` of $92.00 for the Review Lead's session,
  summed by the tick into `budget.json` (`92.0 100.0 claims-stopped`). The cases read that file, not a
  fixture.
- The two health problems of case 3 are written to `registry/health.json`, the file every runner part
  adds to; the tick preserves entries it does not own, so the count stayed 2.
- `celestia pause`'s own answer still names health problems the old way
  (`Health problems: …; ….`). That is the command presenter, outside this Story.
- The run kept its three cases inside the first minute of the runner, before the `loop` timer reaches the
  keychain and opens a `timer:publishing.loop` problem. The scratch home and the runner are gone; no
  `caffeinate` child was left behind (the pause released it).
