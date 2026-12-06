# Verification report — Epic 9 court sweep fixes

Branch `fix/epic-9-court-sweep`. Stated head `aab56742`, stated base `main` `29e88def`.

Read state: head is `6924f915` (one docs commit after `aab56742`); `main` is `c204ce3f`, one commit
after the stated base. `git merge-base main HEAD` is `29e88def`, so the four fix commits sit on the
stated base and `main` only adds the UAT record. The sweep evidence exists only on `main`, not on the
branch. No product file was changed by this verification; the four mutations were reverted.

## Verdict

| Item | Result |
| --- | --- |
| Four gates | PASS, `6746 passed` |
| Fix 1, deploy restarts a Lab Validator | PASS against evidence and test |
| Fix 2, untagged Labs `sleep` placeholder | PASS against evidence and test |
| Fix 3, type then `Enter` after one gate | PASS against evidence and test |
| Fix 4, busy Agent with an old child, no item | PASS for the stated rule and its tests; the sweep recorded an idle DM, not a busy one |
| Mutation per fix | 4 of 4 red |
| Duplicate and young-child guards | PASS, one row per Agent and no row for a young child |

Safe to merge: yes. All four gates pass and the mutation set is clean. Safe to rerun the court: yes,
but a green run will not prove fix 4 covers the sweep's DM, because that DM was idle
(`tests/uat/run/2026-12-05-04/evidence/stall-sessions.json`, `"status": "idle"` at 16:02:57Z) and the
widened `hung-session` rule is gated on `SessionStatus.BUSY`
(`runtime/celestia/shared/domain/rules/health_digest.py:205`).

## 1. Four gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1151 files already formatted`, exit 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`, exit 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `6746 passed in 412.05s`, exit 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0`, exit 0 |

The fix report's counts match. Targeted suites after the reverts: 248 passed.

## 2. Fix against sweep evidence

### Fix 1 — the deploy restarts every live session, Lab Validator included

Evidence: `tests/uat/run/2026-12-05-04/evidence/tc-91302-sessions-before.tsv` lists
`lab-1-validator	18e45ddc-…` beside the five shared Agents. `tc-91302-reload-log.txt` restarts only
the five shared Agents and never names `lab-1-validator`; the reload comes only after the operator
killed that process at 16:27. `tc-91302-sessions-after.tsv` keeps the Validator on the old tree
`49d6103` while the shared Agents reach `d47cb02`; `tc-91302-sessions-final.tsv` shows it on
`d47cb02` only after the kill.

Code: `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:195` now answers
`list(self._registry.sessions())` at `:198`, not a `SHARED_ROLES` filter. A Lab Validator has a
worktree (`shared/domain/rules/session_worktree.py:27` returns `work/<lab>/validator`), so its step
resumes its transcript; a Lab Dev returns `None` and only the reconcile brings it back, as AD-1 says.

Test: `test_should_enqueue_a_runtime_update_step_for_a_lab_validator_when_it_runs_an_older_sha`
asserts the step, `end_reason == runtime-update`, `Relaunch(Role.VALIDATOR, SESSION)` and one
`WakeAgentCommand`. `test_should_reload_when_the_restarted_lab_validator_ended_at_the_old_tree`
covers the reload half.

### Fix 2 — the Labs placeholder is found untagged and killed

Evidence: `evidence/panes-start.txt` holds `Labs %5 sleep` and `evidence/panes-after-lab.txt` holds
`Labs %5 sleep PH= SESS=`, both option fields empty. `evidence/panes-after-dev-end.txt` holds
`Labs %7 sleep SESS=aa918cb5-…`, an ended Agent's kept pane. That is exactly the two shapes the
rule separates.

Code: `runtime/celestia/shared/api/impl/tmux_cli_api.py:178` is
`if placeholder == "1" or (tagged == "0" and command == "sleep"):`. The format at `:38` reads the
placeholder option, a `1/0` flag for the session option, and `pane_current_command`. A tagged pane is
left alone, so the tombstone rule of RD-5 holds. `placeholders()` is read from the tmux server, so
the runner finds the pane from its own process.

Test: `test_should_kill_an_untagged_placeholder_a_runtime_before_the_option_left` builds
`%5 - 0 sleep`, `%6 0 1 claude`, `%7 0 1 claude` from a second `TmuxCliApi` and asserts `("%5",)` and
one `kill-pane`. `test_should_kill_the_placeholder_pane_opened_by_another_instance_when_the_first_…`
pins the tagged `1` shape and the exact format string.

### Fix 3 — the keys rung types, then presses Enter after the same gate

Evidence: `evidence/wake-po-pane-draft.txt` shows the runner's line in the Nahida prompt as a draft
(`❯ [factory-wake id=w-1] New work is waiting. Run \`celestia inbox\`.`), and
`evidence/wake-po-failures.txt` repeats `po: wake w-2 reached no rung`. The operator's `Enter` at
15:55 submitted it (`log.md`).

Code: `runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py:195` keeps one
`may_type_keys` gate, then calls `type_text` at `:212` and `press_enter` at `:213` as two tmux
events. `TmuxApi.send_keys` is deleted from the protocol, the implementation, the fake and the
tests.

Test: `test_should_type_the_line_then_press_enter_as_two_events_when_the_session_had_no_socket_report`
starts with `messaging_socket=None` and asserts one typed line and `enters == 1`.
`test_should_type_the_line_and_press_enter_as_two_events_when_a_wake_is_typed` pins the two tmux
argv lists.

### Fix 4 — a busy Agent whose oldest child outlasts the window

Evidence for the gap: `evidence/dm-pane-stall.txt` shows the DM idle after `Worked for 5s · done
4:02 PM` with the draft `❯ celestia inbox`; `evidence/stall-sessions.json` records
`"status": "idle"` and `"messaging_socket": "/tmp/cc-socks/3275.sock"`. The Validator's 16:04
cross-session message wrote no inbox item, so the old rule had no item to key on. That part of the
cause is supported. The report's phrase "a busy DM on a child shell" is not supported by the
evidence: every recorded DM status is idle, and the registry snapshot is taken at 16:02:57Z, after
the 16:02 ack and before the 16:04 message.

Code: `runtime/celestia/shared/domain/rules/health_digest.py:210` adds the second shape only when
`not items`; `:211` skips a missing child, a missing age, or `age < minutes * 60`; `:213` writes one
`hung-session` row with the child command and age. The digest reads the age through
`ProcessApi.age_seconds` (`shared/api/impl/posix_process_api.py:98`), and a failed `ps` answers
`None`, which proves nothing.

Test: the rule test
`test_should_report_a_busy_agent_with_no_unacked_item_when_its_oldest_child_outlasts_the_window`
asserts one row for a 6-minute child at a 5-minute window; the use-case test
`test_should_name_a_busy_agent_with_no_unacked_item_when_its_child_outlasts_the_window` asserts the
row, the `health` inbox item, exactly one `WakeAgentCommand`, and `(terminated, killed) == ([], [])`.

## 3. Mutations

Each fix was removed, the named test run, then the file restored with `git checkout HEAD --`.

| Removed | Export | Failure |
| --- | --- | --- |
| `_sessions` reverted to the `SHARED_ROLES` filter | `git checkout 29e88def -- runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py` | `AttributeError: 'NoneType' object has no attribute 'sessions'` at `test_restart_on_signal_usecase.py:446`; 1 failed, 23 deselected |
| untagged `sleep` branch removed from `placeholders()` | one-line edit at `tmux_cli_api.py:178` | `AssertionError: assert () == ('%5',)` at `test_tmux_cli_api.py:219`; 1 failed, 54 deselected |
| `press_enter` removed from `_type_keys` | one-line delete at `wake_agent_handler.py:213` | `AssertionError: assert 0 == 1` (`tmux.enters`) at `test_wake_agent_handler.py:271`; 1 failed, 1 passed, 91 deselected |
| no-item branch removed from `hung_sessions` | condition forced to `if child is None or True:` | rule test failed (no row); use-case test failed `ValueError: not enough values to unpack (expected 1, got 0)` at `test_run_health_digest_usecase.py:958`; 2 failed, 91 deselected |

After the reverts, `git diff HEAD` is empty for the product tree and the 248 targeted tests pass.

## 4. Duplicate and young-child check

- **No duplicate.** A session takes exactly one branch: `if not items:` writes the child-age row and
  `continue`s at `health_digest.py:221`; a session with items falls through to the existing row at
  `:229`. `RunHealthDigestUseCase` then applies `dedupe` at
  `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:119`, keyed by
  `(check, subject)`, so an Agent has at most one `hung-session` row per digest. A busy Agent with
  items and an old child gets the item row only, not two rows.
- **No young-child row.** `health_digest.py:211` skips `age_seconds < minutes * 60`; the rule test
  `test_should_report_nothing_when_the_busy_agents_oldest_child_is_younger_than_the_window` uses a
  3-minute child at a 5-minute window and asserts `found == ()`. A child with no readable age is
  also skipped (`age_seconds is None`).

## 5. Findings

1. **Defect 4 does not match the recorded DM shape.** The sweep's DM was idle, not busy
   (`evidence/stall-sessions.json`, `stall-sessions` entry, `"status": "idle"`; `dm-pane-stall.txt`,
   `Worked for 5s · done 4:02 PM`). The widened rule at `health_digest.py:205` starts with
   `if session.status is not SessionStatus.BUSY: continue`, so it cannot name that DM. The evidence
   better supports defect 3 as the DM cause: the pane held a typed wake line that no `Enter`
   submitted. Fix 3 addresses that. Fix 4 is a valid backstop for a busy variant, not a fix for the
   observed wedge.
2. **Design text is inconsistent.** `designs/01-project-structure/modules.md:125` gained "with or
   without unacked inbox items", but
   `designs/01-project-structure/configuration.md:98` still says "A `busy` Agent with unacked inbox
   items whose transcript has not grown …". One of the two needs the same sentence.
3. **Split type/`Enter` has a small retry gap.** If `type_text` succeeds and `press_enter` raises,
   the line stays as a draft; `may_type_keys` then refuses the next tick because the pane shows a
   draft (`wake_agent_handler.py:195`). The old single call could not split that way. The window is
   narrow (same pane, same server) and the gate is by design, so this is a residual risk, not a
   gate failure.
4. **Stated head/base differ from read state.** Head is `6924f915`, not `aab56742`; `main` is
   `c204ce3f`, not `29e88def`. The four fix commits and the stated merge base are present, so the
   difference is a docs and UAT-record commit only.

## Limits

- No UAT run was made and the VM was not started. Evidence was read from `main` at
  `tests/uat/run/2026-12-05-04/`; it is not on the branch.
- No live court was driven, so the claim that a restarted Lab Validator actually reloads the runner
  rests on the two unit tests and the code path, not on a process observation.
