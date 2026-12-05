# Review — Blind Hunter, round 2, Story 9.5

Object: `git diff 8bd64c25..90d8138d` on `feat/9-5-no-work-waits` (12 files, +393/−54). Context:
`git diff c1b09141..90d8138d`. Round-1 rows: `triage-9-5-r1.md`. Only this lens. No edits.

Lines are read from `git show 90d8138d:<path>` (the working tree is on `feat/9-4`). No test run in this
session; every claim below is from the head blobs and their call sites.

## Findings

### H1 — HIGH — the acked/healed row is still re-itemed on a non-due pass, and a dependency key can be lost

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:120-123,145`

```python
            if not new_problems(previous, agents, self._held(digests)):
                return ClockResponse(())
            problems = dedupe((*problems_in(previous), *agents))
            return self._write(previous, problems, digests, now, scheduled=False)
```
```python
        new = new_problems(previous, problems, self._held(digests))
```

The gate (line 120) re-checks only the Agent rows, as the comment says. But `_write` recomputes `new`
from `problems`, and `problems` is the earlier digest's whole problem list plus the Agent rows. A row
that the earlier digest named and that the Delivery Manager acked is "new" again: `new_problems` keeps a
named row when it is not in `still_held` (`health_digest.py:315`). So the first Agent row that appears
after an ack writes an item that names every acked scheduled row, healed or not, without reading
`_runs`, `_staging` or `_recorded`. The comment on lines 118-119 states the opposite guarantee.

Sharp edge: `_consume(new)` (`:164-178`) removes every open `plan:depends-on:<story>` key whose Story is
in `new`. A carried-forward `dependency-changed` row therefore removes a *newer* key for the same Story
that no item ever named. The real change is reported to nobody.

A wrong implementation passes. `test_should_not_re_item_a_healed_acked_agent_row_on_a_non_due_pass`
(`test_run_health_digest_usecase.py:958`) adds no second, new Agent row, so the gate returns at line 121
and `_write` never runs. With the gate kept and line 145 changed to `new_problems(previous, agents, ...)`
the whole suite stays green, because both forms agree whenever no row was carried forward.

Smallest fix: pass the set this pass proved to `_write` and use it for `new` and `_consume`:
`proven=agents` on the early path, `proven=problems` on the scheduled path, and
`new = new_problems(previous, proven, self._held(digests))`. Test: a scheduled digest names
`staging-failing`, its item is acked, then a blocked Agent appears. The item must name only
`blocked-session`.

### M1 — MEDIUM — both new rows trust a stored status, so an ended session is a permanent problem

`runtime/celestia/shared/domain/rules/health_digest.py:122,166`

```python
        if session.status in (SessionStatus.BLOCKED, SessionStatus.WAITING):
```
```python
        if session.status is not SessionStatus.BUSY:
```

No liveness call. A registry entry is removed only by a stop step (`advance_stop_usecase.py:129`). A
session that ends with its crash budget spent is recorded ended and never resumed
(`refresh_session_status_usecase.py:190-215`), and its entry stays. If it was `blocked` when it died,
`blocked-session` says "waiting for the User" on every pass, forever; a dead `busy` entry does the same
through `hung-session`. Acking the item makes it new again at the next pass, so the DM cannot clear it.

Round-1 F14 reported this. W1's edit changed the status test on this exact line and left liveness out.

Smallest fix: skip a session whose process no longer answers, for both rows: require
`process.command_of(session.pid) is not None` (pass `process` into `hung_sessions`, or filter the list in
`_agent_rows`). Do not use `is_live` alone: it matches `--session-id`, and a resumed process runs with
`--resume <id>` (`claude_cli_process_api.py:81`), so `is_live` is false for a resumed Agent between tool
calls. Test: a blocked session with a dead pid writes no row.

### M2 — MEDIUM — the AC2 and AC6 use-case tests run on the due path, so a scheduled-only row passes

`runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py:1003,1032`

```python
        seeded={"health.jsonl": [_digest(minutes_ago=20)]},
```

Both tests seed a digest 20 awake minutes old, so the pass is due and takes the scheduled branch. An
implementation that computed `blocked_sessions` and `unanswered_help_requests` only inside `_runs()`
would pass both. The story's promise is a row within one 60 s loop; only AC1's test (`:853`) seeds a
non-due digest. A wrong implementation ships a 15-minute row and stays green.

Smallest fix: seed `_digest(minutes_ago=1)` with `awake=timedelta(minutes=1)` in both tests, and assert
`checks.asked == []` so the scheduled pass is proved not to have run.

### M3 — MEDIUM — "oldest child" is the lowest pid, and the test only proves list order

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:245-251`,
`runtime/celestia/shared/api/impl/posix_process_api.py:28-44`,
`runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py:1045-1056`

```python
            for pid in self._process.children(session.pid):
```

`children()` returns the `ps` lines in pid order and reads no start time. The rule returns the first
child that has a command, so it names the lowest pid. The new test injects
`children_of={PID: [9001, 9002]}` and asserts the first element. An implementation that returns the
newest child passes when the fake lists that child first. W9 required "the oldest named"; the test
proves the fixture order, not age.

Smallest fix: make `children()` return oldest first (add `etime` or `lstart` to the `ps` call and sort
by it), and give the fake a start time per child, so the test can list the newer pid first.

### M4 — MEDIUM — the DM skill omits the two new checks, so AC6's notice has no instruction

`skills/factory-delivery-manager/SKILL.md:490-491`; `runtime/celestia/shared/files/repositories/test_health_digest_skill.py:30-34`

```markdown
Each problem names its `check`, its `subject` and a `detail` in plain words. The checks are `stuck-lab`,
`stale-claim`, `staging-failing`, `dependency-changed` and `health-problem`.
```

The story writes `blocked-session` and `hung-session` items to the DM. The DM's only description of a
digest problem omits both, and the test pins that list. The DM's three answers (fix it, ask the PO,
escalate) say nothing about a blocked Agent, which AC6 calls "one notice to the User". Nothing tells the
DM to tell the User, so the notice depends on improvisation.

Smallest fix: add both names with one answer each (`blocked-session`: ask the User;
`hung-session`: read the named item and command, then act) and add the names to the test parameters.

### L1 — LOW — the oldest-item clock is untested, so dropping it passes

`runtime/celestia/shared/domain/rules/health_digest.py:171-175`;
`test_health_digest.py:303-318`; `test_run_health_digest_usecase.py:1045-1051`

```python
        since = max(moment, growth, session.started_at)
```

Every `hung_sessions` test sets the oldest item's time equal to `last_growth` (12 min / 12 min, and
10 / 10). Removing `moment` from the max changes no test, so the "a fresh item is never blamed" clause is
unproven. W9 asked for "the clock from the oldest item".

Smallest fix: one test with growth 20 awake minutes ago, the oldest item 1 minute ago, and awake time 20
→ no row; one with the item older than growth → a row.

### L2 — LOW — the DM merge rule tells the DM to ask for a verdict on both paths

`skills/factory-delivery-manager/SKILL.md:310-312`

```markdown
plan the PR carries. Ask the Review Lead to review the head, then request the merge on its `approve`
verdict at that SHA; never recheck on a timer.
```

The sentence sits before the two bullets, so it applies to a PR that adds a work unit. There the User's
Decision Record is the approval (lines 320-323) and the Review Lead's verdict is not consumed. AC4 gives
the ask to the PO, so the DM also becomes a second asker. A literal DM sends a needless ask and waits for
a verdict the path does not use.

Smallest fix: move the sentence into the "Inside an approved work unit" bullet, or begin it "Inside an
approved work unit, ask ...".

### L3 — LOW — the record canon still says a digest means the 15-minute script ran

`.ai-aftifacts/planning-artifacts/architecture/.../designs/README.md:118`;
`designs/02-factory-records/health.digest.md` ("Written when");
`designs/01-project-structure/modules.md:125`

```markdown
| `health.digest` | `health.jsonl` | log | runner | The 15-minute health script ran (FR-27) |
```

A digest is now also written on any loop pass with a new Agent row, and `last_scheduled_digest` exists
only because of that. The canon's "Written when" is false, and `modules.md:125` lists five checks that
omit `blocked-session` and `hung-session`. AGENTS.md says a design disagreement is a finding: fix the
code or propose a correction, never diverge silently.

Smallest fix: propose a correction with `bmad-correct-course` that widens "Written when", and add the two
check names to `modules.md:125`.

### L4 — LOW — shipped prose keeps the triage id and states the old clock

`runtime/celestia/shared/domain/rules/health_digest.py:134,329,360`;
`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:1,118-119`;
`runtime/celestia/modules/clocks/models/requests/run_health_digest_request.py:6`

```python
    """The newest digest the 15-minute clock wrote; an early Agent-row write is not the clock.
```
```python
            # that healed or was acked waits for the next scheduled digest to prove it still stands (W2).
```

Three docstrings and one comment carry "(W2)", against AGENTS.md §3 ("No provenance, no ticket
numbers"). The module docstring and the request docstring still say the gate reads the newest
`health.digest`, which is no longer true. `unanswered_help_requests` says "the subject is the missing
helper" while the subject is now `helper:request.id`.

Smallest fix: drop "(W2)"; say "the newest scheduled digest" in both docstrings; say the subject holds
the helper and the request id.

## Counts

- High: 1 (H1)
- Medium: 4 (M1–M4)
- Low: 4 (L1–L4)
- Total: 9

## Not re-reported

Round-1 F5 (two `stuck-lab` rows share the Story key), F8 (per-loop read cost) and F10 (skill-test
placement) were not in the triage and sit outside this lens's focus. They still stand.

## Not verified

- The 60 s loop timing, a real DM ack cycle, a real transcript mtime, and a pid that a real `ps` returns.
- That the court's registry keeps an ended entry in practice: read from the code paths only.
- Any test result; no gate was run.
