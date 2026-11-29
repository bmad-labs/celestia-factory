# Verify report — Story 8.1, final gates

Branch `feat/8-1-contacts-seed`, head `f0d9ee7`. The only change since `c7131d7` is
`runtime/celestia/shared/files/repositories/test_skill_sendmessage_names.py` (24 insertions, 18
deletions). No product code changed. No repo file was edited by this round, nothing was committed, no VM
was started. Falsification ran in `/tmp/verify-8-1-final/`, a `git archive f0d9ee7` export.

## 1. Gates at `f0d9ee7`

| Gate | Output |
| --- | --- |
| `ruff format --check` | `1131 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5877 passed in 583.71s (0:09:43)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` |

Baseline `5,877` and `36`. The pytest wall time is longer than the usual ~6 min because the flake check
in section 3 ran 50 extra pytest invocations alongside it; the count is the same.

## 2. Q5 re-falsification

The test now compares each skill's prose against an exact clause, one constant per class:
`FIXED_CLAUSE` / `LAB_CLAUSE` (`:16-31`), with `OLD_CLAIM` (`:15`) for the round-1 sentence.

Mutation A, a reword inside the clause: `skills/factory-po/SKILL.md:10`,
"`SendMessage` takes a display name only, never a fixed id" → "…, never a fixed-id string".

```text
>       assert without_clause == [], f"clause does not match for: {without_clause}"
E       AssertionError: clause does not match for: ['po']
E       assert ['po'] == []
test_skill_sendmessage_names.py:66: AssertionError
FAILED ...::test_should_contain_the_clause_for_its_class_when_every_role_skill_is_read
1 failed in 0.04s
```

Mutation B, the round-1 defect restored: `skills/factory-architect/SKILL.md:10`, the clause replaced by
"Use the name `.factory/contacts.json` lists, never a fixed id".

```text
FAILED ...::test_should_name_the_display_name_rule_when_a_role_skill_is_read[architect]
FAILED ...::test_should_contain_the_clause_for_its_class_when_every_role_skill_is_read
2 failed, 6 passed in 0.04s
```

Both directions are red. This closes the round-3 gap: a reword, and the old claim, each fail the test.

## 3. Flake check — `test_login_coordinator`

Test named in the builder report (`report-build-8-1-r4.md:52`):
`runtime/celestia/modules/auth/usecases/test_login_coordinator.py::test_should_answer_ok_and_clear_the_state_when_the_child_ended_on_its_own`.

| Run set | Result |
| --- | --- |
| The one test, 10 times in a row | **10 passed, 0 failed** |
| The one test, 10 times with 12 busy CPU loops running | **10 passed, 0 failed** |
| The module `test_login_coordinator.py` (14 tests), 10 times | **10 runs × 14 passed, 0 failed** |
| The module, 4 concurrent runs per round, 5 rounds | **20 runs × 14 passed, 0 failed** |

Total: **50 runs, 0 failures.** No failure line to paste. Logs:
`/tmp/verify-8-1-final/flake.log`, `flake-stress.log`, `flake-module.log`, `flake-parallel.log`.

The flake is not explained away: the test has one race by construction. It adds no wait between the code
write and the status read:

- `login_coordinator.py:126` `self._auth.submit_code(self._attempt, code)` writes the code to the PTY
  master (`claude_auth_api.py:121-122`, `PtyLoginChild.write` `:138-141`).
- `login_coordinator.py:130` calls `self._auth.status(...)` immediately, which runs the shell script's
  `auth status` branch (`test_login_coordinator.py:298-305`).
- The child touches `logged-in` only after its `read code` returns (`:308-309`). Nothing orders the
  child's `touch` before the parent's `status`. If `status` wins, the flow answers `CF612` (or the
  assertion at `:346-348` fails) even though the product is correct.

Risk: **medium for the epic, low for this Story.** The test and the code it covers are in
`modules/auth`, untouched by Story 8.1, and 50 runs did not reproduce it; the builder saw it once in a
full-suite run. My recommendation for the epic owner: give the test a wait for the child's side effect
(poll `logged-in` with a short deadline) or drive `submit_code` through a fake child, before the Epic 8
UAT gate. It should be tracked; it must not be read as a Story 8.1 defect.

## 4. The round-3 AC map and claim check still hold

Only the Q5 test file changed, so every cited line is unchanged. Re-read at `f0d9ee7`:

| AC | Test, as cited in `report-verify-8-1-r3.md` | Still holds |
| --- | --- | --- |
| 1 | `test_seed_contacts_usecase.py:20`; `test_start_factory_usecase.py:198`; `test_contacts_seed.py:22,35,47`; `tests/e2e/test_factory_lifecycle.py:76-81` | yes |
| 2a | `test_seed_contacts_usecase.py:43`; e2e `:67-72` | yes |
| 2b | `TC-8.1-01` AC 2 rule, NOT RUN | yes (unrun) |
| 3 | `test_seed_contacts_usecase.py:59,86` plus the hand-edit cases | yes |
| 4 | `test_seed_contacts_usecase.py:264`; `test_commit_state_usecase.py:34` | yes |

Claim check, re-run on `06d22e1..f0d9ee7`:

| Claim | Result |
| --- | --- |
| No new `CF` code | CONFIRMED: no `CF<NNN>` in added runtime lines |
| `contacts.schema.json` unchanged | CONFIRMED |
| No design document changed | CONFIRMED |
| `epics.md` unchanged | CONFIRMED |
| `set_contacts_usecase.py` unchanged | CONFIRMED |
| Seed writes only through `SnapshotRepository.replace` | CONFIRMED: `seed_contacts_usecase.py:49`; `open(` / `write_text` / `write_bytes` count is 0 in the file |

## 5. Verdict

**PASS**

Four gates at the expected counts; the Q5 pin now fails on a reword and on the old claim; the AC map and
the claim check are unchanged from round 3 and re-verified here.

Carried out, unchanged from round 3 and not a defect of this Story:

- **MEDIUM, epic risk:** `test_login_coordinator` carries a write-then-read race (section 3). 50 runs
  green, builder saw one suite failure. Fix before the Epic 8 UAT gate.
- **GAP, live:** AC 2b has no run proof until `TC-8.1-01` runs; AC 4's live commit proof is `TC-8.1-03`.

Exact unrun list:

- `TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md` — NOT RUN
- `TC-8.1-02-the-delivery-manager-list-survives-a-restart.md` — NOT RUN
- `TC-8.1-03-the-seeded-contacts-are-committed-on-factory-state.md` — NOT RUN

`/tmp/verify-8-1-final/` is scratch and can be deleted.
