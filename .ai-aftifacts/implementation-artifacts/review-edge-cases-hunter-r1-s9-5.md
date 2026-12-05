# Edge Cases Hunter — round 1, Story 9.5

Lens: Edge Cases Hunter only. Object: `git diff c1b09141..8bd64c25` on `feat/9-5-no-work-waits`.
Model: deepseek-v4.1-flash, effort high. Session `review-edge-cases-hunter-r1-s9-5`.
No file under review was edited.

## Counts

| Severity | Count |
| --- | --- |
| high | 1 |
| medium | 6 |
| low | 6 |
| **total** | **13** |

Highest finding: **E1**. An early `health.digest` becomes the newest digest, so `digest_due` measures
from it. One new Agent row moves the 15-minute clock, and the five scheduled checks run late. Repeated
early writes can stop them indefinitely. This contradicts the spec's own claim.

## How the paths were traced

The pure rules and the use case were run against the commit's own fakes (`git archive 8bd64c25`), so each
"real" finding below has an observed output, not an inference. Other findings say "theoretical" and give
the fault that must happen first.

---

## E1 — high — an early digest resets the 15-minute clock

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:114-118`

```python
        if not digest_due(previous, self._clock):
            problems = dedupe((*problems_in(previous), *agents))
            if not new_problems(previous, problems, self._held(digests)):
                return ClockResponse(())
            return self._write(previous, problems, digests, now)
```

`…/run_health_digest_usecase.py:147`

```python
        self._records.append(HEALTH, digest)
```

`runtime/celestia/shared/domain/rules/health_digest.py:313`

```python
    """The newest `health.digest` of `health.jsonl`: the record that is the digest clock (AD-12)."""
```

Spec claim, `spec-…-9-5-…md:68`: `15-minute clock and the dedupe key stay unchanged.`

**Failing scenario.** The newest digest is 14 awake minutes old. A `waiting` Agent appears, so `agents`
holds one new row. The pass at line 115 writes a digest at once, at `T`. `last_digest` now returns the
`T` digest, and `digest_due` asks `awake_since(T)`. At `T+1` minute, 15 awake minutes have passed since
the scheduled digest, but the gate sees 1 minute and the five scheduled checks do not run. A new
`(check, subject)` row inside each 15-minute window repeats this, so `_runs`, `_staging` and `_recorded`
can be starved without limit.

Observed with the commit's fakes: the early digest was written at `09:00`, and the next call asked the
gate about `09:00`, not about the scheduled `08:46` that already had 15 awake minutes. No scheduled
digest was written.

**Smallest fix.** Gate the full pass on a stored `last_full_digest_at` (one snapshot), or on a full-pass
digest the code can identify, and leave the early digest out of that clock.

**Real.**

## E2 — medium — an acked problem wakes the Delivery Manager again one minute later

`…/run_health_digest_usecase.py:115-116` and `:139`

```python
            problems = dedupe((*problems_in(previous), *agents))
            if not new_problems(previous, problems, self._held(digests)):
```

```python
        new = new_problems(previous, problems, self._held(digests))
```

`runtime/celestia/shared/domain/rules/health_digest.py:299-300`

```python
    second item each 15 minutes would only duplicate it. Once the Delivery Manager acks that item the
    problem has lost its messenger, so a still-broken problem is new again.
```

**Failing scenario.** The newest digest named `staging-failing lint`. The DM handled it and acked the
item. The next 60 s pass carries that problem through `problems_in(previous)`, `_held` finds no unacked
item, and `new_problems` returns it as new. The code writes a new digest, a new item and a wake. If the
DM acks a standing problem again, the cycle repeats every loop and E1 resets the clock each time.

Observed: with the previous item acked and one minute of awake time, one digest, one item and one
`WakeAgentCommand` were written with no new Agent row present.

The spec says the early pass writes `only when a row is new` (`:67`), and the class docstring says
`only a new problem writes an item and a wake` (`:76`). Neither holds here.

**Smallest fix.** Use `agents` (not `previous + agents`) as the `current` set for the early trigger and
for the early `new`; keep the carried rows only in the written problem list.

**Real.**

## E3 — low — a resolved Agent row stays in the newest digest

`.../run_health_digest_usecase.py:115` · `runtime/celestia/shared/domain/rules/health_digest.py:184-185`

```python
    """The problems an earlier digest named, so a loop pass can carry them forward unchanged."""
```

**Failing scenario.** The newest digest names `blocked-session po` ("waiting for the User"). The User
answers and the session resumes (`waiting` → `busy`). `agents` no longer holds the row, but the early
pass carries it from `previous`, and `new_problems` finds nothing new, so no digest replaces the old one.
`celestia records tail --record health --n 1` keeps reporting the Agent as waiting until a full pass.
E1 can delay that full pass.

**Smallest fix.** Do not carry `blocked-session` / `hung-session` rows into an early digest; rebuild the
early problem list from a stored last-full-scheduled set plus the fresh Agent rows.

**Real.**

## E4 — medium — wall-clock minutes count a Mac sleep as no progress

`runtime/celestia/shared/domain/rules/health_digest.py:166-169`

```python
        moment = _moment(oldest.time) or session.started_at
        growth = last_growth.get(session.agent_id) or session.started_at
        since = max(moment, growth)
        stalled = int((now - since).total_seconds() // 60)
```

**Failing scenario.** The Mac sleeps 8 h with a `busy` Agent that holds one unacked item. On wake the
loop runs `_agent_rows` before the due check, so the row is written even when no digest is due. The item
and the transcript are 10 wall minutes old, and the rule reports `no progress for 490 minutes`. Every
other check uses `clock.awake_since` for this reason (AD-12; `_stalled_minutes` at `:377` does).

Observed: `busy with no progress for 490 minutes` for an 8 h sleep over a 10-minute-old item.

**Smallest fix.** Give `hung_sessions` the awake minutes (`clock.awake_since(since)`), as
`_stalled_minutes` already reads them.

**Real.**

## E5 — medium — the session start is not a lower bound, so a relaunch is blamed at once

`runtime/celestia/shared/domain/rules/health_digest.py:167-168`

```python
        growth = last_growth.get(session.agent_id) or session.started_at
        since = max(moment, growth)
```

Spec claim, `spec-…-9-5-…md:70-71`: `the oldest unacked item and the session start bound the clock, so a
fresh item is never blamed early.`

**Failing scenario.** A session ended and `relaunch_command` resumed the same transcript
(`runtime/celestia/modules/sessions/usecases/relaunch.py:33`); `started_at` is the relaunch instant. The
transcript file exists with the pre-crash mtime, and the inbox still holds an item from before the crash.
`last_growth` is that old mtime, so `since` ignores `started_at`; the first loop reports a `hung-session`
for a session that is 60 s old. The same happens when a `waiting` Agent resumes with a backlog: its
status flips to `busy` but its transcript mtime is from before the wait.

Observed: a session with `started_at = now`, a 10-minute-old item and a 10-minute-old transcript returned
`busy with no progress for 10 minutes`. The commit's own test encodes this
(`runtime/celestia/shared/domain/rules/test_health_digest.py:253-280`: `make_session(...)` starts at `NOW`
and the test expects 12 minutes).

**Smallest fix.** `since = max(moment, growth, session.started_at)`. The wait→busy variant also needs the
instant the status became `busy` (one registry field or one record), because `started_at` predates the
wait.

**Real.**

## E6 — medium — a long tool call writes no transcript line, so a working Agent is reported

`…/run_health_digest_usecase.py:229-230` · `runtime/celestia/shared/domain/rules/health_digest.py:169`

```python
            path = self._transcripts.find(session.session_id)
            return datetime.fromtimestamp(path.stat().st_mtime, UTC) if path is not None else None
```

**Failing scenario.** Claude Code writes the assistant line before a tool runs and the result after it
returns. During a long call the transcript mtime does not move. A Dev Agent starts the full gate,
`uv run … pytest`, which the same spec measured at `6 min 13 s` (`spec-…-9-5-…md`, Commands). With the
default `busy_no_progress_min = 5`, the Agent receives a `hung-session` in the middle of a healthy run.
Nothing marks a live child as progress; the child command is only copied into the detail.

**Smallest fix.** Treat a live child that started after `since` as progress, or raise the default above
the slowest gate. A child with a growing CPU time can also serve as the signal.

**Real** (the rule is as designed; the false positive is measured by the repo's own gate).

## E7 — medium — a second open request to the same gone helper disappears

`runtime/celestia/shared/domain/rules/health_digest.py:136,140`

```python
        Problem(HEALTH_PROBLEM, helper, f"help request {request.id} has no live session")
        for request in help_requests
        if request.is_open
        for helper in request.helpers
        if _live_agent(entries, helper, locks, process) is None
```

`dedupe` (`:280`) keeps one row per `(check, subject)`. The subject is the helper, not the request.

**Failing scenario.** Two open requests address the same absent Agent (for example the DM at the
`delivery-manager` step, or a Lab member at the `lab` step). Two `Problem` rows are built and
`dedupe` keeps the first. The Delivery Manager only learns of one request; the other wait stays silent,
which is the failure this Story exists to remove.

Observed: two requests produced two rows, and `dedupe` returned one.

**Smallest fix.** Make the subject unique per request (`f"{helper} {request.id}"`), or put every request
id in one aggregated detail.

**Real.**

## E8 — medium — a failed contacts write is never retried, despite the docstring

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1580` and `:1619`

```python
        if opened is not None:
```

```python
        self._add_lab_contacts(config, lab_id, names, now)
```

`…/execute_request_usecase.py:1631`

```python
        chose. A snapshot that cannot be written logs: the Lab exists, and the next `lab-create` retries.
```

**Failing scenario.** The `lab.created` record lands, then `_add_lab_contacts` fails (a filesystem fault,
or a crash between `:1618` and `:1619`). The failure is logged and the call succeeds. Every later
`lab-create` for this `lab_id` returns at `:1580` before `_add_lab_contacts`. A later Lab's create adds
only that later Lab's members. The first Lab's members never enter `may_message`. The stated retry does
not exist.

**Smallest fix.** Call `_add_lab_contacts` (it is additive and idempotent) on the replay path too, using
the recorded names, or correct the docstring and accept the gap.

**Real** on a write fault or crash; theoretical otherwise.

## E9 — low — a missing transcript is not reported as an input fault

`…/run_health_digest_usecase.py:229-234` · class contract at `:74`

```python
    A read that fails adds one `health-problem` naming the input, so the Delivery Manager hears of the
```

**Failing scenario.** `TranscriptRepository.find` returns `None` (a cleaned-up or never-created
transcript) or `stat` raises `OSError`. `_growth` logs and returns `None`; `hung_sessions` reads that as
"no growth" and reports the Agent. No `health-problem` names the missing transcript, unlike every other
input in this use case. The DM sees a hung Agent, not a broken read, and cannot tell the two apart.

**Smallest fix.** Return an explicit "unreadable" result and add one `_unreadable("transcript <agent>",
…)` row when the transcript is absent after the window.

**Theoretical→real observability gap** (a missing transcript is normal in the first minute of a session,
so the fault must be timed).

## E10 — low — "oldest child command" is the first child in `ps` order

`…/run_health_digest_usecase.py:239-242`

```python
            for pid in self._process.children(session.pid):
                command = self._process.command_of(pid)
                if command:
                    return command
```

**Failing scenario.** A Claude process has two or more live children. `ProcessApi.children` promises no
order, and no start time is read. The detail can name a short helper command while the oldest, stuck
command is another one. The AC promises "its oldest child command".

**Smallest fix.** Order the children by start time (`ps -o lstart`), or change the report text to "a
child command".

**Real**, information only.

## E11 — low — contacts of a Lab closed after a failed Validator launch stay in the file

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1619-1624`

```python
        self._add_lab_contacts(config, lab_id, names, now)
        try:
            self._launch_validator(lab_id, names["validator"], worktree)
        except FactoryError, OSError:
            # A Lab with no App Validator is closed again, so the DM can open a fresh slot.
            self._close_lab(lab_id, unit, now, REFUSED_LAUNCH_SUFFIX)
```

**Failing scenario.** The Validator launch fails. `_close_lab` closes the Lab, but the contacts were
already written and are not removed. `may_message` lists `lab-N-dev` / `lab-N-validator` for a Lab that
never opened. The DM is told it may message Agents that do not exist. The Lab id is not reused, so the
stale rows stay forever.

**Smallest fix.** Write the contacts after the launch succeeds, or remove them in `_close_lab`.

**Real** on a launch failure.

## E12 — low — a failed digest append orphans the item and repeats every loop

`…/run_health_digest_usecase.py:147` · `_held` at `:310` (`by_id` at `:323`)

```python
        self._records.append(HEALTH, digest)
```

```python
        by_id = {record.id: record for record in digests}
```

**Failing scenario.** `_write_item` succeeds, then `append(HEALTH, digest)` raises (a disk fault; the
append is not guarded, unlike the item append). The DM holds an item whose `ref` names a digest that does
not exist. `_held` cannot resolve the ref, so the problem is never "held". The next loop writes another
item and another wake, every 60 s, while the disk refuses the digest. The ordering predates this Story;
the new 60 s cadence turns one lost write into a sustained wake loop.

**Smallest fix.** Append the digest before the item (its id is known), guard the append, and let the next
loop write the item.

**Real** on a write fault.

## E13 — low — a partial Delivery Manager list written before the seed is never repaired

`runtime/celestia/shared/domain/rules/contacts_seed.py:13-17` ·
`runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:43-45`

```python
        kept = {
            role: members for role, members in existing.items() if role not in seeded or _is_id_list(members)
        }
```

**Failing scenario.** `contacts.json` is absent or lacks `may_message` when a Lab is created (the User
deleted it, or the runner was up before `start` seeded it). `_add_lab_contacts` writes the Delivery
Manager entry as only `[lab-1-dev, lab-1-validator]`. A later `start` runs `seed_contacts`: the Delivery
Manager is a seeded Role and its value is a valid id list, so `kept` keeps it and `missing` skips it. The
Delivery Manager never gains `po`, `architect`, `review-lead` or `operations-director`. The normal order
(the seed runs before any Lab) hides this.

**Smallest fix.** Union the seeded list for a Role the seed owns, or stop `_add_lab_contacts` from
writing a seeded Role's key.

**Theoretical** (a deleted or never-seeded file at Lab creation).

---

## Traced, no finding

| Path | Why it is handled |
| --- | --- |
| A transcript that grows one line per minute | `find` + `stat` only; a fresh mtime clears the row. |
| A transcript with a huge line | `find` globs paths; it never reads the line. |
| Two Labs, one missing Validator | `blocked_sessions` loops every run log; each Story gets its own row. |
| Contacts written twice | `_add_lab_contacts` adds only missing ids and returns when `changed` is false. |
| Digest dedupe across a restart | `previous` and the DM items are on disk; the digest id carries microseconds, so no `CF104`. |
| The DM absent while the court runs | `refresh_session_status` records `session.ended` and relaunches a dead session; an unregistered DM is not a running court. |
| A missing `help/requests.jsonl` or `labs.jsonl` | `records()` answers `[]` for a missing file, so no false `health-problem`. |
