# Review — Verification Gap Finder: Story 8.4, round 3 (final)

Lens: every acceptance criterion has a test that fails when the behaviour breaks, and no test passes
for the wrong reason.

- Target: `git diff a41289c..ac9e197`, branch `story/8.4-stop-progress`, HEAD `ac9e197`.
- Earlier rounds: `review-verification-gap-8-4.md`, `-r2.md`, routed by `triage-8-4-r2.md`; fixes claimed
  in `report-build-8-4-r3.md`.
- Environment: `.ai-aftifacts/implementation-artifacts/current-situation-epic-8.md`. No VM run.
- Method: read every file in `d536777..ac9e197` and every test that touches it; searched the tree for the
  changed symbols (`poll_runner`, `STOP_POLL_ANSWER_TIMEOUT`, `_replace_stream`, `No Agent is saving now`);
  then ran my own mutations in disposable copies of `ac9e197` at `/tmp/verify-gap-8-4-r3/{c1..c5}`
  (`git archive ac9e197`, no `.git`). Baseline on the copy: **87 passed**
  (`test_runner_commands.py`, `test_cli_app.py`, `tests/e2e/test_factory_lifecycle.py`, 108 s).
  The repo tree is untouched; the host `pytest` run seen during the round belonged to another session.

## Count

| Severity | Count |
| --- | --- |
| high | 0 |
| medium | 1 |
| low | 2 |

## Findings

### F1 — medium — the 2 s answer bound on the stop's status poll is set but nothing asserts it

- **Changed surface:** `runtime/celestia/apps/cli_app.py:196`
  `poll_runner=RunnerRpcApi(home.socket, answer_timeout=STOP_POLL_ANSWER_TIMEOUT)`, and
  `runtime/celestia/shared/domain/constants/timings.py:93` `STOP_POLL_ANSWER_TIMEOUT = HOOK_ANSWER_TIMEOUT`.
- **Impacted consumer:** the User's progress line during a poll that stalls, AC 1 (`epics.md:2118`, "one
  line at least every 5 s") and NFR-7; the wait at `runner_commands.py:313`, whose sleep clamps assume the
  next `control.status` costs about a poll.
- **Existing test evidence:**
  - `test_should_keep_the_cadence_when_one_poll_takes_three_seconds` (`test_runner_commands.py:428`) pins
    the look-ahead arithmetic with a 3 s fake, but its stalled answer (`TIMEOUT`, `:389`) is raised at
    once, so no test ever carries the client's 2 s bound into the cadence.
  - `test_cli_app.py:987` forwards `poll_runner` through unchanged, and the stand-in client
    (`monkeypatch.setattr(cli_app, "RunnerRpcApi", lambda *arguments, **named: runner)`, `:1108`, `:1131`,
    `:1155`) swallows every constructor keyword, so the timeout value is invisible.
  - Repo-wide grep for `STOP_POLL_ANSWER_TIMEOUT` and `poll_runner` finds only the definition, the wiring,
    the pass-through parameter (`runner_commands.py:218`) and the forwarding lambda. No assertion.
  - The repo already proves this exact wiring elsewhere: `test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner`
    (`test_cli_app.py:459`) records `answer_timeout` per method for `start`, and `test_hook_app.py:447`
    asserts the hook's 2 s.
- **Missing verification:** one assertion that the stop's `control.status` client is built with the 2 s
  answer timeout (and that `control.stop` keeps the runner default).
- **Demonstration:** in `/tmp/verify-gap-8-4-r3/c2` I changed `cli_app.py:196` to
  `poll_runner=RunnerRpcApi(home.socket)`, i.e. the runner's 30 s default. Result: **87 passed**, the e2e
  stop case and the 3 s cadence case among them. The same revert then leaves the User with a silent screen
  for up to 30 s while the runner accepts the socket and does not answer — the trouble this fix exists to
  remove.
- **Consequence:** a revert or a refactor of the one keyword ships a 30 s hole in the 5 s promise with a
  green suite; only the cadence arithmetic is protected, not the bound it depends on.
- **Disposition:** `patch` — extend `test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner`
  (or add its sibling) to run `main(["stop"])` with a recording client and assert
  `timeouts["control.status"] == timedelta(seconds=2)` while `timeouts["control.stop"] is None`; adding
  `("STOP_POLL_ANSWER_TIMEOUT", timedelta(seconds=2))` to `test_timings.py`'s table pins the constant too.

### F2 — low — AC 4's mapped case still never reaches its Given

- **Changed surface:** `runner_commands.py:301-306` prints a headline and the
  `No Agent is saving now; waiting for the runner to finish` line whenever `control.status` is not yet
  `stopped`, whatever `saving()` says, so "no Agent is still saving" is a state inside the wait, not an
  instant `Stopped.`
- **Impacted consumer:** AC 4 (`epics.md:2125-2126`), which the spec maps only to
  `test_should_print_the_stopped_summary_without_a_progress_line_when_no_agent_is_still_saving`
  (`test_runner_commands.py:524`).
- **Existing test evidence:** that case scripts `[ALREADY_STOPPED]` as its first answer (`:526`), so it
  exercises "the first `control.status` already answers stopped". The running + `saving() == ()` state is
  asserted nowhere: grep for `No Agent is saving now` finds the phrase table (`:717`), two negative
  assertions (`:636`, `test_cli_app.py:1166`), and the new UAT case — no positive assertion through
  `stop`. `TC-8.4-03` cannot see it either: with no session the record says `stopping: false`, so its
  first answer is `stopped`.
- **Missing verification:** a case whose status stays `running` while `saving()` is `()`.
- **Demonstration:** a regression that drops that line, or prints a bare count, in the "all saved, step
  still running" state leaves AC 4's mapped case green, because the case never leaves the already-stopped
  path.
- **Consequence:** AC 4's proof rests on a state that is not its Given, and the zero-count path through
  the CLI has no assertion. Carried from round 2 (F2 there); `triage-8-4-r2.md` has no row for it.
- **Disposition:** `patch` — add the seam case (`[WAITING]`, `saving=lambda: ()`) asserting the
  `No Agent is saving now` line, or rename this case and let `TC-8.4-03` carry AC 4.

### F3 — low — the spec's `## Verification` section still describes the pre-fix UAT harness

- **Changed surface:** `spec-8-4-stop-names-the-agent-it-waits-for.md`, "Tests, one line per acceptance
  criterion" and "UAT on the VM".
- **Impacted consumer:** the leader who accepts the Story from that section.
- **Existing test evidence:** the section says five `sleep 300` pids, `date +%s` stamps, a single
  `2>&1` capture, "the last line's text starts `Stopped. No Agent runs.`", `evidence/tc-8403-stop.txt`
  holding both streams, `FakeClock, test_runner_commands.py:63-71`, and that the e2e stop case "is
  unchanged". The committed cases disagree: `TC-8.4-01` uses five tmux panes on `-L celestia` with
  per-pane `window_id`, a stderr-only fifo with `time.time()` stamps at two decimals, the summary in
  `tc-8401-stop-out.txt`, and `saved` / `drop-inside-180` checks; `TC-8.4-03` separates
  `tc-8403-stop-err.txt`; `FakeClock` moved to `test_runner_commands.py:73-79`; and `ac9e197` adds
  `tests/e2e/test_factory_lifecycle.py:130`, which the section does not name.
- **Missing verification:** none in code; the artifact that states the Story's proof is stale.
- **Demonstration:** a leader checking a run against the spec looks for a file layout and a "last line"
  check the cases no longer produce, and can reject a correct run or accept the wrong evidence.
- **Consequence:** the Story's stated proof does not match its cases. Carried from round 2 (F3 there);
  not routed by `triage-8-4-r2.md`.
- **Disposition:** `patch` — rewrite those rows from the case files and the new e2e case.

## Round-2 fixes, verified by my own mutation

| r2 fix | Mutation I applied | Result I measured |
| --- | --- | --- |
| rebinding of a broken stream | `runner_commands.py:190` `_replace_stream(stream)` → `pass` (c1) | **1 failed** — e2e `assert 120 == 0`, stdout held only the headline; 86 passed |
| the closed-descriptor half of S1 | `runner_commands.py:185` `if stream is None: return` → `stream = sys.stdout` (c5) | **1 failed** — e2e `json.loads` on stdout saw the progress lines; confirms the `None` guard, not the rebinding, is what that shape pins |
| 2 s poll bound, cadence half | `runner_commands.py:294` `- (watch.poll + cost)` → `- watch.poll` (c4) | **1 failed** — `test_should_keep_the_cadence_when_one_poll_takes_three_seconds`; 82 passed |
| 2 s poll bound, answer-timeout half | `cli_app.py:196` `answer_timeout=STOP_POLL_ANSWER_TIMEOUT` dropped (c2) | **0 failed** — 87 passed. This is F1 |
| connection-only "gone" decision | `runner_commands.py:295` `if not healthy and not runner.is_running():` → `if not healthy:` (c3) | **2 failed** — the timeout case (`exit_code 1`) and the non-OK count case |
| r2 F1 / T7 subtraction | `runner_commands.py:303,306` `int(now - started)` → `int(now)` (c5, second mutation) | **1 failed** — `Waited 1002 s.` |

So two of the three fixes the brief names are pinned end to end (rebinding, connection-only gone), and
the third is pinned in its arithmetic but not in the value it depends on.

## Do the new tests pass for the wrong reason?

| New test | Check I ran | Verdict |
| --- | --- | --- |
| `test_should_finish_the_stop_and_exit_zero_when_the_progress_stream_is_closed` (`:130`) | `_replace_stream` removed (c1); `None` guard defeated (c5) | Holds: shape 1 pins the rebinding through exit 120, shape 2 pins the `None` guard. Neither shape is vacuous |
| `test_should_keep_the_cadence_when_one_poll_takes_three_seconds` (`:428`) | look-ahead cost removed (c4) | Holds: gap reached 7 s |
| `test_should_keep_waiting_and_say_the_runner_is_slow_when_one_status_times_out` (`:606`) | gone on any failed call (c3) | Holds |
| `test_should_keep_the_last_count_when_the_runner_answers_an_error` (`:640`) | same mutation (c3) | Holds |
| `test_should_count_one_agent_fewer_when_a_final_save_arrives` (`:457`) | `int(now)` (c5) | Holds: `Waited 1002 s.` |
| `test_should_print_only_the_response_object_when_a_stop_progresses_with_json` (`test_cli_app.py:1124`) | read only | Sound: `capsys` holds pytest's own streams, so a progress line sent to stdout would break the one-line count |
| `test_should_read_the_shutdown_state_without_claiming_no_agent_saves…` (`test_cli_app.py:1147`) | read only | Sound: `_saving` returning `()` would print `No Agent is saving now` and fail the negative assertion |
| `test_should_refuse_a_poll_that_cannot_keep_the_cadence…` | read only | Sound: each parameter breaks one guard in `__post_init__` |

One note that is not a finding: in the `2>&-` shape CPython starts with `sys.stderr is None` (probed on
3.14 here), so that shape never enters the rebinding path. It still pins the `None` guard, and the pipe
shape pins the rebinding, so the pair is complete — but the `report-build-8-4-r3.md` T1 row reads as if
both shapes prove the flush-time fix.

## Other findings

- The UAT's `gap-ok` (`TC-8.4-01:216`) still compares printed lines only to each other, never the last
  line to the stop's own end: the exit file carries no timestamp, so a product that prints four lines and
  then goes silent for the remaining ~180 s of the wait still yields `gap-ok True`. The cadence itself is
  caught by `test_runner_commands.py:423` and by the e2e's lines. Carried from round 2, unchanged.
