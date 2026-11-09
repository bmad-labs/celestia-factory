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
- Story 1.19: Log in to Claude Code before the Factory starts
- Story 1.20: Shared Role worktrees follow the current staging

## Requirements & Constraints

- `celestia start` runs every check before any Agent session exists; a failed check answers one code
  and starts nothing (FR-1, CF604, CF605, CF606, CF608, CF609).
- The runner is the only writer of runner state under `~/.celestia/<repo>/`; the CLI is a thin socket
  client (D19, D20).
- `control.*` methods are for the User's own process tree only. A session caller gets `CF201`; a process
  that cannot be bound gets `CF207` (AD-2).
- Factory records are JSONL under `.factory/`; secrets never enter a record, a log or a committed file
  (AD-5, NFR-2, AD-10).
- Every setting is Protected and validated at start and at deploy; a wrong value or unknown key is
  `CF608`, a missing required key `CF604` (AD-22).
- The Factory runs its own pinned Claude Code install, never the User's (AD-22).
- A login URL, code or token is a secret: it goes only to the User's caller and `registry/login.json`,
  which no session may read (FR-39, AD-25).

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

## Cross-Story Dependencies

- Story 1.7 and 1.18 own the start checks and the pinned install this Story extends; the auth check runs
  after the pin is proved installed.
- Story 1.8 owns the one launch function; the login gate runs there before any tmux window.
- Story 1.17 owns the locked deploy the login child runs from.
