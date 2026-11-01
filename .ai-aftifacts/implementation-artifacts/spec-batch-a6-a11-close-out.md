---
title: 'Batch A6–A11 of the 2026-11-03 close-out proposal'
type: 'feature'
created: '2026-11-01'
status: 'in-progress'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/AGENTS.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Six items of `sprint-change-proposal-2026-11-03-close-out.md` §4.1 leave runtime state or a
wrong answer behind: old runtime trees and old Claude Code installs never go, `celestia start` cannot see an
older runner, the Blueprint check reads the User's folder and not `staging`, a launch that dies at once is
reported as running, and a crash keeps no pane tail and tells no one.

**Approach:** Fix each at its owner: prune in `FileRuntimeRepository.install` and
`NpmClaudeInstallApi.prune`; report the runner's own tree SHA in `control.status` and compare it in
`celestia start`; re-check the Blueprint under `work/staging`; read the pane once after `new_window` and
retry once; capture the pane tail on `crash`, hold it in the health problem message and in a `notice` to the
Delivery Manager, then wake the DM.

## Boundaries & Constraints

**Always:** keep the live runtime tree and the deployed Claude Code pin; a removal failure is a warning;
never edit `designs/`, `epics.md`, `sprint-status.yaml`, `_bmad/`, `.claude/skills/`, `.agents/skills/`,
`_input/`; fake every outside call in tests; the four pinned gates pass after every item.

**Never:** remove a tree a live session may run from; wait the 10 s crash window inside a launch (the
tick owns it); add a new abstraction for one caller; edit the design package for the new `control.status`
field.

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/files/repositories/file_runtime_repository.py` — `install` writes the record; the prune belongs after it, `_discard` already opens read-only folders.
- `runtime/celestia/shared/api/impl/npm_claude_install_api.py` — one folder per pin under `tools/`; `install` replaces only its own folder.
- `runtime/celestia/modules/control/usecases/prepare_claude_code_usecase.py` — installs, then proves the pin; the prune belongs after the pass.
- `runtime/celestia/modules/control/usecases/get_status_usecase.py` and `models/presenters/status_presenter.py` — the `control.status` answer.
- `runtime/celestia/apps/runner_app.py` — `RUNTIME` is `<runtime>/<sha>`; `build_runner` wires the status use case.
- `runtime/celestia/shared/transports/cli/runner_commands.py` — `start`; `apps/cli_app.py` builds the job and the absolute Blueprint path.
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py` — `_check_blueprint` before, `_prepare_work_clone` gives `work/staging`.
- `runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py` — `new_window` then register.
- `runtime/celestia/modules/sessions/usecases/refresh_session_status_usecase.py` — `_end`, then `kill_window` on `crash`.
- `runtime/celestia/shared/domain/apis/tmux_api.py`, `shared/api/impl/tmux_cli_api.py` — the `capture-pane` port; a `pane_tail` sibling of `prompt_text`.
- `runtime/celestia/shared/domain/rules/inbox.py` — `notice`, `summary`, `inbox_log`; `WakeAgentCommand` is the wake.

## Tasks & Acceptance

**Execution:**
- [ ] `runtime/celestia/shared/files/repositories/file_runtime_repository.py` — keep the live tree and the newest other after a successful install; warn on a failed removal.
- [ ] `runtime/celestia/shared/api/impl/npm_claude_install_api.py` + `shared/domain/apis/claude_install_api.py` — `prune(pin)` keeps the pin and the newest other folder.
- [ ] `runtime/celestia/modules/control/usecases/prepare_claude_code_usecase.py` — prune after the smoke test passed.
- [ ] `runtime/celestia/modules/control/usecases/get_status_usecase.py`, `status_presenter.py`, `apps/runner_app.py` — `runtime_sha` in `control.status`.
- [ ] `runtime/celestia/shared/transports/cli/runner_commands.py`, `apps/cli_app.py` — restart the job once when the runner's SHA differs from the deployed one.
- [ ] `runtime/celestia/modules/control/models/requests/start_factory_request.py`, `usecases/start_factory_usecase.py`, `shared/domain/apis/git_api.py`, `shared/api/impl/git_cli_api.py`, `shared/transports/cli/runner_commands.py`, `apps/cli_app.py` — send the Blueprint path relative to the repo root and re-check it under `work/staging`.
- [ ] `runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py` — one pane check and one retry after `new_window`.
- [ ] `runtime/celestia/shared/domain/apis/tmux_api.py`, `shared/api/impl/tmux_cli_api.py`, `modules/sessions/usecases/refresh_session_status_usecase.py` — read the pane tail on `crash`, keep it in the health problem message, write a `notice` to the Delivery Manager and wake it.
- [ ] Every `test_*.py` beside the subject — one test per behaviour named in the sprint change proposal.

**Acceptance Criteria:**
- Given three deploys, when the third installs, then only its tree and the one before it remain, and the live tree never goes.
- Given three Claude Code folders, when the pin installs and its smoke test passes, then only the pin and the one before it remain; a failure leaves them.
- Given a running runner on the deployed SHA, when `celestia start` runs, then launchd is not touched; on another SHA it is restarted once.
- Given a Blueprint part that exists only in the User's checkout, when `celestia start` runs, then it refuses `CF604` with a message that says it is not pushed.
- Given a pane that is dead after `new_window`, when the launch runs, then it retries once; a live pane is not retried.
- Given a crash, when the tick records it, then the pane tail is kept, the DM holds one `notice` item, and the DM was woken.

## Implementation Notes

- A6: `FileRuntimeRepository.install` calls `_prune` after the record; the newest other tree stays, every older one goes. Chosen over an ordered list in `registry/runtime.json` because the design has no schema for that file and mtime already orders the deploys.
- A7: `ClaudeInstallApi.prune(pin)` keeps the pin and the newest other folder; `PrepareClaudeCodeUseCase` calls it after `_prove_pin`, so a failed smoke test keeps every version. The registry holds no Claude Code version, so "skip a version a session reports" is the kept previous folder, not a registry read.
- A8: `control.status` gains `runtime_sha`; the runner computes it from `RUNTIME.parent == home.runtime`; `start` asks `control.status` and reloads the launchd job once on a gap. `cli_app` reads `registry/runtime.json` through `FileRuntimeRepository`.
- A9: `control.start` takes `blueprint_relative_path`; `GitApi.toplevel` (new method) gives the CLI the repo root; the runner re-checks `work/staging/<relative>` after the work clone, since the folder exists only then.
- A10: `LaunchSessionHandler._launch_window` reads `list-windows` once after `new_window`, kills and retries once, then refuses `CF999`; the constant is `LAUNCH_ATTEMPTS = 2`.
- A11: `TmuxApi.pane_tail` reads `capture-pane -p -t <window> -S -20`. The tick writes the tail into the `claude-agents` health problem message and into a `notice` to `delivery-manager`, then wakes it; `_end` reports whether the record was new, so one crash sends one notice.
- `deferred-work.md`: the eight entries these items close are removed.

## Design Notes

`session.ended` and the record catalog have no field for a pane tail, and `inbox.item.summary` is cut to
200 characters. So the tail goes in the `claude-agents` health problem message (uncut) and in the DM
notice summary (cut by `rules.inbox.summary`).

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` — `808 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` — `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 pytest -q` — `2446 passed`.
- `node --test "installer/**/test_*.mjs"` — `36 pass, 0 fail`.

**UAT:** no case was written. This batch is not a Story, so no case owns it: A6 and A9 could run on a
scratch home with a local bare `origin`; A7 needs a real 270 MB npm install, A8 a `launchd` job in the
User's GUI domain, and A10/A11 real tmux panes on `-L celestia`. The existing BLOCKED `TC-1.7-01`,
`TC-1.8-01`, `TC-1.11-02`, `TC-1.17-01` and `TC-1.18-01` cases own the manual runs of the same behaviour.
