# Edge Cases Hunter — Story 9.5, round 2

Base `8bd64c25`; head `90d8138d`; context base `c1b09141`. Lens: path enumeration only.
Round-1 rows: `triage-9-5-r1.md`. No file edited.

## How this run was checked

- Affected suites at the head, in a clean `git archive` tree: 385 passed
  (`runtime/celestia/modules/clocks`, `test_health_digest.py`, `test_contacts_seed.py`,
  `test_execute_request_usecase.py`). Skill-text suite: 20 passed
  (`test_plan_review_request.py`).
- E1 was proven with a throwaway probe against the head code (not committed).

## Round-1 fix check

| Row | Verdict |
| --- | --- |
| W1 `BLOCKED` row | Holds. `session_health.py:56` maps `waiting` to `BLOCKED`; the rule reads both. |
| W2 scheduled clock | Holds for the gate; **residual bug is E1 below**. |
| W5 help wiring | Holds: the new use-case test fails when the call is removed. |
| W6 awake time | Holds: `clock.awake_since(since)` at `health_digest.py:175`. |
| W7 relaunch window | Holds: `max(..., session.started_at)`; `started_at` is rewritten on relaunch (`launch_session_handler.py:334`). |
| W8 two help requests | Holds: subject is `helper:request-id`; two requests dedupe as two. |

## Findings

### E1 — medium, real — an acked scheduled problem is re-reported by an early pass

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:145`

```python
        new = new_problems(previous, problems, self._held(digests))
```

`execute` builds `problems = dedupe((*problems_in(previous), *agents))` at line 122 and calls
`_write`. `_write` computes `new` over that whole set. A scheduled problem named by `previous` whose
item the DM already acked is not held, so it counts as new even though the early pass never re-ran the
scheduled check that produced it.

**Scenario.** The 14-minute-old scheduled digest names `staging-failing tests`; the DM acks it. A
blocked Agent row appears. The next loop is not due, so only Agent rows are read, but the item and the
early digest now name `staging-failing tests` too, and the DM is woken for it. If the check healed in
the meantime, the DM acts on a false problem. Probe at the head:

```
DIGESTS [('runner:health-early:...', ['staging-failing/tests', 'blocked-session/po'])]
ITEMS  ['Health digest found', 'Health digest found staging-failing tests; blocked-session po']
CHECKS []                       # the staging check never ran
BUS    [WakeAgentCommand(agent_id='delivery-manager', item='health')]
```

`test_should_not_re_item_a_healed_acked_agent_row_on_a_non_due_pass` misses this: it has no *other* new
Agent row, so the early branch returns before `_write`.

**Smallest fix.** Decide `new` from the freshly read rows only, while recording the carried set. Pass
the candidate tuple into `_write` (`agents` for the early pass, `problems` for the scheduled pass) and
call `new_problems(previous, candidates, held)`. The digest still records `problems`.

### E2 — medium, real — the PO help-request route asks the DM, not the Review Lead

`skills/factory-po/SKILL.md:366-367`

```markdown
   missing one answers `CF401`. Ask the Review Lead for that review with one `SendMessage` message item,
   or with `celestia help-request open` when the review is the blocker; the Review Lead answers you. Its
```

The help ladder does not route a PO request to the Review Lead.
`shared/domain/rules/help_ladder.py:48` sets `START_STEP["po"] = HelpStep.DELIVERY_MANAGER`, and
`helpers_for` returns `("delivery-manager",)` (verified at the head). So `celestia help-request open`
asks the DM. The Review Lead is not a helper at that step, and `may_answer` refuses it there; it is
allowed only at `higher` after a 5-awake-minute move-up, and `_ring` at that step rings only the DM.

**Scenario.** "The review is the blocker", so the PO takes the named alternative. The item lands in the
DM's inbox. The Review Lead cannot answer it and is not rung. The ask waits at least 5 awake minutes and
then depends on the DM relaying it. The text's promise, "the Review Lead answers you", is false.

**Smallest fix.** Remove the help-request alternative from this sentence, or say the request opens at
the DM step and the PO moves it up. Do not claim the Review Lead answers directly.

### E3 — medium, real — a `SendMessage` answer leaves the PO's help request open

`skills/factory-review-lead/SKILL.md:92-93`

```markdown
or the Delivery Manager asks you to review a Plan PR, answer that asker with one `SendMessage` or
`celestia help-request reply`, then post one `celestia review verdict` with no `story_id`; the verdict
```

`SendMessage` writes a `message` item. It does not write `help.replied`, so the request stays `open`.
`AdvanceHelpClocksUseCase` then moves it up after 5 awake minutes. From `higher` it writes a notice:
"A Help Request ran out at step higher: ask the User as one Escalation". The helper is live, so
`unanswered_help_requests` does not flag it either.

**Scenario.** The PO opens a help request (the E2 path). The Review Lead answers with `SendMessage`,
because the text allows it. Five minutes later the runner escalates an already-answered request to the
User.

**Smallest fix.** Pair the form to the ask: a `SendMessage` ask gets `SendMessage`; an open help request
gets `celestia help-request reply`, which closes it.

### E4 — low, real — the PO asks for a merge the DM already owns

`skills/factory-po/SKILL.md:369`

```markdown
   Ask the Delivery Manager for the merge after that verdict lands.
```

The DM skill (`factory-delivery-manager/SKILL.md:310-312`) already tells the DM to "request the merge on
its `approve` verdict". The PO cannot see the verdict item; it waits on the Review Lead's answer, which
may be a `send-back`. So the PO can ask for a merge on a non-approve verdict, and on an approve verdict
the DM gets a second, redundant merge request with a different `request_id` after its own merge.

**Smallest fix.** Delete the sentence and let the PO wait for the DM's `merged` item, or make the ask
conditional on an `approve` answer and say the DM owns the merge.

### E5 — low, real — "oldest child command" has no start time

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:245-252`, text at
`shared/domain/rules/health_digest.py:184`

```python
            for pid in self._process.children(session.pid):
                command = self._process.command_of(pid)
                if command:
                    return command
```

```python
                f"oldest child command: {command}",
```

`ProcessApi.children` promises no order. `PosixProcessApi.children` returns `ps -A -o pid=,ppid=` order,
which is PID order. The first child is usually the oldest, but PID reuse can invert that. The new test
`test_should_name_the_oldest_of_two_child_commands` passes `[9001, 9002]` in that order, so it proves
"first", not "oldest".

**Scenario.** A pid-reusing host: the busy Agent's newer child has a lower PID. The report names the
newer command as the oldest, which misleads the DM.

**Smallest fix.** Name it "a child command" and relax the AC wording, or add a start-time field to
`ProcessApi` and pick the earliest.

### E6 — low, theoretical — a relaunch loop hides a stalled busy Agent

`runtime/celestia/shared/domain/rules/health_digest.py:174`

```python
        since = max(moment, growth, session.started_at)
```

`started_at` is rewritten on every relaunch, so each restart gives a fresh progress window. A restarter
faster than `busy_no_progress_min` (a runtime deploy loop, an RSS-triggered restart loop) keeps
`stalled` under the threshold, and no row names the Agent. Today the resume budget stops early-crash
loops after one retry, so this needs an outside restarter. No relaunch counter guards it.

**Smallest fix.** Count relaunches since the oldest unacked item, and report when the count crosses a
small limit.

### E7 — low, theoretical — an early digest can mark a dependency consumed

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:963-972` (unchanged code, new
record population)

```python
            if record.kind != HEALTH_DIGEST or not _newer(record.time, merged):
```

An early digest carries `problems_in(previous)` forward. `_consumed_dependencies` reads every digest
newer than a merge and collects `dependency-changed` subjects. An early digest written after a merge can
carry a `dependency-changed` problem that a previous digest already reported, so a later lost dependency
write for that Story is skipped. Needs a lost write plus a repeat dependency change in the carry window.

**Smallest fix.** Ignore `runner:health-early:` digests in `_consumed_dependencies`.

### E8 — low, doc only — the helper docstring contradicts the new subject

`runtime/celestia/shared/domain/rules/health_digest.py:134`

```python
    """Every open Help Request whose helper has no live session; the subject is the missing helper."""
```

The subject is now `f"{helper}:{request.id}"` (line 139). Correct the docstring.

## Paths checked with no defect

- A scheduled digest starved by the early name: `EARLY_DIGEST_PREFIX` matches what `digest_record`
  writes; an old `runner:health:` record counts as scheduled; no early-only log can persist.
- Heal then break, and ack then break, for an Agent row: re-read each loop; held only while the item is
  unacked. Both behave.
- Session starts and sleeps before the first read: `awake_since` plus `started_at` give a zero window.
- Missing transcript after a fresh start: `last_growth` None falls back to `started_at`.
- Two help requests one second apart: unique record ids and unique subjects.
- Early digest then later scheduled digest: the gate uses the scheduled record; `previous` still drives
  what is new.
- `record.request_id` is a string on every writer path; the schema allows `runner:health-early:`.
