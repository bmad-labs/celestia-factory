# Review — Verification Gap Finder, Round 2, Story 9.9

Lens: verification gaps only. Object: `git diff 87459f9c..a095c5ed` on
`feat/9-9-small-failures-speak-once` (context `af9112dc..a095c5ed`). No source file edited.

Counts: **0 high, 2 medium, 2 low** = 4 open findings. Two more gaps found in the reviewed diff are
already closed by uncommitted changes in the working tree and are listed, not filed.

## Method

A copy of the tree at `a095c5ed` ran each new test with its fix reverted or replaced by a plausible
wrong implementation. Bytecode was disabled and `__pycache__` cleared per run (a stale `.pyc` gave one
false pass during the first pass; that result was discarded and re-run). The reviewed test files match
`a095c5ed` exactly (`git show … | diff` per file). The 24 new cases were counted from the collection:
the eight touched test files hold 438 cases at `87459f9c` and 462 at `a095c5ed`.

## Findings

### M1 — the `term_at is None` guard in `_ended_steps` is untested, and its removal crashes `control.status`

- **Severity:** medium.
- **Changed surface:** `runtime/celestia/modules/control/usecases/get_status_usecase.py:147` —
  `        if step.phase is ShutdownPhase.DONE and step.term_at is not None`
- **Impacted consumer:** `celestia status` and the `control.status` poll inside `celestia stop`
  (`runner_commands.py:318`); the record state is produced by
  `runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:80` —
  `                shutdown = shutdown.with_session(replace(step, phase=ShutdownPhase.DONE))` —
  which marks a step `DONE` with no `term_at` when the session's registry entry is already gone.
- **Existing test evidence:** no test builds a `DONE` step without `term_at`. Removing the guard left
  `runtime/celestia/modules/control/usecases/test_get_status_usecase.py` green (21 passed).
- **Missing verification:** `_ended_steps` with a `DONE` step whose `term_at` is `None`.
- **Demonstration:** with the guard removed, such a step reaches `_date(None)` at
  `get_status_usecase.py:145`; a direct call raises `AttributeError 'NoneType' object has no attribute
  'astimezone'`. `control.status` then fails, the stop poll counts it as a slow poll, and
  `_wait_until_stopped` never sees `stopped` — the stop waits out its limit and boots nothing out.
- **Disposition:** `patch` — one case in `test_get_status_usecase.py`: a finished stop whose only step
  is `SessionShutdown("po", ShutdownPhase.DONE, NOW, end_reason="stop")`; assert
  `to_data()["ended"] == []` and no raise.

### M2 — the `_display_names` failure guard is untested; its removal breaks every `control.status`

- **Severity:** medium.
- **Changed surface:** `runtime/celestia/modules/control/usecases/get_status_usecase.py:93-101` —
  `        try:` … `        except (FactoryError, OSError, ValueError) as error:` …
  `            return {}`
- **Impacted consumer:** every `control.status` (`get_status_usecase.py:66` calls
  `self._display_names()` unconditionally, even with no ended step); `celestia stop` polls it.
- **Existing test evidence:** `FakeConfig` already takes `error=`
  (`modules/control/usecases/fakes.py:57`) but no `GetStatusUseCase` test uses it with an error.
  Deleting the `try/except` left all 21 `test_get_status_usecase.py` cases green.
- **Missing verification:** a failing config load, or a failing `labs.jsonl` read, during a status.
- **Demonstration:** a corrupt `factory.toml` (or an unreadable `labs.jsonl`) raises inside
  `_display_names`; with the guard gone the whole status call fails, so `celestia status` cannot say
  what state the Factory is in and the stop poll never reaches `stopped`.
- **Disposition:** `patch` — build `GetStatusUseCase` with `FakeConfig(error=FactoryError(
  ErrorCode.CONFIG_INVALID))` and a finished stop naming one ended Agent; assert `state == "stopped"`
  and the `ended` entry still carries the fixed id. (`_target` wraps its argument in a working
  `FakeConfig`, so this case needs the use case built directly.)

### L1 — UAT scenario 2's "shutdown record names the same Agent and reason" has no assertion

- **Severity:** low.
- **Changed surface:** `tests/uat/testcases/TC-9.9-01-small-failures-speak-once.md:119-125` —
  `            jq -r '.sessions[] | [.agent_id, .end_reason, (.final_save_at != null)] | @tsv' \` and
  `cat "$RUN_DIR/evidence/tc-9901-s2-record.tsv"`
- **Impacted consumer:** the case's observation for AC 9.9-3.
- **Existing test evidence:** the block only writes and prints the TSV; nothing compares it with
  `tc-9901-s2-lines.txt`. The unit tests pin `ended`, so the product behaviour is covered; the UAT
  sentence it claims to prove is not.
- **Missing verification:** the record's Agent ids and reasons equal the printed ended lines.
- **Demonstration:** a stop that prints a line for an Agent whose step is absent from `stop.json` (or a
  reason that differs) passes the case as written; the tester has no check to read.
- **Disposition:** `patch` — after the TSV, assert every row with `term_at` set appears in the printed
  lines and each `end_reason` appears in a line, or remove the "And" claim.

### L2 — round-1 F10's coarse dedupe still passes: "any draft-cleared record exists → return"

- **Severity:** low.
- **Changed surface:** `runtime/celestia/modules/control/usecases/set_hold_usecase.py:140` —
  `        if saved.id != record.id:` (the only dedupe).
- **Impacted consumer:** a second `hold --clear-draft` on a later second or day.
- **Existing test evidence:** `test_should_write_one_record_when_the_same_clear_is_asked_twice`
  (`test_set_hold_usecase.py:280-294`) runs both calls at the same frozen `NOW`. An implementation that
  returns early whenever the Agent already has any `hold.draft-cleared` record passes all 19 set-hold
  cases (verified by inserting that early return).
- **Missing verification:** two clears at different times with different text.
- **Demonstration:** the second destructive draft is left in the pane with no record and no key —
  the exact hazard AC 9.9-4 exists to stop — and no test fails.
- **Disposition:** `patch` — the round-1 F10 case: clear at `NOW` and at `NOW + timedelta(days=1)`
  with different prompt text; assert two records, each holding its own text, and two key presses.

## Closed in the uncommitted working tree (checked, not filed)

These were gaps in `a095c5ed`; the working tree already changes each one, so triage need not re-fix
them. They are outside the reviewed commit.

- Board notice key: `since = self._now()` instead of the health problem's `since` passed all 28 board
  cases at `a095c5ed` (the "next sync" case used a frozen clock), which would write one item per sync,
  the AC2 violation. The working tree's test advances the clock one minute.
- UAT scenario 2 grep: `'was ended \([a-z-]+\);'` matches nothing the shipped printer writes
  (`Nahida was ended (stop) at 2026-11-02T09:00:00Z.`); `test -s` fails on correct output. The working
  tree uses `'was ended \([a-z-]+\)( at [^ ]+)?\.'`.
- UAT label: `BLOCKED` with `Control NONE` named "a live court" as the missing harness while
  `TC-9.7-01` calls the same court drivable. The working tree relabels it `NOT RUN` / `Control PARTIAL`.
- `jq -r '.[].key'` on `registry/health.json` reads an object as an array; the working tree uses
  `.problems[].key`.

## Answers to the six questions

| Question | Answer | Evidence |
| --- | --- | --- |
| Do the 24 new tests fail when their fix is reverted? | Yes, every one. Reverting `prompt_draft.py` fails 5/5; the old `set_hold_usecase.py` fails 5; the `hold` check fails the `CF101` case; the old board regex fails the non-project 404 row; a hardcoded project number fails the project-7 case; the old printer fails its case; the old `ended` item shape fails the schema case; the five-Agent case fails without display names; the mode filter fails both restart/session cases; a count-based `is_new` fails the new rule case; dropping the `is_new` filter fails the AC1 case; keys-before-record fails 2 cases. | revert/mutation runs in the `a095c5ed` copy |
| Does clear-draft fail if the record moves after the keys? | Yes. Moving `press_key`/`clear_line` above the append fails `test_should_send_no_key_when_the_record_cannot_be_written` and the same-second case. | two failures, `test_set_hold_usecase.py` |
| Does the AC1 test fail on a count-based `is_new`? | The pure test does (`test_should_mark_a_new_story_when_the_plan_count_does_not_change` fails); the integration "no row" test still passes under a count rule, so the rule test is the one that pins it. | `test_plan_change.py` run |
| Does the `ended` schema test validate the real answer? | For shape, yes: the old `{name, reason, final_save}` item fails it. Not for presence: `ended` is optional, so dropping the key from `to_data()` still passes it. Presence is pinned by the data assertions in three other cases. | `presenter` mutations |
| Does the board regex table cover a non-ProjectV2 404? | Yes at `a095c5ed`: `("gh project: HTTP 404: Not Found", False)`, and the old regex fails exactly that row. | `test_board.py` run |
| Is the record count 6663 and the UAT label honest? | 6663 is true: 6663 collected at the reviewed state and the full suite ran **6663 passed, 0 failed (378.86 s)**; the delta from 6639 is the 24 new cases. The label is not: it says `BLOCKED`/`Control NONE` for a court the same VM harness can start (see closed list). | `pytest --collect-only`, full run, `TC-9.7-01` |

## Checks run

- All 462 cases of the eight touched test files pass at `a095c5ed`; full suite 6663 passed.
- Every new case re-run under its reverted fix or a wrong implementation (table above).
- The `a095c5ed` test and source files diffed against the experiment copy before use.
- Working-tree (`git diff`) runtime and UAT changes read to check which findings are already closed.
