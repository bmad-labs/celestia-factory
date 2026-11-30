# Report — plan phase, Story 8.5 (The sign-in can be read before the first start)

Date: 2026-11-30. Commit `e62c732`, branch `main`. Role: planner subagent, Story 8.5 only.

Deliverable: `.ai-aftifacts/implementation-artifacts/spec-8-5-auth-before-first-start.md`.
No source file, test or design file was edited. No gate was run. No VM was started.

## What I read

- `epics.md:2129-2148` (Story 8.5, four criteria) and `:104` (FR-44).
- `epic-8-context.md` Story 8.5 section; `tests/uat/run/2026-11-10-04/summary.md:32` (defect D1);
  `current-situation-epic-8.md` Environment and Paused sections.
- `apps/cli_app.py` (whole), `shared/transports/cli/runner_commands.py`, `login_command.py`,
  `claude_pin.py`, `test_login_command.py`, `apps/test_cli_app.py` (structure, login tests, fixtures).
- `modules/auth/` (controller, coordinator, presenters, fakes, socket test),
  `shared/api/impl/claude_auth_api.py`, `shared/api/impl/runner_rpc_api.py`,
  `shared/domain/apis/claude_auth_api.py`, `shared/domain/types/factory_home.py`,
  `utils/error_codes.py`, `utils/response.py`, `utils/test_error_codes.py`.
- `designs/01-project-structure/README.md:130-150`, `modules.md:40-80`,
  `01-project-structure/error-codes.md:46,57`, `configuration.md:17-27`,
  `03-ingress-api/user-control.md:16,22`; the C2 clause in
  `sprint-change-proposal-2026-11-10-epic-8-contracts.md:196-313`.
- `tests/uat/testcases/TC-8.2-01-*`, `tests/uat/run/2026-11-29-06/summary.md`,
  `tests/uat/test-plan.md:498-521,955-980`, `pyproject.toml`.

## Findings

### The design gate is already closed (criterion 4)

C2 was approved and applied on 2026-11-10, in commit `a41289c`:

- `README.md:148` — `| auth | business | runner, CLI | … CLI entry auth.status, which reads
  ClaudeAuthApi.status and no registry/login.json …|`
- `README.md:141` — the CLI row names `auth` (`auth.status` only, when no runner answers).
- `modules.md:56`, `:63`, `:71` — heading `runner app, CLI`, controller entry, and the
  `ReadAuthStatusUseCase` row returning `LoginPresenter` with no `url`.
- `user-control.md:16`, `:22` — the User command row and the runner-not-running rule.
- `error-codes.md:57` — CF612's "when" cell already says `celestia auth` with no runner names
  `celestia start`.

So the AC outcome holds before the build. No design edit is needed in the build. The leader's
detail-tier record is `.ai-aftifacts/implementation-artifacts/correct-course-8-5-auth-cli-entry.md`
(boundary: `epics.md:2147-2148`); it records the applied clause, the `LoginPresenter` decision and one
optional sentence-scope note. The build does not edit `designs/`.

### E3 is answered by the contract, not by code

`epics.md:2142` now reads: `CF612` naming `celestia start`, which starts the runner and prints the
authorize URL; no URL and no `--code` before a runner. `error-codes.md:57` states the same. The old
epic-8-context text (URL plus `celestia login --code`) is stale. A URL can exist only while a runner
holds a login child (`claude_auth_api.py:62-87` prints no URL; `LoginCoordinator._begin:141-157` owns the
child). The plan prints no URL.

### The CF612 message must be overridden on the CLI path

`ErrorCode.LOGIN_REQUIRED` (`error_codes.py:226-230`) carries "open the printed sign-in URL, then run
`celestia login --code`". With no runner no URL is printed, so the CLI answer uses its own sentence in
`login_command.py`: "Claude Code is not logged in. Run `celestia start`: it starts the runner and prints
the authorize URL to open." The enum text stays; `test_error_codes.py:19-32` pins it and does not change.
`error-codes.md:57` already allows the override.

### CF601 has one producer on this path

`call_runner` (`runner_commands.py:88-92`) turns the transport `FactoryError` from
`runner_rpc_api.py:42-43`/`:69-73` into `Response.failure(CF601)`. The new `_auth_command` checks
`error_code is RUNNER_UNAVAILABLE` and answers from the local read instead. The other CF601 producers
(`stop` limit `:238`, `_wait_until_running:350`, `macos_launchd_api`, the observing use case, guarding
fakes) are not reachable from `auth`. The local read can answer CF000, CF612 or CF999 only.

### The local read must not load the config

`LoginCoordinator.read():58-63` calls `ConfigRepository.load()`, which raises CF604/CF608 when the
config is missing or invalid — a fresh machine. `ReadAuthStatusUseCase` therefore takes the pin as a
value, computed by the CLI's tolerant `pin_of` (`claude_pin.py:44-57`), and reads only
`ClaudeAuthApi.status`. It takes no login-file path, so it cannot read `registry/login.json`, and it has
no spawn.

### Presenter choice

`modules.md:71` names `LoginPresenter` (`state`, `url?`) for `auth.status`. The plan keeps it. The local
`data` is `{"state": …}`; `control.auth` answers `{"state", "method"}`. "The two paths agree" is the
login state on the same machine. A reviewer who needs identical `data` must reopen C2. This is the one
contract judgement in the plan; it is written into the spec (Decisions, question 3) and into the
leader's proposal file.

### The VM credential reads only in a GUI session

`current-situation-epic-8.md:38`: a GUI-session `claude auth status` says `loggedIn: true`, an SSH one
says false. The guest's credential is the login keychain item, and it was absent at run
`2026-11-29-08`. Consequences for the UAT:

- TC-8.5-01 (signed in, no runner) needs `tart-box gui` and a `cua-vm` Terminal; a headless run cannot
  prove it, and if the sign-in is still absent the case is BLOCKED (environment), as in `2026-11-29-08`.
- TC-8.5-02 (no sign-in) uses SSH, where the same binary prints `loggedIn: false`.
- TC-8.5-03 (two paths agree) brings a runner up **without a court**: `celestia start <empty folder in
  the product repo>` refuses CF604 at `StartFactoryUseCase.execute:123`, before `RequireLoginCommand:128`,
  so the runner stays listening and no Agent launches. Signed in or signed out, both paths can be
  compared; signed out is the free path.

### Test home for criterion 4

Criterion 4 has no runtime behaviour and its subject is a design document outside `runtime/`.
`runtime/celestia/utils/test_error_codes.py` sets the precedent: a test reads a design file from the
repo root. The plan puts the guard in `runtime/celestia/apps/test_module_map.py`, beside the app whose
module map it checks.

## Contract problems

None that blocks the build. Two records the leader must own:

1. Criterion 4's edit is already applied; the proposal file is a record, not a clause change. If the
   leader expects a design edit, that expectation is stale (evidence above).
2. `modules.md:58` still says "The User's shell is the only caller: an Agent gets `CF201`" for the whole
   `auth` section. Without a runner the CLI cannot bind a caller, so `auth.status` cannot refuse an
   Agent. The answer holds no secret (state only). The optional clarification belongs in the leader's
   proposal file. It blocks nothing; the login protocol's CF201 is unchanged
   (`modules/auth/test_auth_socket.py:73`).

## Build shape the leader gets

- 1 new use case, 1 new pure-sentence function in `login_command.py`, a small `cli_app` wiring change
  (`_factory_home` split, `_auth_without_runner`, `main(auth=…)`), 2 new test files, 3 app tests,
  3 UAT cases, 3 plan rows.
- 1 test per criterion, named with `test_should_<outcome>_when_<condition>`; criterion 2's test seeds a
  stale `registry/login.json` with a URL and asserts it is byte-equal after the call, so it pins the
  no-runner path and "no login file read", not just a message.
- Gates: the standard four commands. No design render, because no design file changes.

## Open questions

None unanswered. E3, C2, the presenter, the VM session and the missing-binary message each have an
answer with evidence in the spec's "Open questions" section.

## Deferred

- The CF999 sentence on the CLI path names a runner log that does not exist.
- The 10 s auth-status wait has no progress line, under NFR-7. Pre-existing on both paths.

## State left behind

- Files created: this report and `spec-8-5-auth-before-first-start.md`.
- The tree still holds the Story 8.3 residue (`current-situation-epic-8.md`,
  `TC-8.3-01-the-question-names-the-spec-path.md`, untracked `report-*.md`, run folders). Untouched.
- No process started. No VM started. Branch unchanged at `e62c732`.
