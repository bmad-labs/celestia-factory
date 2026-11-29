# Triage — Story 8.1, round 2

Head: `37cc425` on `feat/8-1-contacts-seed`. Sources: `report-verify-8-1-r2.md`,
`review-blind-hunter-8-1-r2.md`, `review-edge-cases-8-1-r2.md`, `review-verification-gap-8-1-r2.md`.

Round 1 is closed: the verifier proved every claimed fix by mutation. Three things remain, and one of
them is a mistake in **my** round-1 instruction.

## Owner: builder

| id | Sev | Location | Defect today | Required fix |
| --- | --- | --- | --- | --- |
| Q1 | medium | `seed_contacts_usecase.py:43` `kept = {role: members for role, members in existing.items() if _is_id_list(members)}` | The filter runs over **every** key, so a value the seed does not own and cannot repair is **deleted** from the document. Measured: `{"lab-1-dev": "lab-1-validator", "po": [...]}` loses `lab-1-dev` | Decide by ownership, not by validity: keep every entry whose Role the seed does not seed, exactly as it is; replace only an entry the seed seeds. AD-3 says the seed "adds only the Roles that are missing and rewrites no list that exists", so it must never delete one. Adjust `_document` so an untouched value is copied through, not coerced |
| Q2 | medium | `test_seed_contacts_usecase.py` (the `may_message: []` case) | `[]` is falsy, so `current.get("may_message") or {}` gives the same `{}` and the `isinstance` guard is unpinned: replacing the guard with `or {}` leaves all 8 cases green, and a truthy non-map body then raises `AttributeError` inside `start` | Add a case with a **truthy** non-map body, `{"may_message": ["po"]}`, and one with `{"may_message": "po"}`; both must seed all five Roles and write successfully |
| Q3 | medium | `test_seed_contacts_usecase.py` | `_is_id_list`'s element check (`all(isinstance(member, str) …)`) has no case: a list with a non-string member is kept and written back, against `contacts.schema.json:26-31` | Add `{"po": ["architect", 5]}`: `po` is seeded, `lab-1-dev`'s valid list is untouched |
| Q4 | medium | `skills/factory-dev/SKILL.md:10`, `skills/factory-validator/SKILL.md:10` | **My round-1 instruction was wrong.** A Dev's and a Validator's display name is generated per Lab and recorded in `lab.created` (`validator_name` for the Validator); it is not in the Term Set. Those two skills now send a Lab Agent to a name no session has | Say the two classes apart in all seven skills: a fixed Role's display name comes from the active Term Set; a Lab Agent's comes from its `lab.created` row. The Validator's is `validator_name` (`skills/factory-delivery-manager/SKILL.md:134-135`). The file lists fixed ids, and that stays |
| Q5 | medium | `test_skill_sendmessage_names.py:15,45` | The case pins one exact substring, so a reword that keeps the mistake passes. Baseline proves it: the stale claim in other words passes both asserts | Assert the shape a reader needs: each of the seven files names the Term Set as the source for a fixed Role's name, and the two Lab skills name the `lab.created` record; and no file claims the contacts file lists names. Keep the test readable — one assert per property, with the file name in the failure |
| Q6 | low | `skills/factory-*/SKILL.md:23-24` (Boot step 4) | Boot step 4 says "the display names of the active Term Set" and gives no path, so an Agent cannot find it | Name the file, `.factory-runtime/config/term-sets/<active_term_set>.toml`, the way step 3 names `user_priorities_path` |
| Q7 | low | `tests/e2e/test_factory_lifecycle.py:76-80` | The assertion's meaning is unstated: it compares the file's mtime with the earliest `session.started`, a launch record, not the first turn | Add a one-line comment saying what it proves (the seed wrote the file before the first launch) and that the precise order proof is the unit order test |
| Q8 | low | `spec-8-1-contacts-seed.md` | Four sentences still describe the pre-fix case: `at` instead of `time`, the `cp` copy instead of the state file, the old AC 4 row, and the old case list | Update them to the case as it now is |

## Owner: verifier — one case row

| id | Sev | Location | Defect | Required fix |
| --- | --- | --- | --- | --- |
| V1 | medium | `TC-8.1-01:110` (the widened AC 2 check) | The widened regex hits a **benign** line: a pane that says "`contacts.json` is present, nothing missing" matches `contacts` + `missing` and fails a correct run | Narrow the check to phrasings that are unambiguous errors only: `no such file`, `cannot find`, `does not exist`, `failed to open`, `not found`. Drop bare `missing`/`absent`. Record in the case that a hit on one of these is the fail |

## Not fixed — with the reason

| id | Finding | Reason |
| --- | --- | --- |
| BH3, EC1 | A member must be a real fixed id (`["PO"]`, `""`, duplicates) | The Delivery Manager path does not validate ids either (`set_contacts_usecase.py:29-55`), so the file's contract in code is shape, not id-hood, and the schema is only checked by design tooling. Making the seed stricter than its own writer is a new rule no Story asks for. Q3 pins the type check that does exist |
| EC2, BH6 | The e2e mtime comparison cannot see a same-second write on a whole-second filesystem | It cannot produce a false failure, and the precise order proof is the unit order test the verifier mutated (it goes red when the seed moves after the launch). Q7 states what the e2e adds |
| EC5 | A mixed list such as `["po", 5]` has no case beyond Q3's | Q3 covers that branch; a second member type adds nothing |

## Round rule

After this batch, the verifier re-runs the gates and the mutants once, and the leader reads the diff. A
new full review round starts only if the product change exceeds a small patch (about 60 changed lines).
The two skills and the tests are the bulk of this batch; the product change is Q1 alone.
