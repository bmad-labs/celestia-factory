---
title: 'Story 1.18: Claude Code pin and smoke test'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '5bcb208115f58af6c698704804d8dee5a5b99a8c'
warnings: []
deferred:
  - summary: >-
      The Factory's socket wake still sends the user line alone, and Claude Code 2.1.308 drops it in silence;
      the smoke test proves the transport works only with the `auth` line first.
    evidence: |-
      Measured 2026-11-01 on 2.1.308: a line written to `$CLAUDE_CODE_MESSAGING_SOCKET` alone leaves the
      session `idle`; the same line after `{"type":"auth","token":"<CLAUDE_CODE_MESSAGING_TOKEN>"}` arrives as
      a user turn. `05-claude-code-integration/wake.md` and `unix_socket_messaging_api` both say the auth line
      is optional. The fix needs `hook.session-start` to report the token, which means an `_api.json` schema
      change, a `messaging_token` field on the registry entry whose schema is closed, and AD-12's text. A
      `bmad-correct-course` pass owns it; the smoke test already sends the token and records
      `socket_handshake`.
    location: runtime/celestia/shared/api/impl/unix_socket_messaging_api.py
    severity: high
  - summary: >-
      The bell line reaches a woken session as a task notification, not as a user turn, so the design's
      "stderr = the doorbell line" is a wake and not a turn.
    evidence: |-
      Measured 2026-11-01 on 2.1.308: `FileChanged` with `asyncRewake` and exit 2 moves the session from
      `idle` to `busy`, and the transcript records `<task-notification>… Stop hook blocking error from
      command "FileChanged": [factory-wake …]`, never a `user` message. `wake.md` should say the bell wakes
      the Agent and that the line is context, not a prompt. The smoke test's `bell_as_user_turn` evidence
      records the fact.
    location: runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py
    severity: medium
  - summary: >-
      `StopFailure.error` is `unknown` for an API rejection; the `rate_limit` value Story 1.15 branches on
      has never been observed.
    evidence: |-
      Measured 2026-11-01 on 2.1.308: an interactive turn rejected with `400` fired `StopFailure` with
      `error: "unknown"`, `last_assistant_message: "API Error: 400 …"` and `prompt_id`. A `-p` turn fires no
      `StopFailure` at all. Producing a real rate limit needs a plan at its limit, which no run can arrange.
      Story 1.15's `HandleRateLimitUseCase` matches `rate_limit` exactly; a real limit may report another
      string, so the match should be checked against a real value once one exists.
    location: runtime/celestia/modules/metering/usecases/handle_rate_limit_usecase.py
    severity: medium
  - summary: >-
      Installed Claude Code versions are never pruned, so `~/.celestia/tools/claude/` grows by about
      270 MB per upgrade.
    evidence: |-
      Story 1.17's deferred item named this Story for the cleanup. A version folder may still be the one a
      session runs (a running session reads its executable from disk), so a removal rule has to wait for the
      last session on that version, the same wait a runtime GC needs. The Story's acceptance criteria do not
      ask for it, and a wrong removal breaks a live Agent.
    location: runtime/celestia/shared/api/impl/npm_claude_install_api.py
    severity: low
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/claude-cli.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/hooks.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/status-line.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** nothing today keeps the Factory on its own Claude Code. `~/.celestia/tools/claude/2.1.308/claude`
is a symlink to the User's Homebrew cask, so a `brew upgrade` moves every Agent under a running session, and
`celestia install-check` accepts whatever `claude` the User's `PATH` finds. Six behaviours the Factory depends on
are `[ASSUMPTION]` until a real session proves them (DQ-2, DQ-3).

**Approach:** the Factory installs the pinned version into `~/.celestia/tools/claude/<pin>/` itself, from npm, and
refuses any install that is not a real file at that path. `celestia smoke-test` runs the smallest real session per
check in a scratch home and a scratch Claude config folder, logs the real hook inputs and the pre-trust key, and
answers `CF606` naming the failed check. `control.start` installs a missing pin, runs the smoke test when the pin
has no passing run, and refuses `CF606` before any Agent launches.

## Boundaries & Constraints

**Always:** D18 layers; `shared/domain/` standard library only; every outside call (`npm`, `claude`, `tmux`, the
socket) behind a `shared/domain/apis/` interface, faked in unit tests. The pin is `factory.toml`
`claude_code_version`; the binary is `~/.celestia/tools/claude/<pin>/claude`, a real file. `DISABLE_UPDATES=1` and
`DISABLE_AUTOUPDATER=1` stay in every settings file and every session env. A smoke run writes only inside its
scratch folder and `~/.celestia/tools/claude/<pin>/smoke-test.jsonl`; the scratch folder is kept when a check
fails and removed when all pass. Evidence is redacted before it is written. A failed smoke test leaves every
running Agent on the version it runs and opens health problem `claude-smoke`.

**Never:** the User's `claude` or `~/.claude/`; the live Factory home `~/.celestia/<repo>/`; the User's tmux server
`-L celestia`; a symlink as the Factory binary; a second Claude Code install path; a smoke check that needs a
Story, a Lab or a GitHub repo; deleting a version folder a session may still run.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Pin install missing | no `tools/claude/2.1.308/`, npm works | `npm install -g --prefix <tools>/2.1.308 @anthropic-ai/claude-code@2.1.308`, the real binary linked at `2.1.308/claude`, `--version` equals the pin | npm fails: `CF605`, the temp folder removed |
| Binary is a symlink | `2.1.308/claude` → Homebrew | `installed` is false, so start installs beside it and replaces it | — |
| Old pin still installed | `2.1.300/` and `2.1.308/` both present | the new version installs beside the old one; `2.1.300/` is untouched | — |
| Pin has a passing run | `smoke-test.jsonl` last line `passed: true` for the pin | `control.start` launches without a smoke run | — |
| Pin has no passing run | new pin, no evidence file | the smoke test runs before the first launch | a failed check: `CF606`, health `claude-smoke`, no launch |
| Smoke passes | all checks pass | `passed: true` line appended, scratch folder removed, `CF000` | — |
| Smoke fails | one check fails | run stops at that check, `CF606` names it, the scratch folder is kept and printed | — |
| Install check | the Factory binary is absent or the User's | `CF607` naming `tools/claude/<pin>/claude` | — |
| Hook input logged | `SessionStart` on the scratch session | redacted input and its field names in the evidence file | a value that looks like a secret is `"<redacted>"` |
| Socket absent | `CLAUDE_CODE_MESSAGING_SOCKET` unset | the check fails and names it; DQ stays open | `CF606` |

</frozen-after-approval>

## Code Map

**Domain — new**
- `shared/domain/apis/claude_install_api.py` — `ClaudeInstallApi`: `binary(pin)`, `installed(pin)`, `install(pin)`.
- `shared/domain/apis/claude_smoke_api.py` — `ClaudeSmokeApi`: the primitives of one scratch session (`print_turn`, `start`, `agents`, `send_socket_line`, `ring`, `transcript`, `stop`, `wait_status`).
- `shared/domain/apis/smoke_test_api.py` — `SmokeTestApi`: `run(pin) -> SmokeReport`, `passed(pin)`.
- `shared/domain/types/smoke_check.py` — `SmokeCheck(id, title)`, `SmokeResult(check, passed, detail)`, `CHECKS`.
- `shared/domain/types/smoke_report.py` — `SmokeReport(pin, results, evidence, log, scratch, started)`, `passed`, `to_data()`.
- `shared/domain/rules/smoke_checks.py` — `first_failure`, `failure_message`, `redact`, `cost_readings`, `user_turns`, `PRE_TRUST_KEY`, `SECRET_KEY`.

**Impl — new**
- `shared/api/impl/npm_claude_install_api.py` — `NpmClaudeInstallApi(tools, run)`: npm into `.<pin>.tmp`, link the real binary, rename, verify.
- `shared/api/impl/claude_smoke_process_api.py` — `ClaudeSmokeProcessApi`: subprocess `claude -p`, private `tmux -L`, Unix socket line, transcript read.
- `shared/api/impl/claude_smoke_probes.py` — new: the scratch home, the probe scripts, the settings file.
- `shared/api/impl/claude_smoke_test_api.py` — `ClaudeSmokeTestApi`: the eight checks in order, the evidence file.

**Transport and apps — new/changed**
- `shared/transports/cli/smoke_test.py` — new: `run_smoke_test(smoke) -> (Response, str)`.
- `shared/transports/cli/claude_pin.py` — new: the pin from the repo's `.factory-runtime/config/factory.toml`, else the runtime default.
- `shared/transports/cli/install_check.py` — the `claude` row checks the Factory install, not `PATH`.
- `shared/domain/constants/tools.py` — `REQUIRED_TOOLS` drops the `PATH` `claude` row.
- `apps/cli_app.py` — the `smoke-test` command.
- `apps/runner_app.py` — wire the install and smoke APIs into `control`.

**Start and settings — changed**
- `modules/control/usecases/prepare_claude_code_usecase.py` — new: install the pin, prove a new pin, `CF606`, health
  `claude-smoke`; `start_factory_usecase.py` calls it.
- `shared/domain/rules/render_settings.py` — `StopFailure` joins `HOOK_PINS`.
- `runtime/settings/{po,architect,delivery-manager,review-lead,operations-director}.json` — the `StopFailure` hook.

**Reuse:** `ClaudeCliProcessApi` (`--version`, `agents --json`), `UserClaudeSettingsRepository`/`ClaudeProvider` (the User's provider, no key copied), the `claude-key` helper shape of `LaunchSessionHandler`, `FileDoorbell.last_line`, `UnixSocketMessagingApi.send_line`, `JsonHealthProblemRepository`, `FactoryError`/`ErrorCode`.

**Read-only:** `designs/**`, `epics.md`, `sprint-status.yaml`, `_bmad/**`, `_input/**`, `~/.claude/**`.

## Tasks & Acceptance

**Execution:**
- domain: `smoke_check.py`, `smoke_report.py`, `smoke_checks.py` + `test_smoke_checks.py`; the three API protocols
- install: `npm_claude_install_api.py` + `test_npm_claude_install_api.py`
- smoke: `claude_smoke_probes.py`, `claude_smoke_process_api.py`, `claude_smoke_test_api.py` + their two tests
- CLI: `smoke_test.py` + `test_smoke_test.py`, `claude_pin.py` + test, `install_check.py` and `test_install_check.py`, `tools.py` and `test_tools.py`, `cli_app.py` and `test_cli_app.py`
- start: `start_factory_usecase.py` + `test_start_factory_usecase.py`; `runner_app.py` + `test_runner_app.py`
- settings: `render_settings.py` + `test_render_settings.py`; the five Role files
- `tests/uat/testcases/TC-1.18-*.md`, `tests/uat/test-plan.md`, `tests/uat/run/2026-11-01-07/`

**Acceptance Criteria:**
- Given `claude_code_version` in `factory.toml`, then the Factory runs `~/.celestia/tools/claude/<pin>/claude`, a real file it installed, never the User's install, with updates off.
- Given `celestia smoke-test` or a changed pin, then a scratch session proves the six behaviours and logs one real `StopFailure` and `FileChanged` input and the pre-trust key name.
- Given the smoke test fails on a new version, then start fails with `CF606` naming the check and the running Agents keep their version.

## Design Notes

**How the binary is obtained — the decision AD-22 left open.** npm is the documented per-version installer, and the
official page names the two rules this Story needs. `https://code.claude.com/docs/en/setup` → *Install with npm*
(`npm install -g @anthropic-ai/claude-code@<version>`) and → *Install on network storage*: "Keep each version in
its own directory: upgrading an npm installation in place with `npm install -g` deletes the previous binary …
Install each new version next to the old ones and move users to it." npm's own `--prefix` chooses the directory, so
the Factory runs `npm install -g --prefix ~/.celestia/tools/claude/<pin> @anthropic-ai/claude-code@<pin>` into
`.<pin>.tmp`, verifies `bin/claude --version`, links the real binary to `<pin>/claude`, and renames the folder into
place. Measured on 2026-11-01 with npm 11.13.0: the install takes about 6 s, `bin/claude` is a symlink to
`../lib/node_modules/@anthropic-ai/claude-code/bin/claude.exe`, a 273 MB self-contained binary that answers
`2.1.308 (Claude Code)`. `<pin>/claude` is a hardlink of that file, so it is a real file with no second 273 MB copy,
and a symlink at that path fails `installed`. The native installer was rejected: it writes `~/.local/bin/claude` and
`~/.local/share/claude/versions/`, which is the User's own install, and it deletes versions on its own.

**The six checks, and the smallest session that proves each.** A headless `claude -p` session cannot prove the
status line or `agents --json` (measured: no status-line call in `-p` mode), so the checks split by session kind.
The `-p` session proves the `--settings` hooks (a project `disableAllHooks: true` sits in the scratch cwd and the
hook still runs), the `PreToolUse` deny (the refused Bash command leaves no file), and the `StopFailure` input (a
dead `ANTHROPIC_BASE_URL` fails the turn with no spend). One interactive session in a private `tmux -L
celestia-smoke-<id>` proves `idle`, then `busy`, the messaging-socket line as a user turn, the `FileChanged`
`asyncRewake` wake, the cumulative `cost.total_cost_usd` of the status line, and finally `waiting` after a tool call
the permission mode makes wait. Six checks in the interactive sessions, plus the two headless turns: a
first run showed that a `-p` turn fires no `StopFailure`, so that proof moved to an interactive session.

**What the smoke test is not.** It is not a sandbox test, a `--resume` test or a `SendMessage` test: R18 lists
those, the Story's acceptance criteria do not, and each adds a session to the bill.

**What the real runs found (DQ-2, DQ-3, and three surprises).** Measured on 2.1.308, 2026-11-01, in
`tests/uat/run/2026-11-01-07`:

- **DQ-2 holds, with one correction.** The key is `projects["<cwd>"].hasTrustDialogAccepted`, and `cwd` must
  be the folder **as the OS resolved it**: under `/var/folders/…` the unresolved string leaves the trust
  dialog up and the session never starts. `_prepare` and the evidence now use `Path.resolve()`.
- **DQ-3 holds.** `StopFailure` carries `error` (with `last_assistant_message`, `prompt_id`, `effort`) and
  `FileChanged` carries `file_path`. An API `400` gives `error: "unknown"`; the rate-limit value itself is
  still unproven, and Story 1.15's `rate_limit` branch reads a value no run has produced.
- **A `-p` turn fires no `StopFailure`.** The check therefore runs one interactive session whose first turn
  a local stub endpoint rejects with `400`: no model call, no cost, and the hook fires.
- **The messaging socket needs its `auth` line.** AD-12 and `unix_socket_messaging_api` send the user line
  alone, and 2.1.308 drops it in silence. With
  `{"type":"auth","token":"$CLAUDE_CODE_MESSAGING_TOKEN"}` first, the line arrives as a user turn. The smoke
  test sends both when the session gave a token, and records `socket_handshake: true`; the Factory's own
  wake rung now sends the session's `auth` line first: the smoke test found the hole and the same
  build closed it (see `05-claude-code-integration/wake.md` and `configuration.md`).
- **The bell line is not a user turn.** `FileChanged` `asyncRewake` wakes the session, but the stderr text
  arrives as a task notification ("Stop hook blocking error from command …"), not as a user message
  (`bell_as_user_turn: false`). The check therefore proves the wake by `claude agents --json` leaving
  `idle`, and logs the real `FileChanged` input. `05-claude-code-integration/wake.md` says "exit `2`,
  stderr = the doorbell line"; the *wake* is right, the *turn shape* is not.
- **`crossSessionInbound: accept` was not needed** for a runner-origin post, but it stays pinned.

**The gate is not the whole install.** `control.start` needs an interactive session to prove `StopFailure`,
and `celestia smoke-test` needs the User's provider. Both are inside the same interface, so a start on a new
pin pays one smoke run, once, and never again for that pin.


## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**UAT:** `tests/uat/testcases/TC-1.18-*.md`, run folder `tests/uat/run/2026-11-01-07`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 514 files already formatted
- `uv run --no-project --with ruff ruff check`: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1642 passed
- `node --test "installer/**/test_*.mjs"`: 36 passed

**UAT (2026-11-01, `tests/uat/run/2026-11-01-07`):**
- TC-1.18-01 PASS: `~/.celestia/tools/claude/2.1.308/claude` is a regular file of 274 675 680 bytes, mode
  `0755`, no symlink, and answers `2.1.308 (Claude Code)`; it replaced the Homebrew symlink. A second pin
  installed into a scratch tools folder and left `2.1.300/claude` in place.
- TC-1.18-02 PASS: with a symlink at the Factory path `install-check` exited 3 with `CF607` and named the
  path as missing; with the real file it exited 0 with `All 5 tools pass.`
- TC-1.18-03 PASS: one real run, 38 s, all eight checks passed on 2.1.308, and the evidence holds the real
  `SessionStart`, `PreToolUse`, `StopFailure` and `FileChanged` field names plus the pre-trust key. The
  scratch home held every session: `transcript_path` was under the system temp folder, not `~/.claude`.
- TC-1.18-04 PASS: a real runner refused `control.start` with `CF606` naming `file-changed-wake`, opened
  health problem `claude-smoke`, launched nothing, and did not run the smoke test again once it passed.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 8 findings — high 0, medium 0, low 5, false 0, maybe-false 0, accepted 3
- findings:
  - `[low]` `[patch]` **Large Class**: `claude_smoke_test_api.py` held the scratch home, the probe scripts,
    the settings builder and the eight checks in 627 lines. The home, the scripts and the settings moved
    to `claude_smoke_probes.py` (188 lines); the checks stay at 465.
  - `[low]` `[patch]` **Dead Code**: `smoke_checks.statuses` lost its only caller when the impl read
    `AgentStatus.status` directly; it and its test are gone.
  - `[low]` `[patch]` **Duplicated Code**: the `claude-key` helper script was written twice (launch handler
    and smoke test); `key_helper_script` now lives in `rules/claude_provider.py` and both call it.
  - `[low]` `[patch]` The `auth` line was built by hand as JSON; `json.dumps` escapes it instead, and a test
    pins that line on the wire.
  - `[low]` `[patch]` A smoke run on a missing install ran `claude` from a path that does not exist and
    failed each check with a confusing message; it now refuses `CF605` naming the path.
  - `[accepted]` **Long Method**: `ClaudeSmokeTestApi.run` is one method because each step depends on the
    previous one's session; splitting it would pass six collaborators around for no gain.
  - `[accepted]` **Primitive Obsession**: the evidence is a nested `dict`, because the hook input shapes are
    unknown until a run logs them (that is DQ-3's point); typing them would pin a shape the pinned version
    has not promised.
  - `[accepted]` **Long Parameter List**: `ClaudeSmokeTestApi` takes six (tools, api, provider, settings,
    now, clock/sleep). Each is one seam the tests use; bundling them would hide the clock injection.


## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the
leader reviews the diff and commits.

Summary: the Factory now installs the pinned Claude Code itself, from npm, one folder per version under
`~/.celestia/tools/claude/`, and refuses a symlink at that path. `celestia install-check` judges that
install and never the User's `claude`. `celestia smoke-test` runs a scratch home and a scratch Claude config
folder through eight checks and logs the real hook inputs and the pre-trust key;
`~/.celestia/tools/claude/<pin>/smoke-test.jsonl` holds one line per run. `control.start` installs a missing
pin, proves a new pin once, refuses `CF606` naming the failed check, and opens health problem
`claude-smoke`.

Files changed:
- `shared/domain/types/smoke_check.py` — new: the eight checks and their order.
- `shared/domain/types/smoke_report.py` — new: the report of one run.
- `shared/domain/types/smoke_launch.py` — new: one scratch session's argv and env.
- `shared/domain/rules/smoke_checks.py` — new: redaction, field names, the failure message, the cost and
  turn readers.
- `shared/domain/apis/claude_install_api.py`, `claude_smoke_api.py`, `smoke_test_api.py` — new interfaces.
- `shared/domain/rules/claude_provider.py` — `key_helper_script`, shared with the launch handler.
- `shared/domain/rules/render_settings.py` — `StopFailure` joins the pinned hooks.
- `shared/domain/apis/messaging_api.py` — `send_line` takes an optional token.
- `shared/domain/types/factory_home.py` — `claude_tools(root)`.
- `shared/domain/constants/tools.py` — `claude` leaves the `PATH` list.
- `shared/api/impl/npm_claude_install_api.py` — new: the per-version npm install.
- `shared/api/impl/claude_smoke_process_api.py` — new: `claude -p`, the private tmux server, the socket, the
  rejecting stub endpoint, the transcript.
- `shared/api/impl/claude_smoke_test_api.py` — new: the scratch home, the settings file, the eight checks,
  the evidence file.
- `shared/api/impl/unix_socket_messaging_api.py` — the `auth` line.
- `shared/transports/cli/install_check.py` — the Factory install row.
- `shared/transports/cli/claude_pin.py`, `smoke_test.py` — new: the pin, the command.
- `modules/control/usecases/prepare_claude_code_usecase.py` — new; `start_factory_usecase.py` calls it.
- `modules/control/models/requests/prepare_claude_code_request.py` — new.
- `modules/sessions/commands/handlers/launch_session_handler.py` — the shared key helper.
- `apps/cli_app.py` — the `smoke-test` command.
- `apps/runner_app.py` — `OutsideCalls` gains the install and the smoke test.
- `runtime/settings/*.json` — the `StopFailure` hook in each Role file.
- Tests: `test_smoke_checks.py` (14), `test_npm_claude_install_api.py` (7),
  `test_claude_smoke_test_api.py` (15), `test_claude_smoke_process_api.py` (8), `test_smoke_test.py` (4),
  `test_claude_pin.py` (5), `test_prepare_claude_code_usecase.py` (7), `test_unix_socket_messaging_api.py`
  (+1), plus the changed suite files (1642 tests in all).
- `tests/uat/` — four cases, the test-plan rows, the run in `2026-11-01-07`.
- `.ai-aftifacts/implementation-artifacts/deferred-work.md` — the four gaps of this Story.

Residual risks: none on the auth line; the Factory's socket wake now sends it, so wake rung 1 works on 2.1.308
until the correct-course pass (deferred, high); a smoke run costs about $0.12; installed versions are never
pruned. No review subagent was available in this harness, so the review pass is a self-review.
