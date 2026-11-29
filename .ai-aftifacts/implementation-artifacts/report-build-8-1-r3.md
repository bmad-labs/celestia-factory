# Build report — Story 8.1, fix round 2

Head of the round: `37cc425` on `feat/8-1-contacts-seed`. New head: `c7131d7`. One commit,
`fix(talk): leave a contacts list the seed does not own untouched`. It also carries the verifier's
three case files, which include the V1 rule.

The triage file is `.ai-aftifacts/implementation-artifacts/triage-8-1-r2.md`. All eight builder rows are
worked. The "Not fixed — with the reason" rows were not touched, and the case files were not edited by me.

## Per id

| id | What changed |
| --- | --- |
| Q1 | `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:43-49`: `kept` now keeps every entry whose Role the seed does not seed, and keeps an entry the seed seeds only when `_is_id_list` accepts it. `_document` (`:60-74`) takes the seeded map and copies an entry the seed does not own through exactly as it is; only an owned entry becomes `list(members)`. Test `test_should_keep_an_entry_the_seed_does_not_own_when_its_value_is_no_id_list` (`test_seed_contacts_usecase.py:158`): `{"lab-1-dev": "lab-1-validator", "po": [...]}` keeps the string untouched while the four missing Roles are added. |
| Q2 | `test_seed_contacts_usecase.py:224,244`: `test_should_seed_every_role_when_the_may_message_body_is_a_list` (`{"may_message": ["po"]}`) and `..._is_a_string` (`{"may_message": "po"}`). Both seed all five Roles and write. The `[]` case stays. |
| Q3 | `test_seed_contacts_usecase.py:181`: `{"po": ["architect", 5]}` is seeded because it holds a non-string member, and `lab-1-dev`'s valid list is untouched. |
| Q4 | The seven Role skills, line 10: the sentence now says a fixed Role's display name comes from the active Term Set, and a Lab Agent's is generated per Lab and read from `lab.created` (`dev_name` for the Dev, `validator_name` for the Validator). The file-lists-fixed-ids sentence stays. |
| Q5 | `runtime/celestia/shared/files/repositories/test_skill_sendmessage_names.py:45-62`: one test, four properties, one assert each with the failing Role named — every skill names `active Term Set`; `dev` and `validator` name `lab.created`; every skill says the contacts file lists fixed ids; no skill claims the file lists names. |
| Q6 | The seven skills, Boot step 4: names `.factory-runtime/config/term-sets/<active_term_set>.toml` in place of "the display names of the active Term Set". |
| Q7 | `tests/e2e/test_factory_lifecycle.py:75-76`: the comment says the assertion proves the seed wrote before the first launch, that it compares against a `session.started` launch record, and that the precise order proof is the unit order test. |
| Q8 | `.ai-aftifacts/implementation-artifacts/spec-8-1-contacts-seed.md`: the e2e row in the file table names the order check; the AC 1 e2e row names `time`, four contacts and the order; the UAT row reads `time` and says the mtime comes from the state worktree file, not the `cp` copy; the AC 2 pane rule is the narrowed one; the test table lists the new ownership, mixed-value and non-map cases. |

## Mutation per new or changed test

Each mutation was applied, the named test was run, the file restored.

| Test | Mutation | Result |
| --- | --- | --- |
| `test_should_keep_an_entry_the_seed_does_not_own_when_its_value_is_no_id_list` | Restore the validity filter on every key (`if _is_id_list(members)`) | Fails: `KeyError: 'lab-1-dev'` — the entry is deleted |
| `test_should_seed_every_role_when_the_may_message_body_is_a_list`, `..._is_a_string` | Replace the `isinstance` guard with `current.get("may_message") or {}` | Both fail: `AttributeError: 'list' object has no attribute 'items'` (and the same for the string). The `[]` case still passes, which is why it was unpinned |
| `test_should_seed_a_role_when_its_list_holds_a_value_that_is_no_id` | Relax `_is_id_list` to a list/tuple check only, no member check | Fails: `po` keeps `["architect", 5]` instead of the seeded four |
| `test_should_name_where_a_display_name_comes_from_when_every_role_skill_is_read` | Put the old sentence back in `skills/factory-dev/SKILL.md` | Fails: the Lab-record list contains `'dev'`; the fixed-id and Term Set asserts also see the old text |
| The round-1 number case, still present | (Proven in round 1: drop the member check or the seed write) | Still green with the Q1 code and red when the seed stops replacing an owned invalid value |

Q6, Q7 and Q8 change text only and pin no behaviour, so no mutation applies. Q5's property test was
also shown red by the Q4 rewrite path above.

## Gates

From the repo root, in order:

```text
uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5877 passed in 368.35s

node --test "installer/**/test_*.mjs"
tests 36 / pass 36 / fail 0
```

Round start had 5,873 passing; this round adds four tests (Q1, Q3, Q2 list, Q2 string). The Q5 test
replaced the round-2 one, so the count moves by four, not five.

## Not fixed

| id | Reason |
| --- | --- |
| None in Q1-Q8 | All eight rows are done. |
| BH3, EC1, EC2, BH6, EC5 | These are the triage's "Not fixed — with the reason" rows and were not reopened. |

## Notes

- The seed no longer deletes an entry it does not own. A non-owned value is copied through as it is, even
  when the schema would reject it; AD-3's rule wins over shape repair, which is the DM path's job.
- A Role the seed owns is still replaced by the seeded list when its value is no list of ids, so a hand
  edit of an owned Role cannot keep a broken value.
- No schema, design document, `epics.md`, `set_contacts_usecase.py` or `CF` code changed.
- The spec and this report stay untracked for the leader's artifact commit; the round commit holds the
  code, skills, tests and the verifier's case edits.

## Commit

`c7131d7 fix(talk): leave a contacts list the seed does not own untouched`
