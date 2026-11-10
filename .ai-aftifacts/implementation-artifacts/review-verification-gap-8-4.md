# Review — Verification Gap Finder: Story 8.4 "Stop says which Agent it waits for"

Lens: every acceptance criterion has a test that fails when the behaviour breaks, and no test passes
for the wrong reason.

- Target: `git diff a41289c..a5ccd05`, branch `story/8-4-stop-progress`.
- Story: `epics.md:2108-2127`. Plan: `spec-8-4-stop-names-the-agent-it-waits-for.md`.
- Environment: `.ai-aftifacts/implementation-artifacts/current-situation-epic-8.md`. No VM run.
- Method: read every changed file and every test that touches it; searched the whole repo by symbol
  and by printed string; then mutated a copy at `/tmp/verify-gap-8-4/repo` to see which mutation the
  suite catches. The repo tree is untouched. Line numbers are against the working tree at review time;
  other reviewers edited the three UAT case files while I read them, and their checks are unchanged.
- Baseline on the copy: `5840 passed in 450.49s` (`uv run --no-project --with pytest==9.2.0 … pytest`).

## Count

| Severity | Count |
| --- | --- |
| high | 1 |
| medium | 3 |
| low | 1 |

## Findings

### F1 — high — `TC-8.4-01` cannot pass: the headline the runner sends carries a health clause

- **file:line:** `tests/uat/testcases/TC-8.4-01-a-stop-says-who-is-still-saving.md:188`, `:201`
- **Quoted code:**
  ```
  print("headline-count", texts.count("Stopping. Each Agent saves its work first."))
  ...
  texts.count("Stopping. Each Agent saves its work first.") == 1,
  ```
- **Why it cannot pass:** the line the CLI prints is not that string. `control.stop` answers
  `FactoryStatusPresenter.of("running", HEADLINE, self._health.problems())`
  (`stop_factory_usecase.py:71`), and `factory_status_presenter.py:23` builds
  `f"{headline} {health}"`, which is `Stopping. Each Agent saves its work first. No health problem.`
  The CLI reports `plain_summary(started)` (`runner_commands.py:189` → `:225`).
  Measured on the real path (real runner, real CLI, e2e `test_should_end_every_session_and_boot_the_job_out_when_the_cli_stops`),
  first printed line: `Stopping. Each Agent saves its work first. No health problem.`
  So `texts.count(<bare headline>)` is `0`, `headline-count 0`, and `checks-ok` is `False` on a
  correct product. The `startswith` check above it passes; the exact-equality check never can.
- **Consequence:** AC1 (`epics.md:2118`) keeps no passing proof. The four unit cases inject their own
  headline (`test_runner_commands.py:344`), so they never see the production string either. The
  Story's own UAT fails, and the failure looks like a product defect.
- **Fix:** compare the prefix, not the line:
  `sum(text.startswith("Stopping. Each Agent saves its work first.") for text in texts) == 1`, and
  correct the row in `tests/uat/test-plan.md:504` to match.

### F2 — medium — no test in the repo ever looks at a progress line

- **file:line:** `runtime/celestia/shared/transports/cli/runner_commands.py:167-169`
  (`print(line, file=sys.stderr)`), against `runtime/celestia/apps/test_cli_app.py:797`
  (`assert captured.err == ""`).
- **Quoted code:**
  ```
  def _report_progress(line: str) -> None:
      """A stop's progress is not the command's answer: stdout keeps one response, so the lines go to stderr."""
      print(line, file=sys.stderr)
  ```
- **Why it cannot fail:** every new case passes its own writer — `report=lambda line: lines.append(...)`
  (`test_runner_commands.py:393`, `:429`) or `report=lines.append` (`:461`, `:488`) — so `_report_progress`
  never runs. Its only mention in a test is the emptiness check at `test_cli_app.py:797`, on a stop
  that answers `stopped` at once and therefore prints nothing. A grep for `Waited` and
  `still saving` under `runtime/` finds the producer only.
  Experiment: replace the body with `return None`. The 88 tests of `test_runner_commands.py`,
  `test_cli_app.py` and `test_shutdown.py` pass, and all 32 tests under `tests/` pass.
- **Consequence:** the half of AC1 the User actually sees — a line on screen every 5 s — has no
  automated proof. Deleting the writer, or leaving stderr closed, ships green.
- **Fix:** assert the line in the test that already produces it. The e2e stop prints the headline and
  two `Waited` lines today (measured), and `factory_scratch.py:303-311` keeps the finished process at
  `target.last_cli` with `capture_output=True`. Add
  `assert "Stopping. Each Agent saves its work first." in target.last_cli.stderr` to
  `tests/e2e/test_factory_lifecycle.py:103`, or a `capsys` case on `stop()` with the default
  `report=`.

### F3 — medium — the CLI wiring that supplies the count is untested

- **file:line:** `runtime/celestia/apps/cli_app.py:186`
- **Quoted code:** `return stop(runner, launchd, runner_label(repo()), saving=lambda: _saving(home))`
- **Why it cannot fail:** `_saving` is covered alone (`test_cli_app.py:1034`), and the four seam cases
  pass their own `saving=` (`test_runner_commands.py:386,422,454,486`). The one CLI case that runs `stop`
  for real, `test_should_boot_the_job_out_after_the_stop_answers_stopped`
  (`test_cli_app.py:782`), gets `stopped` on the first status answer, so it returns before the count is
  ever read. Experiment: `saving=lambda: ()` — `test_cli_app.py` and all of `tests/` stay green
  (79 passed).
- **Consequence:** a stop in production would print `No Agent is still saving. Waited N s.` for the
  whole wait and AC2 could never be observed, with no failing test.
- **Fix:** in `test_cli_app`, replace `cli_app.stop` with a spy, write a `stop.json` with two `NOTICE`
  steps to `HOME.stop_file`, call `main(["stop"])`, and assert the spy's `saving()` returns
  `("po", "architect")`. The composition is what breaks; a spy fits it, and it needs no clock.

### F4 — medium — the 5 s cadence has no margin, so the case's whole-second gap check can read 6

- **file:line:** `runtime/celestia/shared/transports/cli/runner_commands.py:228`,
  `runtime/celestia/shared/domain/constants/timings.py:88`,
  `tests/uat/testcases/TC-8.4-01-a-stop-says-who-is-still-saving.md:191`
- **Quoted code:**
  ```
  elif now - reported_at >= watch.line_seconds or names != last:      # runner_commands.py:228
  STOP_PROGRESS_SECONDS = 5.0                                          # timings.py:88
  print("gap-ok", all(gap <= 5 for gap in gaps))                       # TC-8.4-01:191
  ```
- **Why it cannot fail in the unit suite:** the threshold equals the limit, and one line costs five
  polls, so the printed interval is `line_seconds + 5 × poll overhead` — above 5 s by construction.
  `FakeClock.sleep` (`test_runner_commands.py:78`) advances exactly `seconds`, so the fake gaps are
  exactly `5.0` and the overshoot is invisible. A real-clock run shows it (next block).
  Measured on the real clock (`/tmp/verify-gap-8-4/drift.py`, real `stop()`, real `time.sleep`,
  44 lines over 230 s): real gaps `5.015`-`5.047` s, and the whole-second stamps read
  `[... 5, 5, 6, 5, 5 ...]` — `max_whole_gap=6`, `any_gap_over_5=True`, at line 27 of 44.
- **Consequence:** a `TC-8.4-01` stop runs ~190 s (three sessions time out at 180 s,
  `timings.py:49`), which is ~38 lines, past the line where the measured run shows the 6. So
  `gap-ok` is `False` on a correct product, and with F1 the case has two independent reasons to fail.
  It also means NFR-7 ("no line for more than 5 s", `epics.md:115`) is missed, not met: the lines are
  5.02-5.05 s apart.
- **Fix:** report with one poll of margin — `now - reported_at >= watch.line_seconds - watch.poll`
  (≈4 s), or `STOP_PROGRESS_SECONDS = 4.0` — and relax the UAT to `gap <= 6` so a slow guest never
  fails a correct build.

### F5 — low — the singular and zero wordings have no test

- **file:line:** `runtime/celestia/shared/transports/cli/runner_commands.py:240`, `:242`
- **Quoted code:**
  ```
  count = "No Agent is still saving"
  ...
  count = "1 Agent is still saving"
  ```
- **Why it cannot fail:** a grep for both strings under `runtime/` and `tests/` finds the producer
  only. No unit case reaches either branch. The UAT regex `[0-3] Agents? (is|are) still saving` does match
  the singular form, but it is a `wait_until` condition, not an assertion on the wording.
- **Consequence:** a grammar or wording change ships unseen. The zero branch is the one every healthy
  stop prints, so its text is the one the User reads most.
- **Fix:** a table case over `_progress_line` for `()`, `("po",)` and two names, beside the other
  `test_runner_commands.py` cases.

## Mutation evidence — what the suite does catch

Run in `/tmp/verify-gap-8-4/repo`, each mutation restored after the run.

| Mutation | Result | Verdict |
| --- | --- | --- |
| `report` prints to stdout (not stderr) | 1 failed (`tests/e2e/test_factory_lifecycle.py::test_should_end_every_session_and_boot_the_job_out_when_the_cli_stops`) | guarded |
| drop the `or names != last` count trigger | 1 failed (`test_should_count_one_agent_fewer_when_a_final_save_arrives`) | guarded |
| headline printed again on the second poll | 2 failed | guarded |
| `_saving` reads `sessions.json` | 1 failed (`test_should_read_the_saving_agents_from_stop_json_when_the_cli_builds_its_list`) | guarded |
| `_report_progress` body → `return None` | 0 failed (88 + 32 tests) | **F2** |
| `saving=lambda: ()` in `cli_app.py:186` | 0 failed (79 tests) | **F3** |

So AC2's count rule, the headline-once rule, the stdout contract and `_saving`'s own read are all
pinned. The two unguarded links are the two that carry the change to the User.

## Other findings

- The fake at `test_runner_commands.py:348-361` answers `{"summary": HEADLINE}` for `control.stop`,
  but production answers `HEADLINE + " No health problem."` (`factory_status_presenter.py:23`). The
  fake hides exactly the suffix that makes F1 unprovable. Build the fake answer with
  `FactoryStatusPresenter` so a unit case can see the real first line.
- Measured on the real path, a healthy five-session stop prints
  `Stopping. Each Agent saves its work first. No health problem.`, then
  `No Agent is still saving. Waited 5 s.` and `No Agent is still saving. Waited 10 s.`, then
  `Stopped. No Agent runs.` The count reaches zero while the command still waits ~10 s for the
  shutdown tail. AC1 exists so the User can tell a slow stop from a hung one; a zero count for the
  whole tail is a third reading — "nothing is saving, so why does it wait?" — and no test names it.
  Product question for triage, not a verification gap.
- `TC-8.4-02`'s BLOCKED reason holds up: `advance_stop_usecase.py:99-131` always reaches `done` from
  a timed-out or killed step, inside `STOP_WAIT` 205 s, and `STOP_WAIT` has no config override I
  found. The unit cases it cites do assert the message, the retry command and `CF601`.
