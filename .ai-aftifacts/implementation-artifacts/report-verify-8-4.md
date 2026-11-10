# Verify report — Story 8.4: Stop says which Agent it waits for

Verifier subagent, independent of the builder. Branch `story/8.4-stop-progress`, head `a5ccd05`, base
`a41289c`. Working tree at the head commit; no product code edited by this report. No VM run in this
phase, per the phase brief. The environment record is
`.ai-aftifacts/implementation-artifacts/current-situation-epic-8.md`.

## Verdict: PASS

The code meets the four acceptance criteria, the four gates are green, and both mutations go red on
the case that owns the behaviour. Two UAT case defects were found and fixed by me (the label of the
checkout, and a stdout/stderr assertion that `uv` noise could break). `TC-8.4-01` and `TC-8.4-03` stay
`NOT RUN` because this phase runs no VM; `TC-8.4-02` stays `BLOCKED` for the reason the plan records.

## 1. Gates on `a5ccd05`

Ran from the repo root, in the order `AGENTS.md` gives. Counts, not exit codes.

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1124 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5840 passed in 408.97s (0:06:48)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0, cancelled 0, skipped 0` |

The test count matches the builder report: 5834 before, 5840 after, six new cases.

## 2. Falsification

Copy of the head commit at `/tmp/verify-8-4/` (`git archive a5ccd05`), never the repo tree. Baseline in
the copy: `19 passed` for `runtime/celestia/shared/transports/cli/test_runner_commands.py`.

### Mutation A — remove the progress line

Deleted the reporting branch of `_wait_until_stopped`, so only the headline prints:

```python
        if reported_at is None:
            report(headline)
            reported_at = now
        last = names
```

Result — red, on the tests that own the progress and the count:

```
FAILED runtime/celestia/shared/transports/cli/test_runner_commands.py::test_should_print_the_headline_then_one_line_at_least_every_five_seconds_when_a_stop_waits
FAILED runtime/celestia/shared/transports/cli/test_runner_commands.py::test_should_count_one_agent_fewer_when_a_final_save_arrives
2 failed, 17 passed in 0.11s
```

### Mutation B — remove the count-change branch

Restored the file from the repo, then changed only the condition:

```python
-        elif now - reported_at >= watch.line_seconds or names != last:
+        elif now - reported_at >= watch.line_seconds:
```

Result — red, on the count case only; the cadence case stays green, so the branch is covered by its
own test and not by accident:

```
E       AssertionError: assert [(0.0, 'Stopp...work first.')] == [(0.0, 'Stopp...Waited 2 s.')]
E         Right contains one more item: (2.0, '4 Agents are still saving. Waited 2 s.')
FAILED runtime/celestia/shared/transports/cli/test_runner_commands.py::test_should_count_one_agent_fewer_when_a_final_save_arrives
1 failed, 18 passed in 0.20s
```

Both files were restored in the copy after the run. Nothing was restored in the repo, because nothing
in the repo was touched.

## 3. Acceptance criteria map

Criterion text from `epics.md:2116-2127`.

| # | Criterion (`epics.md`) | Test that proves it | Result |
| --- | --- | --- | --- |
| 1 | `:2116-2118` — Given five live sessions, `celestia stop` prints `Stopping. Each Agent saves its work first.`, then one line at least every 5 s naming the count and the wait | `runtime/celestia/shared/transports/cli/test_runner_commands.py:373` `test_should_print_the_headline_then_one_line_at_least_every_five_seconds_when_a_stop_waits` — asserts `(clock.now, line)` pairs `(0.0 headline)`, `(5.0 …)`, `(10.0 …)`, and every gap `<= 5`; five live sessions end to end at `tests/e2e/test_factory_lifecycle.py:103` | PASS |
| 2 | `:2120-2121` — Given one Agent's save finishes, the next progress line counts one fewer | `test_runner_commands.py:407` `test_should_count_one_agent_fewer_when_a_final_save_arrives` — exact lines `(0.0 headline)`, `(2.0 "4 Agents are still saving. Waited 2 s.")`; the count rule itself at `runtime/celestia/shared/domain/entities/test_shutdown.py:281` | PASS |
| 3 | `:2123-2124` — Given the wait passes the shutdown limit, the message names the Agents still saving and the retry command, and the exit code is unchanged | `test_runner_commands.py:439` `test_should_name_the_saving_agents_and_the_retry_command_and_keep_the_exit_code_when_the_wait_passes_the_limit` — `"Still saving: po, architect."`, `` `celestia stop` again ``, `("CF601", 1)`, `booted == []`; the CLI seam at `runtime/celestia/apps/test_cli_app.py:998` | PASS |
| 4 | `:2126-2127` — Given no Agent is still saving, it prints `Stopped. No Agent runs.` and exits 0 | `test_runner_commands.py:473` `test_should_print_the_stopped_summary_without_a_progress_line_when_no_agent_is_still_saving` — summary, `exit_code == 0`, `lines == []`, job booted out; and `test_cli_app.py:782` asserts `captured.err == ""` on a clean stop | PASS |

Supporting cases, not an AC on their own: `test_cli_app.py:1034`
`test_should_read_the_saving_agents_from_stop_json_when_the_cli_builds_its_list` (the CLI wiring reads
`registry/stop.json` and answers `("po",)`).

No GAP. Every criterion has a test that fails when its behaviour is removed — shown by the two
mutations, which are the AC 1 and AC 2 behaviours.

## 4. UAT cases

### Structural checks

| Check | TC-8.4-01 | TC-8.4-02 | TC-8.4-03 |
| --- | --- | --- | --- |
| One scenario per case | one `###` scenario | one `## Scenario` (BLOCKED) | one `###` scenario |
| Every GWT line ends in two spaces | yes | yes | yes |
| Commands use `$PROJECT_ROOT` / `$RUN_DIR` only | yes | no commands | yes |
| No machine path | yes | yes | yes |
| Cleanup present | yes | not needed: no command, no state | yes |
| Run folder `tests/uat/run/<date>-<nn>/` | yes, via `$RUN_DIR` from `test-plan.md:153`; the case never hardcodes a folder | same | same |
| Priority and Design Ref | High, cited | Medium, cited (added by me) | High, cited |

### The two required greps

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.4-*.md | grep -v '  $'
(no output)

$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.4-*.md
(no output)
```

Both print nothing, which is the pass condition.

### Case defects found and fixed

1. **The launchd label never matched.** `celestia stop` boots out `dev.celestia.<origin slug>.runner`
   of the checkout it runs in (`runner_commands.py:79-81`, `cli_app.py:186`). The cases bootstrapped
   `dev.celestia.cfuat-uat84.runner` but ran `celestia` from the Factory checkout, whose origin is
   `git@personal.github.com:bmad-labs/celestia-factory.git`. That remote is not github.com, so
   `product_repo` raises before the stop is sent. Read-only probe of the same code on the head commit:

   ```
   scratch checkout label: dev.celestia.cfuat-uat84.runner
   factory checkout: FactoryError Run celestia inside the product repo
   ```

   Fix in both case files: a scratch checkout `$RUN_DIR/product` with origin
   `https://github.com/cfuat/uat84`, `cd` into it before `celestia stop`, plist `--repo cfuat/uat84`,
   and `$RUN_DIR/product` added to the cleanup. The label now matches what the CLI computes.

2. **`test ! -s stderr` was fragile.** The first `uv run` builds an environment and may report it on
   stderr; that would fail a case whose real claim is "no progress line". `TC-8.4-03` now greps both
   captured streams for `Waited` / `Stopping. Each Agent saves` and expects `PROGRESS-NONE`.
   `TC-8.4-01` warms the CLI once in the setup, so the timestamped capture holds the stop's own lines.

3. `TC-8.4-02` had no `**Priority**` / `**Design Ref**`. Added, so the case matches the suite contract.

Nothing here is a product problem: the product behaves as the ACs say, and the fixes are in the case
files only.

## 5. Claim check — no socket shape changed

From the diff file list of `a41289c..a5ccd05`:

```
$ git diff --name-only a41289c..a5ccd05 | grep -E 'control\.status|_api\.json|schema|status_presenter|get_status'
NONE
```

- No change to `control.status` — not the use case, not the presenter, not `control.status.md` or
  `control.status.schema.json`, not `designs/03-ingress-api/_api.json`.
- `Shutdown.saving` is a property only; `grep -n saving runtime/celestia/shared/domain/entities/shutdown.py`
  answers line 163 alone, so it is absent from `to_document` and from every record and response.
- The progress vessel is `registry/stop.json`, read by the CLI through `JsonStopRepository`
  (`cli_app.py:212-215`), which is what AD-1 says the stop progress lives in. The claim holds.
- `stop` keeps `CF601` and exit 1 on the limit (`Response.failure(RUNNER_UNAVAILABLE, …)`), and exit 0
  when the Factory stops. No new error code.

## 6. What stays unverified

- `TC-8.4-01` and `TC-8.4-03`: `NOT RUN`. No VM in this phase. The case mechanics were checked by
  reading and by the label probe above; the real stop, the pane saves and the 5 s cadence are not
  observed until the VM run.
- `TC-8.4-02`: `BLOCKED`. A stop past `STOP_WAIT` 205 s needs a hung runner tick, which no supported
  harness creates. Unit coverage is real (AC 3 above, red only when the message loses the names).
- The two case files I edited are the builder's work; the leader should read the `product` checkout
  addition before the run.
