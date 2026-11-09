---
title: 'Log in to Claude Code before the Factory starts'
type: 'feature'
created: '2026-11-09'
status: 'in-review'
route: 'dispatch'
baseline_commit: 'c6f365c'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `celestia start` launches tmux windows without checking whether Claude Code is authenticated in
the Factory config folder. An unauthenticated install then fails deep inside a session, and a VM has no
browser the User can reach.

**Approach:** Detect the login with `claude auth status --json` at `start` and before every launch. Refuse
`CF612` naming the authorize URL. Add `control.auth` and `control.login` so the runner runs `claude auth login`
as a supervised PTY child, relays the URL out and the pasted code in, then verifies with `auth status` again.
The Factory moves text only; Claude Code keeps the credential.

## Boundaries & Constraints

**Always:** `control.auth` and `control.login` accept only the User's caller; an Agent gets `CF201`. No URL,
code or token enters `.factory/`, a record or a log line; only `registry/login.json` holds the pending state,
mode `0600`. One pending login at a time. A pending URL is answered unchanged by a second start. The login
child runs from the Factory config folder with the pinned binary.

**Never:** store or copy a token; forward a port; add a host-side browser service; log command output; change
`runtime/config/profiles/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Start, logged in | `celestia start`, `loggedIn: true` | start continues, no auth message | N/A |
| Start, no login | `loggedIn: false`, no pending | no session, answer `CF612`, message names the URL and `celestia login --code <code>` | a login child is started so the URL exists |
| Start, login pending | a pending login | no session, `CF612` with the same URL, child untouched | N/A |
| Paste code, accepted | `control.login {action: code, code}` then status true | state `verified`, child stopped, `login.json` gone | N/A |
| Paste code, not accepted | status still false | `CF612`, state stays `pending` | message names the retry command |
| Timeout | now past `deadline` | child stopped, state cleared, `CF612` on the next code/start | no child left |
| Cancel | `control.login {action: cancel}` | child stopped, `login.json` gone | N/A |
| Agent caller | a registered session calls `control.*` | `CF201` | nothing changes |

</frozen-after-approval>

## Code Map

- `designs/03-ingress-api/_api.json` -- the two rows restored from `8b8a82c`; `render_api.py` and
  `tools/render_agent_commands.py` regenerate `rpc/`, `agent-commands.md` and the catalog.
- `designs/01-project-structure/{error-codes.md,modules.md,shared-domain.md,configuration.md,README.md}` and
  `designs/README.md` -- the design rows the proposal approves.
- `runtime/celestia/utils/error_codes.py` -- the Enum; `error-codes.md` message must match byte for byte.
- `shared/api/impl/claude_cli_process_api.py` -- the shape to copy: `tools/<pin>/claude`, `CLAUDE_CONFIG_DIR`.
- `shared/domain/types/factory_home.py` -- `claude_config` is the login child's config folder; add
  `login_file` there.
- `modules/control/usecases/start_factory_usecase.py` -- gate after `_prepare_claude_code`, before
  `SyncStagingCommand`.
- `modules/sessions/commands/handlers/launch_session_handler.py` -- the one launch function; gate before
  `ensure_session`.
- `apps/runner_app.py` -- `OutsideCalls`, `real_outside_calls`, `_launch_session_handler`, the RPC map.
- `apps/cli_app.py` + `shared/transports/cli/` -- `celestia auth`, `celestia login`, the `open` call.
- `shared/domain/rules/bind_caller.py` and `rpc_server._refusal` -- every `control.*` already refuses an
  Agent with `CF201`; reuse it.

## Tasks & Acceptance

**Execution:**
- [x] `designs/*` + `error_codes.py` + `components` -- apply the approved rows, render, byte-match `CF612`
- [x] `shared/domain/enums/login_state.py`, `entities/login_session.py`, `rules/login_state.py` -- the pure
      state table and the pending-login entity
- [x] `shared/domain/apis/claude_auth_api.py`, `shared/api/impl/claude_auth_api.py` -- `status`, PTY
      `start_login`, `submit_code`, `stop`
- [x] `modules/auth/{auth_controller,models,usecases/login_coordinator}.py` -- one pending login, deadline,
      verify, cancel/expire, no secret in logs
- [x] `runner_app.py`, `start_factory_usecase.py`, `launch_session_handler.py` -- wiring and both gates
- [x] `apps/cli_app.py`, `shared/transports/cli/login_command.py` -- `auth`, `login`, `open_browser`
- [x] tests beside each subject; `spec-1-19-login-protocol.md`; `tests/uat/TC-1.19-01..04`

**Acceptance Criteria:**
- Given `celestia start` and no login, when it runs, then it answers `CF612`, names the URL and
  `celestia login --code <code>`, and no launch command is sent.
- Given a pending login, when `celestia login --code <code>` succeeds, then `auth status` is checked,
  `registry/login.json` is gone and the next start continues.
- Given an Agent caller, when it calls `control.auth` or `control.login`, then the answer is `CF201`.
- Given any record, log or `.factory/` file after a full login flow, then no URL, code or token appears.
- Given a timeout or `--cancel`, then the child is stopped and the pending state is cleared.

## Implementation Notes

- The config carries two new keys, `login_timeout_min` (default 10) and `open_browser` (default true), in
  `factory.toml`, its schema (both copies), the annotated example and the shipped default. `open_browser`
  mirrors `open_iterm_on_start`: `celestia login` reads it without the schema load, and a VM sets it false.
- Every `--settings` template denies `Read(//<home>/registry/login.json)`, and the launch handler requires
  the rule for every Role, so a template without it refuses `CF608`. The validator keeps no holdout or
  secrets deny, but it now has the login deny.
- The start gate goes through `RequireLoginCommand` to `RequireLoginHandler`, so a use case never calls
  another module's use case (modules.md rule). The launch handler may call the auth use case directly,
  because a command handler is an allowed caller.
- `status()` raises `CF999` when `claude auth status --json` fails or prints no `loggedIn` boolean. A
  `loggedIn: false` answer is a normal state, not an error.
- `start_login` reads the URL for at most `LOGIN_URL_TIMEOUT` (20 s), not the whole login deadline; the
  child stays alive for the code. A child that prints no URL is stopped before `CF999`.
- After the code, the coordinator checks `auth status` once. A false answer keeps the pending login and
  answers `CF612`, so the User can paste again while the child is alive.
- An expired login, or one whose child this runner process lost (a restart), is cleared and answers `none`;
  `start` and `require_login` then begin a fresh login.
- The e2e stand-in `claude` answers `auth status --json` as logged in, and the new CLI/e2e/unit tests were
  added beside their subjects. The UAT cases are written; no VM run was made for this Story.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- expected: clean
- `uv run --no-project --with ruff==0.17.3 ruff check` -- expected: clean
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- expected: all pass
- `node --test "installer/**/test_*.mjs"` -- expected: all pass
- `python3 tools/render_api.py`, `uv run --no-project tools/render_agent_commands.py`,
  `python3 tools/check_api.py`, `python3 tools/check_data.py` from `designs/` -- expected: clean

**Results (2026-11-09):**
- `ruff format --check` and `ruff check`: clean.
- `pytest`: 5801 passed (50 more than the baseline).
- `node --test "installer/**/test_*.mjs"`: 36 passed.
- `check_api.py`: 47 methods, 281 negative cases, 0 problems. `check_data.py`: 12 examples, 67 negative
  cases, 0 problems. `check_settings.py`: 2 files, 0 problems. Renderers are idempotent.
- A real PTY run of `ClaudeAuthProcessApi` against a stand-in `claude` read the URL, fed the code,
  turned `auth status` to logged in, and stopped the child.

**UAT:** TC-1.19-01 NOT RUN; TC-1.19-02 NOT RUN; TC-1.19-03 BLOCKED (the User's own sign-in);
TC-1.19-04 NOT RUN. No VM run was made for this Story.
