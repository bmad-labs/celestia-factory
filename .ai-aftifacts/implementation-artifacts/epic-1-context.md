# Epic 1 Context: Start, watch and control the Factory

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

The User installs the Factory into a product repo, starts it from Claude Code, and watches each Agent as a
tab in iTerm2. The User can pause, resume, stop and ask status. The Factory keeps running with the chat
closed, after a crash and after the Mac sleeps. Guards and the daily budget are on from day one.

## Stories

- Story 1.1: Repo scaffold and tool check
- Story 1.2: Install the Factory into a product repo
- Story 1.3: Validated Factory settings
- Story 1.4: Blackboard record and snapshot store
- Story 1.5: GitHub App token and the `factory/state` branch
- Story 1.6: Runner control socket and `celestia` CLI
- Story 1.7: Start checks before any Agent runs
- Story 1.8: Launch Agent sessions in tmux with their Profiles
- Story 1.9: Watch the Factory in iTerm2
- Story 1.10: Guards that keep Agents inside their lane
- Story 1.11: Keep sessions alive through crashes and closed tabs
- Story 1.12: Wake an Agent when work waits
- Story 1.13: Survive sleep and stay awake on its own
- Story 1.14: Pause, resume, hold and stop
- Story 1.15: Cost meter and budget guard
- Story 1.16: Status in plain words
- Story 1.17: Locked runtime deploy and Profile restart limits
- Story 1.18: Claude Code pin and smoke test
- Story 1.19: Log in to Claude Code before the Factory starts — code on `main` (`961b4477`, `07c2b3c5`)
- Story 1.20: Shared Role worktrees follow the current staging — code on `main` (`18ad4d9d`, merge `803baa19`)
- Story 1.21: The host helper completes the login without a file — not built

## Requirements & Constraints

- `celestia start` runs every check before any Agent session exists; a failed check answers one code
  and starts nothing (FR-1, CF604, CF605, CF606, CF608, CF609, CF612).
- The runner is the only writer of runner state under `~/.celestia/<repo>/`; the CLI is a thin socket
  client (D19, D20).
- `control.*` methods are for the User's own process tree only. A session caller gets `CF201`; a process
  that cannot be bound gets `CF207` (AD-2).
- Factory records are JSONL under `.factory/`; secrets never enter a record, a log or a committed file
  (AD-5, NFR-2, AD-10).
- Every setting is Protected and validated at start and at deploy; a wrong value or unknown key is
  `CF608`, a missing required key `CF604` (AD-22).
- The Factory runs its own pinned Claude Code install, never the User's (AD-22).
- Login (FR-39, AD-25, NFR-2): `claude auth status --json` in the Factory config folder at `start` and
  before every launch; `loggedIn: false` refuses `CF612` and names the URL and `celestia login --code
  <code>`. One supervised `claude auth login` PTY child at a time. The URL, the code and every token are
  secrets: they go only to the User's caller and to `registry/login.json` (mode `0600`), which every
  `--settings` template denies to every session. Timeout `login_timeout_min` (default 10). A VM or
  container gets the URL out and the code back as text; no port is forwarded.
- Host helper (AD-25 last bullet, FR-39 bullet 3, Story 1.21): `login_host_command` reads the URL with
  `control.login`, opens it on the host, reads the clipboard only while a login is pending and only for a
  code-shaped value, sends it with `control.login code`, and never logs or stores it.
  `celestia login --code` stays the fallback and needs no helper. No design file names this key yet;
  only the spine (`ARCHITECTURE-SPINE.md:610`), the PRD (`prd.md:179`) and `epics.md:858-877` do.
- Role worktrees (AD-8, Story 1.20): each shared Role worktree (`work/<role>/`, on a detached HEAD) follows
  `origin/staging` at every start unless its Agent left work there. An uncommitted change or a commit
  `origin/staging` lacks is never dropped; the start opens health problem `worktree-stale:<role>` and
  still succeeds. `designs/04-egress-api/git.md:26` still says "only when absent".
- A lost login during a run (Story 9.28, D31, AD-13 "Lost login"): `StopFailure` `authentication_failed`
  plus `loggedIn: false` pauses waking and dispatch, writes one `claude-login` health problem and opens
  one Escalation "run `celestia login`". The pause ends when `auth status` answers `loggedIn: true`.

## Technical Decisions

- Clean Architecture in plain Python: one controller per module; use cases hold logic; `shared/domain/`
  is the standard-library-only business layer (D18).
- One composition root per process in `apps/`; constructor injection, no DI framework.
- The runner owns supervised children: sessions, the login child, and the shutdown sequence (AD-1,
  AD-25).
- Runner state files live in `registry/`; `.factory/` holds committed Factory records and snapshots
  (AD-5, AD-11).
- A caller is bound from the socket peer's process chain; the User is a caller outside every registered
  session (AD-2).
- The CLI forwards one JSON-RPC call per command and prints one response shape (D20).
- Login code on the branch (module `auth`, `modules.md:56-77`):
  - `modules/auth/auth_module.py:11-12` maps `control.auth` and `control.login` to
    `AuthController.auth` / `.login` (`auth_controller.py:15`, `:19`).
  - `modules/auth/usecases/login_coordinator.py` — `LoginCoordinator`: `execute` (`:65`, actions
    `start`, `code`, `status`, `cancel`), `require_login` (`:79`), `_code` (`:122`, waits for the child to
    end, then reads `auth status`), `_begin` (`:141`), `_clear` (`:186`). Messages at `:24-31`.
  - `modules/auth/commands/handlers/require_login_handler.py:15` — the start gate; sent from
    `start_factory_usecase.py:157`, after the pin check and before `SyncStagingCommand`.
  - `modules/sessions/commands/handlers/launch_session_handler.py:110` — the launch gate;
    `:337` requires the `login.json` deny rule (`render_settings.py:73` `login_deny_rule`).
  - `shared/api/impl/claude_auth_api.py` — `ClaudeAuthProcessApi.status` (`:62`), `start_login` (`:89`,
    URL pattern `:30`), `submit_code` (`:121`), `stop` (`:124`); `PtyLoginChild` (`:131`).
  - `modules/auth/usecases/read_auth_status_usecase.py` — `celestia auth` with no runner (added by
    Story 8.5, commits `282953c4`, `2a1eac75`).
  - CLI: `apps/cli_app.py:144-153` (`auth`, `login --code`, `--cancel`), `_auth_command` `:429`;
    `shared/transports/cli/login_command.py` — `open_browser` (`:21`), `open_url` (`:34`, runs `open`).
  - Wiring: `apps/runner_app.py:460` (one `LoginCoordinator`), `:862` (`AuthController`), `:1047`
    (`RequireLoginHandler`).
  - Config: `login_timeout_min`, `open_browser` in `shared/config/schemas/factory-config.schema.json:76-80`,
    `shared/domain/entities/config.py:76-77`, `runtime/config/factory.toml:16-17`,
    `designs/01-project-structure/configuration.md:27-28`. `login_host_command` exists in none of them.
- Role worktree code on the branch: `modules/control/usecases/start_factory_usecase.py` —
  `_prepare_work_clone` (`:333`), `_refresh_role_worktree` (`:361`), `_stale_worktree` (`:388`),
  `STALE_WORKTREE_PROBLEM` (`:73`). `SHARED_ROLES` (`shared/domain/enums/role.py:15`): PO, Architect,
  Delivery Manager, Review Lead, Operations Director. Git calls through `GitApi` only (`status`,
  `ref_sha`, `merge_base`, `reset_hard`, `worktree_add_detached`).
- Lost-login pause code (Story 9.28): `modules/metering/usecases/handle_rate_limit_usecase.py` opens the
  pause; `modules/metering/usecases/sum_meters_usecase.py:391` `_release_claude_login` and `:446`
  `_login_state` read `ClaudeAuthApi.status` each tick and end it. It does not call `LoginCoordinator`.

## Cross-Story Dependencies

- Story 1.7 and 1.18 own the start checks and the pinned install this Story extends; the auth check runs
  after the pin is proved installed.
- Story 1.8 owns the one launch function; the login gate runs there before any tmux window.
- Story 1.17 owns the locked deploy the login child runs from.
- Story 1.21 builds on 1.19: the helper is a client of `control.login` (`start`, `status`, `code`) and
  must keep `celestia login --code` working unchanged.
- Story 9.28 consumes 1.19's `ClaudeAuthApi.status`; its Escalation tells the User to run
  `celestia login`, which the 1.21 helper then completes.
- Story 9.6 (`70c206cd`) checks named skills in every shared Role worktree; deferred item
  `deferred-work.md:539-541` waits on 1.20 to pair each Role with its own worktree.
- Later commits that changed 1.19 code: `81167617` (wait for the login child to end before reading the
  state), `282953c4` / `2a1eac75` / `4b81f626` (Story 8.5, `celestia auth` with no runner). The 1.20
  methods are unchanged since `18ad4d9d`; other parts of `start_factory_usecase.py` changed in Epic 9.
