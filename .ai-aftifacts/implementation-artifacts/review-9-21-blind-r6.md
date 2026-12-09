# Story 9.21 blind hunter review, round 6 (final)

Range: `ff028f84...5a1f1379` on `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal`, base
`37b5ebaf`. Read at `5a1f1379` in an own copy at `$TMPDIR/celestia-review-blind-9-21-r6/repo`
(`git archive`, not the working tree). Lens: is the clear-as-start design right in every shape? An old
finding is repeated only where its fix is wrong.

Method: read the round-6 code diff (`0b55a1c1`), the report `## Round 6`, the spec (decision 1, AC 5
row, AC 5 test row), the ACs (`epics.md:2735-2736`), `obligations.md:26`, and every consumer of
`session.started`. Probes ran in the copy, never in the tree. Product tests in the copy: `4899 passed`
over the sessions, clocks, control, metering, reading, delivery, rule and file-repository folders.
Two mutants were applied to the copy and restored (`shasum` matches `5a1f1379`). No VM, no
`tests/uat/`, no planning edit, no product edit, nothing left running.

Only product change in the range: the clear record (`register_session_start_usecase.py`, `runner_app.py`)
and the record-only plan anchor (`obligations.py`, `sweep_obligations_usecase.py`). The rest is tests
and docs.

## Verdict

**PASS.** 0 high, 0 medium, 5 low.

The two failures of round 5 are fixed in every shape I could construct. A `/clear` now writes a
`session.started` for the new id at the clear, and the plan window is the oldest start of the newest PO
session id. A same-turn push after the clear settles the row, a Stop no longer moves the window, a
restart of the same id keeps it, and a second clear opens a new one.

## Findings

### L1 (low) — `home` is an optional dependency with a wrong fallback

Location: `runtime/celestia/modules/sessions/usecases/register_session_start_usecase.py:50` and `:103`

```python
        home: FactoryHome | None = None,
...
        config = self._home.claude_config if self._home is not None else Path.home() / ".claude"
```

`FactoryHome.claude_config` is `<home>/claude` (`factory_home.py:162-165`), not the User's
`~/.claude`. The only composition root passes `home` (`runner_app.py:642`), so the fallback is dead
code that becomes a wrong `transcript` in a `session.started` record if a caller ever forgets the
argument. Input: a second composition root builds the use case without `home`. Failure: the record
names a transcript no reader can find; `cost_inputs` counts a session whose file is absent.

Fix: make `home: FactoryHome` a required constructor argument and delete the `Path.home()` branch.
One caller passes it; no test constructs without it after round 6.

### L2 (low) — two docstrings say a clear keeps the session id, which it does not

Locations: `runtime/celestia/shared/domain/rules/obligations.py:485-486` (`open_obligations`) and
`:484-489` (`_plan_rows`)

```python
    The window opens at the oldest `session.started` of the PO's newest session id: a resume, a restart or
    a `/clear` (which writes a start for the new id) keeps that id and the window, while a new PO session
    opens a new one.
```

A resume and a restart keep the id; a `/clear` **changes** it (`register_session_start_usecase.py:66-78`
rebinds `session_id=request.session_id`). The spec decision 1 states the split correctly. A future
reader who trusts the docstring will mis-model the window.

Fix: "a resume or a restart keeps that id and the window; a `/clear` opens a new id and the window opens
at the start its report writes".

### L3 (low) — the record catalog no longer describes when a clear writes `session.started`

Location: `.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/_catalog.json:303`

```json
    "when": "A Claude Code session started or was resumed by the runner (D11).",
```

A `/clear` is neither: the User starts the new session, and the runner records it. The `writer` is still
`runner`, so the catalog is not wrong about the writer, but its `when` is now incomplete.

Fix: extend `when` to name the clear (a `/clear` starts a new session id in the same process and the
runner records its start), then re-run `tools/render_records.py`. This is a planning-artifact edit, so
propose it with `bmad-correct-course`; no code depends on it.

### L4 (low) — a clear after a pre-clear Plan push reopens the row while the Plan PR waits

Locations: `runtime/celestia/shared/domain/rules/obligations.py:502-506`

```python
    newest_at = max(moment for moment, _ in starts)
    current = next(record for moment, record in reversed(starts) if moment == newest_at).fields["session_id"]
    window = [(moment, record) for moment, record in starts if record.fields["session_id"] == current]
    opened_at, opened = min(window, key=lambda pair: pair[0])
    if _plan_settled(records_by_log, opened_at):
```

Input: the PO pushes `plan/<unit>` at `T0`, the Plan PR is still open at `T0+5`, and the User runs
`/clear` at `T0+5`. `plan_present` is false until the PR merges. Failure: the window opens at `T0+5`,
the `T0` push is before `opened_at`, and at `T0+20` the sweep rings the PO and writes
`obligation.overdue rering` for a plan it pushed in the same Factory run. This is the approved "safe
side" of decision 1 (a restart or clear re-opens the window), and it was the round-5 case 1 shape, so it
is not a regression; it is recorded here because the design row says "since the Factory start" and a
clear is not a Factory start.

Fix, if the User agrees it is noise: settle the row on a plan push since the **oldest start of the
current PO session chain**, or record the pre-clear id on the clear record and let `_plan_settled` see
it. Otherwise correct `obligations.md:26` to say "since the current session start" and keep the code.
No code change is required to pass this round.

### L5 (low) — no product test pins that a restart resumes the clear's id

Locations: `runtime/celestia/modules/control/usecases/start_factory_usecase.py:531-564`
(`_last_session_id`) and `runtime/celestia/shared/domain/rules/test_obligations.py:663`
(`test_should_keep_the_clear_window_when_a_stop_and_start_reports_the_same_session`)

```python
    def _last_session_id(self, agent_id: str) -> str:
        """The newest session id this Agent's own log holds, or `""` when it holds none or is damaged.
```

The rule test seeds the resume of `sid-b` by construction. The path that matters after a real
`control.stop` is `_last_session_id`, which picks the newest `session.started` id; if it regressed to the
pre-clear id, the restart would write a start for the old id and the plan window would jump to the
resume. My probe `test_probe_a_restart_reads_the_clear_id_as_the_newest_start` passes, but no product
test drives it.

Fix: add one `start_factory` test that seeds `sid-a` (old) and a clear start for `sid-b`, then asserts
`_last_session_id("po") == "sid-b"`. The same test would fail if the clear record is dropped.

## Hunted cases

| # | Input | Result | Probe |
| --- | --- | --- | --- |
| 1 | `/clear`, then a push in the same turn, then a Stop | handled: the push is at or after the clear record, so the row settles; the Stop writes only `last_stop_at`, which the rule no longer reads | rule probe `…a_clear_then_a_push_in_the_same_turn_settles`; `test_should_settle_the_plan_row_when_a_push_comes_after_the_clear` |
| 2 | `/clear`, then a stop/start that resumes the same id | handled: the newest id is still `sid-b`; `min` keeps the clear | rule probe `…a_restart_after_the_clear_keeps_the_clear_window`; `test_should_keep_the_clear_window_when_a_stop_and_start_reports_the_same_session` |
| 3 | two clears in a row | handled: the second clear's record is the newest id and the window | rule probe `…two_clears_open_at_the_second_clear`; r5 probe |
| 4 | a clear on a session with no logged start | handled: the clear record is the only start, so the row opens at the clear and no earlier push settles it | rule probe `…a_clear_on_a_session_with_no_logged_start_opens_at_the_clear` |
| 5 | a clear while the `plan:` row is open (rung to the cap, health raised) | handled: `overdue_actions` drops actions before `opened_at`, so the new window starts at ring 1, not health or escalation; `_maintain_health` removes the old problem | rule probe `…a_clear_while_the_row_is_open_restarts_the_ring_count` |
| 6 | the registry id after a `control.stop` + start | handled: `_last_session_id` reads the clear start and resumes the cleared id | use-case probe `…a_restart_reads_the_clear_id_as_the_newest_start`; **L5** for the missing product test |
| 7 | two `session.started` records for one id (clear + resume) | handled: different request ids, one per write; `_plan_rows` keeps the oldest, `cost_inputs`/`read_session_log` keep the newest per id | rule probe `…a_duplicate_start_for_the_clear_id_keeps_the_window`; repo index dedupes a same-key replay |
| 8 | a `/clear` hook delivered twice | handled: the retry binds the caller to the cleared id, takes the `_save` branch, and writes no second record; a same-key replay with the same fields returns the first record | use-case probe `…the_clear_hook_replay_writes_one_record` |
| 9 | a clear with `profile=None` | no record, registry still rebinds: the window falls back to the old id, so a pre-clear push settles it and a silent plan can pass. Only an older home or a hand-edited registry reaches it | use-case probe `…a_clear_with_no_profile_writes_no_record` (documents, not a finding) |
| 10 | a clear after a pre-clear Plan push, PR open | **L4**: the row reopens at the clear and rings in the same Factory run | rule probe `…a_clear_after_a_plan_push_reopens_the_row_while_the_plan_waits` |
| 11 | a non-PO sessions log with the newest start | handled: the path filter keeps the PO log only | rule probe `…an_agent_start_record_cannot_anchor_the_plan_row` |
| 12 | no registry PO (fresh start, or a PO that just ended) | r5 L3 stays: the newest start, dead or not, anchors the row. The round-6 change neither fixes nor worsens it; its r5 fix (skip an id whose last record is `session.ended`) is unchanged and is not re-raised | rule probe `…no_registry_po_still_anchors_on_the_dead_prior_session` |

Extra checked: the record is written under `agent_dir(bound.agent_id)` (`agents/po/sessions.jsonl` or
the Lab folder), the same path `record_source("sessions", agent_id=…)` and `record_globs("sessions")`
read. The record passes `P_SESSION_STARTED` through the real `JsonlRecordRepository` +
`JsonschemaValidator` (`fields`, `time` at millisecond precision, transcript ending in the new id).
The record's `request_id` is `runner:session:<new>:clear`, so a later launch (`:start`, `:resume:<marker>`)
does not collide with it. A Dev clear copies `story_id`, so `_attempt` names the cleared session, which
is the live one after the clear. The runner runs every command and tick on one worker thread
(`runner_app.py:435-437`), so the registry save and the record append cannot interleave with a sweep.

## Evidence

Probe files in the copy:

- `shared/domain/rules/test_probe_blind_9_21_r6.py` → 9 passed.
- `modules/sessions/usecases/test_probe_blind_9_21_r6.py` → 4 passed.

Product tests in the copy: `pytest -q` over `modules/sessions modules/clocks modules/control
modules/metering modules/reading modules/delivery shared/domain/rules shared/files/repositories` →
`4899 passed in 329.53s`. The changed files alone (`test_obligations.py`,
`test_sweep_obligations_usecase.py`, `test_register_session_start_usecase.py`) → `109 passed`.
`ruff format --check` and `ruff check` on the changed files → clean.

Mutations, applied to the copy, tested, restored (`shasum` matches `5a1f1379` for both files):

| Mutant | Test | Result |
| --- | --- | --- |
| drop the `_record_clear` call | `test_register_session_start_usecase.py` | KILLED (`1 failed`, the clear-write test) |
| anchor on the oldest start overall | `test_obligations.py` + `test_sweep_obligations_usecase.py` | KILLED (`10 failed`, including the clear, stop/start and newest-id tests) |

Not rerun: the full `7279 passed` claim of the report, and UAT `TC-9.21-01` (no VM).
