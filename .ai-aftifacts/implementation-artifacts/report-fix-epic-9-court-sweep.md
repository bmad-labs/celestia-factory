# Fix report — Epic 9 court sweep

Branch `fix/epic-9-court-sweep`, from `main` at `29e88def`. Source run:
`tests/uat/run/2026-12-05-04/`. No `epics.md` or UAT run file changed. The only design change is the
one-sentence `hung-session` row the leader approved for defect 4.

| Defect | Commit |
| --- | --- |
| 1. Open Lab blocks the runner reload | `1ad544fc` |
| 2. Placeholder never killed | `65d96c0e` |
| 3. PO wake never lands | `65d96c0e` |
| 4. DM wedge | `aab56742` |

## Defect 1 — an open Lab blocks the runner reload

**Cause.** `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:195` kept only
`SHARED_ROLES`:

```python
return [entry for entry in self._registry.sessions() if entry.role in SHARED_ROLES]
```

A Lab App Validator runs `Role.VALIDATOR`, so the deploy wrote no restart step for it. It stayed on the
old tree, and `runtime/celestia/modules/control/usecases/restart_runner_usecase.py:97` correctly
refused to reload while any live session held the old tree. The spine says every session restarts at a
deploy (AD-1), shared and Lab.

**Fix.** `_sessions` returns every registered entry. A Lab Dev has no resume worktree, so its step
ends the session and the reconcile dispatches a new one, as AD-1 already says.

**Test.** `test_should_enqueue_a_runtime_update_step_for_a_lab_validator_when_it_runs_an_older_sha`
in `runtime/celestia/modules/sessions/usecases/test_restart_on_signal_usecase.py`, and
`test_should_reload_when_the_restarted_lab_validator_ended_at_the_old_tree` in
`runtime/celestia/modules/control/usecases/test_restart_runner_usecase.py`.

Red before (`29e88def`):

```text
AttributeError: 'NoneType' object has no attribute 'sessions'
runtime/celestia/modules/sessions/usecases/test_restart_on_signal_usecase.py:446
```

## Defect 2 — the Labs placeholder is never killed

**Cause.** The placeholder in the run came from the first `celestia start`, which ran the earlier tree
`a00a65`. That runtime created the pane with no option. The second start ran the new tree, but
`runtime/celestia/shared/transports/cli/iterm_view.py:84` returns on the already-attached view before
`open_placeholder` at `:92`, so the new CLI never tagged the pane. The runner's find at
`runtime/celestia/shared/api/impl/tmux_cli_api.py:160` read only panes whose
`@celestia-placeholder` was `1`, so it answered `()` and the first Lab Agent split beside `%5 sleep`.

**Fix.** `PLACEHOLDER_FORMAT` now names the placeholder option, the session option and
`pane_current_command`. A pane is a placeholder when the option is `1`, or when it carries no session
option and runs `sleep` (the pane an older CLI left). An ended Agent's kept pane also runs `sleep` but
carries its session option, so it is not killed. This keeps the tombstone rule of RD-5.

**Test.** `test_should_kill_an_untagged_placeholder_a_runtime_before_the_option_left` in
`runtime/celestia/shared/api/impl/test_tmux_cli_api.py` uses two `TmuxCliApi` instances and a
live-shaped pane list (`%5 - 0 sleep`, Lab Agent panes tagged).

Red before:

```text
AssertionError: assert () == ('%5',)
Right contains one more item: '%5'
runtime/celestia/shared/api/impl/test_tmux_cli_api.py:210
```

## Defect 3 — the PO wake never lands

**Cause.** `runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py:195` called
`tmux.send_keys`, which put the literal line and `Enter` in one tmux invocation:

```python
options = ["-t", window_id, "-l", text, ";", "send-keys", "-t", window_id, "Enter"]
```

Claude Code keeps that combined input as a draft, so the doorbell line was typed and never submitted.
The design's row is two events: `send-keys -l '<line>'` then `send-keys Enter`
(`04-egress-api/tmux.md:16`). The `Enter` the User pressed later proved the line was in the prompt.

**Fix.** `_type_keys` runs the same gate, then `type_text` and `press_enter` as two calls. The unused
`TmuxApi.send_keys` method is deleted from the protocol, the implementation, the fake and its tests.

**Test.**
`test_should_type_the_line_then_press_enter_as_two_events_when_the_session_had_no_socket_report` in
`runtime/celestia/modules/sessions/commands/handlers/test_wake_agent_handler.py` starts a session with
`messaging_socket=None`. `test_should_type_the_line_and_press_enter_as_two_events_when_a_wake_is_typed`
in `runtime/celestia/shared/api/impl/test_tmux_cli_api.py` pins the two tmux commands.

Red before:

```text
AssertionError: assert [] == [('@7', '[factory-wake id=w-1] New work is waiting. Run `celestia inbox`. Do not reply to this message.')]
runtime/celestia/modules/sessions/commands/handlers/test_wake_agent_handler.py:270
```

## Defect 4 — the DM wedge

**Cause (verified in source).** A cross-session `SendMessage` writes only the `dm-*` Channel record
(`runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py:69`). It writes no inbox
item and sends no `WakeAgentCommand`; the design says this on purpose
(`designs/03-ingress-api/rpc/hook.message-sent.md:6`). The health digest's `hung-session` row at
`runtime/celestia/shared/domain/rules/health_digest.py` required an **unacked inbox item**:

```python
items = unacked_by_agent.get(session.agent_id, ())
if not items:
    continue
```

The DM acked its `build-result` item at 16:02. The Validator's message at 16:04 was not an item, so a
busy DM on a child shell had nothing to key the row on. `RewakeInboxesUseCase` also had nothing to ring.
The wake-path return for a busy Agent (`wake_agent_handler.py:101`) is correct by design.

**Fix (leader decision).** The existing `hung-session` check now also covers a `busy` Agent whose
oldest child command has run longer than `busy_no_progress_min`, with or without unacked items. The row
names the Agent, the child command and its age, reaches the same digest item and DM wake, and kills
nothing. The digest pass reads the child's age through the new `ProcessApi.age_seconds`; a child with
no readable age proves nothing.

**Test.** `test_should_report_a_busy_agent_with_no_unacked_item_when_its_oldest_child_outlasts_the_window`
and `test_should_report_nothing_when_the_busy_agents_oldest_child_is_younger_than_the_window` in
`runtime/celestia/shared/domain/rules/test_health_digest.py`;
`test_should_name_a_busy_agent_with_no_unacked_item_when_its_child_outlasts_the_window` in
`runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py` proves the row, the DM item
and the wake; `test_should_answer_the_elapsed_seconds_when_ps_prints_the_age` in
`runtime/celestia/shared/api/impl/test_posix_process_api.py`.

Red before:

```text
ValueError: not enough values to unpack (expected 1, got 0)
runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py:960
```

The widened use is a one-sentence row in `designs/01-project-structure/modules.md` (Clocks module) and
is noted in the Story 9.5 spec's deferred list.

## Verification

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1151 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | 6746 passed |
| 4 | `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

Targeted suites after the fixes: 203 passed; the health, digest and process suites: 109 passed. No UAT
run was made; this branch changes no UAT file and the VM was not started.
