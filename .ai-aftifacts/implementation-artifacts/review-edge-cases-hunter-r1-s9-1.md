# Round 1 — Edge Cases Hunter — Story 9.1

Lens: Edge Cases Hunter only. Object: `git diff 592cef8b..5b0b1067` on `feat/9-1-stop-notice-session`.
Session: `review-edge-cases-hunter-r1-s9-1`. No source edit made.

Verdict: 7 findings — 1 high, 3 medium, 3 low. One high: AC-4's transcript resume cannot fire
after a normal `celestia stop`, because the stop deletes the registry entry the code reads.

## Findings

### F1 — HIGH — an open Lab's Validator never resumes its transcript after a stop

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:361`

```python
                session.session_id if session is not None else "",
```

`runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:129`

```python
        self._registry.remove(entry.agent_id)
```

**Scenario.** `celestia stop` ends each session, then deletes its registry entry
(`test_should_kill_children_remove_the_registry_entry_and_record_the_end_after_the_grace` asserts
`registry.sessions() == []`). `celestia start` then runs `_launch_open_labs`: `registered.get("lab-1-validator")`
is `None`, so line 361 passes `""` to `relaunch_command`. In `relaunch.py` the empty id is not `None`,
so `has_transcript(cwd, "")` fails and `resume_session_id` becomes `None`; the handler launches a fresh
session with a new id. The transcript of the stopped Validator stays on disk, unused.

**Why it fails the Story.** AC-4: "`start` relaunches it (resuming its transcript when one exists)".
The stop→start flow is AC-2/AC-3/AC-4 and UAT Scenario 3. The method's own docstring at line 327 says
"a dead one resumes its transcript". The only test that resumes (`test_should_launch_the_app_validator_of_an_open_lab_when_start_runs`)
fabricates a registry entry with `FakeRegistry`, a state the stop cannot leave behind. The UAT is
**NOT RUN**, and Scenario 3 checks registration and name only, never the resumed id.

**Smallest fix.** When `session is None`, take the newest `session.started` of that agent from
`self._records.records(f"{agent_dir(agent_id)}/sessions.jsonl")` and pass its `session_id`
(and `holdout_read` if the record carries it). No registry write is needed; `relaunch_command` already
drops the id when the transcript is missing.

**Real.**

### F2 — MEDIUM — the `labs` health problem is opened and never closed

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:339`

```python
            self._health.add(LAB_PROBLEM, message, self._now())
```

**Scenario.** A corrupt `labs.jsonl` opens problem `labs`, whose message says "Fix the file, then run
`celestia start` again." The user fixes the file and starts again. The success path never calls
`self._health.remove(LAB_PROBLEM)`; `_refresh_role_worktree` at line 285 shows the pattern used for
`worktree-stale:<role>`. The stale problem is reported by `celestia status` and by the start headline
for ever, and the advice in the message never takes effect.

**Smallest fix.** Call `self._health.remove(LAB_PROBLEM)` after a successful read, next to line 341.

**Real.**

### F3 — MEDIUM — one Lab Validator refusal aborts the whole start, with no running-Agents context

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:368`

```python
            running.append(self._bus.execute(replace(command, display_name=names.get(lab))))
```

**Scenario.** `_launch_shared_agents` (lines 310-321) wraps every refusal and appends
`Agents running: …`; `_launch_open_labs` does not. Two open Labs, and Lab 1's Validator is refused
`CF603` (`NAME_TAKEN` by a live process whose registry id differs, so line 355 does not skip it) or
`CF602`. Then: `execute` raises a bare error although the shared court is up; `_hold_awake` at line 163
never runs, so the Mac is not held awake; Lab 2's Validator is never launched. All three contradict the
docstring's stated intent ("a broken file never hides the shared Agents that are already up") and the
partial-failure convention one method above.

**Smallest fix.** Wrap the loop body in `try/except FactoryError`, log or add a health problem per Lab,
and continue; do not let one Lab cancel the others or `_hold_awake`.

**Real** (needs the stale-registry state; the abort path itself is certain).

### F4 — MEDIUM — a combined git magic prefix is not stripped, so AC-5's command is denied

`runtime/celestia/shared/domain/rules/holdout_path.py:44`

```python
    return word.startswith((":!", ":(exclude)"))
```

**Scenario.** Git accepts magic in any order and combination inside the parens:
`git diff -- ':(exclude,glob)holdouts/**'`, `git status -- ':(top,exclude).ai-aftifacts/planning-artifacts/holdouts/**'`,
`':(exclude,icase)holdouts/**'`. None starts with `":(exclude)"`, so the word survives, `is_holdout`
matches it, and the guard denies a command that only excludes the folder. AC-5 says such a command
must give "no deny, no `guard.alert`, no `holdout_read` mark". The tests cover only the exact
`:(exclude)` spelling.

**Smallest fix.** If the word starts with `":("`, split the magic list at the first `")"` and test
whether `"exclude"` is one of the comma-separated items.

**Real.**

### F5 — LOW — a corrupt `sessions.jsonl` bricks `agent.inbox`

`runtime/celestia/modules/talk/usecases/read_inbox_usecase.py:47`

```python
        latest = latest_session_start(self._records.records(path), request.session_id)
```

**Scenario.** `jsonl_record_repository.py:228` (`records.append(Record.from_dict(document))`) raises
`TypeError`/`KeyError` for a line that is valid JSON but not a record object; truncated lines are
skipped, but a `123` line or an object with no envelope field is not. `_visible` has no guard, so the
whole `agent.inbox` call fails. The Agent then cannot read any item, including the shutdown notice it
needs to save. `StartFactoryUseCase` guards the same class of failure for `labs.jsonl`
(`start_factory_usecase.py:333`); this path does not.

**Smallest fix.** Wrap the `records()` call (or `_visible`) in `except (FactoryError, OSError, KeyError, TypeError, ValueError)` and return `waiting` — the rule already treats "cannot prove it is old" as "show it".

**Real, narrow trigger** (a hand-edited or foreign-written line; a crash leaves only a skipped partial line).

### F6 — LOW — a truncated `labs.jsonl` line is skipped, so the corrupt-file health problem never opens

`runtime/celestia/shared/files/repositories/jsonl_record_repository.py:225-227`

```python
        except ValueError:
            # A line cut by a crash mid-write; the records around it are whole.
            continue
```

**Scenario.** A crash mid-write is the likely corruption. `records()` returns the readable lines and
raises nothing, so `_launch_open_labs` takes the success path, opens no `labs` problem, and a Lab whose
`lab.created` line was cut is silently absent — its Validator stays down with no signal. Only a line
that parses as JSON and is not a record reaches the guarded branch, so the test's `BrokenRecords`
scenario is not the common one.

**Smallest fix.** Check `_read_records` for skipped lines and raise, or return the skip count so the
start can open one health problem; do not change the skip itself (it protects every other log).

**Real** (low impact: the record is lost either way).

### F7 — LOW (theoretical) — an equal-millisecond notice is shown, and a naive time raises

`runtime/celestia/shared/domain/rules/inbox.py:75`

```python
    return moment is not None and moment < latest_start
```

**Scenario A.** A stop notice written in the same millisecond as the resumed `session.started` — or
after the wall clock steps backwards — is not stale, so the resumed Agent re-reads the stop that ended
its last run. `Record.create` keeps milliseconds, so production needs a clock step; only a fixed test
clock produces the tie.
**Scenario B.** `_moment` at line 80 returns a naive datetime for a record time with no offset, and
`moment < latest_start` (or `max(moments)` on mixed values) raises `TypeError` → F5's inbox failure.

**Smallest fix.** Compare `(moment, record.id) < (latest_start, start_id)` (UUIDv7 sorts by time), and
have `_moment` attach `UTC` when `tzinfo` is `None`.

**Theoretical.**

## Checked, handled (no finding)

- Notice written in the same second as the start: F7 only; production times are millisecond ISO-8601.
- A resumed session with a new start: `_record_start` writes one `session.started` per resume
  (`launch_session_handler.py:233-250`), same `session_id`; `latest_session_start` takes the max. OK.
- Two notices for one session: each is filtered and both are acked in one write; the ack id names the
  first item and the count, so a repeat is idempotent. OK.
- An ack write that fails: `execute` raises before returning items; nothing is acked, the next read
  retries with the same id. No new gap.
- An open Lab whose Validator is live: skipped by `session_id in live` or the held lock; the lock probe
  fails the start on purpose (pre-existing convention).
- Two open Labs: both launched.
- A Lab destroyed between the read and the launch: not reachable — `control.start` and `lab-destroy` are
  runner commands on the one worker thread, and a `SESSION` record does not block. A `stop`/`restart`
  record blocks the start before any side effect (lines 120-128).
- A Bash command with both `:!` and a real holdout read: `strip_exclude_pathspecs` keeps the read word;
  tested. OK.
- A pathspec in quotes: `shlex.split` removes the quotes; tested. OK.
- A corrupt `labs.jsonl`: guarded for raising readers; see F6 for the silent skip.
- `labs.jsonl` open/close rules (`live_labs`) and the `validator_name` lookup are guarded by
  `isinstance`; `validator_name` is schema-required.

## Verification note

The four commands are reported green in the Story spec (6380 passed). The UAT `TC-9.1-01` is NOT RUN;
F1 is invisible to the unit suite because every resume test supplies a registry entry the stop deletes.
