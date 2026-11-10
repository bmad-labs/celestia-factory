# Review — Verification Gap Finder: Story 8.4, round 2

Lens: every acceptance criterion has a test that fails when the behaviour breaks, and no test passes
for the wrong reason.

- Target: `git diff a41289c..d536777`, branch `story/8.4-stop-progress`, HEAD `d536777`.
- Round 1: `review-verification-gap-8-4.md`, routed by `triage-8-4-r1.md`; fixes claimed in
  `report-build-8-4-r2.md`.
- Environment: `.ai-aftifacts/implementation-artifacts/current-situation-epic-8.md`. No VM run.
- Method: read every changed file and every test that touches it; searched the whole repo for the
  changed symbols (`_progress_line`, `_wait_until_stopped`, `runner_commands` importers, `.saving`,
  the printed strings); then ran four mutations in a copy at `/tmp/verify-gap-8-4-r2/repo`
  (`rsync` of the working tree at `d536777`, no `.git`). Three were the builder's own claims, one was
  mine. Each mutation was restored, and the copy's `runner_commands.py`, `cli_app.py` and e2e file
  now `diff -q` clean against the repo. The repo tree is untouched.
- Baseline on the copy: 75 passed (`test_runner_commands.py`, `test_cli_app.py`, the e2e stop case).
- The questions in the brief, answered after the evidence: the UAT case does now count lines that
  **begin with** the headline (F-r1-H1 closed); the stderr assertion is on the **real** CLI process,
  not a fake (M5 closed, mutation confirms); no new case asserts only a mock's call for a behaviour
  that has no real-boundary assertion.

## Count

| Severity | Count |
| --- | --- |
| high | 0 |
| medium | 1 |
| low | 2 |

## Findings

### F1 — medium — the "how long it has waited" half of AC 1 is pinned only by fakes that start their clock at 0.0

- **Changed surface:** `runtime/celestia/shared/transports/cli/runner_commands.py:245`
  `report(_progress_line(names, int(now - started)))` — the number printed after `Waited`.
- **Impacted consumer:** the User's progress line on stderr, AC 1 at `epics.md:2119` ("how long it has
  waited"), and the e2e check at `tests/e2e/test_factory_lifecycle.py:126` (`assert "Waited" in
  target.last_cli.stderr`).
- **Existing test evidence:**
  - `test_runner_commands.py:415` asserts `text.startswith("5 Agents are still saving. Waited ")` — the
    number is never read.
  - `test_runner_commands.py:446-447` is the one case with a number, and its clock starts at `0.0`
    (`FakeClock`, `:73-75`), so `int(now - started)` and `int(now)` produce the same `2`.
  - `test_runner_commands.py:567-584` feeds the literal `5` to `_progress_line`, so it never exercises
    the call site that computes it.
  - `test_cli_app.py:1114` asserts only `"2 Agents are still saving" in captured.err`; its clock also
    starts at `0.0` (`StopClock`, `test_cli_app.py:935-937`).
  - The e2e asserts the substring `Waited`, nothing numeric.
  - Grep for `Waited` over `runtime/` and `tests/` finds these five sites and no other assertion.
- **Missing verification:** one assertion of the printed wait from a clock origin that is not zero.
- **Demonstration:** in the copy I replaced `int(now - started)` with `int(now)`. Result: 74 passed
  (`test_runner_commands.py` + `test_cli_app.py`) and the e2e stop case passed (1 passed). On a real
  Mac `time.monotonic()` is machine uptime, so the shipped line would read `Waited 93452 s.` for a
  14 s stop, and every test in the diff is still green.
- **Consequence:** a refactor that drops `- started` (or seeds `started` wrongly) ships a nonsense
  number to the one line AC 1 adds, with a green suite.
- **Disposition:** `patch` — give `FakeClock`/`StopClock` a non-zero origin
  (`self.now = 1000.0`) and let `test_should_count_one_agent_fewer_when_a_final_save_arrives` keep
  expecting `Waited 2 s.`; no new case is needed, and the existing exact-lines assertion then separates
  `now - started` from `now`.

### F2 — low — the unit case the spec maps to AC 4 never reaches its Given

- **Changed surface:** `runner_commands.py:233-250` prints the headline for any answer that is not
  `stopped`, whatever `saving()` says, so "no Agent is still saving" is a state with a headline and
  progress lines, not with `Stopped.` at once.
- **Impacted consumer:** AC 4, `epics.md:2126-2127`, which the spec maps solely to
  `test_should_print_the_stopped_summary_without_a_progress_line_when_no_agent_is_still_saving`
  (`spec-8-4-stop-names-the-agent-it-waits-for.md`, "Tests, one line per acceptance criterion").
- **Existing test evidence:** that case (`test_runner_commands.py:485`) scripts `[ALREADY_STOPPED]` as
  its first answer, so it exercises "the first `control.status` already answers stopped". The new
  `_progress_line` table (`:567-584`) covers the zero wording as a string only; no case runs the wait
  with `saving() == ()` and a `running` status. `TC-8.4-03` cannot see it either: with no session,
  `stop_factory_usecase.py` records `stopping: false`, so its first answer is `stopped`.
- **Missing verification:** a case whose status stays `running` while `saving()` is `()` — the real
  state measured in the e2e today (`No Agent is still saving. Waited 1 s.` … `Waited 13 s.`).
- **Demonstration:** a regression that prints a headline plus zero-count lines in that state (which is
  what the product does now) or that suppresses the count line there is not observed by any unit case;
  AC 4's mapped case would still pass because it never leaves the already-stopped path.
- **Consequence:** AC 4's proof rests on a state that is not its Given, and the zero-count path through
  the CLI has no assertion. This was edge-case review r1 #8 and has no row in `triage-8-4-r1.md`.
- **Disposition:** `patch` — add the `running` + `saving=lambda: ()` seam case and assert the
  `No Agent is still saving` line (or rename this case and let `TC-8.4-03` carry AC 4). The wording
  question itself is triage's, not this lens's.

### F3 — low — the spec's `## Verification` section still describes the pre-fix UAT harness

- **Changed surface:** `spec-8-4-stop-names-the-agent-it-waits-for.md` "### UAT on the VM" (the two
  table rows and the paragraph after them).
- **Impacted consumer:** the leader who accepts the Story from that section: it says the evidence is
  `date +%s` stamps over `celestia stop 2>&1`, five `sleep 300` pids, and "the last line's text starts
  `Stopped. No Agent runs.`".
- **Existing evidence:** the case files were rewritten in this commit and disagree with every one of
  those: `TC-8.4-01` captures stderr alone into a fifo and stamps with `time.time()` at two decimals
  (`TC-8.4-01:143-150`), the summary goes to `tc-8401-stop-out.txt` and is not in the stamped file
  (`:148-149`, `:192`), the sessions are tmux panes not `sleep` pids (`:88-130`), and no check looks at
  a "last line" (`:203-215`). The same section says the e2e stop case "is unchanged" while the commit
  adds two assertions to it (`tests/e2e/test_factory_lifecycle.py:123-126`).
- **Missing verification:** none in code; the artifact that states the Story's proof is out of date.
- **Consequence:** a leader checking a run against the spec would look for a format the case no longer
  produces, and could reject a correct run or accept the wrong evidence.
- **Disposition:** `patch` — rewrite those rows from the case files; they are the source of truth.

## Round-1 gaps, re-checked

| r1 id | State now | How I checked |
| --- | --- | --- |
| H1 (UAT counts the bare headline) | **closed** | `TC-8.4-01:191` `headlines = sum(text.startswith(HEADLINE) for text in texts)`, `:208` `headlines == 1`; the stamp line is stderr only, so the health clause cannot break it. `test-plan.md:504` matches |
| M1 / F4 (5 s cadence had no margin) | **closed** | `runner_commands.py:244` fires at `now + watch.poll >= next_line`; the e2e on the real clock measured `Waited 1, 5, 9, 13 s` — 4 s gaps. Mutation back to `now >= next_line` fails `test_runner_commands.py:414` |
| M2 (closed stderr aborted the wait) | **closed** | `runner_commands.py:173-174` `contextlib.suppress(OSError)`; `test_runner_commands.py:509` raises `BrokenPipeError` from the real default writer |
| M3 (unknown read as empty) | **closed** | `_saving` → `None` (`cli_app.py:212-219`), `_progress_line` `None` branch (`:258-259`); `_limit_message` skips the clause for `None` |
| M4 (a vanished runner read as a timeout) | **closed** | `runner_commands.py:195-202` boots the job out and answers `_unreachable_message()`; `test_runner_commands.py:540` asserts the message, `CF601`, exit 1 and the bootout |
| M5 / F2 (progress line unguarded) | **closed** | e2e asserts on `target.last_cli.stderr` of a real `cli_app.py` subprocess (`factory_scratch.py:299-311`, `capture_output=True`); my mutation to `pass` fails that case |
| M6 / F3 (CLI count wiring unguarded) | **closed** | `test_cli_app.py:1085` runs `main(["stop"])` with the real `saving=lambda: _saving(home)` and asserts `2 Agents are still saving` in `capsys.err`; `saving=lambda: ()` fails it |
| M7 (whole-second stamps) | **closed** | `test_runner_commands.py:411-415` on fractional stamps from `latency=0.01`; UAT `:198` `gap <= 5.0` on `time.time()` stamps |
| M8, M9, M10 (UAT label, window ids, cleanup) | **closed** | `TC-8.4-01:42,48-51,69` label `dev.celestia.cfuat-uat84.runner`; `:93,116` per-pane `window_id`; `:234` `kill-session`, no `kill-server` |
| F5 (singular/zero wording) | **closed** | `test_runner_commands.py:567-584`, four parametrized wordings |
| L1, L2 | **closed** | `shutdown.py:168` uses `not step.final_save`; `live-demo.md:380` says a line every 5 s |

## Mutation evidence — my own runs, in `/tmp/verify-gap-8-4-r2/repo`

| Mutation | Claimed by | Result I measured |
| --- | --- | --- |
| `runner_commands.py:174` `print(line, file=sys.stderr)` → `pass` | builder (M5) | e2e failed — `assert 'Stopping…' in ''`, `last_cli.stderr == ''` |
| `runner_commands.py:244` `now + watch.poll >= next_line` → `now >= next_line` | builder (M1/M7) | 1 failed — `test_should_print_the_headline_then_one_line_at_least_every_five_seconds_when_a_stop_waits`, `assert all(later - earlier <= 5.0 …)` |
| `cli_app.py:186` `saving=lambda: _saving(home)` → `saving=lambda: ()` | builder (M6) | 1 failed — `test_should_count_the_agents_from_stop_json_on_the_cli_progress_line`, stderr read `No Agent is still saving. Waited 4 s.` |
| `runner_commands.py:245` `int(now - started)` → `int(now)` | none | **0 failed** — 74 passed, and the e2e passed. This is F1 |

So the three fixed links the builder claimed are genuinely pinned, and the waited number is not.

## Other findings

- The UAT's `gap-ok` (`TC-8.4-01:198`) compares printed lines only to each other, never the last line
  to the stop's own end: the exit file (`:150`) carries no timestamp. A product that prints four lines
  and then goes silent for the remaining ~180 s of the wait still yields `gaps` of 4 s,
  `count-drops True`, `headline-count 1` and `checks-ok True`. The cadence itself is caught by
  `test_runner_commands.py:414` and by the e2e's four lines, so this is a weak claim in the case rather
  than an unverified behaviour. [low]
- Carried from r1 and still unrouted: the count reaches zero while the stop still waits. Measured on
  the real e2e today, the stderr is `No Agent is still saving. Waited 1 s.` through `Waited 13 s.`, so
  the line AC 1 adds reads "nothing is saving, why does it wait" for the whole tail. Product question
  for triage, unchanged by this round. [low]
- `timings.py:85-87` now states NFR-7 as "no command leaves the User without a progress line for more
  than 5 s", but `start` waits up to `RUNNER_START_WAIT` 10 s with no line (`runner_commands.py:121-127`
  → `:285-299`). Start is outside this diff; the new comment asserts a rule the product does not meet
  and no test names either way. [low]
- r1's other finding still holds in the unit fake: `test_runner_commands.py:371` answers
  `{"summary": HEADLINE}` for `control.stop`, while production answers `HEADLINE + " No health
  problem."` (`factory_status_presenter.py:23`). The e2e now observes the real string, so the coverage
  exists; the fake still cannot tell the two apart. [low]
