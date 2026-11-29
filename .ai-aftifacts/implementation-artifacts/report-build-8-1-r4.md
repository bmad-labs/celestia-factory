# Build report — Story 8.1, fix round 3

Head of the round: `c7131d7` on `feat/8-1-contacts-seed`. New head: `f0d9ee7`. One commit,
`test(talk): pin the SendMessage clause in every role skill`. Test-only.

Gap closed: `report-verify-8-1-r3.md` Q5 — the names-claim check matched three adjacent phrasings, so
"lists fixed ids and also lists names" stayed green.

## The test

`runtime/celestia/shared/files/repositories/test_skill_sendmessage_names.py`:

- `FIXED_CLAUSE` (lines 16-22): the canonical clause a fixed-Role skill carries.
- `LAB_CLAUSE` (lines 23-29): the canonical clause a Lab skill (`dev`, `validator`) carries. Both classes
  read the same text today; each has its own constant so a reword of one class does not move the other.
- `OLD_CLAIM = "the name `.factory/contacts.json` lists"` (line 15): the pre-fix wording.
- `test_should_contain_the_clause_for_its_class_when_every_role_skill_is_read` (lines 50-66): asserts every
  file contains the clause for its class and no file contains the old claim. The failure names the Roles:
  `clause does not match for: [...]` and `old claim still present in: [...]`.
- The parametrized `test_should_name_the_display_name_rule_when_a_role_skill_is_read` stays.

The removed phrases (`FIXED_SOURCE`, `LAB_RECORD`, `FIXED_IDS`, `CLAIMS_FILE_NAMES`) are now covered by the
clause itself: a skill that inserts or drops a word fails the clause match.

## Mutation

Changed one word in `skills/factory-architect/SKILL.md`: `never a fixed id` → `never a fixed name`.
Restored after the run.

Red lines:

```text
FAILED .../test_skill_sendmessage_names.py::test_should_name_the_display_name_rule_when_a_role_skill_is_read[architect]
FAILED .../test_skill_sendmessage_names.py::test_should_contain_the_clause_for_its_class_when_every_role_skill_is_read
E         Left contains one more item: 'architect'
```

The clause test names `architect` in the list, so the failure points at the file.

## Gates

From the repo root, in order:

```text
uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
first run: 1 failed, 5876 passed — runtime/celestia/modules/auth/usecases/test_login_coordinator.py::test_should_answer_ok_and_clear_the_state_when_the_child_ended_on_its_own
rerun alone: 14 passed
full rerun: 5877 passed in 357.63s

node --test "installer/**/test_*.mjs"
tests 36 / pass 36 / fail 0
```

The one failure is a pre-existing flake in the auth login coordinator (`test_login_coordinator.py`), which
this round does not touch; it passed alone and in the full rerun. Count unchanged at 5,877 because the Q5
test replaced its predecessor.

## Commit

`f0d9ee7 test(talk): pin the SendMessage clause in every role skill`
