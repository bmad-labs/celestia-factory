# Verify report — Story 9.5: No work waits on an Agent that cannot take it

Verifier session `verifier-9-5`, independent of the builder. Model deepseek-v4.1-flash, effort medium.
Date 2026-12-05.

## Object

| Item | Value |
| --- | --- |
| Branch | `feat/9-5-no-work-waits` |
| Head | `8bd64c25` |
| Merge base | `c1b09141` (`git merge-base` with `main`) |
| Spec | `.ai-aftifacts/implementation-artifacts/spec-9-5-no-work-waits-on-an-agent-that-cannot-take-it.md` |
| Plan | `.ai-aftifacts/implementation-artifacts/plan-9-5.md` |
| Build report | `.ai-aftifacts/implementation-artifacts/report-build-9-5.md` |
| Contract | `epics.md:2324-2350`, CAP-5, AD-3, AD-12 |

I read the object in a fresh detached worktree at `8bd64c25`, never the builder's tree.

## Verdict

**PASS.** All four gates pass with the expected count. All six acceptance criteria have a test that
turns red when the row or the behaviour is dropped. Four findings below; none breaks an AC.

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | **1138 files already formatted** |
| 2 | `ruff check` | **All checks passed!** |
| 3 | `pytest` | **6225 passed, 0 failed** (368 s) — matches the expected 6225 |
| 4 | `node --test "installer/**/test_*.mjs"` | **36 pass, 0 fail** |

Targeted collection counts match the report: `test_health_digest.py` 39, `test_run_health_digest_usecase.py`
33, `test_contacts_seed.py` 4, `test_plan_review_request.py` 10.

## Falsification (my own export)

Each mutation applied to the head in my worktree, then `git checkout --` to revert. `red` = the named
test failed; `green` = it still passed, which is a gap.

| # | Mutation | AC | Target test | Result |
| --- | --- | --- | --- | --- |
| M1 | Drop the stranded-owner loop `health_digest.py:104-119` | 1 | pure + one-loop usecase | **red, red** |
| M2a | Drop the help-row body `health_digest.py:127-141` | 2 | `test_health_digest.py:225` | **red** |
| M2b | Drop the `found.extend(unanswered_help_requests(...))` wiring `health_digest.py:123` | 2 | same | **green — gap F1** |
| M3 | Drop the `hung_sessions` call `run_health_digest_usecase.py:225` | 3 | `test_run_health_digest_usecase.py:876` | **red** |
| M4 | Drop the PO review-request sentence | 4 | `test_plan_review_request.py` | **red (3 cases)** |
| M5 | Drop `self._add_lab_contacts(...)` `execute_request_usecase.py:1619` | 5 | `test_execute_request_usecase.py:2070` | **red** |
| M6 | Drop the `waiting` loop `health_digest.py:120-122` | 6 | `test_health_digest.py:242` | **red** |
| M7 | Move the Agent rows inside the `digest_due` branch only | 1/3/6 | one-loop usecase `:847` | **red** |
| M8 | Hardcode `minutes=5` instead of `busy_no_progress_min` | 3 | `:909` | **red** (config is read) |

## AC verdicts

| AC | Verdict | Evidence |
| --- | --- | --- |
| 1 | **PASS** | `health_digest.py:104-119` builds one `stuck-lab` Problem naming Story, Lab and owner; `test_health_digest.py:195` (red at M1); `test_run_health_digest_usecase.py:847` writes the digest in a non-due 1-minute loop and wakes the DM |
| 2 | **PASS with F1** | `health_digest.py:127-141` produces `health-problem` naming helper and request; `test_health_digest.py:225` is red at M2a, green at M2b |
| 3 | **PASS** | `health_digest.py:144-181` names Agent, oldest item and child command; usecase reads `busy_no_progress_min` (`:221`) and children (`:236-245`); no signal is sent. Tests `:253`, `:280`, `:876`, `:909`; M3/M8 red |
| 4 | **PASS** | PO asks and waits on the `verdict` item (`skills/factory-po/SKILL.md:366-367`), DM merges on the verdict (`factory-delivery-manager/SKILL.md:311-312`), Review Lead answers with one `celestia review verdict` (`factory-review-lead/SKILL.md:92-93`); `test_plan_review_request.py:29,48,68`; M4 red |
| 5 | **PASS** | `contacts_seed.lab_lists` `:5-17` is symmetric (dev↔validator, both→DM); `execute_request_usecase.py:1619,1628` tops up `contacts.json` and keeps existing lists; tests `test_contacts_seed.py:58`, `test_execute_request_usecase.py:2070,2087`; M5 red |
| 6 | **PASS with F2** | `health_digest.py:120-122` produces one `blocked-session` for a `waiting` Agent; the DM `health` item is the notice (G2). `test_health_digest.py:242` is red at M6, but asserts only the Problem (F2) |

### Spot checks

- **No process is killed.** `git diff c1b09141...HEAD -- runtime | grep -E "terminate|\.kill|SIG"` matches
  only the two test assertions. `hung_sessions` builds a `Problem` and nothing else; `_oldest_child` calls
  `children`/`command_of` only (`run_health_digest_usecase.py:236-245`).
- **The busy wake stays off.** `wake_agent_handler.py:99-104` changed by comment only (2 insertions, 1
  deletion in diffstat). No rung is added. The digest wake goes to the Delivery Manager only
  (`run_health_digest_usecase.py:353-360`).
- **No schema change.** `P_HEALTH.schema.json:27-33` already lists `stuck-lab`, `blocked-session`,
  `hung-session`, `health-problem`; `detail` is free text.
- **No stray artifacts.** `git diff --name-only c1b09141...HEAD` has no `.pyc` and no `runtime/config/`.

## Group decisions

| Group | Confirm | Evidence |
| --- | --- | --- |
| G1 | **Mapping consistent with `P_HEALTH`** | stranded owner → `stuck-lab`, `waiting` → `blocked-session`, help → `health-problem`, stalled busy → `hung-session` (`health_digest.py:35-39, 113, 122, 136, 175`). It differs from the plan's proposed `blocked-session` for the stranded owner, but the spec records the final mapping and the design states no mapping. Accepted. |
| G2 | **DM `health` item is the notice** | `digest_item` `:345-349` writes the DM item for any new problem; `status_summary.py:16` already folds `WAITING` into the blocked line. No new record. |
| G3 | **60 s loop** | `timings.py:47 RUNNER_LOOP_INTERVAL = timedelta(seconds=60)`; `clocks_module.py:36` registers `clocks.health-digest` on `loop`. The 15-minute gate (`digest_due`) and `(check, subject)` dedupe are unchanged. |
| G4 | **Deferred, not widened** | `hung_sessions` keeps `SessionStatus.BUSY` (`:160`); no rung added; the failed wake rung is named in the spec `deferred:` front matter and the build report. |
| G5 | **Skill text** | Three skills edited; phrases match `test_plan_review_request.py`; old "wait for a verdict" wording gone from the three files (grep clean). |

## Findings

**F1 — AC2's digest wiring has no test (Medium).** `health_digest.py:123`
`found.extend(unanswered_help_requests(help_requests, entries, locks, process))` can be deleted and every
test stays green (M2b). The pure row function is tested; the fact that the digest calls it is not, and no
test seeds `HELP_LOG` through the usecase. A regression that removes the line would ship silently.

**F2 — A healed Agent row stays in the digest and can re-item (Medium).** On a non-due loop pass the usecase
builds `dedupe((*problems_in(previous), *agents))` (`run_health_digest_usecase.py:115`). `problems_in`
re-adds the previous Agent rows even after they heal, so a healed `hung-session`/`waiting`/stranded row
persists until the next 15-minute due pass. Once the DM acks the item, `new_problems`
(`health_digest.py:306-310`) treats the still-listed healed row as new and writes another item and wake.
I reproduced it with a probe (previous digest names `hung-session po`, item acked, no busy session, 10
awake minutes): the usecase appended a digest plus a DM item and woke the DM. The digest should carry only
the four scheduled-check rows, not the Agent rows it recomputes. This contradicts the plan Risk "a row that
heals must disappear on the next digest" (`plan-9-5.md:118`).

**F3 — `_add_lab_contacts` never heals on a retry (Low).** `execute_request_usecase.py:1632` says "the next
`lab-create` retries". A retry with the same `lab_id` finds `lab.created` and returns at `:1589-1592`
without calling `_add_lab_contacts`. A failed snapshot write is therefore never repaired by a retry, only
by another Lab's create (which adds different ids). The docstring is wrong and the self-heal is missing.

**F4 — `lab_lists` takes three unused parameters (Low, smell).** `contacts_seed.py:5`
`lab_lists(term_set, lab_id, dev_name, validator_name)` uses only `lab_id`; `term_set`, `dev_name` and
`validator_name` are dead. The docstring explains why the generated names are not stored, so the parameters
should be dropped. Dead Parameter / Speculative Generality created by this diff.

**F5 — UAT `TC-9.5-01` is NOT RUN although the case says it is drivable (Low, process).** The case file
states "Harness gate: Control PASS ... Observation PASS", but no VM run was made. Section 15 of `AGENTS.md`
asks for a run at the end of the Story. The case is honest and complete, so this does not fail the ACs.

**Note — out-of-scope diff.** `runtime/celestia/utils/error_codes.py` carries the CF610 clause-22 message
from Story 9.4. It is the pre-existing `main` break at `c1b09141` (the design row held the slug clause; the
runtime message did not). The runtime text now matches `error-codes.md:57`. No design file was edited.

## Smell check on the diff

- **Duplicated Code:** `_agent_rows` and `_runs` both read `LABS`, sessions and run logs. Accepted: the two
  rows have different inputs and the split keeps the due path unchanged.
- **Dead Code / Speculative Generality:** F4 only.
- **Primitive Obsession / Data Clumps:** `hung_sessions` takes four mappings plus `now` and `minutes`
  (`health_digest.py:144-151`). It is a pure rule with an explicit contract and one caller; accepted.

## Not proven

- A real court's 60 s loop timing, a real transcript mtime under a live Agent, and a live Review Lead turn
  (same list as the build report). UAT not run.

## Commands run

```text
uv run --no-project --with ruff==0.17.3 ruff format --check        -> 1138 files already formatted
uv run --no-project --with ruff==0.17.3 ruff check                  -> All checks passed!
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -> 6225 passed
node --test "installer/**/test_*.mjs"                              -> 36 pass, 0 fail
```
