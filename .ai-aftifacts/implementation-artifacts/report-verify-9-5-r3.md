# Verify report — Story 9.5, round 3 (final)

Verifier session `verifier-9-5`, independent of the builder. Model deepseek-v4.1-flash, effort medium.
Date 2026-12-05.

## Object

| Item | Value |
| --- | --- |
| Branch | `feat/9-5-no-work-waits` |
| Head | `c466acc2` |
| Base | `c1b09141` (`git merge-base`) |
| Round-2 head | `90d8138d` |
| Triage | `.ai-aftifacts/implementation-artifacts/triage-9-5-r2.md` (Z1-Z7; Z8 accepted) |

I read the object in a fresh detached worktree at `c466acc2`, never the builder's tree.

## Verdict

**PASS.** All four gates pass with the expected count. Z1-Z7 close, and each has a test that turns red when
its fix is removed. AC1-AC6 pass. Two record-accuracy notes and one merge-coordination note follow; no code
defect remains. **Safe to merge**, provided the UAT file is resolved to the corrected `feat/9-4` version.

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | **1138 files already formatted** |
| 2 | `ruff check` | **All checks passed!** |
| 3 | `pytest` | **6257 passed, 0 failed** (360 s) — matches the expected 6257 |
| 4 | `node --test "installer/**/test_*.mjs"` | **36 pass, 0 fail** |

Targeted collection: `test_health_digest.py` 44, `test_run_health_digest_usecase.py` 43,
`test_contacts_seed.py` 4, `test_plan_review_request.py` **24**, `test_health_digest_skill.py` **19**,
`test_posix_process_api.py` 9 — **143 together**; `test_execute_request_usecase.py` 263. The total rose
by 12 from round 2, which is the new-test count (5 + 4 + 2 + 1).

The spec's targeted sentence lists `test_plan_review_request.py` 21 and `test_health_digest_skill.py` 7;
collection says 24 and 19. The sum 143 is right, so the two numbers are typos (finding F1).

## Z1-Z7

| Id | Verdict | Evidence |
| --- | --- | --- |
| Z1 | **PASS** | `_write` now takes `new` (`run_health_digest_usecase.py:126-131, 138-146`). A non-due pass computes `new` over the Agent rows only (`:119-123`); the digest still carries the earlier rows, the DM item does not. `test_should_item_only_the_new_agent_row_when_an_acked_scheduled_row_still_rides_the_digest` (`:1077`) asserts the digest lists `stale-claim` and `blocked-session` while the item names only `blocked-session po` |
| Z2 | **PASS** | PO text asks with `SendMessage` to the Review Lead's display name and warns that a PO `help-request open` starts at the DM (`skills/factory-po/SKILL.md:366-370, 391-396`). `help_ladder.start_step("po")` is `DELIVERY_MANAGER` (`help_ladder.py:48-50`), so the warning is true. Tests `test_plan_review_request.py::test_should_address_the_review_request_to_the_review_lead_not_the_delivery_manager` and the parametrized PO cases |
| Z3 | **PASS** | Review Lead answers a `help` item with `celestia help-request reply`, otherwise `SendMessage` (`skills/factory-review-lead/SKILL.md:91-95`); test param pins the command. `SendMessage` takes a display name only, as the skill header says |
| Z4 | **PASS** | `blocked_sessions` adds `is_live` (`health_digest.py:122-124`); the busy list adds `is_live` (`run_health_digest_usecase.py:207-211`). Tests `:1168` (blocked) and `:1186` (busy) skip a drowned entry |
| Z5 | **PASS** | Non-due AC6 test `:1130` and AC2 test `:1149` seed a digest 14 awake minutes old and still write the row |
| Z6 | **PASS** | `PosixProcessApi.children` asks `ps -o lstart=` and sorts oldest first (`posix_process_api.py:29-48`); `_oldest_child` takes the first (`:250-259`). Tests `test_posix_process_api.py::test_should_list_the_oldest_child_first_when_start_time_disagrees_with_pid_order` and the two-child use-case test `:1045` |
| Z7 | **PASS** | DM skill names `blocked-session` and `hung-session` (`skills/factory-delivery-manager/SKILL.md:490-492`); `test_health_digest_skill.py` params pin both |
| Z8 | **accepted** | The DM owns the merge; the PO's review ask is Z2. No change. |

## Falsification (my own export)

Each mutation applied to the head in my worktree, then `git checkout --` to revert. Every target turned red.

| Id | Mutation | Target test | Result |
| --- | --- | --- | --- |
| Z1 | early `new` recomputed over carried problems | `...item_only_the_new_agent_row...` | **red** |
| Z2 | PO loses "one `SendMessage` to its display name" (both sections) | `test_plan_review_request.py` (3 cases) | **red** |
| Z3 | Review Lead loses `celestia help-request reply` | `test_plan_review_request.py[review-lead reply]` | **red** |
| Z4a | `is_live` dropped from `blocked_sessions` | `...skip_a_blocked_entry_whose_session_is_no_longer_live` | **red** |
| Z4b | `is_live` dropped from the busy list | `...skip_a_busy_entry_whose_session_is_no_longer_live` | **red** |
| Z5a | Agent rows emptied on a non-due pass | `...blocked_session_row_on_a_non_due_pass` | **red** |
| Z5b | same mutation | `...help_request_row_on_a_non_due_pass` | **red** |
| Z6 | `children` keeps raw `ps` order | `...oldest_child_first_when_start_time_disagrees...` | **red** |
| Z7 | DM skill loses the two check names | `test_health_digest_skill.py` (2 cases) | **red** |

## AC verdicts

| AC | Verdict | Evidence |
| --- | --- | --- |
| 1 | **PASS** | `health_digest.py:105-121` one `stuck-lab` naming Story, Lab and owner; `test_health_digest.py:197`; one-loop write `test_run_health_digest_usecase.py:848` |
| 2 | **PASS** | `health_digest.py:128-147` one `health-problem` naming helper and request, with liveness; `test_health_digest.py:227`; non-due wiring `test_run_health_digest_usecase.py:1149` |
| 3 | **PASS** | `health_digest.py:149-188` names Agent, oldest item and oldest child; awake clock; session-start bound; no signal. Oldest child by start time (Z6). Tests `test_health_digest.py:303,351,373`; `test_run_health_digest_usecase.py:876,1045`; no-kill assertions |
| 4 | **PASS** | PO asks with `SendMessage` and warns off `help-request open` (`factory-po/SKILL.md:366-370`); Review Lead answers the asker with `help-request reply` or `SendMessage` (`factory-review-lead/SKILL.md:91-95`); DM merges on the verdict (`factory-delivery-manager/SKILL.md:311-312`); `test_plan_review_request.py:33,55,74,96` |
| 5 | **PASS** | `contacts_seed.lab_lists` symmetric; `execute_request_usecase.py:1615,1627`; `test_contacts_seed.py:58`, `test_execute_request_usecase.py:2070,2087` |
| 6 | **PASS** | `health_digest.py:121-124` reads `BLOCKED` (Claude's `waiting`) with liveness and writes one `blocked-session`; the DM `health` item is the notice; non-due test `test_run_health_digest_usecase.py:1130` |

### Spot checks

- **No process is killed.** `hung_sessions` builds a `Problem`; `_oldest_child` reads `children`/`command_of`
  only. The only `terminate`/`kill` hits in `git diff c1b09141..HEAD -- runtime` are test assertions.
- **The busy wake stays off.** `wake_agent_handler.py:101-103` is comment only; the digest wake still goes
  to the Delivery Manager.
- **No schema change.** `P_HEALTH.schema.json:27-33` already lists the four check values.
- **`children` order.** The only other caller, `advance_stop_usecase.py:123`, kills every child and does
  not depend on order.
- **No stray artifacts.** `git diff --name-only 90d8138d..HEAD` has no design, config or `.pyc` change.

## UAT case and label

The corrected case is `tests/uat/testcases/TC-9.5-01-a-silent-wait-becomes-one-health-problem.md` at
commit `63d7a225` on `feat/9-4-setup-story-reaches-main` (the main working tree). It is sound:

- Scenario 1 reads `registry/sessions.json` with `.sessions[]`, which matches
  `json_registry_repository.py:43,60` (`{"sessions": [...], "updated_at": ...}`). It also counts before and
  after, so a pre-existing `stuck-lab` row cannot pass the wait.
- Scenario 2 uses registry `status == "blocked"` (the status `session_health._status` writes for Claude's
  `waiting`), not the impossible `waiting`.
- The harness gate is **PARTIAL** (Control and Observation), not the earlier overclaim.
- The label is **`NOT RUN` (drivable, unscheduled)**: honest. `test-plan.md:631` carries the same label.

**Finding F2:** the 9.5 branch at `c466acc2` does **not** carry the correction. Its case still has `.[]`,
the `waiting` Given, and the `PASS` gate, and `test-plan.md:631` still says `waiting`. The file is absent at
the base `c1b09141`, so both branches add it; a 9.5 merge will conflict (or regress the case) unless the
corrected `feat/9-4` version wins.

## Findings

**F1 — two targeted counts in the spec are wrong (Low, record).** `spec-9-5...md` says
`test_plan_review_request.py` 21 and `test_health_digest_skill.py` 7; collection is 24 and 19. The "143
together" sum is correct.

**F2 — the UAT correction is only on `feat/9-4` (Low, merge coordination).** The 9.5 branch still holds the
uncorrected case. Resolve the merge in favour of `63d7a225`.

**F3 — UAT still NOT RUN (Low, process).** The case is drivable but no VM run was made. This matches the
case label, so it is honest, not a false PASS.

## Commands run

```text
uv run --no-project --with ruff==0.17.3 ruff format --check        -> 1138 files already formatted
uv run --no-project --with ruff==0.17.3 ruff check                  -> All checks passed!
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -> 6257 passed
node --test "installer/**/test_*.mjs"                              -> 36 pass, 0 fail
```
