# Triage — Story 8.1, round 1

Head of the round: `6efd811` on `feat/8-1-contacts-seed`, base `06d22e1`.
Sources: `report-verify-8-1.md`, `review-blind-hunter-8-1-r1.md`, `review-edge-cases-8-1-r1.md`,
`review-verification-gap-8-1-r1.md`.

Two owners this round. The **verifier** owns the UAT case files; the **builder** owns code, skills and the
spec. They run one after the other, not in parallel, because the tree is shared.

## Owner: verifier — the cases

Three findings are high because each one makes a case die on a **correct** product. Fix the case, never
the product.

| id | Sev | Finding | Required fix |
| --- | --- | --- | --- |
| C1 | high | VG1: `TC-8.1-01:87` reads `started["at"]`, but a `session.started` record field is `time` | Read the field the record actually has; prove it against a real `session.started` line from an earlier run |
| C2 | high | VG2: `TC-8.1-01:80` stats the evidence **copy**, which `cp` stamps at copy time, so the order check is meaningless | Stat the state file before copying, or copy with `-p`; the mtime compared must be the `.factory/contacts.json` in the scratch state worktree |
| C3 | high | VG3: `TC-8.1-03:46` waits on `git log --format=%H -n 1 -- path`, which exits 0 with empty output when the path has no commit, so the wait passes instantly | Make the check fail on empty output: test the output, not the exit code |
| C4 | medium | VG4: `TC-8.1-01:110` proves AC 2's "no Agent reports the file missing" with one two-word regex | Widen it to the wordings an Agent would plausibly use (`contacts`, `contacts.json` with `missing`, `absent`, `no such file`, `cannot find`, `not found`), and say in the case what a hit means |
| C5 | medium | BH4: `TC-8.1-01:69` defines the `celestia()` helper inside a block the case never sources | Use the same env-script pattern the other multi-step cases use, or export everything before the first command |
| C6 | medium | BH5: `TC-8.1-02:80` exports do not include `PRODUCT_ROOT` and `CELESTIA`, though `:81-82` use them | Export every variable the case uses, before it is used |

Re-run the two format greps after the edits and paste them.

## Owner: builder — code, skills, spec

| id | Sev | Location | Required fix |
| --- | --- | --- | --- |
| P1 | medium | `seed_contacts_usecase.py:52` `list(members)` | An existing `may_message` value that is not a list of strings is coerced: a string is split into characters, a number raises `TypeError` and the start dies `CF999`. Keep a value only when it is a list or tuple of `str`; treat any other value for that Role as **no list** and seed it. One case with `{"po": "architect"}` and one with `{"po": 5}`, both asserting the Role is seeded and no other list changes |
| P2 | medium | `contacts_seed.py:8-9` docstring | The docstring claims the Term Set "names each fixed id" as the reason the filter exists. Say what the filter does and why it can only be a guard: the Term Set is schema-validated and requires all five ids (`term-set.schema.json:23-33`, `load_config.py:152`), so a missing name refuses at `config.load()` before the seed writes |
| P3 | medium | `seed_contacts_usecase.py:36-38` | The comment promises "a hand-edited file must not block a start", but a non-object body still raises `ValueError` in the store. Narrow the comment to what the branch does, and add a case for `{"may_message": []}` |
| P4 | medium | `tests/e2e/test_factory_lifecycle.py:66-72` | The start test asserts the file's contents but not AC 1's order. Assert the file's mtime is not later than the first `session.started` time in the same scratch run |
| P5 | medium | `skills/factory-*/SKILL.md:10` (7 files) | "use the name `.factory/contacts.json` lists, never a fixed id" contradicts the file, which stores fixed ids (AD-3 `:158`, `contacts.jsonc:9-11`). Replace the sentence in all seven: the file lists fixed ids, and the display name for one comes from the active Term Set, which Boot step 4 already tells the Agent to read. Add one test that reads the seven files and fails if the sentence claims the file lists names |
| P6 | low | `test_start_factory_usecase.py:207` | Also assert `count(SeedContactsCommand()) == 1` |
| P7 | low | `test_seed_contacts_usecase.py:104` `is before` | `deepcopy` the document, then compare equality |
| P8 | low | `spec-8-1-contacts-seed.md` AC table | The extended e2e start test is listed as AC 4 evidence; its contents assertion is AC 1. Move the row |

## Not fixed — with the reason

| id | Finding | Reason |
| --- | --- | --- |
| BH2, EC4 | Seed from the Role map alone, or refuse `CF604` when a shared name is missing | The Term Set is schema-validated with all five required (`term-set.schema.json:23-33`) at `load_config.py:152`, so a missing name refuses before the seed runs. AD-3 (`:158`) says the list comes "from the Term Set and the Role map", so the filter stays as the guard it is; P2 documents the real reason |
| EC3 | A key with an empty list counts as present, so it is never topped up | An empty list is a list the DM chose. AC 3 says seed a Role that is *missing* a list, not one whose list the DM emptied |
| EC5 | A file with all five lists but no `updated_at`/`updated_by` is left unchanged | Rewriting it would break AC 3's "writes no change when nothing is missing". The lists are the seed's contract; the metadata belongs to whichever writer last replaced the document |
| BH10 | Keep the DM's `updated_at`/`updated_by` on a top-up | `updated_by` names the writer of the version on disk. On a top-up the runner wrote that version |
| BH11 | Share `_document` with `set_contacts_usecase` | The DM builder takes a `SetContactsRequest`; sharing it means touching the DM path, which the Story excludes. The plan records the duplication and its reason |
| VG7 | The seed passes all of `SHARED_ROLES`, not the Roles that actually launched | The seed runs **before** the launch, which AC 1 itself requires. It cannot know which launches succeed |
| VG "other" low | TC-8.1-03 is the only proof of AC 4 | The journal unit test proves the write is journaled, which is what the loop commits on. The live commit is the UAT case's job |

## Round rule

No high or medium finding may stay open in product code. The cases are the verifier's; the code, the
skills and the spec are the builder's. The builder commits the round on `feat/8-1-contacts-seed` after the
verifier's case work is in the tree, so one commit carries both.
