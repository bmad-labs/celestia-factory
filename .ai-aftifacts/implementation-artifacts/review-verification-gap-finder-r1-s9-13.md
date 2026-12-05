# Review — Verification Gap Finder, round 1 — Story 9.13

Object: `git diff 11fa38ba..9beeca9c` on `feat/9-13-runner-runs-deployed` (one commit,
`9beeca9c`). Story: `epics.md:2506-2520`, CAP-13. Lens: verification gaps only.

Read: the full diff, every new test, `epics.md:2506-2520`, the Story spec, the build report, the UAT
case and plan row, `runner_app.py` (timer registration order), `runner_commands.py` (`start`,
`runner_job`), `restart_runner_usecase.py`, `macos_launchd_api.py`, `json_registry_repository.py`,
`refresh_session_status_usecase.py`.

## AC map (what the tests actually pin)

| AC | Test the spec cites | Pins | Gap |
| --- | --- | --- | --- |
| 1 | `test_runner_commands.py:309` `test_should_name_the_deployed_runtime…` | the job built from a **recorded** deploy names `<root>/celestia/apps/runner_app.py` | first start with no record (the AC's Given) never asserted end to end |
| 1 | `test_cli_app.py:354` `test_should_write_plist…` | real plist read; index 3 equals `h/runtime/<sha>/…`, so the checkout is disproven | record is pre-written by `_record_deploy`, so the deploy-then-job path is not exercised |
| 1 | `test_runner_commands.py:335` `test_should_refuse_cf604…` | refusal writes no plist | only refusal, not success |
| 2 | `test_restart_runner_usecase.py:87…` | each gate of `RestartRunnerUseCase` in isolation | never wired to a runner; reload child never runs |
| 2 | `test_runner_app.py:1535` `test_should_adopt_a_live_session…` | a hand-built post-reload runner keeps a registry entry and reports the monkeypatched `RUNTIME` name | does not perform a reload; proves no adoption of sessions that came from the old tree |
| both | `test_macos_launchd_api.py:117` | script **text** contains the verbs and argv order | script never executed |
| wire | none | — | `build_runner` composition untested |

Count check: `pytest --collect-only -q` prints `6322 tests collected`, so the spec's
"6322 passed" is the current total. The build report still shows `FILLED_AFTER_PYTEST` (finding 8).

---

### 1. No test carries a deploy through the reload to a request that runs new code

- **Severity:** high
- **Changed surface:** the loop entry `entries["loop"].append(TimerEntry("control.restart-runner", restart_runner.execute))` (`runtime/celestia/apps/runner_app.py:805`) and the request wiring (`runtime/celestia/apps/runner_app.py:484`, `restart_runner.request`).
- **Impacted consumer/site:** a running runner after a deploy; AC2 (`epics.md:2515-2520`) and the spec's PASS row "the new process answers the new `runtime_sha`".
- **Existing test evidence:** `test_should_adopt_a_live_session_on_the_first_tick_when_the_registry_holds_it` (`runtime/celestia/apps/test_runner_app.py:1535-1576`) does not reload anything. It writes `registry/runtime.json` (`:1543-1545`), replaces `runner_app.RUNTIME` with the new tree (`:1546`) **before** `build_runner` (`:1558`), seeds a registry entry already at `new_sha` (`:1547-1557`), fires one tick, and asserts `result["data"]["runtime_sha"] == new_sha` (`:1576`). `_running_runtime_sha` (`runner_app.py:406-412`) returns `RUNTIME.name`, so the assertion only echoes the monkeypatch. No test in `runtime/celestia/apps/test_runner_app.py` fires `target.timers["loop"]` with a recorded deploy and an old-tree registry.
- **Missing verification:** any assertion that (a) a deploy of a new tree makes the running process ask for a reload, (b) after the reload a request is answered by code that exists only in the new tree (a marker), and (c) the live session ids survive that handover.
- **Wrong implementation that still passes:** keep `RestartRunnerUseCase` exactly as tested but append a no-op: `entries["loop"].append(TimerEntry("control.restart-runner", lambda: None))`. Build a runner from the old `RUNTIME` in a test and fire the loop: no test does this, so nothing fails. Likewise, replace the adoption test's `build_runner` call with `runner_app.RUNTIME` left old and the status assertion still passes if `_running_runtime_sha` is changed to read `home.runtime_record` instead of `RUNTIME` — then even a process on the old tree reports the new SHA.
- **Demonstration:** merge a runner change. Deploy installs it, sessions restart, the loop calls nothing, the runner keeps the old code, and `celestia status --json` in the UAT is the only thing that would notice — and that is unrun.
- **Consequence:** the Story's whole observable goal (J26) can be absent and the suite stays green.
- **Disposition:** `patch` — in `apps/test_runner_app.py`, build one runner from the old `RUNTIME` with `launchd=FakeLaunchd` and a recorded new deploy whose tree contains a marker function/setting, clear the registry of old-tree entries, fire `target.timers["loop"]` (or call the registered entry by name), assert exactly one `reload_after_exit` with the new root plist and one request answered with the marker; then build the "second" runner from the marker tree and assert the same session ids are still in the registry. The UAT marker (`TC-9.13-01:105`) is the pattern to mirror; here it can be a marker in `control.status` output.

### 2. The composition that connects a deploy request to the loop entry is untested

- **Severity:** high
- **Changed surface:** `restart_runner = RestartRunnerUseCase(launchd or MacosLaunchdApi(...), …, runtime_sha)` and `DeployRuntimeUseCase(..., restart_runner.request)` (`runtime/celestia/apps/runner_app.py:468-485`).
- **Impacted consumer/site:** the production runner built by `build_runner`; every test of the two use cases injects the callables directly and never goes through this construction.
- **Existing test evidence:** `build_runner` gained a `launchd` parameter for exactly this test (`runner_app.py:416-422`), and no test passes it: `grep -n "launchd=" runtime/celestia/apps/test_runner_app.py` returns nothing; all ten `build_runner(` calls use four positional arguments. `test_should_register_publishing_entries…` (`test_runner_app.py:352-380`) asserts only the entry **name**, which a wrong callable also satisfies. `test_deploy_runtime_usecase.py:198` asserts the fake callable records the SHA — it never proves `build_runner` passes that same callable.
- **Missing verification:** a test that builds the runner, performs a deploy (or calls the deploy use case obtained from the runner), and observes the reload request reaching the entry that will reload.
- **Wrong implementation that still passes:** pass `lambda sha: None` at `runner_app.py:484`, or construct `RestartRunnerUseCase` with a registry that never returns the sessions (`JsonRegistryRepository` replaced by a stub returning `[]`). All 6322 tests pass; the reload is never requested.
- **Demonstration:** a deploy through `control.deploy` in production records nothing, the loop entry returns at `restart_runner_usecase.py:44` (`self._requested != deployed.sha`), and the runner never reloads.
- **Consequence:** same as finding 1, one layer lower: the units pass, the composed system does not reload.
- **Disposition:** `patch` — extend an `apps/test_runner_app.py` test that already builds a runner with `launchd=FakeLaunchd`; run the deploy entry against a fake git/app-token, then fire the loop and assert one reload for the deployed root.

### 3. The reload script is asserted as text, never executed

- **Severity:** medium
- **Changed surface:** `MacosLaunchdApi.reload_after_exit` (`runtime/celestia/shared/api/impl/macos_launchd_api.py:71-101`).
- **Impacted consumer/site:** launchd itself; the only behaviour AC2 needs — the old runner stops, the job is booted out, the new plist is bootstrapped.
- **Existing test evidence:** `test_should_leave_one_detached_child_to_reload_after_the_runner_exits` (`test_macos_launchd_api.py:117-140`) asserts substrings `'kill -TERM "$1"' in argv[2]`, `'launchctl bootout "$2"'`, `'launchctl bootstrap "$3" "$4"'`, the argv tail, and `start_new_session`. It never runs `/bin/sh`. The sibling test `test_should_refuse_cf601…` (`:143`) only checks the spawn error. No test runs the script: `grep -rn "reload_after_exit" runtime tests` shows only these two tests plus the use case fake.
- **Missing verification:** execution-order proof of the script.
- **Wrong implementation that still passes:** reorder to `launchctl bootstrap "$3" "$4"` before `launchctl bootout "$2"` while leaving both lines present; or send `kill -TERM "$2"` (the service, not the pid) — both strings still match the assertions. The runner then double-loads or never stops, and every test passes.
- **Demonstration:** the first real deploy leaves the old job loaded or kills the wrong target; launchd reports a duplicate service, the runner never comes back, and the suite is green.
- **Consequence:** the restart step ships unverified; only the UAT (unrun) could catch it.
- **Disposition:** `patch` — run the actual script in the test with fake `kill`, `sleep` and `launchctl` executables prepended to `PATH` (the repo already fakes external commands through small executables in app tests), record their call order, and assert `TERM(pid) → bootout(service) → bootstrap(domain, plist)`. Keep the argv assertions as a secondary check.

### 4. The AC1 first-start path (no record, deploy succeeds) asserts no root

- **Severity:** medium
- **Changed surface:** `start`'s branch `target = recorded if recorded is not None else deploy()` then `launchd_job = job(target.root)` (`runtime/celestia/shared/transports/cli/runner_commands.py:132-140`).
- **Impacted consumer/site:** the first `celestia start` after an install; AC1's Given.
- **Existing test evidence:** `test_should_name_the_deployed_runtime_when_start_writes_the_launchd_job` (`test_runner_commands.py:309-332`) passes `deployed=lambda: deployed`, so it takes the recorded branch. `test_should_write_plist_restart_job_and_wait_for_socket_when_runner_is_down` (`:118-145`) is the only successful no-record start: it passes `deploy=lambda: _deploy(tmp_path)` (`:133`) and asserts only `mock_launchd.steps` and the runner call (`:139-145`); it never reads `mock_launchd.jobs[0]`. `test_cli_app.py:354` pre-writes the record with `_record_deploy` (`:356`), so `cli_app`'s real first-install branch (`cli_app.py:213-226`, `_deploy_runtime` at `:242-267`) is never entered by a test.
- **Missing verification:** the deployed root on the no-record branch.
- **Wrong implementation that still passes:** in `runner_commands.start`, call `deploy()` for its side effect, then `launchd_job = job(RUNTIME_CHECKOUT)`; or in `cli_app._runner_command`, pass `lambda root: runner_job(repo(), home, RUNTIME, _uv())`, ignoring `root`. The refusal test still passes, the recorded-deploy test still passes, and `test_cli_app` still passes because its record exists.
- **Demonstration:** the first start after an install deploys a tree and then writes a plist that still names the User's checkout — exactly J7.
- **Consequence:** the regression this Story exists to remove can return on the one path that has no test.
- **Disposition:** `patch` — add to `test_runner_commands.py`: `start("bp", None, FakeRunner(up_after=1), mock_launchd, job, deployed=lambda: None, deploy=lambda: _deploy(tmp_path), …)` and assert `mock_launchd.jobs[0].program_arguments[3] == str(tmp_path/"home"/"runtime"/DEPLOYED/"celestia"/"apps"/"runner_app.py")`; also assert `deploy` ran once and the runner got `control.start`.

### 5. The loop-order claim breaks on the late-config path, and a test pins the broken order

- **Severity:** medium
- **Changed surface:** `# The reload is the loop's last entry: it comes after publishing.loop committed the state` and the append (`runtime/celestia/apps/runner_app.py:803-805`); `publishing` entries are appended inside `config_is_good` (`runner_app.py:493-513`) **after** `build_runner` finishes registering everything else.
- **Impacted consumer/site:** a runner built while `factory.toml` is missing/invalid and fixed later; its `loop` list is `[…, "control.restart-runner", "publishing.loop"]`.
- **Existing test evidence:** `test_should_close_the_config_problem…` (`test_runner_app.py:463-489`) asserts exactly that order (`"control.restart-runner"` at `:486` before `"publishing.loop"` at `:487`). The valid-config test (`:352-380`) asserts the reverse, so both orders are pinned as correct.
- **Missing verification:** the intended invariant "reload is always the last loop entry".
- **Wrong implementation that still passes:** leave the fixed append and make the reload happen before the state commit on any runner whose config was repaired at runtime. Every test passes; the second order is asserted as expected.
- **Demonstration:** on such a runner the reload child sends SIGTERM after the loop starts; `publishing.loop` may run after the boot-out request, so a state write can race the process exit — the exact write-after-reload that AD-1 and the comment forbid.
- **Consequence:** the reload ordering guarantee holds only for the happy path, and the test suite documents the violation as correct.
- **Disposition:** `patch` — append `control.restart-runner` in one place after all other registration, or make `config_is_good` insert publishing entries before it; assert `target.timers["loop"].entries[-1].name == "control.restart-runner"` in both the valid-config and the repaired-config tests, so `:486`/`:487` must change.

### 6. "Live session" is not checked for liveness, and no test uses a non-live entry

- **Severity:** medium
- **Changed surface:** `return any(entry.runtime_sha == self._running_sha for entry in self._registry.sessions())` (`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:58`).
- **Impacted consumer/site:** the reload gate; `RegistryRepository.sessions()` returns every entry, and `refresh_session_status_usecase._end` (`:189`) saves an ended entry rather than removing it (`_registry.remove` appears only in `advance_stop_usecase.py:129`).
- **Existing test evidence:** `test_should_wait_for_the_last_live_session_to_restart` (`test_restart_runner_usecase.py:99-116`) uses one `SessionStatus.IDLE` entry and then clears the whole list (`:111`). `test_should_keep_the_tree_when_the_registry_does_not_read` (`:161`) covers the exception. No test has an entry with `status=SessionStatus.DOWN` or an ended session at the old SHA.
- **Missing verification:** one assertion that a non-live registry entry at the old tree does not block the reload.
- **Wrong implementation that still passes:** compare `runtime_sha` without any liveness check (the current code). A crashed Agent whose entry is kept at the old SHA blocks the reload forever; the waiting test cannot see it because it clears the list.
- **Demonstration:** a court with one Agent that crashed before the deploy keeps `runtime_sha=OLD`; every loop sees `_live_on_old_tree() == True`, returns, and the runner never adopts the merge until the User runs `celestia start`.
- **Consequence:** J26 returns for any court with a dead-but-registered Agent, silently.
- **Disposition:** `patch` — make the gate ignore entries that are not live (exclude `SessionStatus.DOWN` and ended/session-record state), and add `test_should_reload_when_a_dead_session_still_records_the_old_tree` with `status=SessionStatus.DOWN`. If "every registry entry must leave the old SHA" is intended, the Story must say how a dead entry ever leaves, and a test must prove it.

### 7. The UAT is labelled NOT RUN while its own harness gate says PARTIAL

- **Severity:** low
- **Changed surface:** `tests/uat/testcases/TC-9.13-01-the-runner-runs-its-deployed-code.md:8` `**Status**: **NOT RUN** — drivable…` and `:13-16` `Observation PARTIAL — … a live Proposal merge and the launchd child's GUI-domain restart are unobserved`; plan row `tests/uat/test-plan.md:635`; spec `Verification` line "UAT: `TC-9.13-01` is `NOT RUN` (drivable, unscheduled)".
- **Impacted consumer/site:** the Story's UAT record and the next reader of the plan.
- **Existing test evidence:** AGENTS section 9: "When it cannot, write the case anyway and mark it BLOCKED with the missing harness"; the case's own gate names two unobservable steps. The case is recorded as drivable and merely unscheduled.
- **Missing verification:** a status that matches the gate.
- **Demonstration:** the reader treats `NOT RUN` as "run it later", while the case admits the launchd GUI-domain restart cannot be observed; the gap that findings 1 and 3 leave is then never closed by a run.
- **Disposition:** `patch` — set the case and plan row to `BLOCKED` naming the two missing observations, or downgrade the gate to FULL with evidence that both steps are observable. Do not claim both.

### 8. The build report records a template placeholder as the pytest result

- **Severity:** low
- **Changed surface:** `.ai-aftifacts/implementation-artifacts/report-build-9-13.md:36` `| 3 `pytest` | FILLED_AFTER_PYTEST |`.
- **Impacted consumer/site:** the Story record; the spec (`spec-9-13…md:82`) states 6322 passed.
- **Existing test evidence:** `pytest --collect-only -q` prints `6322 tests collected in 1.36s`; I did not run the full 6-minute suite, so 6322 *collected* is verified and 6322 *passing* is not re-verified here.
- **Missing verification:** the passed count in the report.
- **Demonstration:** the committed report asserts no test result at all; a reader cannot tell whether gate 3 ran.
- **Disposition:** `patch` — write the measured result, or drop the gate row and let the spec hold the count.

### 9. UAT scenario 2 greps the wrong tree for the marker

- **Severity:** low
- **Changed surface:** `tests/uat/testcases/TC-9.13-01-the-runner-runs-its-deployed-code.md:80` `grep -c "MARKER_9_13" "$PROJECT_ROOT/runtime/celestia/apps/runner_app.py"`.
- **Impacted consumer/site:** the case's Given; `PROJECT_ROOT` is the branch checkout, and `grep -c "MARKER_9_13" runtime/celestia/apps/runner_app.py` in this commit prints `0`.
- **Existing test evidence:** the later Then correctly greps `$FACTORY_HOME/runtime/<new sha>/…` (`:105`); the Given does not.
- **Missing verification:** the Given cannot be satisfied by the branch under test.
- **Demonstration:** a runner who follows the case records `0` as evidence of the marker and cannot tell whether the marker was merged, deployed or absent.
- **Disposition:** `patch` — grep the merge tree (`git -C "$PRODUCT_ROOT" show origin/main:…`), not `$PROJECT_ROOT`, and name the PR that adds the marker.

---

## Per-test wrong implementation that still passes

| New test | Wrong implementation it does not catch |
| --- | --- |
| `test_should_reload_the_job_for_the_new_runtime_when_every_session_restarted` | the use case builds the right plist but `runner_app` never calls the entry (finding 2) |
| `test_should_wait_for_the_last_live_session_to_restart` | liveness never checked; only the test's list-clearing unblocks (finding 6) |
| `test_should_reload_once_when_a_second_request_names_the_same_deployed_sha` | `_reloaded` set before the spawn, so a failed spawn never retries; the test only counts successes |
| `test_should_keep_running_the_same_tree_when_no_deploy_is_recorded` | passes for any implementation that reloads only when `deployed is None` |
| `test_should_keep_running_the_same_tree_when_the_deployed_sha_is_the_running_one` | passes if the running-SHA comparison is inverted (it still returns none here) |
| `test_should_keep_the_tree_when_the_registry_does_not_read` | passes if any `OSError`-only path is taken; `FactoryError` is the test's one error |
| `test_should_raise_cf601_…_when_the_child_cannot_start` | `_reloaded` is not cleared on the raise, so the next loop never retries; untested |
| `test_should_ask_for_one_reload_when_a_new_runtime_is_installed` | passes for a deploy that requests before the shims install (order not asserted) |
| `test_should_ask_for_no_reload_when_the_deploy_is_already_current` | passes if the request is skipped for any reason, including a failure |
| `test_should_leave_one_detached_child_to_reload_after_the_runner_exits` | any script whose text holds the verbs (finding 3) |
| `test_should_refuse_cf601_when_the_reload_child_cannot_start` | correct |
| `test_should_name_the_deployed_runtime_when_start_writes_the_launchd_job` | takes the recorded branch only (finding 4) |
| `test_should_refuse_cf604_and_write_no_plist_when_no_runtime_can_be_deployed` | correct |
| `test_should_restart_the_job_when_a_checkout_runner_answers_no_runtime` | correct for the checkout case |
| `test_should_write_plist_start_runner_and_send_start_when_runner_is_down` (cli) | record pre-written; the deploy path is bypassed (finding 4) |
| `test_should_adopt_a_live_session_on_the_first_tick_when_the_registry_holds_it` | pre-builds the post-reload state; a no-op reload passes (finding 1) |
| timer-list assertions (`[7, 16, 0]`, flat list) | count is consistent (loop 16 without publishing), but the flat list pins the wrong order (finding 5) |

## Other findings

- `RestartRunnerUseCase.execute` sets `_reloaded` only after a successful `reload_after_exit` (`restart_runner_usecase.py:51-52`), so a raised `CF601` retries next loop — good; but the raise escapes the timer entry. Confirm the timer records and continues rather than stopping the loop; no test covers a raised reload inside a fired loop.
- `_live_on_old_tree` logs and keeps the tree on a registry read failure; a permanently unreadable `sessions.json` therefore blocks every future reload with only a warning. No health problem is opened, so the User sees nothing.
