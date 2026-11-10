# TC-8.4-02: The limit names the Agents still saving and the retry command

Proves Story 8.4 acceptance criterion 3 (`epics.md:2123-2124`, FR-43, NFR-7): when the wait passes the
shutdown limit, the answer names the Agents still saving and the command that retries the stop, and the
exit code is unchanged (`CF601`, exit 1).

**Status**: BLOCKED — no supported harness can hold a runner tick past `STOP_WAIT`

**Host / environment**: the VM `factory-lab`; a scratch Factory home served by the real `runner_app.py`
under a scratch launchd label; the real `celestia` CLI; five registered sessions.

**Harness gate**: Control NO — a stop that passes `STOP_WAIT` needs the runner's one worker thread stuck
past 180 s + 10 s + three ticks, and nothing the harness controls can freeze that thread. Observation
YES — the CLI's stderr, its stdout and its exit code read the result. The unit case covers the behaviour
and this run stays BLOCKED for the User.

## Why the limit is not reachable

`advance_stop_usecase.py` always reaches `done` from a killed or timed-out step: a session that does not
save is SIGTERMed at 180 s and recorded at 190 s, inside `STOP_WAIT` 205 s (`timings.py`). The only way
past the limit is a hung runner tick, and a hang is not a state a supported harness can create on demand.
The earlier run `tests/uat/run/2026-11-01-02` (TC-1.14-03) is the closest evidence: its two unsaved
sessions ended at 193 s, inside the limit.

## Scenario, for the User to run if a hung tick ever happens

**Priority**: Medium  
**Design Ref**: `epics.md:2123-2124` (Story 8.4, FR-43, NFR-7); `shared/transports/cli/runner_commands.py`
`_limit_message`; `shared/domain/constants/timings.py` `STOP_WAIT`

**Given** five registered sessions whose saves never arrive, and a runner whose tick stops advancing  
**When** `celestia stop` runs past `STOP_WAIT` 205 s  
**Then** it prints progress lines until the limit, then one message that names the Agents still saving  
**And** the message names `celestia status` and `celestia stop` as the retry  
**And** it exits 1 with `CF601` and boots no launchd job out  

## Unit coverage

`runtime/celestia/shared/transports/cli/test_runner_commands.py::test_should_name_the_saving_agents_and_the_retry_command_and_keep_the_exit_code_when_the_wait_passes_the_limit`
asserts the message names `po, architect`, the retry command and `still stopping after 3 s`, and that
`(result.to_dict()["code"], result.exit_code) == ("CF601", 1)` with `mock_launchd.booted == []`.

`runtime/celestia/apps/test_cli_app.py::test_should_keep_the_job_loaded_and_answer_cf601_when_the_stop_never_finishes`
asserts the same at the CLI seam: `CF601`, the saving names in the message, and the job left loaded.
