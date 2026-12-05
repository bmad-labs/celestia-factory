# Round 2 — Edge Cases Hunter — Story 9.1

- Lens: Edge Cases Hunter only. No other lens applied.
- Object: `git diff 5b0b1067..aae3160b` on `feat/9-1-stop-notice-session`; context `git diff 592cef8b..aae3160b`.
- Model: deepseek-v4.1-flash, effort high. Session `review-edge-cases-hunter-r2-s9-1`. No source edit made.
- Round 1 read: `review-blind-hunter-r1`, `review-edge-cases-hunter-r1`, `review-verification-gap-finder-r1`.
  No fixed row is re-reported; every row below is a path the round-1 fix did not close, or a new path.

Verdict: 8 findings — 3 medium, 5 low. Highest: a Lab refusal or a lock-probe error still aborts the
whole start after the court is up, so the later Lab and `_hold_awake` are lost. The round-1 fix added a
message; it did not add the continue that round 1 asked for.

## Findings

### F1 — MEDIUM — a torn `labs.jsonl` line still launches Labs, and can relaunch a destroyed Lab

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:346-354`

```python
        if torn:
            message = (
                f"{LABS_LOG} holds a line that does not read, so no open Lab it names was checked. "
```

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:364`

```python
        for lab in live_labs(records):
```

**Scenario.** `_labs_has_torn_line` answers True, the start adds health problem `labs`, then falls
through and launches every Lab `records()` could read. A crash mid-append of `lab.destroyed` leaves that
line torn. `JsonlRecordRepository._read_records` skips it
(`jsonl_record_repository.py:225-227`), so `live_labs` reads the Lab as open. Measured with the shipped
store: a valid `lab.created` plus a torn `lab.destroyed` reads as `["lab.created"]` and
`live_labs() == ("lab-1",)`. The start then relaunches a Validator for a Lab the User destroyed, and its
answer says "no open Lab it names was checked", which is false. The Story spec says the same: a torn
line "still answers with the shared Agents running", i.e. the Lab work is skipped.

**Smallest fix.** `return` after `self._health.add(...)` in the `torn` branch, so the answer matches its
own message and the spec. A Lab list read from a file known to be incomplete is never launched from.

**Real** (the torn line is the crash this code is meant to survive).

### F2 — MEDIUM — a per-Lab refusal or lock-probe error aborts the start after the court is up

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:367-369`

```python
            if session is not None and (
                session.session_id in live or self._lock_held(agent_id, session.session_id)
            ):
```

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:391-396`

```python
            except FactoryError as error:
                if not running:
                    raise
                raise FactoryError(
                    error.error_code, f"{error.message}. Agents running: {', '.join(running)}"
                ) from None
```

**Scenario A.** A registry entry for `lab-1-validator` exists and its lock file cannot be read (mode
`000`, EPERM, a directory in its place). `_lock_held` (`:441-449`) raises `CF602` at `:368`, outside the
`try` at `:389`, so the error leaves `_launch_open_labs` unwrapped: `_hold_awake` (`:167`) never runs,
lab-2 is never checked, and the start answer names no running Agent.

**Scenario B.** `bus.execute` refuses lab-1 (`CF603` NAME_TAKEN by a live process whose id differs).
`running` already holds the five shared names, so `if not running` is always false: the wrapped error is
always raised, lab-2's Validator is never launched, and `_hold_awake` is skipped. This is exactly the
round-1 F3 consequence; the round-2 change added the message and kept the abort.

**Smallest fix.** Move `_lock_held` inside the `try`, and continue on a per-Lab refusal
(`except FactoryError as error: logger.warning(...); self._health.add(f"lab-launch:{lab}", ...); continue`),
or raise only after the loop so `_hold_awake` still runs.

**Real** (A needs an unreadable lock; B needs a stale live holder — the path itself is certain).

### F3 — MEDIUM — a damaged sessions log silently resumes an older session or starts fresh

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:405-412`

```python
        path = record_source("sessions", agent_id=agent_id)
        if path is None:
            return ""
        try:
            records = self._records.records(path)
        except (FactoryError, OSError, KeyError, TypeError, ValueError) as error:
            logger.warning("%s: the session log did not read, so no id resumes: %s", agent_id, error)
            return ""
```

**Scenario A.** The newest `session.started` of the current Validator session is the torn last line of
a crash. `records()` skips it; `max(started, key=record.time)` (`:420`) picks the previous start, which
may be the *older, ended* id. The start then resumes the session the User had already replaced.

**Scenario B.** A line that parses but lacks the envelope raises `KeyError`; the handler only logs and
returns `""`. `relaunch_command` then drops the id for lack of a transcript named `""` and launches a
fresh session, although the old transcript exists — AC-4 says "resuming its transcript when one exists".

In both, no health row opens for the sessions log, and the same start calls
`self._health.remove(LAB_PROBLEM)` (`:354`), so `celestia status` reports the Lab path as clean while the
resume cause remains. The `labs` read got this treatment and the sessions read did not.

**Smallest fix.** Reuse `_labs_has_torn_line` for the sessions file, and `self._health.add` a
`"sessions:<agent>"` problem on any skip or read error; do not fall back to an older id when a line was
skipped (launch fresh and say so).

**Real, narrow trigger** (a crash or a hand-edited line; the skip is permanent).

### F4 — LOW — `:(attr:exclude)` is stripped, so a holdout read passes the guard

`runtime/celestia/shared/domain/rules/holdout_path.py:43`

```python
EXCLUDE_MAGIC = re.compile(r":(?:!|\([^)]*\bexclude\b[^)]*\))")
```

**Scenario.** Git's magic list may hold `attr:<name>`, and `exclude` is a legal attribute name:
`git diff -- ':(attr:exclude).ai-aftifacts/planning-artifacts/holdouts/**'`. The word matches
`\bexclude\b` and is dropped. Measured: stripped to `git diff --`, `is_holdout` false, so no deny, no
`guard.alert`, no `holdout_read` mark — while git selects holdout paths by attribute. The pre-change
code (`startswith(":(exclude)")`) denied it.

**Smallest fix.** Split the magic list on `,` after the first `(` and strip only when a token equals
`exclude` (not `attr:exclude`), e.g. `any(part == "exclude" for part in magic.split(","))`.

**Real** (deliberate evasion; the guard is a tripwire, so the pass matters).

### F5 — LOW — an exclude pathspec inside a nested shell is still denied

`runtime/celestia/shared/domain/rules/holdout_path.py:40`

```python
    return " ".join(word for word in words if not _is_exclude_pathspec(word))
```

**Scenario.** `bash -c "git diff -- ':!.ai-aftifacts/planning-artifacts/holdouts/**'"`. `shlex.split`
makes the whole inner command one word that starts with `bash`, so nothing is dropped. Measured:
`holdout_after_strip == true` → deny `CF203`, a `holdout-read` alert, and a `holdout_read` mark, for a
command that only excludes the folder. AC-5 says such a command gets "no deny, no `guard.alert`, no
`holdout_read` mark". The UAT Scenario 4 uses only the bare form.

**Smallest fix.** After the word filter, run the same test on a shlex parse of every word that itself
looks like a command (`-c` argument), or strip `:!`/`:(…exclude…)` tokens from the raw text with a
blog boundary that also stops at quotes.

**Real** (the shape needs a wrapper shell; Claude Code does run `sh -c` forms).

### F6 — LOW — a Validator worktree that exists but is empty passes the launch check

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:381`

```python
            if not command.cwd.is_dir():
```

**Scenario.** A crashed `lab-create` leaves `work/lab-1/validator/` with no `.git` —
`execute_request_usecase.py:1884` calls exactly that state "a crash's leftover". The start accepts the
directory, `has_transcript` still finds the transcript (it lives under `home/claude`, keyed by the
folder path), and the Validator resumes in a folder that is not a git worktree. Every review it makes
reads no code, and no health row says why. `_prepare_work_clone` uses the precise test
(`self._git.is_repository(worktree)`, `:258`).

**Smallest fix.** `if not self._git.is_repository(command.cwd):` — same problem key, same message.

**Real, rare state.**

### F7 — LOW — the UAT waits 180 s for a stop whose own bound is 205 s

`tests/uat/testcases/TC-9.1-01-a-stop-notice-ends-with-its-session.md:123`

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 2 -- "$RUN_DIR/evidence/tc-9103-gone.sh"
```

**Scenario.** Scenario 3 stops the whole court, then waits for the Validator's registry entry to go. If
the Validator does not final-save within `FINAL_SAVE_TIMEOUT` (180 s), `AdvanceStopUseCase` kills it at
`noticed_at + 180 s`, waits `SHUTDOWN_GRACE` (10 s), and only then writes `session.ended` and removes
the entry: up to 190 s after the notice, against a 180 s wait started after the stop command. The stop
is correct and the case fails. The product's own wait is
`STOP_WAIT = FINAL_SAVE_TIMEOUT + SHUTDOWN_GRACE + 3 * RUNNER_TICK_INTERVAL` (205 s).

**Smallest fix.** Wait 240 s (or `STOP_WAIT` plus a margin), keeping the 2 s interval.

**Real** (flake, not a wrong result).

### F8 — LOW — a `lab-worktree:<lab>` row outlives its Lab

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:397`

```python
            self._health.remove(LAB_WORKTREE_PROBLEM.format(lab=lab))
```

**Scenario.** Start N finds `work/lab-1/validator` gone and adds `lab-worktree:lab-1`. The User does not
restore it; the Lab is destroyed instead (`lab-destroy` refuses only while a Story holds it, and no
Validator runs). `live_labs` no longer names lab-1, so the loop never reaches `:397`, and the row stays
for `HEALTH_PROBLEM_TTL_HOURS` 24 h, telling the User to restore the worktree of a Lab that no longer
exists. The same skip keeps the row when a live Validator makes the loop `continue` at `:370` while the
folder is back.

**Smallest fix.** After the loop, remove every `lab-worktree:<lab>` row whose lab is not in
`live_labs(records)`, and remove the row before the live `continue` when `command` exists.

**Real** (needs the User to choose destroy over restore).

## The nine hunt items

| Hunt item | Answer |
| --- | --- |
| A sessions log with a resumed id and an older ended id | `max(started, key=record.time)` is right: `Record.create` writes UTC `Z` milliseconds, so the string order is chronological, and archives are read oldest first. The failure is the torn/unreadable log, F3. |
| A stop in progress when `start` runs | Handled: a full stop blocks at `:126`. A `session`-mode stop cannot race the new Lab loop, because `_destroy_lab` appends `lab.destroyed` before the first tick can kill, and `live_labs` then excludes the Lab. An unreadable `registry/stop.json` is ignored (pre-existing, outside this diff). |
| A Lab whose Validator worktree exists but is empty | F6. |
| Two Labs, one missing | Handled: the missing one adds `lab-worktree:<lab>` and the loop continues; a test covers both launches. The refusal case is F2. |
| A torn line at the end vs the middle | Same result: both are skipped by the store and both set `torn`. F1 is the consequence. |
| `:(top)` without exclude | Correct: measured `:(top).ai-aftifacts/…/holdouts/**` keeps the word and is denied. F4 is the `attr:` variant; F5 the nested shell. |
| A non-notice item older than the notice | Handled by the `kind`/`item` guard in `inbox.py:67`, and the new use-case test pins both the shown item and the ack. |
| A notice with no `session_id` (an old record) | Handled: `is_stale_shutdown` keeps it, and `test_should_return_a_notice_with_no_session_id_when_the_session_resumes` pins it. |
| A health row removed while another cause holds it | F3: the `labs` row is cleared while the sessions-log cause remains. F8 is the inverse (a row kept after its cause is gone). |

## Carried from round 1, still open (not recounted)

- `inbox.py:78-82` `_moment` returns a naive `datetime` for a record with no offset, so
  `moment < latest_start` can raise `TypeError` outside the `records()` guard and fail the whole
  `agent.inbox`. Unchanged in this round; theoretical (runner-only writer).
- Round-1 F7's equal-millisecond tie is unaddressed; production needs a clock step, as round 1 said.

## Verification

- Touched modules: `uv run --no-project … pytest -q` over the five changed test files — **187 passed**.
- Holdout probe with the shipped code: `:(top)…` → held (deny, correct); `:(attr:exclude)…` → stripped,
  not held (F4); `bash -c "… ':!…'"` → not stripped, held (F5).
- Torn-destroy probe with `JsonlRecordRepository`: a valid `lab.created` plus a torn `lab.destroyed`
  reads only `lab.created` and `live_labs` names the Lab (F1).
- Not verified: a live court, the real tmux launch, the real transcript resume. The UAT is **NOT RUN**
  and no run folder exists. F1, F3, F6 are reachable only from a damaged or left-over home, which no
  test builds.
