# Build report — Story 8.4, fix round 1

Branch `story/8.4-stop-progress`. Base `a5ccd05`; one new commit `d536777`
`fix(control): keep a stop's progress honest when the state or the stream is missing`. Amended nothing,
merged nothing, pushed nothing.

Triage: `.ai-aftifacts/implementation-artifacts/triage-8-4-r1.md`. Every high and medium row is fixed.
`L3` and `L4` stay unfixed, as the triage's own last section says.

`epics.md` was already modified in the working tree by the leader (the AC 1 reword) when this round
started. It is left uncommitted and unedited, and the UAT case and the plan row now follow its wording.

## Per id

### H1 — the headline carries the health clause (test layer)

The product still prints `plain_summary(started)`, which is `HEADLINE + " No health problem."`; that is
the standard summary and AC 1 now allows the clause. The case counts lines that **begin with** the
headline instead of lines equal to it:

- `tests/uat/testcases/TC-8.4-01-a-stop-says-who-is-still-saving.md` (checks block): `headlines =
  sum(text.startswith(HEADLINE) for text in texts)`, and `checks-ok` requires `headlines == 1`.
- Same file, header paragraph and the `**Then**` lines: the headline is named as the standard summary
  that may carry the health clause.
- `tests/uat/test-plan.md` row `TC-8.4-01`: same wording.

### M1 — the cadence looks ahead, not back

`runtime/celestia/shared/transports/cli/runner_commands.py:230,241-246`: the loop keeps `next_line =
now + line_seconds` and fires when `now + watch.poll >= next_line`. With `poll` 1 s and
`line_seconds` 5 s a line is due every 4 s, so the printed gap stays inside 5 s even when a poll costs a
little. The docstring says why.

### M2 — a closed stderr cannot abort the wait

`runner_commands.py:168-175`: the write is `with contextlib.suppress(OSError):`. A `head -1` pipe or a
closed descriptor now ends nothing and the bootout still runs.

### M3 — unknown is not empty

- `runtime/celestia/apps/cli_app.py:212-219`: `_saving` answers `tuple[str, ...] | None`; a missing or
  unreadable `registry/stop.json` is `None`, not `()`.
- `runner_commands.py:253-267`: `_progress_line` prints `Reading the shutdown state. Waited n s.` for
  `None`, and only prints `No Agent is still saving` when the record says so.
- `_limit_message` (`:269`) takes the same type; `if names:` skips the clause for `None` as it did for `()`.

### M4 — a vanished runner is not a timeout

`runner_commands.py:212-251` returns `(Response | None, names, unreachable)`. On a failed `control.status`
the wait answers `unreachable=True`; `stop` (`:177-210`) then boots the job out and returns
`Response.failure(RUNNER_UNAVAILABLE, _unreachable_message())` (`:277`) — `CF601`, exit 1, no limit, no
names. The real timeout keeps the limit message and leaves the job loaded.

### M5 — the progress line on stderr is pinned

`tests/e2e/test_factory_lifecycle.py:124-126`: the real `celestia stop` subprocess must carry
`Stopping. Each Agent saves its work first.` and a `Waited` line on stderr. That test drives `main` →
`_runner_command` → `stop` → `_wait_until_stopped` → `_report_progress` in a real process.

### M6 — the CLI wiring that supplies the count is pinned

`runtime/celestia/apps/test_cli_app.py:985` adds `_stop_with_fake_clock`, which keeps `cli_app.stop`'s real
body but injects a scripted `StopWatch`; `:1085`
`test_should_count_the_agents_from_stop_json_on_the_cli_progress_line` writes a two-step `stop.json`,
calls `main(["stop"])`, and requires `2 Agents are still saving` in `capsys.err` with `Stopped.` on stdout.

### M7 — fractional stamps, and the bound the product promises

`runtime/celestia/shared/transports/cli/test_runner_commands.py:384` now runs `ScriptedStopRunner` with
`clock` and `latency=0.01`: every socket call charges the clock. Stamps are fractional and the assertion
is `all(later - earlier <= 5.0 ...)`. The UAT reader also timestamps with `time.time()` at two decimals,
so `TC-8.4-01` checks `gap <= 5.0` on fractional stamps (no `date +%s` rounding to 6).

### M8 — the launchd label

Confirmed fixed in the case files (the verifier's edit, adopted by this commit): each case makes a scratch
checkout at `$RUN_DIR/product` whose origin is `https://github.com/cfuat/uat84`, `cd`s into it, and the
plist runs `--repo cfuat/uat84`. `runner_label(product_repo(...))` therefore computes
`dev.celestia.cfuat-uat84.runner`, which is the label the case bootstraps and boots out.

### M9 — the real window id per session

`TC-8.4-01` setup reads `#{window_name} #{pane_pid} #{window_id}` and writes each pane's own `window_id`
into its registry entry.

### M10 — cleanup touches no other server

`TC-8.4-01` now uses a per-run server `-L celestia-uat84` for `kill-session`, `new-session`, `new-window`,
`list-panes` and `send-keys`, and cleanup is `kill-session -t uat84`, never `kill-server`. `TC-8.4-03`
creates no tmux session and no longer kills a server at all.

### L1 — one home for the save rule

`runtime/celestia/shared/domain/entities/shutdown.py:168`: `and not step.final_save`.

### L2 — the demo expected output

`docs/demo/live-demo.md:380`: the stop prints the headline with its health clause, then a progress line
every 5 s, then `Stopped. No Agent runs.`

### Not fixed

| id | Reason |
| --- | --- |
| L3 | The triage marks it correct and unfixed: a `TERM` step has not saved, so it still counts. The Story spec's `## Deferred` already records the grace-window reading. |
| L4 | `time.monotonic` and sleep are the existing timing rule, outside this Story. |

## Mutations — each new test fails when its behaviour is removed

Every mutation was applied to the repo file, the owning test was run, and the file was restored with the
edit tool. The working tree is back at `d536777`; `git diff` is empty apart from the leader's `epics.md`.

| Test (where) | Mutation | Result |
| --- | --- | --- |
| `test_runner_commands.py:384` cadence (M1/M7) | `runner_commands.py:244`: `now + watch.poll >= next_line` → `now >= next_line` (the old look-back) | 1 failed — `assert all(later - earlier <= 5.0 …)` is False |
| `test_runner_commands.py:509` closed stream (M2) | `runner_commands.py:168`: drop `with contextlib.suppress(OSError):` | 1 failed — `BrokenPipeError` out of `_report_progress` |
| `test_runner_commands.py:540` vanished runner (M4) | `runner_commands.py:236`: `return None, names, True` → `False` | 1 failed — message was `The Factory is still stopping after 205 s. Still saving: po, architect.` |
| `test_runner_commands.py:576` wording (M3) | `runner_commands.py:253`: delete the `names is None` branch | 1 failed — expected `Reading the shutdown state…`, got `No Agent is still saving…` |
| `test_cli_app.py:1074` missing record (M3) | `cli_app.py:219`: `else None` → `else ()` | 1 failed — `assert () is None` |
| `test_cli_app.py:1085` count from `stop.json` (M6) | `cli_app.py:186`: `saving=lambda: _saving(home)` → `saving=lambda: ()` | 1 failed — stderr read `No Agent is still saving. Waited 4 s.` |
| `tests/e2e/test_factory_lifecycle.py:124` stderr (M5) | `runner_commands.py:174`: `print(line, file=sys.stderr)` → `pass` | 1 failed — `assert 'Stopping…' in ''` (stderr empty) |

## Gates

From the repo root, in order, on `d536777`:

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1124 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5848 passed in 317.12s (0:05:17)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0, cancelled 0, skipped 0` |

5848 is `5840 + 8`: the rewritten cadence case replaced its old self, and eight cases were added — the
closed stream, the vanished runner, four parametrized wordings, the missing record, and the CLI count
line. The e2e stop keeps its one case and gains two assertions.

## Commit

`d536777 fix(control): keep a stop's progress honest when the state or the stream is missing`

## Adopted from the verifier

The verifier's uncommitted case edits are part of this commit: the `$RUN_DIR/product` checkout and
`cd` (M8), the plist `--repo cfuat/uat84`, the warm `celestia status` call, the `TC-8.4-03` grep over both
streams, and `TC-8.4-02`'s `Priority` and `Design Ref`. Nothing in `epics.md` is committed.
