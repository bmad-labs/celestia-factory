---
title: 'Story 1.9: Watch the Factory in iTerm2'
type: 'feature'
created: '2026-10-31'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '7c46d5f96a0752dd7083cebadd4955369881982e'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/macos-host.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-iterm-view-contract.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After `celestia start` the Agents run in tmux, but the User sees nothing. No command opens the view.

**Approach:** The CLI (never the runner) opens one iTerm2 window that runs `tmux -L celestia -CC attach -d -t factory`: after an ok `celestia start` when `open_iterm_on_start` is true, and on `celestia open`. Any failure prints the attach command and the reason; the command still exits 0.

## Boundaries & Constraints

**Always:** D18 layers. `osascript` behind new `ItermApi` (`MacosItermApi`), tmux behind `TmuxApi`; tests fake `subprocess.run` and assert exact argv. The view step never changes the exit code of the command.

**Decisions (agent, autonomous run 2026-10-31):**
- `ItermApi.open_window(command: str) -> str | None`: None = opened, else the reason in plain words. `MacosItermApi`: no `/Applications/iTerm.app` → "iTerm2 is not installed" without `osascript` (an unknown app can raise a macOS "Where is" dialog); else `osascript -e 'tell application "iTerm2" to create window with default profile command "<command>"'`; exit ≠ 0 → last stderr line; `OSError` or timeout → reason. Reason: no error code exists or is needed for an exit-0 outcome.
- `TmuxApi.has_session() -> bool` (`has-session -t factory` exit 0); a tmux that does not run → False. CLI builds `TmuxCliApi` with the CLI's own `PATH`.
- Wait for the session: poll every 0.25 s up to `ITERM_VIEW_SESSION_WAIT` 10 s (design value). Missing → reason "the tmux session factory is not running".
- `OSASCRIPT_TIMEOUT` 60 s `[ASSUMPTION]`: the first run waits for the User to answer the macOS automation prompt.
- `open_iterm_on_start` read by the CLI from `<runtime>/config/factory.toml` with `tomllib`, key only; missing key or unreadable file → `true`. Reason: the CLI has no third-party dependency for the full schema load; the runner already validated the file before an ok start.
- Start opens the view only when `control.start` answered `ok`. Summary gets one more sentence: opened → "Opened the Factory view in iTerm2 (one tab per Agent)."; else "Open the Factory view with: tmux -L celestia -CC attach -d -t factory (<reason>)." Same sentence is the whole `celestia open` summary, response `ok`, data `{summary}`.
- `celestia open` calls no runner (socket method none, `user-control.md`) and needs no product repo: the tmux server `-L celestia` is the User's.
- Proposal `sprint-change-proposal-2026-10-31-iterm-view-contract.md` adds `ItermApi`, `has_session()`, the two timings to the design.

**Never:** runner-side view; installer changes (advice already printed); a guard on Agents running `open`; run `osascript`, iTerm2 or tmux in a test.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Start opens | start ok, flag true, session up, osascript exit 0 | summary + "Opened …"; exit 0 | N/A |
| Flag off | start ok, `open_iterm_on_start = false` | no tmux, no osascript; summary unchanged | N/A |
| Start fails | start answers refused | no view step; exit 3 | N/A |
| Open | `celestia open`, session up | same osascript argv; exit 0 | N/A |
| No iTerm2 | no `/Applications/iTerm.app` | no osascript; attach command + "iTerm2 is not installed"; exit 0 | printed |
| Refused | osascript exit 1, stderr "Not authorized to send Apple events to iTerm2. (-1743)" | attach command + that line; exit 0 | printed |
| No session | has-session fails for 10 s | no osascript; attach command + reason; exit 0 | printed |

</frozen-after-approval>

## Code Map

- `runtime/celestia/apps/cli_app.py` -- add `open` subcommand; start path gains the view step; `main` gains injectable `view` outside calls (existing start test must inject a fake, else it would run real tmux/osascript)
- `runtime/celestia/shared/transports/cli/runner_commands.py` -- reuse `plain_summary`; `start` unchanged
- `runtime/celestia/shared/domain/apis/tmux_api.py`, `shared/api/impl/tmux_cli_api.py` -- add `has_session()`; reuse `_tmux`, `SESSION`
- `runtime/celestia/shared/api/impl/run_fakes.py` -- `FakeRun` for argv asserts
- `runtime/celestia/shared/domain/constants/timings.py` -- add the three timings (session wait, poll interval, `osascript` timeout)
- `runtime/celestia/shared/config/load_config.py` -- reuse `FACTORY_FILE`
- Do not touch: runner app, `StartFactoryUseCase`, installer.

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/apis/iterm_api.py`, `shared/api/impl/macos_iterm_api.py` + test -- interface and `osascript` impl; argv, missing app, refused, timeout
- [x] `shared/domain/apis/tmux_api.py`, `shared/api/impl/tmux_cli_api.py` + test -- `has_session()`
- [x] `shared/domain/constants/timings.py` -- `ITERM_VIEW_SESSION_WAIT`, `OSASCRIPT_TIMEOUT`
- [x] `shared/transports/cli/iterm_view.py` + test -- `open_view(tmux, iterm, wait, monotonic, sleep) -> str` sentence; `open_iterm_on_start(config_directory) -> bool`
- [x] `apps/cli_app.py` + test -- `open` command; view step after ok start when flag true
- [x] `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-iterm-view-contract.md`

**Acceptance Criteria:**
- Given fake `run` and a fake runner that answers start ok, when `main(["start", "bp"])` runs with the flag true, then the recorded argv are `[<tmux>, "-L", "celestia", "has-session", "-t", "factory"]` then `["osascript", "-e", 'tell application "iTerm2" to create window with default profile command "tmux -L celestia -CC attach -d -t factory"']`, and the exit code is 0.

## Implementation Notes

- `open_iterm_on_start` is read with `is not False`: a value that is not a boolean opens the view, the default.
- `main` builds `TmuxCliApi` (CLI `PATH`) and `MacosItermApi` when the caller passes none. `apps/test_cli_app.py` has an autouse fixture that replaces both with objects that fail on use, so a test that forgets to inject fakes fails instead of running real tmux or `osascript`. Found because the old start-timeout test reached a real `tmux has-session` once during the build (no server started; `has-session` only checks).
- `MacosItermApi` escapes `\` and `"` in the command before it goes into the AppleScript string.
- Risk for the smoke test (Story 1.18): iTerm2 runs `tmux …` with its own environment; when `tmux` is not on that `PATH` (Homebrew in `/opt/homebrew/bin`), the window opens and closes at once. The command stays exactly as D26 says; a real first run must confirm it.
- Smells accepted: Long Parameter List, `cli_app.main` (8 parameters, 7 with defaults; test seams for outside calls, same as `launchd`). Duplicated Code, `iterm_view._session_missing` and `runner_commands._wait_until_running` are both deadline-poll loops; one answers a reason, the other raises `CF601`. None found for the other guide words.

## Verification

**Commands:**
- the 4 commands of `AGENTS.md` §9 -- expected: all pass

## Review Triage Log

| Id | Layer | Location | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| BH-1 | blind | `iterm_view.py:44` | `UnicodeDecodeError` escapes the guard, so an ok `celestia start` exits 1 | medium | patch (G1) | `tomllib.load` decodes UTF-8 and raises `UnicodeDecodeError`, which is a `ValueError`, not an `OSError` or `TOMLDecodeError` (checked in 3.14). `main`'s `except Exception` turns it into `CF999`, exit 1. The design says an unreadable file means `true` |
| BH-2 | blind | `test_iterm_view.py:101` | No case for a non-boolean switch, though `is not False` is a stated decision | low | patch (G2) | The parametrisation covers `off`, `on`, `unset`, `not-toml`, `no-file`. A quoted `"false"` is a plausible typo and untested |
| BH-3 | blind | `tmux_cli_api.py:27` | `has_session()` hides every tmux failure, so the reason can be wrong | false | reject | `TmuxApi.has_session` is documented as "False also when tmux itself does not run", and the design row says the CLI waits then prints the attach command. The sentence is true in both cases |
| BH-4 | blind | `iterm_view.py:51` | The 10 s wait can last about 20 s when tmux hangs | low | reject | Real: the deadline is read only after a call that can itself spend `TMUX_COMMAND_TIMEOUT`. Bounding it needs a remaining-time parameter on `TmuxApi`, which is more than a correction, for a hung-server corner |
| BH-5 | blind | `iterm_view.py:15` | `SESSION_POLL_SECONDS` sits in a transport module, outside `timings.py` and the fixed-timings table | medium | patch (G3) | `configuration.md` "Fixed timings and limits (… in `shared/domain/constants/`)" lists every fixed timing; 0.25 s is a fixed timing and `test_timings` cannot see it |
| BH-6 | blind | `configuration.md:33` | The `celestia start` answer-wait row is stale after the view step | false | reject | The row documents `RUNNER_START_ANSWER_TIMEOUT`, the socket answer timeout for `control.start`. The view step runs after that answer, and the two new timings have their own rows |
| BH-7 | blind | `macos_iterm_api.py:39` | Exit 0 is treated as "the window opened" | low | reject | The design defines exit 0 as the result, no cheap signal tells the two apart, and the spec records the `PATH` risk for the smoke test |
| BH-8 | blind | `macos_iterm_api.py:39` | The reason is raw stderr, not "plain words" | false | reject | The design Failure row states the reason is the last stderr line. The docstring's "plain words" describes the shape, not a reformat |
| BH-9 | blind | `macos_iterm_api.py:7` | One hard-coded app path can report "not installed" for a Setapp install | false | reject | The design names `/Applications/iTerm.app` as the check, with the reason that an unknown app can raise a "Where is" dialog |
| BH-10 | blind | `cli_app.py:133` | Nothing tells the User to answer the macOS automation prompt | low | reject | A first-run hint is new user-facing text the intent does not ask for; the 60 s timeout is documented as the answer window |
| BH-11 | blind | `test_cli_app.py` | The start-plus-view-failure path is untested | low | patch (G6) | The suite covers start+opened, switch off and start refused. The failure sentence and the exit-0 promise have no test on the start path |
| BH-12 | blind | `spec:74` | The spec's ACs are narrower than the epic's three | low | reject | The fix is to edit this build's spec |
| BH-13 | blind | `spec:86` | No verification evidence is recorded in the spec | low | reject | The fix is to edit this build's spec; this review re-runs the checks |
| BH-14 | blind | `test_cli_app.py:246` | `ATTACH` is repeated and the test re-derives the script | false | reject | Each test file pins the literal independently and `test_macos_iterm_api` pins the script format, so a change to either fails a test |
| BH-15 | blind | `sprint-status.yaml:47` | Story is `in-progress` while the spec is `in-review` | low | patch (G7) | The file's own header says the story moves to `review` when implementation completes |
| EH-1 | edge | `iterm_view.py:42` | Same as BH-1 | medium | patch (G1) | Same root cause, same evidence |
| EH-2 | edge | `iterm_view.py:29` | A missing iTerm2 is masked by the session reason | low | reject | The spec's matrix defines this order: no session, no `osascript`, session reason. Reporting the app first is a design change |
| EH-3 | edge | `iterm_view.py:50` | Same as BH-4 | low | reject | Same root cause, same evidence |
| EH-4 | edge | `iterm_view.py:29` | The session can end between the check and the attach | low | reject | A millisecond-wide race whose guard would add a second check on state not demonstrated; the design prints the attach command on a failure the User sees |
| EH-5 | edge | `cli_app.py:101` | A `control.start` answer whose data is not an object raises `TypeError` | false | reject | The runner's `control.start` always answers `{"summary": …}`; no path builds a non-object. A crash on a state the program cannot reach is correct behavior |
| EH-6 | edge | `cli_app.py:127` | Claim "any failure prints the attach command and exits 0" is disproved | medium | patch (G1) | Same root cause as BH-1: the guard read and `open_view` sit inside `main`'s `except Exception`, so a raise there replaces an ok answer with `CF999` |
| VG-1 | verification-gap | `macos_iterm_api.py:7` | The default app path is never observed by a test | medium | patch (G4) | Pre-verified: changing `ITERM_APP` to a wrong path leaves all 708 tests passing, so the whole story could ship with no window and exit 0 |
| VG-2 | verification-gap | `cli_app.py:114` | The default config folder is never observed by a test | medium | patch (G5) | Pre-verified: changing the default leaves all 708 tests passing; the switch would then be read from a missing file and `open_iterm_on_start = false` would be ignored |
| VG-3 | verification-gap (other) | `test_cli_app.py:41` | The injection guard reports `CF999` instead of its `AssertionError` message | low | reject | `main` catches `Exception`, so the guard's message is replaced by a traceback and exit 1. A test that forgets the fakes still fails, so the guard holds |

