# Review 9.24 — verification gap, round 1

Lens: is changed behaviour covered by tests? Head read: `c2ba4d68`. Range: `37b5ebaf...c2ba4d68`.
Scope: `skills/factory-po/SKILL.md`, `runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py`,
`runtime/celestia/shared/domain/rules/test_can_claim.py`, and the `can_claim` branch the pin reads.
ACs: `epics.md:2789-2793`. Spec, plan and report at `c2ba4d68`. No `tests/uat/`, no VM, no planning edit.

Own copy: `$TMPDIR/celestia-review-gap-9-24/src` (`git archive c2ba4d68`). Every file restored byte for byte
after each mutant; `shasum -a 256` of the four touched files equals `git show c2ba4d68:<path>`. Suite after
restore: 57 passed.

## Verdict: **FAIL** — two medium gaps

| Class | Count |
| --- | --- |
| Deliverable clauses audited | 11 |
| Clause covered by a test that fails when the clause is wrong | 6 |
| Clause with no killing test | 5 (2 medium, 2 low, 1 report-only) |
| Mutants run | 11 |
| Mutants killed | 6 (one for the wrong reason, see F5) |
| Mutants that survive the two-file suite | 5 |

No production branch is added by this Story. `can_claim.py` is unchanged, and its `depends_on` guard is
covered (row 9). The gaps sit in the skill text the Story's own test calls its deliverable
(`test_po_skill_setup_stories.py:1` "the text is the deliverable the tests assert").

## Answers to the four questions

| Question | Answer |
| --- | --- |
| Does the test fail when only the `fix` half is deleted? | Yes. M3 (`` `kind: feature` or `kind: fix` `` → `` `kind: feature` ``) fails `test_should_name_every_setup_rule_when_the_po_reads_the_setup_section`. |
| Does it fail when "every setup Story" is removed? | No. M2 (delete ``lists every `kind: setup` Story of the same unit in `depends_on`.``) passes, 57 green. |
| Does it fail when "same unit" is removed? | No. M1 (delete ``of the same unit``) passes, 57 green. |
| Does it fail when the gap-list sentence is deleted? | Yes. M4 (delete the whole `The Plan PR's gap list says …` sentence) fails the same test. |
| Does anything pin the corrected `:359-360` sentence? | No. M5 (restore the stale false text) passes, 57 green. The report calls it `:352`; after the 6-line insert that sentence is `SKILL.md:359-360`. |
| Is the AC 2 pin dependent on `can_claim`'s refusal? | Yes. M6 (`open_dependency = None` at `can_claim.py:85`) fails 2 tests: the new pin and `test_should_refuse_cf413_naming_the_dependency_when_it_is_not_done`. |

## Clause map — which test fails when the clause is wrong

| # | Clause | `file:line` | Test that fails | Verdict |
| --- | --- | --- | --- | --- |
| 1 | `kind: fix` half of the rule | `SKILL.md:347` | `test_should_name_every_setup_rule_when_the_po_reads_the_setup_section` (`test_po_skill_setup_stories.py:33`), M3 | covered |
| 2 | `of the same unit` qualifier | `SKILL.md:347` | **none** — M1 survives | **medium, F1** |
| 3 | `lists every kind: setup Story … in depends_on` | `SKILL.md:347-348` | **none** — M2 survives | **medium, F1** |
| 4 | reason: `A Setup merge moves staging … AD-16 stale-base, CF402` | `SKILL.md:348-350` | **none** — M10 survives | **low, F3** |
| 5 | gap-list sentence | `SKILL.md:350-351` | same test, M4 | covered |
| 6 | `The wait is short … Story 9.26` | `SKILL.md:351-352` | same test, token `Story 9.26`, M11 | covered |
| 7 | corrected `sync writes … status-only done` sentence | `SKILL.md:359-360` | **none** — M5 survives | **medium, F2** |
| 8 | example `depends_on: ["checkout.setup"]` | `SKILL.md:339` | `test_should_plan_the_setup_story_before_the_feature_story_when_the_example_is_the_plan` (`:70`), M7 | covered |
| 9 | `depends_on` refusal guard | `can_claim.py:85-90` | `test_should_refuse_todo_cli_1_when_its_setup_story_is_in_review` (`test_can_claim.py:188`), M6 | covered |
| 10 | exact `CF413` detail string with the setup id | `can_claim.py:87-89` | same pin, exact `(code, detail)` at `test_can_claim.py:202` | covered |
| 11 | `kind=kind` wiring in the test helper | `test_can_claim.py:37,43` | **none** — M8 survives | **low, F4** |

## Mutants — which test kills each

Harness: `$TMPDIR/celestia-review-gap-9-24/mutants.py`, `mutants2.py`, `mutants3.py`, `mutants4.py`. One
exact string replacement, both test files run, file restored.

| Mutant | Change | Result | Killing test |
| --- | --- | --- | --- |
| M1 | `SKILL.md:347` drop `of the same unit` | **survives**, 57 passed | none |
| M2 | `:347-348` drop `lists every kind: setup Story … in depends_on.` | **survives**, 57 passed | none |
| M3 | `:347` drop ` or kind: fix` | killed, 1 failed | `test_should_name_every_setup_rule…` |
| M4 | `:350-351` delete the gap-list sentence | killed, 1 failed | `test_should_name_every_setup_rule…` |
| M5 | `:359-360` restore the stale `does not write … yet` text | **survives**, 57 passed | none |
| M6 | `can_claim.py:85` → `open_dependency = None` | killed, 2 failed | `test_should_refuse_todo_cli_1…` and `test_should_refuse_cf413_naming_the_dependency…` |
| M7 | `SKILL.md:339` example `depends_on: []` | killed, 1 failed | `test_should_plan_the_setup_story_before_the_feature_story…`, `assert () == ('checkout.setup',)` |
| M8 | `test_can_claim.py:43` → `kind="feature"` | **survives**, 57 passed | none |
| M9 | `:350` rewrap the quote, same words | killed, 1 failed | `test_should_name_every_setup_rule…` (false red, F5) |
| M10 | `:348-350` delete the whole reason clause | **survives**, 5 passed (section file) | none |
| M11 | `:351-352` delete the `wait is short` clause | killed, 1 failed | `test_should_name_every_setup_rule…` |

## Findings

### F1 (medium) — the AC 1 rule sentence has no pin on its operative clause

- **Changed surface:** `SKILL.md:347-348`, the sentence AC 1 is about: "Every `kind: feature` or `kind: fix`
  Story of a work unit lists every `kind: setup` Story of the same unit in `depends_on`."
- **Existing test evidence:** `test_po_skill_setup_stories.py:33-41` checks that four raw substrings exist in
  the section. The four tokens (`:21-24`) hold exactly one fragment of that sentence — `` `kind: feature` or
  `kind: fix` `` — plus the gap-list quote and two Story references. No token contains `depends_on`, `lists
  every`, or `same unit`.
- **Missing verification:** any assertion on the clause that tells the PO what to write. After whitespace
  normalisation, assert the sentence itself, in the pattern the file already uses at `:78`
  (`" ".join(section(...).split())`).
- **Demonstration:** M2 replaces the sentence with `Every kind: feature or kind: fix Story of a work unit.`
  — no dependency, no unit qualifier, no `depends_on`. All 57 tests pass. M1 keeps the sentence but drops
  `of the same unit`, so a feature Story would wait on every unit's setup Stories; all 57 pass.
- **Consequence:** the one sentence AC 1 adds can be deleted down to an adjective and every gate stays green.
  The UAT that would catch it (`TC-9.24-01:53`) is NOT RUN.
- **Disposition:** `patch` — in `test_should_name_every_setup_rule_when_the_po_reads_the_setup_section`, add a
  normalised-text assertion of the full sentence (or the named test plan Q3 offered).

### F2 (medium) — the corrected `main` → `staging` sentence is pinned by nothing

- **Changed surface:** `SKILL.md:359-360`, T3's correction: "The `main` → `staging` sync writes a merged setup
  Story's status-only `done` (Story 9.16). Until that sync runs, a merged setup Story stays `in-review`…".
- **Existing test evidence:** the tokens `Story 9.16` (`:23`) and `` `main` → `staging` sync `` (`:20`) both
  appear in the new paragraph above it (`:348`, `:352`), so both stay satisfied when this sentence is reverted.
- **Missing verification:** a positive pin on `sync writes a merged setup Story's status-only` and a negative
  pin on `does not write a merged setup Story's` (absent from the section at `c2ba4d68`).
- **Demonstration:** M5 restores the old false text from `git show 37b5ebaf:skills/factory-po/SKILL.md` — the
  claim Story 9.16 made false. All 57 tests pass. The section then holds two opposite statements about the
  same sync, which is the defect T3 exists to remove.
- **Consequence:** the PO can tell the User a merged setup Story never becomes `done`, and no unit gate
  notices. `deferred-work.md:80` still carries the same stale claim (report deviation 3).
- **Disposition:** `patch` — add the positive and negative tokens to the same test.

### F3 (low) — the reason clause is unpinned

- **Changed surface:** `SKILL.md:348-350`, "A Setup merge moves `staging` through the `main` → `staging` sync,
  and that move voids the grade of every open Story PR of that unit (AD-16 `stale-base`, `CF402`)…".
- **Existing test evidence:** the only token near it, `` `main` → `staging` sync ``, also sits at `:359`, so it
  does not bind this clause.
- **Missing verification:** a token on `AD-16 `stale-base`, `CF402`` (unique in the section at `c2ba4d68`).
- **Demonstration:** M10 deletes the whole reason; the section file's 5 tests pass.
- **Consequence:** the rule ships without its justification, so the next editor has no stated reason to keep it.
- **Disposition:** `defer` — the AC does not name the reason, so this is content quality, not AC coverage. Close
  it in the same patch as F1 when that test is touched.

### F4 (low) — the new helper parameter is not observed

- **Changed surface:** `test_can_claim.py:37` (`kind="feature"`) and `:43` (`kind=kind`).
- **Existing test evidence:** the new pin passes `kind="setup"` at `:190`, but `can_claim` reads
  `story.status` only (`can_claim.py:85`), so the value never reaches an assertion.
- **Missing verification:** nothing — no branch reads `kind`.
- **Demonstration:** M8 changes `kind=kind` to `kind="feature"`; the pin still passes, 57 green. The diff hunk
  could be dropped and nothing changes.
- **Consequence:** a reader believes the pin exercises a setup Story; it exercises a status. No wrong behaviour
  ships, so this is cosmetic.
- **Disposition:** `patch` — drop the `kind` parameter, or keep it and note in the test that only `status`
  decides. Do not add an assertion on `kind`: `can_claim` ignores it by design.

## Other findings

- **F5 — the 9.24 skill test fails on a pure rewrap (false red).** M9 moves one line break inside the gap-list
  quote, keeping every word: `1 failed`. So a benign reflow of the paragraph turns the suite red, and the
  failure reads as "the rule is gone". `STEPS` compares raw text with newlines (`test_po_skill_setup_stories.py:38`).
  The reason clause (F3) has the opposite problem: a whole sentence can go and the test stays green.
- **The report's Red 2 proof did not exercise the assertion.** Report deviation 2 records `FactoryError:
  … 'depends_on' is a required property`, which is the schema, not `assert stories[1].depends_on ==
  ("checkout.setup",)`. M7 (`depends_on: []`, legal but empty) does reach that assertion and fails it, so the
  test is real; only the recorded proof is weak.
- **The report's line reference for T3 is stale.** It says "`SKILL.md:352` now reads…"; at `c2ba4d68` the
  corrected sentence is `:359-360`, and `:352` is the new paragraph's last line.
