# Triage — Story 8.4, round 2

Head of the round: `d536777`. Sources: `report-verify-8-4-r2.md`, `review-blind-hunter-8-4-r2.md`,
`review-edge-cases-8-4-r2.md`, `review-verification-gap-8-4-r2.md`.

Three reviewers converged on one cluster: the progress line is not safe against a closed or stalled
stream, and a stalled poll can still break the 5 s promise. Patch the cluster **structurally**, not
finding by finding.

## Structural requirement

**S1 — the progress line must never change the command's outcome or its exit code.**
`celestia stop 2>&1 | head -1`, `celestia stop 2>&-`, and a stderr closed before exec must all finish the
stop, boot the job out, and exit 0 when the Factory stopped. The fix must hold at process exit too:
CPython's final flush of a closed stream is what turns a suppressed write into exit 120. Write the line
with a mechanism that cannot raise at flush time, and prove it with a **real subprocess** in both shell
shapes, asserting the exit code and that the stop still ran. (`runner_commands.py:173`, `cli_app.py:388`,
findings BH1, EC1, EC2, EC5, BH4.)

**S2 — the 5 s promise must survive a slow poll.**
One poll's latency is subtracted from the cadence, so a 2 s `control.status` still yields 5 s gaps. The
`control.status` poll inside the wait must use a short timeout of its own (2 s, like the hook answer
bound), not the runner's 30 s default, and the look-ahead must use the measured latency of the last
iteration. Prove it with a fake whose iteration takes 2 s. (`runner_commands.py:234-244`,
`cli_app.py:177`, findings BH2, EC6, EC7.)

**S3 — "the runner is gone" needs connection evidence.**
A timeout, a cut frame or a non-OK answer is not proof the runner stopped. Only a connection-level
failure (missing or refused socket) means gone. A timeout must keep waiting and print that the runner is
taking longer than usual; a non-OK answer must keep the last known count and never claim no Agent is
saving. A second `celestia stop` in another shell must not make the first one lie. (`runner_commands.py:195-202`,
`:235-236`, findings BH3, EC3, EC4.)

## Test rows

| id | Finding | Required fix |
| --- | --- | --- |
| T1 | BH4: the closed-stream case asserts `result.exit_code` from an in-process call, so it cannot see exit 120 | Drive a real subprocess in both shell shapes and assert the exit code and that `launchd.bootout` ran |
| T2 | BH5: `TC-8.4-01:200` treats any drop as proof of a save | Tie the drop to a `final-save` the case itself sends, and assert the count line after it |
| T3 | BH6: `TC-8.4-03:95` uses `grep -q … \|\| echo`, whose exit 2 reads as "not found" | Make the probe distinguish 0, 1 and 2 |
| T4 | BH10: `stamps[0] < 1.0` measures call latency, not the cadence | Assert the cadence from the first **progress** line, not the headline |
| T5 | BH11: `captured.out.startswith("Stopped.")` still passes when a progress line lands on stdout | Assert the exact stdout content for `--json` and for the plain answer |
| T6 | BH13: no case drives the real `celestia stop` with a record the CLI cannot read | One case: `stop.json` unreadable, assert no false "no Agent is saving" claim |
| T7 | VG: `int(now - started)` can become `int(now)` and every test stays green | A fake clock that does not start at 0, so the printed "Waited N s" pins the subtraction |

## Cheap lows — fix now

BH7 (the "no Agent is still saving" line while the runner still answers `running`), BH8 (the limit
message loses "Still saving" when the count is unknown), BH9 (a comment describing the measurement the
fix removed), EC7 (assert `0 < poll < line_seconds` and `poll < limit`).

## Not fixed

| id | Finding | Reason |
| --- | --- | --- |
| BH12 | `epics.md` shows as modified | That is the leader's AC rewording; it lands with the Story's merge commit, not in your diff |
| L3, L4 | TERM-after-timeout counting; sleep and `monotonic` | Accepted in round 1, unchanged |

## Round rule

This is the last fix round before a final review. Fix S1 to S3 and T1 to T7. If a structural change makes
the Story bigger than the plan allows, say so and stop instead of widening it.
