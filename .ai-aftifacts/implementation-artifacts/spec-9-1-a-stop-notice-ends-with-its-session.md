---
id: '9.1'
title: 'A stop notice ends with its session'
status: 'in-review'
epic: '9'
review_loop_iteration: 3
baseline_commit: '592cef8b91b9ce5d316ae937c3a3e906ea169a78'
---

# 9.1 A stop notice ends with its session

Source: `epics.md:2218-2244`. Requirements: FR-36, NFR-4. Capability: CAP-1
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:31-42`). Decisions: AD-1, AD-10, D1, D5, D17,
RD-4.

As the User,
I want a resumed Agent to ignore a shutdown notice written for an earlier session,
So that `stop` then `start` gives me a court that takes work instead of one that thinks it is still ending
(FR-36, NFR-4).

## Story

A stop wrote one `notice` item per session, and the item named no session. A resumed Agent kept its id,
so `agent.inbox` could not tell the stop that ended its last run from a stop for this one, and returned
the old notice for ever (D1, RD-4). `control.start` launched the shared Agents only, so an open Lab's App
Validator stayed down after a stop (D17). The holdout rule matched the text, so a `Bash` command with an
exclude pathspec for the folder was denied as a read (J18, AD-10).

Now every shutdown notice carries `inbox.item.session_id`. `agent.inbox` hides and acks a notice written
before the caller's latest `session.started`, and acks it in the same write as the items it returns.
`start` reads `labs.jsonl` and brings every open Lab's App Validator back. A Bash exclude pathspec
(`:!`, `:(exclude)`) is dropped before the holdout match.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | `celestia stop` with five live sessions | each `shutdown` notice carries its `session_id` in `inbox.item.session_id` | `epics.md:2224-2226` |
| 2 | a shutdown notice written before a session's latest `session.started` | the fresh or resumed session gets the next item, the notice is acked and not returned, within one tick | `epics.md:2228-2231` |
| 3 | a shutdown notice written after the session's latest start | it is returned, and the Agent does its final save and ends | `epics.md:2233-2234` |
| 4 | `labs.jsonl` holds an open Lab whose App Validator has no live session | `start` relaunches it (resuming its transcript when one exists) before it answers and names it | `epics.md:2236-2239` |
| 5 | a Bash command with an exclude pathspec for the holdout folder | no deny, no `guard.alert`, no `holdout_read` mark | `epics.md:2241-2243` |

## AC to test

| AC | Test |
| --- | --- |
| 1 | `modules/control/usecases/test_stop_factory_usecase.py` — `test_should_put_the_session_id_in_every_stop_notice_when_five_sessions_live`; the restart and Epic restart cases assert `session_id`; `test_stop_session_usecase.py` covers a Lab destroy |
| 2 | `modules/talk/usecases/test_read_inbox_usecase.py` — `test_should_hide_and_ack_a_shutdown_notice_older_than_the_callers_latest_start_when_the_session_resumes`, the same-id new-start case and the legacy no-`session_id` case; `shared/domain/rules/test_inbox.py` for the two rules |
| 3 | `test_should_return_a_notice_written_after_the_latest_start_when_the_session_ends`; `test_should_return_a_notice_when_the_session_has_no_start_record` |
| 4 | `modules/control/usecases/test_start_factory_usecase.py` — the open-Lab launch and resume, the fresh launch, the closed Lab, the live Validator and the corrupt `labs.jsonl` cases |
| 5 | `modules/guarding/usecases/test_check_tool_use_usecase.py` — the `:!` and `:(exclude)` cases and a command that still reads beside one; `shared/domain/rules/test_holdout_path.py` for the stripped strings |

## Implementation Notes

- **Notice.** `control.notices.send_notice` and `rules.inbox.notice` take an optional `session_id` and add
  the field only when given. Stop, Epic restart, runtime/signal restart and a single session end pass the
  session's id; pause, resume and budget notices pass none.
- **Inbox.** `ReadInboxRequest.of` carries `Caller.session_id`. `ReadInboxUseCase` reads the caller's
  `sessions.jsonl`, takes `latest_session_start`, and drops from the answer every shutdown notice whose
  `session_id` differs or whose time is before that start. The ack still lists every unacked item, so one
  write both returns and acknowledges. A notice with no `session_id`, a non-notice item, a session with no
  start record, and a session log that does not read are shown: the rule hides only what it can prove is
  old, and a log fault never blocks work delivery.
- **start.** `StartFactoryUseCase` takes the record repository, reads `labs.jsonl` after the shared
  Agents, and for each open Lab takes the newest `session.started` id from the Validator's own log when
  the stop left no registry entry, checks that id against the live listing and its lock, builds
  `relaunch_command` for `work/<lab>/validator`, keeps the Lab's stored `validator_name`, and appends the
  returned name to the headline. A missing or empty worktree is one `lab-worktree:<lab>` problem and that
  Lab is skipped; a refused launch or unreadable lock is one `lab-launch:<lab>` problem and the next Lab
  still runs, so `_hold_awake` and the "Agents running" answer always follow. A `labs.jsonl` that does not
  read opens `labs` and launches nothing; a torn line opens it too, trusts the complete records, skips the
  torn tail, launches the Labs read whole, and a torn `lab.destroyed` removes its Lab. The message names
  how many readable Labs actually started. A damaged sessions log opens `sessions:<agent>` and starts
  fresh, never an older id; a later successful start clears it, as a closed Lab does. A live Validator
  clears `lab-worktree:<lab>` only when its folder is a worktree again.
- **Guards.** `strip_exclude_pathspecs` drops `:!<path>`, `:^<path>` and a `:(…)` magic list whose items
  include the whole word `exclude` from a `Bash` command, including inside a nested shell, before
  `is_holdout`; `:(attr:exclude)` names an attribute and stays. `first_holdout` and every non-`Bash`
  input keep the exact text.

## Verification

Branch `feat/9-1-stop-notice-session`, from `main` at `592cef8b`.

**Red before the fix.** The first test failed at the missing field:

```text
E       TypeError: ReadInboxRequest.__init__() got an unexpected keyword argument 'session_id'
```

**Commands:**

- `uv run --no-project --with ruff==0.17.3 ruff format --check` — 1141 files already formatted.
- `uv run --no-project --with ruff==0.17.3 ruff check` — All checks passed.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` —
  6413 passed.
- `node --test "installer/**/test_*.mjs"` — 36 passed.

**UAT:** `TC-9.1-01` is written and **NOT RUN**: it is drivable on `factory-lab` but no court was started
for this Story. Run folder: none. The case asserts the Validator's resumed id and AC-5's
exclude-pathspec hook answer, alert absence and `holdout_read` absence.

**Fix round 1** added the session-log resume after a stop, the missing-worktree skip, the guarded session
read, the wrapped Lab refusal, the cleared health rows, torn-line detection, the combined exclude magic,
and the binding, non-notice, two-Lab and held-lock tests.

**Fix round 2** isolated each Lab's refusal and lock probe, made a torn line byte-safe and trusted only
whole records, opened a sessions-log problem with a fresh start, chose the newest readable start, and
closed the `attr:exclude`, nested-shell, empty-worktree and stale-row lows.

**Fix round 3** let a kind-less torn tail leave the whole records trusted, cleared `sessions:<agent>` on a
successful or closed start, re-checked the worktree before clearing its row on the live path, worded the
`labs` message from the launches that happened, and stripped git's `:^` exclude magic.

## Open Questions

None. The `labs.jsonl` decision is settled: a corrupt file opens one health problem and never refuses the
start.
