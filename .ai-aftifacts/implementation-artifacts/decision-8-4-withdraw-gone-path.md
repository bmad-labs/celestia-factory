# Leader decision — Story 8.4, withdraw the "runner vanished mid-wait" path

Date: 2026-11-10. Head: `a03eca3`. Decided by the leader; no approval tier changes.

## Why

Triage round 1 row **M4** asked the builder to "say the runner stopped answering and still boot the job
out" when a runner dies mid-wait. Story 8.4's acceptance criteria never ask for that:

- AC 1: headline, then a progress line at most 5 s apart.
- AC 2: the count drops after a save.
- AC 3: past the shutdown limit, the message names the Agents still saving and the retry command, and the
  exit code is unchanged.
- AC 4: with nothing saving, `Stopped. No Agent runs.` and exit 0.

No design clause states what a stop does when the runner disappears: `designs/03-ingress-api/user-control.md`
gives the limit message and the retry, and `CF601` already means "the runner is not running". The path I
asked for invented a state machine — declare the runner gone, boot the job out, clear the stop record —
that a live launchd `KeepAlive` runner contradicts. Four review rounds then fought that invention:

- the two-refused-poll gate fires inside launchd's 10 s `ThrottleInterval` restart window;
- a failed `bootout` is reported as an unload, and the record a restarted runner needs is deleted;
- a `control.stop` that fails on a dead runner still leaves `stopping: true`, so `start` answers `CF602`;
- and two of the remaining findings are tests for code that should not exist.

The defect is the requirement, not the code. Withdraw it.

## What the builder must do

1. **Remove the early "gone" declaration.** The wait runs to its limit, as the design says. A runner that
   does not answer is just a poll that did not answer: print the existing "taking longer than usual" line,
   wait on, and let the limit message do the work. `CF601`, the retry sentence and the exit codes stay.
2. **Remove the bootout that the gone path performs mid-wait.** The bootout after a normal `stopped`
   answer stays.
3. **Never delete `stop.json`.** The CLI is not its writer; the record's lifecycle belongs to the runner.
   Drop `forget_stop` and everything that calls it.
4. **Two consecutive failures no longer mean anything** once the declaration is gone: drop the counter.
5. Delete the tests that only covered the removed path, and the two test gaps the reviewers found only
   exist to prove it (`failures = 0`, the guarded `_replace_stream` in the removed branch).
6. Keep everything else from round 4: the X1 cadence, the X3 `answer_timeout` assertion, `names` starting
   `None`, the guarded writer, the stall wording, and the UAT cases.
7. Update the spec's `## Verification` and any sentence that describes the removed path.

If removing the path leaves AC 3's limit message weaker than the design asks, say so in the report and
stop: that would be a real gap, not this decision's to paper over.

## Gates

All four, with counts. Revert-check the X1 cadence and the X3 timeout once more, because they must survive
the deletion.

Commit on `story/8.4-stop-progress`: `refactor(control): let a stop wait out its limit instead of guessing the runner is gone`.
