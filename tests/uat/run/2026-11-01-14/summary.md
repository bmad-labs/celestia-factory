# UAT run 2026-11-01-14 — Story 2.10 Help Requests and the help ladder

**Cases**: TC-2.10-01 .. TC-2.10-09 (TC-2.10-09 BLOCKED).
**Environment**: a scratch home `/tmp/cfuat-210/home` (removed at teardown), served by the real
`runner_app.py` (`--repo acme/uat210`) straight from the checkout's `runtime/`, with no `factory.toml`:
the help paths need no config, so the socket serves and the `loop` timer runs. The missing config is why a
wake stops at the Claude Code pin, and the runner log says so. Each case ran its Agent's `celestia` calls in
its own shell, registered with `write-session.py`, so the runner bound it by its process tree (AD-2); two
Agents never shared a pid. `$RUN_DIR/seed.py` wrote Lab 1's `general` Channel header (only
`celestia channel create` writes it for real), four old Help Requests, one wait reply and one
`runner.sleep` interval, so the real `loop` timer could show the 5-minute step clock in awake time without a
six-minute wait and without suspending the Mac.
**Not used**: GitHub, keychain, product repo, Claude Code turns, the User's own tmux server, any launchd job.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.10-01 the five fields open at the Lab; an empty `looked` is `CF101` | PASS | `evidence/tc-2101-open.json`, `evidence/tc-2101-requests.jsonl`, `evidence/tc-2101-inbox.json`, `evidence/tc-2101-tail.json`, `evidence/tc-2101-refused.json`, `evidence/tc-2101-count.txt`, `evidence/runner.log` |
| TC-2.10-02 the start step per Role | PASS | `evidence/tc-2102-po.json`, `evidence/tc-2102-architect.json`, `evidence/tc-2102-review-lead.json`, `evidence/tc-2102-requests.jsonl` |
| TC-2.10-03 an answer closes as `answered` and rings the requester | PASS | `evidence/tc-2103-help-id.txt`, `evidence/tc-2103-reply.json`, `evidence/tc-2103-requests.jsonl`, `evidence/tc-2103-inbox.jsonl`, `evidence/tc-2103-tail.json` |
| TC-2.10-04 a wait reply keeps it open and names the minutes | PASS | `evidence/tc-2104-help-id.txt`, `evidence/tc-2104-wait.json`, `evidence/tc-2104-refused.json`, `evidence/tc-2104-requests.jsonl`, `evidence/tc-2104-inbox.jsonl` |
| TC-2.10-05 five awake minutes move up; a sleep and a wait do not | PASS | `evidence/tc-2105-requests.jsonl`, `evidence/runner.log` |
| TC-2.10-06 `move-up`, and the three refusals | PASS | `evidence/tc-2106-open.json`, `evidence/tc-2106-help-id.txt`, `evidence/tc-2106-move.json`, `evidence/tc-2106-closed.json`, `evidence/tc-2106-unknown.json`, `evidence/tc-2106-not-owner.json`, `evidence/tc-2106-requests.jsonl` |
| TC-2.10-07 `higher` is the DM's; a routing Agent answers; silence bounces it back | PASS | `evidence/tc-2107-open.json`, `evidence/tc-2107-open-b.json`, `evidence/tc-2107-lab-answer.json`, `evidence/tc-2107-dm-answer.json`, `evidence/tc-2107-architect-answer.json`, `evidence/tc-2107-requests.jsonl` |
| TC-2.10-08 every Role skill says when to ask | PASS | `evidence/tc-2108-skills.txt`, `evidence/tc-2108-render.txt` |
| TC-2.10-09 a live DM routes to the Architect | BLOCKED | no Factory-launched Claude Code session, GitHub App, keychain or product repo; the case names the same records TC-2.10-07 observed |

## TC-2.10-05 — the clock in awake time

The runner opened its socket at 08:12:12 and the `loop` fired at 08:13:27. It moved the two seeded requests
with six awake minutes (`seed-clock` at `lab`, `seed-higher` at `higher`), and left the two that had five
minutes of span at most three of them: `seed-sleep` (two awake minutes behind a logged three-minute sleep)
and `seed-wait` (a 30-minute wait reply one minute after it opened).

## Notes

- The runner was started straight from `runtime/`; the missing `factory.toml` is the health problem
  `celestia status` would print, and it changed no record the cases assert.
- The scratch home and the runner are gone. `seed.py` and `write-session.py` stay in this folder so the run
  can be repeated on a new day.
