# Build report — Story 8.1, fix round 1

Head of the round: `6efd811` on `feat/8-1-contacts-seed`. New head: `37cc425`. One commit,
`fix(talk): keep a hand-edited contacts list from breaking a start`. It also carries the verifier's
three case files from this round.

The triage file is `.ai-aftifacts/implementation-artifacts/triage-8-1-r1.md`. Only the rows under
"Owner: builder — code, skills, spec" were worked. The rows under "Not fixed — with the reason" were
not touched. The case files were not edited by me.

## Per id

| id | What changed |
| --- | --- |
| P1 | `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:43-55`: `kept` keeps an existing `may_message` value only when `_is_id_list` says it is a list or tuple of `str`; `missing` is computed against `kept`, so any other value for a Role counts as no list and that Role is seeded. `_document` receives `kept \| missing`. Cases: `test_should_seed_a_role_when_its_list_is_a_string` (`test_seed_contacts_usecase.py:108`) and `test_should_seed_a_role_when_its_list_is_a_number` (`:133`), each with `{"po": "architect"}` or `{"po": 5}` beside a valid DM list and a valid `lab-1-dev` list; each asserts the Role gets the seeded list and the two valid lists are unchanged. |
| P2 | `runtime/celestia/shared/domain/rules/contacts_seed.py:5-11`: the docstring now says the Term Set filter can only be a guard, because the term-set schema requires a name for all five shared ids and `config.load()` refuses before the seed writes. It no longer claims the Term Set is the reason the ids can be addressed. |
| P3 | `seed_contacts_usecase.py:36-39`: the comment now says only what the branch does — a body with no `may_message` map reads as no lists, and a body that is not an object already refused in the store. Case `test_should_seed_every_role_when_the_may_message_body_is_no_map` (`test_seed_contacts_usecase.py:158`) writes `{"may_message": []}` and asserts all five lists are seeded, four contacts each. |
| P4 | `tests/e2e/test_factory_lifecycle.py:75-80`: the start test reads the state worktree file's mtime and the `time` of each Agent's first `session.started`, and asserts the mtime is not later than the earliest start. The `datetime` import is at line 12. |
| P5 | Seven Role skills, line 10 each: the sentence now reads "`SendMessage` takes a display name only, never a fixed id: `.factory/contacts.json` lists fixed ids, and the display name for one comes from the active Term Set that Boot step 4 tells you to read." Test `test_should_say_the_contacts_file_lists_fixed_ids_when_every_role_skill_is_read` in `runtime/celestia/shared/files/repositories/test_skill_sendmessage_names.py:37-45` reads all seven files, fails when the old claim is present, and requires the fixed-id sentence. The existing display-name test still passes because "never a fixed id" stays. |
| P6 | `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py:208`: the order test also asserts `commands.count(SeedContactsCommand()) == 1`. |
| P7 | `test_seed_contacts_usecase.py:97,105`: `before = deepcopy(...)` and the assertion compares equality of the document, not object identity. |
| P8 | `.ai-aftifacts/implementation-artifacts/spec-8-1-contacts-seed.md` AC table: the e2e start-test row moved from AC 4 to AC 1 and now names the order assertion. The AC 4 row that described the contents is gone; the AC 2 e2e row stays. |

## Mutation per new or changed test

Each mutation was applied, the named test was run, and the file was restored.

| Test | Mutation | Result |
| --- | --- | --- |
| `test_should_seed_a_role_when_its_list_is_a_string`, `..._is_a_number` | Restore the old `missing` against `existing` and `_document(existing \| missing)` (drop `kept` and `_is_id_list`) | Both fail: string case gets a character list, number case raises `TypeError: 'int' object is not iterable` |
| `test_should_seed_every_role_when_the_may_message_body_is_no_map` | Drop the `isinstance(existing, dict)` branch, read `current.get("may_message", {})` | Fails: `AttributeError: 'list' object has no attribute 'items'` |
| `test_should_say_the_contacts_file_lists_fixed_ids_when_every_role_skill_is_read` | Put the old sentence back in `skills/factory-po/SKILL.md` | Fails: the `claims` dict is not all `False`; the other six skills pass |
| `test_should_seed_the_contacts_before_the_first_launch_when_the_factory_starts` (P6 count) | Send `SeedContactsCommand()` twice in `control.start` | Fails: `count(...) == 1` is false |
| `test_should_start_and_report_the_shared_agents_when_the_cli_starts_the_factory` (P4 order) | Move the seed send after `_launch_shared_agents` | Fails: `assert 1794334136.49 <= 1794334135.97` — the file is newer than the first start |
| `test_should_write_no_change_when_every_started_role_has_a_list` (P7 equality) | Remove `if not missing: return None` | Fails: the use case returns a presenter and writes. P7 itself changes the oracle from identity to equality; it adds no new behaviour, so this is the behaviour it guards |

P2 and P8 change text only and pin no behaviour, so no mutation applies.

## Gates

From the repo root, in order:

```text
uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5873 passed in 362.91s

node --test "installer/**/test_*.mjs"
tests 36 / pass 36 / fail 0
```

Round start had 5,869 passing; this round adds four tests (2 P1, 1 P3, 1 P5).

## Not fixed

| id | Reason |
| --- | --- |
| None in P1-P8 | All eight rows are done. |
| BH2, EC4, EC3, EC5, BH10, BH11, VG7, the "other" low row | These are the triage's "Not fixed — with the reason" rows and were not reopened. |

## Notes

- The `may_message` map is now filtered once, so a kept list is the same `list`/`tuple` a writer left;
  `_document` copies it, as before.
- The change touches no schema, design document, `epics.md`, `set_contacts_usecase.py` or `CF` code.
- The spec and this report are left untracked for the leader's artifact commit. The round commit holds
  the code, skills, tests and the verifier's case edits.

## Commit

`37cc425 fix(talk): keep a hand-edited contacts list from breaking a start`
