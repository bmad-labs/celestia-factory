# Verify report — Story 9.5, final confirmation

Verifier session `verifier-9-5`, independent of the builder. Model deepseek-v4.1-flash, effort medium.
Date 2026-12-05.

## Object

| Item | Value |
| --- | --- |
| Branch | `feat/9-5-no-work-waits` |
| Head | `102c612c` |
| Base | `c1b09141` (`git merge-base`) |
| Round-3 head | `c466acc2` |
| Sources | `report-verify-9-5-r3.md`, `review-verification-gap-finder-r3-s9-5.md`, `review-edge-cases-hunter-r3-s9-5.md` |

I read the object in a fresh detached worktree at `102c612c`, never the builder's tree.

## Verdict

**PASS.** All four gates pass with the expected count. AA1-AA7 close and each has a test that turns red
when its fix is removed. AC1-AC6 pass. No code defect remains. **Safe to merge.**

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | **1138 files already formatted** |
| 2 | `ruff check` | **All checks passed!** |
| 3 | `pytest` | **6263 passed, 0 failed** (372 s) — matches the expected 6263 |
| 4 | `node --test "installer/**/test_*.mjs"` | **36 pass, 0 fail** |

## AA1-AA7

| Id | Verdict | Evidence |
| --- | --- | --- |
| AA1 | **PASS** | The two non-due tests assert `saved.request_id.startswith("runner:health-early:")` and `checks.asked == []` (`test_run_health_digest_usecase.py:1124,1146`). The early id comes from `digest_record(..., scheduled=False)` (`health_digest.py:379`) and the gate uses `last_scheduled_digest` (`:349`) |
| AA2 | **PASS** | Both PO sections hold the exact sentence `Ask the Review Lead ... with one \`SendMessage\` to its display name` (`skills/factory-po/SKILL.md:366,393`); `or with \`celestia help-request open\`` is absent and the refused leg appears only as the warning. Tests `test_plan_review_request.py:57,70` |
| AA3 | **PASS** | The corrected `TC-9.5-01` and `test-plan.md:631` are byte-identical to `63d7a225` (`git diff --quiet 63d7a225 102c612c -- tests/uat/...` = clean). Label: **`NOT RUN (drivable, unscheduled)`**, harness gate **PARTIAL**. `.sessions[]` and `status == "blocked"` match `json_registry_repository.py:43,60` and `session_health.py:55-57` |
| AA4 | **PASS** | `unanswered_messages` (`health_digest.py:152-172`) reports every unacked `message` item for a non-live Agent, keyed by Agent and item. `_agent_rows` reads a non-live Agent's inbox too (`run_health_digest_usecase.py:214-240`). `post_to_channel._item` writes `item: "message"` and `to: receiver` (`post_to_channel_usecase.py:68-80`), so the row fires on a real Channel post. Test `:1213` |
| AA5 | **PASS** | `_elapsed_seconds` parses `[[dd-]hh:]mm:ss` (`posix_process_api.py:93-107`); `children` sorts by `-elapsed` so the oldest is first (`:29-48`). Tests `test_posix_process_api.py:26,41`; the two-child use-case test `:1045` |
| AA6 | **PASS** | `new_problems` uses `still_held` alone (`health_digest.py:327-338`), so a problem an older unacked digest holds is not re-itemed. `agents = dedupe(self._agent_rows())` (`run_health_digest_usecase.py:118`) names a duplicate Agent once. Tests `test_health_digest.py:603`, `test_run_health_digest_usecase.py:1240` |
| AA7 | **PASS** | Review Lead answers `celestia help-request reply` **when its item is a help request**, otherwise `SendMessage` (`skills/factory-review-lead/SKILL.md:91-95`). Test param in `test_plan_review_request.py` pins the condition |

## Falsification (my own export)

Each mutation applied to the head in my worktree, then `git checkout --` to revert. Every target turned red.

| Id | Mutation | Target test | Result |
| --- | --- | --- | --- |
| AA1 | `digest_record(..., not scheduled)` (early id becomes scheduled) | `...blocked_session_row_on_a_non_due_pass` | **red** |
| AA2 | reinsert `or with \`celestia help-request open\`` in the Plan section | `...not_readmit_the_help_request_leg...plan_section` | **red** |
| AA4 | drop the `unanswered_messages` row | `...report_a_message_item_when_its_agent_has_no_live_session` | **red** |
| AA5 | parser accepts only the two-part form | `...read_a_days_elapsed_time_without_a_locale` | **red** |
| AA6 | re-add `not in named or ...` | `...not_re_item_a_problem_an_older_digest_still_holds...` | **red** |
| AA6b | drop `dedupe` around `_agent_rows` | `...name_a_duplicate_agent_once...` | **red** |
| AA7 | drop the help-item condition | `test_plan_review_request.py[reply when help item]` (2 cases) | **red** |

## AC verdicts

| AC | Verdict | Evidence |
| --- | --- | --- |
| 1 | **PASS** | `health_digest.py:105-121` one `stuck-lab` naming Story, Lab and owner; `test_health_digest.py:197`; one-loop write `test_run_health_digest_usecase.py:848` |
| 2 | **PASS** | `health_digest.py:128-147` one `health-problem` naming helper and request, with liveness; `test_health_digest.py:227`; non-due wiring `test_run_health_digest_usecase.py:1146` |
| 3 | **PASS** | `health_digest.py:174-213` names Agent, oldest item and oldest child; awake clock; session-start bound; no signal. Oldest child by elapsed time. Tests `test_health_digest.py:303,351,373`; `test_run_health_digest_usecase.py:876,1045`; no-kill assertions |
| 4 | **PASS** | PO asks with the exact `SendMessage` sentence and refuses the help leg; Review Lead answers the asker with `help-request reply` for a help item; DM merges on the verdict (`factory-delivery-manager/SKILL.md:311-312`); `test_plan_review_request.py:33,57,70,83,105` |
| 5 | **PASS** | `contacts_seed.lab_lists` symmetric; `execute_request_usecase.py:1615,1627`; `test_contacts_seed.py:58`, `test_execute_request_usecase.py:2070,2087` |
| 6 | **PASS** | `health_digest.py:121-124` reads `BLOCKED` (Claude's `waiting`) with liveness and writes one `blocked-session`; the DM `health` item is the notice; non-due test `test_run_health_digest_usecase.py:1124` |

### Record counts

Targeted: `test_health_digest.py` 45, `test_run_health_digest_usecase.py` 45, `test_contacts_seed.py` 4,
`test_plan_review_request.py` 26, `test_health_digest_skill.py` 19, `test_posix_process_api.py` 10 —
**149 together**; `test_execute_request_usecase.py` 263. The spec's round-3 numbers now match collection.
Total rose by 6 from round 3 (6263 = 6257 + 6).

### Spot checks

- **No process is killed.** `hung_sessions` builds a `Problem`; `_oldest_child` reads
  `children`/`command_of` only. The only `terminate`/`kill` hits in `git diff c1b09141..HEAD -- runtime`
  are test assertions.
- **The busy wake stays off.** `wake_agent_handler.py:101-103` is comment only; the digest wake goes to
  the Delivery Manager.
- **No schema change.** `P_HEALTH.schema.json:27-33` already lists the check values.
- **`children` order.** The only other caller, `advance_stop_usecase.py:123`, kills every child and does
  not depend on order.
- **No stray artifacts.** `git diff --name-only c1b09141..HEAD` has no `.pyc`, `runtime/config/` or
  `planning-artifacts/` change.

## Findings

None blocking.

**Observation O1 (Low, not proven).** The `message` row needs the recipient to stay in the registry. A
stopped Agent whose entry is removed by `advance_stop_usecase.py:129` is not reported. This is a deliberate
stop the DM starts, so it is not a silent wait. A real stopped session's registry lifetime, and a real
`SendMessage` → `post_to_channel` write, were not observed; the tests seed both.

**Observation O2 (Low).** `TC-9.5-01` remains `NOT RUN` (drivable, unscheduled) with a PARTIAL gate. The
label is honest; no VM run was made.

## Commands run

```text
uv run --no-project --with ruff==0.17.3 ruff format --check        -> 1138 files already formatted
uv run --no-project --with ruff==0.17.3 ruff check                  -> All checks passed!
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -> 6263 passed
node --test "installer/**/test_*.mjs"                              -> 36 pass, 0 fail
```
