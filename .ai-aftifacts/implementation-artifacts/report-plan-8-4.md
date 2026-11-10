# Planner report — Story 8.4 "Stop says which Agent it waits for"

Date: 2026-11-10. Commit: `a41289c`. Role: planner subagent, Plan phase only. Effort: high.

## Outputs

| File | State |
| --- | --- |
| `.ai-aftifacts/implementation-artifacts/spec-8-4-stop-names-the-agent-it-waits-for.md` | Written: Story header, 4 ACs with `epics.md` lines, `## Implementation Notes`, `## Deferred` |
| `.ai-aftifacts/implementation-artifacts/report-plan-8-4.md` | This report |

Not touched: any source file, any test, any design document, `epics.md`, `sprint-status.yaml`. No VM
start, no runner, no test suite run, no commit.

## Sources read

- `epics.md:98-117` (FR-40 to FR-45, NFR-7), `:275-283` (Epic 8 coverage map), `:2108-2127`
  (Story 8.4 verbatim).
- `tests/uat/run/2026-11-10-04/summary.md` (D6, `:37`; cost, `:45`).
- `.ai-aftifacts/implementation-artifacts/epic-8-context.md` (Story 8.4 brief, `:182-231`),
  `current-situation-epic-8.md` (state, gates, VM), `report-planner-epic-8.md`.
- Spine: AD-1 `ARCHITECTURE-SPINE.md:136`, AD-2 `:144`.
- Designs: `03-ingress-api/user-control.md` (stop row `:13`, CLI rules `:19-27`, Output `:24`),
  `03-ingress-api/runner-socket.md:15` (concurrency), `03-ingress-api/rpc/control.status.md`
  (`:20-36` fields, `:27` agent id rule, `:44` errors), `rpc/control.status.schema.json:154`
  (`additionalProperties: false`), `06-data-modeling/README.md:34` (`stop.json`), `designs/README.md:237`.
- `01-project-structure/error-codes.md:46` (`CF601`), `01-project-structure/configuration.md:88-125`
  (the tuned numbers; no stop-poll row, so no design edit is forced by a new constant).
- Code: `runner_commands.py:150-216`, `cli_app.py:170-208, 314-382`, `shutdown.py:14-230`,
  `timings.py:29-84`, `stop_factory_usecase.py:18-85`, `get_status_usecase.py:49-108`,
  `status_presenter.py`, `factory_status_presenter.py`, `status_summary.py:26-28`,
  `advance_stop_usecase.py:58-190`, `confirm_final_save_usecase.py:46-55`,
  `json_stop_repository.py`, `factory_files.py:76-88`, `factory_home.py:39-42`, `response.py`,
  `control_controller.py`.
- Tests: `test_runner_commands.py`, `test_cli_app.py:695-705, 782-797, 919-1020`, `test_shutdown.py`,
  `tests/e2e/test_factory_lifecycle.py:103-125`, `tests/e2e/factory_scratch.py:299-319`,
  `tests/uat/test-plan.md` (`## 5`), `TC-1.14-03`, `TC-2.7-01`.

## What the Story must change

`celestia stop` waits up to `STOP_WAIT` = 180 s + 10 s + 3 × 5 s = 205 s (`timings.py:82`) and prints
nothing: `runner_commands.py:150-198` owns the wait and has no output channel, and `cli_app.py:377`
prints only the final answer. The headline string already exists twice —
`stop_factory_usecase.py:18` and `status_summary.py:27` — but the CLI never shows it.

Plan, in four parts:

1. `Shutdown.saving` (`shutdown.py`): the Agent ids whose step is not `done` **and** has no
   `final_save_at`. This is the one predicate the Story needs.
2. `runner_commands.stop` / `_wait_until_stopped`: one `StopWatch` dataclass (`limit`, `poll`,
   `line_seconds`, `monotonic`, `sleep`) to keep the parameter list short; print the headline once
   when the wait starts, a line per ≤5 s or per count change, and a limit message that names the
   Agents and the retry command.
3. `cli_app._saving` + `_runner_command`: read `registry/stop.json` through `JsonStopRepository`
   between polls, and hand the CLI a `saving` callable.
4. UAT: `TC-8.4-01` and `TC-8.4-03` on the VM with the Story 1.14 scratch harness; `TC-8.4-02`
   BLOCKED.

## The NFR-7 question, answered

**No new response shape. No contract change.** Three facts decide it:

- AD-1 (`ARCHITECTURE-SPINE.md:136`): "The progress lives in `registry/stop.json`, runner-only and
  never committed … `control.status` reads `stopping` while either mode runs." The spine names
  `stop.json` as the stop-progress vessel and gives `control.status` one flag, not a list.
- `control.status` `data` is closed (`control.status.schema.json:154` `additionalProperties:
  false`; `control.status.md:22-36` lists every field). A `stopping_agents` field would edit
  `_api.json`, `control.status.md` and the schema, then need `tools/render_api.py` — the leader's
  commit, under `AGENTS.md` Policy.
- "One request at a time" does not block the line: `runner-socket.md:15` makes `control.status` the
  read-only method that "reads files only and runs beside" the worker, so the 1 s poll keeps
  answering during the shutdown. The CLI prints between polls; no streaming, no new method.

The cost of the choice: the CLI reads one more runner registry file. Precedent is
`cli_app.py:205-208` `_deployed_sha` reading `registry/runtime.json`, and the read is safe because
`replace_file` (`factory_files.py:76-88`) renames a whole file. The counter-clause is AD-2
(`:144`, "the CLI … sends one JSON-RPC call … and prints the result"); the plan reads it the way
`_deployed_sha` already does. The spec records the alternative, so the leader can reverse it. If the
leader prefers the `data` field, stop the build and route the design edit first.

## Decisions a builder must not silently change

| Decision | Why |
| --- | --- |
| Progress lines go to **stderr** | `user-control.md:24` keeps stdout for the summary and `--json` for the object; the e2e helper parses stdout as JSON (`factory_scratch.py:299-319`), so a stdout line would break `celestia stop --json` |
| "Still saving" = not `done` **and** no `final_save_at` | The count must drop on the save (AC 2), and `advance_stop_usecase.py:99-114` only leaves `notice` on a save or on the 180 s timeout |
| The headline prints only when the first answer is not yet `stopped` | AC 4: an empty court prints `Stopped. No Agent runs.` and nothing else. `stop_factory_usecase.py:51-58` already records `stopping=False` when no session runs |
| The limit message keeps `still stopping after <n> s` verbatim | `test_cli_app.py:994` asserts that substring |
| Fixed ids, not display names | `stop.json` holds no display name (`shutdown.py:48`); `control.status.md:27` says an `agent_id` is never a display name |
| `CF601`, exit 1, unchanged | `error-codes.md:46`; `response.py:38-40`; the Story forbids a new code |

## Verification of this plan

- Every `file:line` in the spec was read in this tree at `a41289c`; the acceptance criteria are
  copied from `epics.md:2116-2127` with their line numbers.
- The count rule was checked against both writers of `registry/stop.json`:
  `confirm_final_save_usecase.py:50-51` (the save) and `advance_stop_usecase.py:99-131` (the end).
- The exit-code claim was checked against `runner_commands.py:169-173`, `response.py:38-40` and
  `error-codes.md:46`.
- The `--json` claim was checked against `factory_scratch.py:299-319` (the e2e helper appends
  `--json` and parses stdout).
- The two direct `stop(...)` call sites in tests (`test_cli_app.py:969` inside `_stop_target`, and
  `:1014`) were read, so the plan knows which call sites the new keyword changes.

## Unverified

- The 5 s cadence and the count drop were not measured on the VM. `TC-8.4-01` measures them.
- The 205 s limit message has no reachable VM state: a timed-out or killed step always reaches
  `done` inside the limit (`advance_stop_usecase.py:99-131`); `TC-1.14-03` recorded two unsaved
  sessions ending at 193 s. Unit test only; the case is BLOCKED in `## Deferred`.
- The scratch-harness stop path (five `sleep` stand-ins) was not run for this Story; the harness
  exists from Story 1.14 (`tests/uat/run/2026-11-01-02`).

## Open questions

None that block the build. The seven questions raised while reading are answered in the spec's
`### Open questions` table, each with the file and line that settles it.
