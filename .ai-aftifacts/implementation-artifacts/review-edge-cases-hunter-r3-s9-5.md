# Edge Cases Hunter — Story 9.5, round 3

Base `90d8138d`; head `c466acc2`; context base `c1b09141`. Lens: path enumeration only.
Round-2 rows live in `triage-9-5-r2.md`; no fixed row is re-reported. No file edited.

## How this run was checked

- Head tree from `git archive c466acc2`; targeted suites at the head: 52 passed
  (`test_run_health_digest_usecase.py` 43, `test_posix_process_api.py` 9).
- Four throwaway probes (not committed): a German `ps` table; a non-due pass with two new
  `blocked-session` rows and one acked scheduled row; two registry rows for one `agent_id`; the
  `new_problems` gate against an older held digest.

## Round-3 fix check (rows this lens touched)

| Row | Verdict |
| --- | --- |
| Z1 item only the re-read rows | Holds. Probe: previous names `stale-claim`, its item acked, two new `blocked-session` rows → one item `blocked-session po; blocked-session architect`, one wake, digest carries `stale-claim` without iteming it. |
| Z2 route the PO ask to the Review Lead | Addressee fixed by `SendMessage`; the ask is now invisible to the digest — H1 below. |
| Z4 liveness on the new rows | Holds. A dead `busy`/`blocked` entry writes no row; `command_of` matches `--session-id`, so a reused pid reads dead. |
| Z6 oldest child by start time | Holds in a C locale; fails under a non-English `LC_TIME` — H2 below. |

## Findings

### H1 — medium, real — a PO `SendMessage` to a Review Lead with no live session waits unseen

`skills/factory-po/SKILL.md:366-367`

```markdown
   missing one answers `CF401`. Ask the Review Lead for that review with one `SendMessage` to its display
   name; the Review Lead answers you. `celestia help-request open` from you starts at the Delivery
```

`SendMessage` writes no `help.opened` record, so `unanswered_help_requests` cannot see it, and the PO is
`idle` after it sends (not `blocked`/`waiting`), so `blocked_sessions` cannot see it either. The only health
rows for a missing owner are the Lab's App Validator (`stuck-lab`) and open help requests.

**Failing scenario.** The Review Lead session is down (crashed, stopped, or before its first
`SessionStart`). The PO asks for the Plan review with `SendMessage`. The message is undeliverable or
errors, the PO ends its turn, and no digest row names the Review Lead. The Plan PR waits until the User
notices. That is the exact class this Story exists to remove, reopened on a non-Lab path.

**Smallest fix.** Give the PO ask a form the digest can read: keep `celestia help-request open` with the
ladder routed to the Review Lead (the Z2 alternative), or add a health row that flags an unacked `message`
item whose target has no live registry session. At minimum, tell the PO to open a help request when the
Review Lead does not answer.

### H2 — low, real — `ps -o lstart` parses only in the C locale, so a non-English month drops the start time

`runtime/celestia/shared/api/impl/posix_process_api.py:33` and `:97`

```python
                ["ps", "-A", "-o", "pid=,ppid=,lstart="],
```

```python
        return datetime.strptime(" ".join(text.split()), "%a %b %d %H:%M:%S %Y").astimezone()
```

`ps` localizes `lstart` from `LC_TIME`; `datetime.strptime` uses the C locale (the runtime never calls
`locale.setlocale`, confirmed). With `LC_ALL=de_DE.UTF-8`, `ps` prints `Di.  1 Dez. …` and `_started_at`
returns `None` for every row. The sort then falls back to `datetime.max`, i.e. `ps` order (pid order).

**Failing scenario.** The runner or CLI inherits a non-English `LC_TIME`. Probe: input `200 … 11:00 Dez`
and `300 … 10:00 Dez` returns `[200, 300]`, though `300` is older. `_oldest_child` names the newer
command as the oldest, which misleads the DM.

**Smallest fix.** Run `ps` with `env={**os.environ, "LC_ALL": "C"}`, or sort by `ps -o etimes=` (elapsed
seconds, locale-free) descending.

### H3 — low, real — `new_problems` re-items a problem held by an older digest

`runtime/celestia/shared/domain/rules/health_digest.py:317`

```python
        if (problem.check, problem.subject) not in named or (problem.check, problem.subject) not in still_held
```

`named` is the latest digest only; `still_held` is every unacked item's digest. The `or` makes a problem
new whenever it is absent from `named`, even when `still_held` already carries an unacked item for it.
So a problem that the latest digest dropped (healed, or a stale registry entry skipped by `is_live`) and
that returns is itemed and woken again while the older item still rides. Probe: `previous` names no
problem, `held` names `stale-claim 4-11`, current has it → `new_problems` returns it.

**Failing scenario.** A `hung-session`/`blocked-session` entry is itemed; its item is unacked; the entry
goes stale and a scheduled digest writes `ok` without it (the digest drops it); the entry returns on a
non-due pass. The DM gets a second item for the same problem, plus a wake, while the first is unacked.

**Smallest fix.** Use `(problem.check, problem.subject) not in still_held` for both cases: `held is None`
already sets `still_held = named`, so the first clause is redundant and is the bug.

### H4 — low, theoretical — a duplicate key in the non-due `agents` tuple is itemed twice

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:122`

```python
            new = new_problems(previous, agents, held)
```

`agents` is not deduped before `new_problems`; only the recorded `problems` is deduped at line 125. A
duplicate `(check, subject)` in `agents` (two registry rows for one `agent_id`, both live and blocked)
gives one digest entry but an item summary naming it twice. Probe: digest `[{'check':'blocked-session',
'subject':'po'}]`, item `Health digest found blocked-session po; blocked-session po`.

**Smallest fix.** Pass `dedupe(agents)` into `new_problems` (or dedupe inside `new_problems`).

## Hunt items checked with no defect

| Hunt | Result |
| --- | --- |
| A child ends between the list and the read | Handled: `command_of` returns `None` for a gone pid, `_oldest_child` continues to the next child (`posix_process_api.py` `command_of`; use case `:256-259`). |
| A registry entry with a live pid but no session | Handled: `is_live` requires `--session-id <id>` in `command_of` when no lock is held; a reused pid reads dead (`live_session.py:20-25`). The lock fd is inherited across `exec` (`factory_exec.py:50`), so the lock matches the live `claude`. |
| A non-due pass with two new Agent rows and one acked | Handled (probe): one item naming both, one wake, the acked scheduled row carried without a new item. |
| A Review Lead that answers twice | Handled: a second `help-request reply` on a closed request raises `STATE_MOVE_INVALID`; a repeated `SendMessage` writes no runner state. `reply_help_usecase.py:63-67`. |
| A stale entry that returns | Detection is correct (skipped while dead, new on return); the duplicate-item consequence is H3. |
| A gated set with a duplicate key | The held/named interaction is H3; the cosmetic duplicate name is H4. |

## Paths with no defect

- `last_scheduled_digest` prefix matches `digest_record`'s `runner:health-early:`; an older
  `runner:health:` record counts as scheduled; `digest_due(None)` still runs the scheduled pass first.
- Non-due pass with an unreadable DM inbox: `held` `None` makes every named problem held; a genuinely new
  row is still itemed.
- `_write` refuses no item and writes no digest on a refused item, so the next pass retries.
- `_agent_rows` returns only the fault row when `labs.jsonl`/`sessions.json` does not read.
