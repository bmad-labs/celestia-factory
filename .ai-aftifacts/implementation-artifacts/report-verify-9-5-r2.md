# Verify report — Story 9.5, round 2

Verifier session `verifier-9-5`, independent of the builder. Model deepseek-v4.1-flash, effort medium.
Date 2026-12-05.

## Object

| Item | Value |
| --- | --- |
| Branch | `feat/9-5-no-work-waits` |
| Head | `90d8138d` |
| Base | `c1b09141` (`git merge-base`) |
| Round-1 fix | `90d8138d` on top of `8bd64c25` |
| Triage | `.ai-aftifacts/implementation-artifacts/triage-9-5-r1.md` (W1-W9, W11 in scope; W10 is the case owner's) |

I read the object in a fresh detached worktree at `90d8138d`, never the builder's tree.

## Verdict

**PASS.** All four gates pass with the expected count. All six acceptance criteria keep a test that turns
red when its row or wiring is removed. W1, W3-W9 and W11 close. **W2 closes its high harm (digest
starvation) but not its second sentence**: an acked scheduled problem is still re-named in the DM item
when a new Agent row shares the pass (finding F1, Medium). Safe to merge with that one follow-up.

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | **1138 files already formatted** |
| 2 | `ruff check` | **All checks passed!** |
| 3 | `pytest` | **6245 passed, 0 failed** (438 s) — matches the expected 6245 |
| 4 | `node --test "installer/**/test_*.mjs"` | **36 pass, 0 fail** |

Targeted collection matches the spec: `test_health_digest.py` 44, `test_run_health_digest_usecase.py` 38,
`test_contacts_seed.py` 4, `test_plan_review_request.py` 20, `test_execute_request_usecase.py` 263.
The total rose by 20 from round 1 (5 + 5 + 10), which is the new-test count.

## W1-W9, W11

| Id | Verdict | Evidence |
| --- | --- | --- |
| W1 | **PASS** | `health_digest.py:122` checks `in (SessionStatus.BLOCKED, SessionStatus.WAITING)`; `session_health._status` writes `BLOCKED` for Claude's `waiting` (`session_health.py:55-57`) and no other writer sets it. `test_health_digest.py:289` builds the status through `verdict_for` |
| W2 | **PARTIAL** | Scheduled clock: `last_scheduled_digest` (`health_digest.py:325-336`) and `digest_record(..., scheduled=True)` (`:355`) keep the 15-minute gate off an early write; test `test_run_health_digest_usecase.py:938`. Healed empty pass: gate at `:117` re-checks only `agents`; test `:958`. **Residual F1**: `_write` recomputes `new = new_problems(previous, problems, held)` over the carried union, so an acked scheduled row is re-named in the DM item when an Agent row is new |
| W3 | **PASS** | PO asks with a `message` or `help` item and the Review Lead answers the asker (`skills/factory-po/SKILL.md:391-394`, `factory-review-lead/SKILL.md:89-95`); the verdict still goes to the DM. `celestia help-request open|reply` and `SendMessage` exist in `agent_command_catalog.py:481-565`. Tests `test_plan_review_request.py:33,55,74,96` |
| W4 | **PASS** | `test_run_health_digest_usecase.py:999` writes one `blocked-session` row and one DM `health` item, with the wake; dropping the session input reds it |
| W5 | **PASS** | `test_run_health_digest_usecase.py:1022` seeds `HELP_LOG` and reads the row through `execute`; removing `health_digest.py:126` reds it |
| W6 | **PASS** | `hung_sessions` takes `ClockApi` and measures `awake_since(since)` (`health_digest.py:181`); `test_health_digest.py:351` (490 min wall, 1 min awake) reports nothing |
| W7 | **PASS** | `since = max(moment, growth, session.started_at)` (`health_digest.py:179`); `test_health_digest.py:373` (start `NOW`, 12 min item) reports nothing |
| W8 | **PASS** | Subject is `f"{helper}:{request.id}"` (`health_digest.py:138`); `test_health_digest.py:250` keeps two requests to one gone helper as two problems and two dedupe keys |
| W9 | **PASS** | `test_run_health_digest_usecase.py:1045` gives two children and asserts the oldest command only; `_oldest_child` returns the first child with a command (`:236-245`; `ps` lists pid ascending) |
| W11 | **PASS** | `lab_lists(lab_id)` (`contacts_seed.py:5`); the `_add_lab_contacts` docstring now names `celestia contacts set` (`execute_request_usecase.py:1632`), which exists (`agent_command_catalog.py:479`). `test_contacts_seed.py:63` calls the one-argument form |

## Falsification (my own export)

Each mutation applied to the head in my worktree, then `git checkout --` to revert. Every target turned red.

| Id | Mutation | Target test | Result |
| --- | --- | --- | --- |
| W1 | `BLOCKED` dropped from the status check | `test_health_digest.py::...refresh_maps_it_to_blocked` | **red** |
| W2a | `last_digest` instead of `last_scheduled_digest` | `...fifteen_minute_clock_on_the_last_scheduled_digest` | **red** |
| W2b | gate compares carried + agents | `...not_re_item_a_healed_acked_agent_row_on_a_non_due_pass` | **red** |
| W4 | sessions dropped from `_agent_rows` | `...one_blocked_session_row_and_one_dm_item` | **red** |
| W5 | `found.extend(unanswered_help_requests(...))` removed | `...help_request_to_an_absent_helper` | **red** |
| W6 | wall time instead of `awake_since` | `...count_awake_time_when_the_mac_slept` | **red** |
| W7 | `session.started_at` dropped from `max` | `...start_the_progress_window_at_the_session_start` | **red** |
| W8 | subject back to `helper` | `...two_help_requests_to_one_gone_helper` | **red** |
| W9 | children iterated in reverse (newest) | `...oldest_of_two_child_commands` | **red** |
| W11 | `lab_lists` back to four parameters | `test_contacts_seed.py::...lab_members_and_the_dm` | **red** |
| W3 | PO skill loses "`message` or `help` item" | `test_plan_review_request.py::...plan_section[...]` | **red** |

## AC verdicts

| AC | Verdict | Evidence |
| --- | --- | --- |
| 1 | **PASS** | `health_digest.py:105-121` one `stuck-lab` naming Story, Lab and owner; `test_health_digest.py:197`; one-loop write `test_run_health_digest_usecase.py:848` |
| 2 | **PASS** | `health_digest.py:128-147` one `health-problem` naming helper and request; `test_health_digest.py:227`; wiring `test_run_health_digest_usecase.py:1022` (W5) |
| 3 | **PASS** | `health_digest.py:149-188` names Agent, oldest item and oldest child; awake clock (W6) and session start bound (W7); no signal. `test_health_digest.py:303,351,373`; `test_run_health_digest_usecase.py:876,1045` |
| 4 | **PASS** | PO asks with a `message`/`help` item and the Review Lead answers (`factory-po/SKILL.md:391-394`, `factory-review-lead/SKILL.md:89-95`); DM merges on the verdict (`factory-delivery-manager/SKILL.md:311-312`); `test_plan_review_request.py:33,55,74,96` |
| 5 | **PASS** | `contacts_seed.lab_lists` symmetric (`:5-20`); `execute_request_usecase.py:1615,1627` tops up and keeps existing lists; `test_contacts_seed.py:58`, `test_execute_request_usecase.py:2070,2087` |
| 6 | **PASS** | `health_digest.py:121-124` reads `BLOCKED` (Claude's `waiting`) and one `blocked-session`; `test_health_digest.py:289`; one DM `health` item `test_run_health_digest_usecase.py:999` (W4) |

### Spot checks

- **No process is killed.** `hung_sessions` builds a `Problem`; `_oldest_child` reads `children`/`command_of`
  only. The only `terminate`/`kill` hits in `git diff c1b09141..HEAD -- runtime` are the test assertions.
- **The busy wake stays off.** `wake_agent_handler.py:101-103` is comment only; the digest wake still goes
  to the Delivery Manager.
- **No schema change.** `P_HEALTH.schema.json:27-33` already lists the four check values.
- **No stray artifacts.** `git diff --name-only 8bd64c25..HEAD` has no design, config or `.pyc` change.

## Findings

**F1 — W2 residual (Medium).** On a non-due pass with at least one new Agent row, `_write` computes
`new = new_problems(previous, problems, self._held(digests))` where `problems = dedupe((*problems_in(previous),
*agents))` (`run_health_digest_usecase.py:115-119, 139-146`). An acked scheduled problem that is still in
`problems_in(previous)` is therefore "new" again and enters the DM item, although the fix comment says it
"waits for the next scheduled digest to prove it still stands". My probe (scheduled digest 14 min ago names
`stale-claim 9-9`, item acked, one `BLOCKED` Agent) produced:

```text
Health digest found stale-claim 9-9; blocked-session po
```

The same applies to a healed Agent row when another Agent row is new. The gate at `:117` already computes
the correct set (`new_problems(previous, agents, held)`); `_write` should take that set instead of
recomputing over the carried union. It self-clears at the next due pass, so it is a false re-report, never a
silent wait.

**F2 — UAT still NOT RUN (Low, process).** `TC-9.5-01` stays `NOT RUN` with the harness gate marked PASS.
Section 15 of `AGENTS.md` asks for a VM run at the end of the Story.

**Note — count correction.** Round 1 said the delivery suite had 267 tests; it has 263. No test file changed
between `8bd64c25` and `90d8138d`, so 267 was a typo, now corrected.

**Note — W10 out of scope.** The UAT case's `jq`/Given and the harness gate belong to the case owner; I did
not check them here.

## Commands run

```text
uv run --no-project --with ruff==0.17.3 ruff format --check        -> 1138 files already formatted
uv run --no-project --with ruff==0.17.3 ruff check                  -> All checks passed!
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -> 6245 passed
node --test "installer/**/test_*.mjs"                              -> 36 pass, 0 fail
```
