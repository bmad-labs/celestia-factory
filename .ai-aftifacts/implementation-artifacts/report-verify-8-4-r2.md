# Verify report — Story 8.4, round 2: Stop says which Agent it waits for

Verifier subagent, independent of the builder. Branch `story/8.4-stop-progress`, head `d536777`, base
`a41289c`. Round 1 report: `report-verify-8-4.md`; triage: `triage-8-4-r1.md`; builder:
`report-build-8-4-r2.md`. `epics.md` is modified in the working tree by the leader (the AC 1 reword) and
is not committed; this report reads the reworded text. No product code edited. No VM run in this phase,
per the phase brief. Environment: `current-situation-epic-8.md`.

## Verdict: PASS

The three product findings that changed behaviour (M1, M2, M3, M4) are fixed and each has a test that
fails when the fix is removed. The four gates are green, both required mutations go red on the case that
owns the behaviour, and no socket shape changed. One new UAT case defect was found and fixed by me: the
`-L celestia-uat84` server put the case's window ids out of reach of the runner, which is fixed to
`-L celestia`. The three UAT cases stay unrun in this phase.

## 1. Gates on `d536777`

From the repo root, in the `AGENTS.md` order. Counts, not exit codes.

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1124 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5848 passed in 351.18s (0:05:51)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0, cancelled 0, skipped 0` |

5848 is round 1's 5840 plus 8, which is the builder's count. The count is explained by the rewritten
cadence case, the closed-stream case, the vanished-runner case, four wordings of the progress line, the
missing-record case and the CLI count line; the e2e stop keeps its one case and gains two assertions.

## 2. Falsification

Copy of the head commit at `/tmp/verify-8-4-r2/` (`git archive d536777`), never the repo tree. Baseline in
the copy: `74 passed` for `test_runner_commands.py` plus `test_cli_app.py`.

### Mutation A — remove the look-ahead in the cadence

`runner_commands.py:244`: `now + watch.poll >= next_line` → `now >= next_line`, which is the old
look-back the triage's M1 names.

Result — red on the cadence case, at the gap assertion, with the fractional stamps the new test uses:

```
>       assert all(later - earlier <= 5.0 for earlier, later in itertools.pairwise(stamps))
E       assert False
runtime/celestia/shared/transports/cli/test_runner_commands.py:414: AssertionError
FAILED ...::test_should_print_the_headline_then_one_line_at_least_every_five_seconds_when_a_stop_waits
1 failed, 24 passed in 0.15s
```

### Mutation B — make `_saving` return `()`

`cli_app.py:218-219`: the body became `shutdown = JsonStopRepository(home.stop_file).read(); return ()`, so
the reader answers "nothing is saving" for every state.

Result — red on three cases: the real reader, the missing-record reading, and the CLI count line that
drives `main(["stop"])`:

```
>       assert "2 Agents are still saving" in captured.err
E       AssertionError: assert '2 Agents are still saving' in 'Stopping.\nNo Agent is still saving. Waited 4 s.\n'
FAILED ...::test_should_read_the_saving_agents_from_stop_json_when_the_cli_builds_its_list
FAILED ...::test_should_read_no_state_when_the_stop_record_is_missing
FAILED ...::test_should_count_the_agents_from_stop_json_on_the_cli_progress_line
3 failed, 46 passed in 1.89s
```

The stderr line in that failure is the triage's M3 defect reproduced: a false all-clear while two Agents
save. The copy was restored to the head content after each mutation; nothing in the repo was touched.

## 3. Acceptance criteria map

Text from the working-tree `epics.md` Story 8.4, with AC 1 as the leader reworded it.

| # | Criterion | Test that proves it | Result |
| --- | --- | --- | --- |
| 1 | five live sessions; `celestia stop` prints the headline `Stopping. Each Agent saves its work first.`, "which is the standard summary and may carry the health clause after it", then one line at least every 5 s naming the count and the wait | `runtime/celestia/shared/transports/cli/test_runner_commands.py:384` — headline first (`stamps[0] < 1.0`, `lines[0][1] == HEADLINE`), `len(lines) >= 4`, every fractional gap `<= 5.0`, each later line starts `5 Agents are still saving. Waited `; the real process at `tests/e2e/test_factory_lifecycle.py:103`, whose :124-126 assertions require the headline and `Waited` on the real CLI's stderr | PASS |
| 2 | one Agent's save finishes, the next progress line counts one fewer | `test_runner_commands.py:419` `test_should_count_one_agent_fewer_when_a_final_save_arrives` — exact lines `(0.0 headline)`, `(2.0 "4 Agents are still saving. Waited 2 s.")`; the count rule at `runtime/celestia/shared/domain/entities/test_shutdown.py:281` | PASS |
| 3 | the wait passes the shutdown limit; the message names the Agents still saving and the retry command, and the exit code is unchanged | `test_runner_commands.py:451` — `"Still saving: po, architect."`, `` `celestia stop` again ``, `("CF601", 1)`, `booted == []`; the real timeout at `runtime/celestia/apps/test_cli_app.py:1014` | PASS |
| 4 | no Agent is still saving; it prints `Stopped. No Agent runs.` and exits 0 | `test_runner_commands.py:485` — summary, `exit_code == 0`, `lines == []`, job booted out; `test_cli_app.py:782` asserts no stderr line on a clean stop | PASS |

No GAP. The cases that the triage added for the new behaviour, and what each pins:

| id | Test |
| --- | --- |
| M1 + M7 | `test_runner_commands.py:384` — fractional stamps with `latency=0.01` per socket call, so a whole-second clock cannot hide the drift |
| M2 | `test_runner_commands.py:509` — a stderr whose `write` raises `BrokenPipeError`; the stop still answers `Stopped.` with exit 0 and still boots the job out |
| M3 | `test_runner_commands.py:576` — four parameterized wordings including `Reading the shutdown state. Waited 5 s.`; `test_cli_app.py:1074` — a missing record is `None`, not `()` |
| M4 | `test_runner_commands.py:540` — a `control.status` that fails answers `CF601` with `The runner stopped answering…`, no limit text, no `Still saving`, and the job unloaded |
| M5 | `tests/e2e/test_factory_lifecycle.py:124-126` — the real subprocess's stderr carries the headline and `Waited` |
| M6 | `test_cli_app.py:1085` — `main(["stop"])` with a two-step `stop.json` prints `2 Agents are still saving` on stderr and `Stopped.` on stdout |

## 4. UAT cases

### The two required greps

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.4-*.md | grep -v '  $'
(no output)

$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.4-*.md
(no output)
```

Both print nothing, which is the pass condition.

### The three round-2 checks

| Check | Result |
| --- | --- |
| Cleanup kills no shared tmux server | PASS — `grep -n kill-server tests/uat/testcases/TC-8.4-*.md` prints nothing. `TC-8.4-01` cleans with `tmux -L celestia kill-session -t uat84`, and its opening line does the same before creating; `TC-8.4-03` opens no tmux session and cleans no tmux state |
| The launchd label matches what the CLI derives | PASS — read-only probe on the head commit: a checkout whose origin is `https://github.com/cfuat/uat84` gives `dev.celestia.cfuat-uat84.runner`, which is the label both cases bootstrap and boot out. `runner_label` is `dev.celestia.{repo.slug}.runner` (`runner_commands.py:79-81`); `slug` is `owner-name` (`github_repo.py:44-45`) |
| Each session registers its own window id | PASS — the setup reads `#{window_name} #{pane_pid} #{window_id}` per pane and writes `windows[role][1]` into that Agent's entry; the round-1 `"@0"` for all five is gone |

### Case defect found and fixed in round 2

The triage's M10 fix moved the panes to a server of the run alone, `-L celestia-uat84`. The runner cannot
see those panes, because its tmux API names one server for every call:

```
runtime/celestia/shared/api/impl/tmux_cli_api.py:14   SERVER = "celestia"
runtime/celestia/shared/api/impl/tmux_cli_api.py:230  [self._binary, "-L", SERVER, *arguments]
```

`AdvanceStopUseCase._end` closes each ended session by the id in the registry
(`advance_stop_usecase.py:140` `self._tmux.kill_window(entry.window_id)`), so the runner would send
`tmux -L celestia kill-window -t @N` with ids minted on another server. Window ids start at `@0` on every
server, so with a `celestia` server up the stop would close five windows it never created — the User's
own panes. Fix in `TC-8.4-01`: every tmux call uses the Factory's server `-L celestia`
(`AGENTS.md` §15 names it as the UAT server), the panes live in the case's own session `uat84`, and
cleanup stays at session granularity, `kill-session -t uat84`, which still honours M10: no server dies,
and no other session is touched. The header, the setup comment and the cleanup comment say why.

Nothing here is a product problem.

## 5. Claim check — no socket shape changed

```
$ git diff --name-only a41289c..d536777 | grep -E 'control\.status|_api\.json|schema|status_presenter|get_status'
NONE
```

- The changed files are the CLI (`cli_app.py`), the CLI transport (`runner_commands.py`), the `Shutdown`
  entity and its test, the timings, the three test files, the demo doc and the UAT files. No
  `control.status` use case, presenter, `control.status.md`, `control.status.schema.json` or
  `designs/03-ingress-api/_api.json`.
- The progress vessel is still `registry/stop.json`: `_saving` reads `home.stop_file` through
  `JsonStopRepository` (`cli_app.py:212-219`). `Shutdown.saving` is a property only, so it reaches no
  record and no response.
- The two new answer texts reuse `CF601` (`RUNNER_UNAVAILABLE`): the real timeout keeps the limit
  message and leaves the job loaded; a vanished runner answers `_unreachable_message` and unloads it.
  No new error code, no exit-code change.

## 6. What remains unrun

| Case | State | Why |
| --- | --- | --- |
| `TC-8.4-01` five Agents, the line every 5 s, the count dropping | `NOT RUN` | Needs the VM `factory-lab`: a real runner under a scratch launchd label, five real panes, real `celestia final-save` from two panes |
| `TC-8.4-03` the empty stop | `NOT RUN` | Needs the VM: a real runner with no registered session and a real launchd job to boot out |
| `TC-8.4-02` the limit message at 205 s | `BLOCKED` | A stop past `STOP_WAIT` needs a hung runner tick, which no supported harness creates. Unit coverage is the evidence, and mutation A/B above show it is real |

The three product rows the triage left open — L3 (a `TERM` step in its grace window still counts) and L4
(`time.monotonic` across sleep) — are accepted by the triage and unchanged; L1 and L2 are fixed
(`shutdown.py:168` reuses `Session.final_save`; `docs/demo/live-demo.md:380` names the progress line).

The case file I edited in this round is `TC-8.4-01`; the leader should read the `-L celestia` change with
the UAT run.
