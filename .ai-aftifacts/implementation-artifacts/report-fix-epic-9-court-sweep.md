# Fix report — Epic 9 court sweep

Branch `fix/epic-9-court-sweep`, from `main` at `29e88def`. Source run:
`tests/uat/run/2026-12-05-04/`. No `epics.md` or UAT run file changed. Design changes are the
`hung-session` row, the direct-message item row and the `configuration.md` alignment the leader
approved for defect 4.

| Defect | Commit |
| --- | --- |
| 1. Open Lab blocks the runner reload | `1ad544fc` |
| 2. Placeholder never killed | `65d96c0e` |
| 3. PO wake never lands | `65d96c0e` |
| 4. DM wedge (busy child row) | `aab56742` |
| 4. DM wedge (direct-message item) | `046f098e` |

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

**Cause (verified in source).** A cross-session `SendMessage` wrote only the `dm-*` Channel record at
`runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py:69`. It wrote no inbox item
and sent no `WakeAgentCommand`. The sweep DM was **idle** (`evidence/stall-sessions.json`), so the
wake path had nothing to ring and the health digest had no item to key a row on. The design already has
the `inbox.item` kind `message`; the direct-message path never used it.

**Fix 1 — the recipient item and its wake (`046f098e`).** `RecordSentMessageUseCase` now also writes
the receiver's inbox `message` item: `ref` is the channel message id, the summary names the sender and
a short line, and the request id is derived from the message id, so a repeat writes no second item and
rings nobody again. It then sends the same `WakeAgentCommand` as any inbox item, so an idle receiver
starts and `RewakeInboxesUseCase` can ring it later. A Channel post keeps `PostToChannelUseCase` and its
own items.

**Fix 2 — the busy child row (`aab56742`, kept).** The existing `hung-session` check also covers a
`busy` Agent whose oldest child command has run longer than `busy_no_progress_min`, with or without
unacked items. The row names the Agent, the child command and its age, reaches the same digest item and
DM wake, and kills nothing. `ProcessApi.age_seconds` answers the child age; an unreadable age proves
nothing.

**Tests.** `test_should_write_one_message_item_and_wake_the_dm_when_a_direct_message_arrives` and
`test_should_write_no_second_item_or_wake_when_the_same_message_is_reported_again` in
`runtime/celestia/modules/observing/usecases/test_record_sent_message_usecase.py`; the controller test
also asserts the item beside the channel record. The busy shape keeps
`test_should_report_a_busy_agent_with_no_unacked_item_when_its_oldest_child_outlasts_the_window`,
`test_should_report_nothing_when_the_busy_agents_oldest_child_is_younger_than_the_window` and the digest
pass test.

Red before fix 1 (no item written):

```text
ValueError: not enough values to unpack (expected 1, got 0)
runtime/celestia/modules/observing/usecases/test_record_sent_message_usecase.py:113
```

Red before fix 2 (no busy row):

```text
ValueError: not enough values to unpack (expected 1, got 0)
runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py:960
```

**Docs.** `modules.md` names the direct-message item and the widened `hung-session` row;
`configuration.md:98` now matches that busy rule. Both are noted in the Story 9.5 spec's deferred list.

## Verification

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1151 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | 6748 passed |
| 4 | `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

Targeted suites after the fixes: 203 passed; the health, digest and process suites: 109 passed; the
observing and runner-app suites: 170 passed. No UAT run was made; this branch changes no UAT file and
the VM was not started.
