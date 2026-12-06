# Review — Round 1, Verification Gap Finder — Story 9.10

- Object: `git diff c787d40c..860edaaf` on `feat/9-10-pronouns` (commit `860edaaf`).
- Story: `epics.md:2444-2459`, CAP-10, FR-37, D20.
- Lens: verification gaps only. No code was changed.

## Checks run

| Check | Result |
| --- | --- |
| Every AC has a listed test | Yes (`spec-9-10…md` "AC to test"). Two of the listed tests do not observe the behavior they are cited for; see F1 and F5. |
| Changed test files | `pytest` on `test_display_names.py`, `test_config.py`, `test_load_config.py`, `test_execute_request_usecase.py`, `test_skill_sendmessage_names.py`, `runtime/config/test_default_config.py`: **415 passed**. |
| Record count against 6701 | `pytest --collect-only -q` prints **6701 tests collected**, which matches the report. The full run was not repeated; the "6701 passed" line was not re-observed. |
| UAT label | `tests/uat/test-plan.md:637` uses `NOT RUN (drivable, unscheduled)` with the per-scenario split in the parenthetical. This matches the status vocabulary at `tests/uat/test-plan.md:300` and rows 9.7-9.9. No finding. |

## Findings

### F1 — The shipped prompt is only checked for its old prefix, so the pronoun sentence can be deleted undetected

- **Severity:** high
- **Changed surface:** `runtime/config/term-sets/teyvat.toml:9-10` and `runtime/config/term-sets/enterprise.toml:5-6` add `Return each member's name with its pronouns …`. AC2 requires "the naming prompt returns pronouns for both members" (`epics.md:2452`).
- **Impacted consumer:** `runtime/config/test_default_config.py:171` `test_should_match_prd_names_and_extend_the_prompt_when_a_term_set_ships`, which the Story spec cites as the AC2 test.
- **Existing test evidence:** the test asserts only
  `runtime/config/test_default_config.py:180` — `assert target["lab_naming_prompt"].startswith(expected["lab_naming_prompt"])`
  and `runtime/config/test_default_config.py:182` — `assert all(entry.get("pronouns") for entry in target["names"].values())`.
  No assertion in `runtime/config/test_default_config.py` or any other test names the pronoun requirement in `lab_naming_prompt`; the word `lab_naming_prompt` appears in tests only at lines 116 and 180 of that file.
- **Missing verification:** an assertion that the shipped prompt asks for pronouns per member.
- **Demonstration:** remove the two appended sentences from both `lab_naming_prompt` values, leaving the PRD text only. `startswith` still passes, the `names` check still passes, and all 6701 tests pass. The DM skill then says "The prompt returns each member's name with its pronouns" (`skills/factory-delivery-manager/SKILL.md:94`) while the prompt never asks for them. Only UAT scenario 1 checks `"pronouns" in data["lab_naming_prompt"]` (`tests/uat/testcases/TC-9.10-01-…md:85`), and that case is `NOT RUN`.
- **Consequence:** AC2's first half can ship broken with a green unit suite.
- **Disposition:** patch — add to the same test: `assert "pronouns" in target["lab_naming_prompt"]` (optionally `assert "each member" in target["lab_naming_prompt"]`). Keep the `startswith` assertion.

### F2 — Both lab-pronoun tests use the same pronoun for both members, so a dev/validator swap passes

- **Severity:** medium
- **Changed surface:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1639` and `:1641`:
  `"dev_pronouns": create.pronouns["dev"],` and `"validator_pronouns": create.pronouns["validator"],`;
  `runtime/celestia/shared/domain/rules/display_names.py:20-21` `LAB_MEMBER_PRONOUNS`.
- **Impacted consumer:** `lab.created` readers (`lab_pronouns`, the DM skill's `validator_pronouns` line) and the record itself.
- **Existing test evidence:**
  - `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:2131` — `"validator": {"name": "Ganyu", "pronouns": "she/her"}` (the dev is also `she/her`), asserted at `:2145` as `== ("Keqing", "she/her", "Ganyu", "she/her")`.
  - `runtime/celestia/shared/domain/rules/test_display_names.py:130` and `:132` — `dev_pronouns="she/her"` and `validator_pronouns="she/her"`, asserted as `{"Keqing": "she/her", "Ganyu": "she/her"}`.
- **Missing verification:** distinct pronoun values for the two members, so the field-to-member pairing is observable.
- **Demonstration:** change line 1639 to `create.pronouns["validator"]` and line 1641 to `create.pronouns["dev"]` (or swap the field names in `LAB_MEMBER_PRONOUNS`). Both tests still see `she/her` for both names and pass. So does UAT scenario 2, which sends `she/her` for both and expects `"lab-1 Keqing she/her Ganyu she/her"` (`tests/uat/testcases/TC-9.10-01-…md:125`).
- **Consequence:** the DM can read the Dev's pronoun as the App Validator's, and no unit test or the current UAT material would show it.
- **Disposition:** patch — make Ganyu `he/him` in `test_should_record_both_pronouns_when_a_lab_is_created` and in `test_should_read_both_pronouns_when_a_lab_is_open`, and in UAT scenario 2 send `he/him` for the validator.

### F3 — The `## Boot` step 4 edit in all seven skills has no assertion

- **Severity:** low
- **Changed surface:** `skills/factory-dev/SKILL.md:28` (and the same line in the other six Role skills): `display names and their pronouns in `.factory-runtime/config/term-sets/<active_term_set>.toml`.` The change replaces `display names in …`.
- **Impacted consumer:** the boot read of the seven Role skills.
- **Existing test evidence:** `runtime/celestia/shared/files/repositories/test_skill_sendmessage_names.py:66-78` checks only the shared addressing clause (`Address an Agent as 'Name (pronouns)'` and the User fallback) anywhere in the whole file. No test reads `## Boot` for a pronoun wording; `grep -rn "and their pronouns" runtime` returns nothing in a test.
- **Missing verification:** the boot line itself.
- **Demonstration:** revert the seven `## Boot` lines to `display names in …`. The whole-file clause test still finds the addressing sentence in the top clause, and all tests pass.
- **Consequence:** a boot step that tells the Agent where to read pronouns can be removed while the suite stays green. The loss is small, because the shared clause repeats the instruction.
- **Disposition:** defer — the behavior is still instructed by the tested clause. Add the assertion only if the boot line is meant to be the one source.

### F4 — The shipped-set guard reads two literal set names, so a third shipped set escapes AC1

- **Severity:** low
- **Changed surface:** `runtime/celestia/shared/config/test_load_config.py:431` — `for term_set_name in ("teyvat", "enterprise"):`, and `runtime/config/test_default_config.py:170` — `@pytest.mark.parametrize("name", ["teyvat", "enterprise"])`.
- **Impacted consumer:** the shipped Term Sets under `runtime/config/term-sets/`.
- **Existing test evidence:** both lists are literal. `runtime/config/test_default_config.py:123-125` parses every `*.toml` under `config/` for TOML syntax only; no test enumerates `term-sets/*.toml` for pronouns.
- **Missing verification:** the set list is derived from the directory.
- **Demonstration:** add a third `term-sets/fantasy.toml` with bare-string names. Both pronoun tests keep passing because neither reads it, so AC1's "a test fails on a name without one" is false for the new shipped set.
- **Consequence:** a new shipped Term Set can ship without pronouns.
- **Disposition:** defer — no third set is planned. Close it by deriving the names from `(CONFIG / "term-sets").glob("*.toml")` when a set is added.

### F5 — `test_should_name_the_entry_without_pronouns…` exercises only the test's own helper

- **Severity:** low
- **Changed surface:** `runtime/celestia/shared/config/test_load_config.py:419` `_names_without_pronouns`, a copy of the "has a pronoun" rule that lives in the test module.
- **Impacted consumer:** none; the guard is used by the shipped-set test at `:428`.
- **Existing test evidence:** `runtime/celestia/shared/config/test_load_config.py:443-455` builds a `TermSet` in memory and asserts the helper returns `["po"]`. No product code runs in the Act phase.
- **Missing verification:** a case where the guard sees an entry from a loaded Term Set, not a hand-built one.
- **Demonstration:** change any production module; this test cannot fail. It only shows that the helper works on its own input. The shipped-set test does protect the real data, so the gap is the "a test fails on a name without one" demonstration, not the guard.
- **Consequence:** the spec's claim that a test fails on a bare name rests on a test that cannot observe product behavior.
- **Disposition:** patch — in the shipped-set test, rewrite one installed entry to a bare name and assert the helper names it, so the failing path runs through `load_config`.

## Other findings

- `user_pronouns` (`runtime/celestia/shared/domain/rules/display_names.py:50`) and `lab_pronouns` (`:55`) have no production caller. `grep -rn "lab_pronouns\|user_pronouns" runtime/celestia --include=*.py` finds only the definitions and their tests. `TermSet.pronouns` (`runtime/celestia/shared/domain/entities/config.py:146`) is used only by `user_pronouns`. AC3's runtime rule is therefore enforced only by the skill prose; the tested helpers are dead code today.
- `pronouns_of` (`runtime/celestia/shared/domain/entities/config.py:130-134`) returns the stored string without `.strip()`, while `_lab_names` stores `name.strip()` (`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1864`). A padded pronoun such as `" she/her "` lands in `lab.created` verbatim. The loader refuses only a blank value. No test covers a padded value.
- `skills/factory-delivery-manager/SKILL.md:94` states "The prompt returns each member's name with its pronouns" as fact. If F1 is closed by adding the prompt sentence, the two stay consistent; if the sentence is ever removed, the skill text is wrong.

## AC coverage summary

| AC | Test that observes it | Gap |
| --- | --- | --- |
| 9.10-1 | Shipped-set test over both sets, plus the `names` assertion in `test_default_config.py:181` | F4 (new set), F5 (bare-name demonstration is self-referential) |
| 9.10-2 | `lab.created` fields test; `request.submitted` string test; DM Labs section test | F1 (prompt half unobserved), F2 (same-pronoun fixture) |
| 9.10-3 | `pronouns_of` and `user_pronouns` fallback tests; whole-file skill clause test for all seven roles | F3 (boot line only); no production consumer, see Other findings |
