# Plan — Story 9.10: Agents address each other correctly

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** Every display name carries its pronouns, so an Agent refers to another Agent, and to the User, the
way the Term Set says (CAP-10, `SPEC.md:135-145`; `epics.md:2444-2459`; D20; FR-37).

**Done.** The three criteria each have a test that fails before the change; the four gates pass; G1 is
approved before the Lab code; the shipped sets ship objects (leader Q3).

## Current state

- The runtime schema already allows the object form: `term-set.schema.json` `$defs.nameEntry` is a `oneOf`
  string or `{name, pronouns}` (`runtime/celestia/shared/config/schemas/term-set.schema.json:60-95`), and
  `name_of` normalizes both (`config.py:108-121`). `TermSet.names` is `Mapping[str, object]` (`:124-127`).
  No reader exposes pronouns.
- The shipped sets are strings: `runtime/config/term-sets/teyvat.toml:9-22` and `enterprise.toml` map each
  Role to a bare name (D20's evidence).
- `lab_naming_prompt` asks for two names and nothing else (`teyvat.toml:5-8`), and `lab.created` records
  `dev_name`/`validator_name` only (`execute_request_usecase.py:1630-1640`). `P_LAB_CREATED` already holds
  `dev_pronouns`/`validator_pronouns` (optional, max 40).
- `lab-create`'s request types both names as strings: `names: {dev: string, validator: string}`
  (`agent_command_catalog.py:1079-1084`).
- Role skills already send an Agent to the Term Set for names (`skills/factory-dev/SKILL.md:28`), and to
  `lab.created` for a Lab member's name (`:11`); no skill mentions pronouns.

## Gaps (flag, do not invent)

**G1 — `lab-create` cannot carry a Lab member's pronouns.** `P_LAB_CREATED` has the two fields, but the
request's `names` schema is `{dev: string, validator: string}` (`agent_command_catalog.py:1079-1084`), and
`execute_request_usecase.py:1630-1640` reads `names["dev"]` as a string. Recommendation: extend each member
to `{name, pronouns}` — the same shape the Term Set uses — and accept a bare string as "no pronouns, so
`they/them`", so the DM skill needs no breaking change; `designs/03-ingress-api/rpc/agent.request.md` and the
`lab-create` example change with it. Contract; **`bmad-correct-course` and the User's approval before the
Lab code.**

**G2 — "the contacts an Agent sees show them" has no render surface.** `contacts.json` `may_message` holds
fixed ids (`seed_contacts_usecase.py:54`), and no presenter renders a name with pronouns. Recommendation: no
file change; the Role skill says to write and to address a peer as `Name (pronouns)`, read from the Term Set
or `lab.created`, so the form appears in messages, PRs and reports. Confirm with the leader; tier detail.

**G3 — the User's pronouns have one source only.** The User's Term Set entry; with none, `they/them`, never
inferred from a name. Code plus skill text, no design gap (`SPEC.md:143-145`).

## Files

| File | Change |
| --- | --- |
| `runtime/config/term-sets/teyvat.toml`, `enterprise.toml` | Every Role name becomes `{name = "…", pronouns = "…"}`; the User entry gains pronouns where the set knows them, else stays a bare name; `lab_naming_prompt` asks for each member's name **and** pronouns. |
| `shared/domain/entities/config.py` | `pronouns_of(value) -> str` (object `pronouns`, else `they/them`), `TermSet.pronouns` beside `display_names`; a `pronouns` that is not a string refuses the load as `CF608` (the existing loader path). |
| `shared/domain/rules/display_names.py` | `lab_pronouns(lab_records) -> dict[str, str]` from `lab.created`, beside the name map; `user_pronouns(term_set)` returning the User entry's value or `they/them`. |
| `modules/delivery/usecases/execute_request_usecase.py` | `lab.created` writes `dev_pronouns`/`validator_pronouns` from `names` (G1), defaulting to `they/them` for a bare string. |
| `modules/delivery/models/requests/execute_request_request.py` | `names` member accepted as a string or `{name, pronouns}` (G1). |
| `skills/factory-*/SKILL.md` | Boot step: read the Term Set names **and** pronouns, address each Agent as `Name (pronouns)`, and use the User's entry's pronouns or `they/them`; the Lab boot reads `dev_pronouns`/`validator_pronouns`. |
| Tests | `shared/config/test_load_config.py`, `shared/domain/entities/test_config.py`, `shared/domain/rules/test_display_names.py`, `modules/delivery/usecases/test_execute_request_usecase.py`, and the skill-text tests under `shared/files/repositories/test_*_skill_*.py`. |

No new dependency; no new record kind.

## First failing test

`runtime/celestia/shared/config/test_load_config.py`:

`test_should_carry_pronouns_for_every_shipped_name_when_the_term_sets_load`

Arrange: the two shipped files, loaded through `load_config`. Act: read each `TermSet.pronouns`. Assert:
every Agent Role and the User entry has a non-empty value, and a fixture set with one bare string fails the
same test. It fails today at `runtime/config/term-sets/teyvat.toml:9-22` (bare strings).

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 every shipped name has `pronouns`, and a test fails on a name without one | the first test, run over both shipped files; `test_should_read_they_them_when_a_term_set_entry_has_no_pronouns` in `test_config.py` |
| 2 the naming prompt returns pronouns for both members and `lab.created` records them | `test_should_record_both_pronouns_when_a_lab_is_created` and a bare-string case in `test_execute_request_usecase.py`; `test_should_read_both_pronouns_when_a_lab_is_open` in `test_display_names.py` |
| 3 the User's entry without pronouns gives `they/them`, never inferred | `test_should_read_they_them_when_the_user_entry_has_no_pronouns` in `test_config.py`; a skill-text test that no skill tells an Agent to guess |

## Behaviour

- **Term Set.** Both forms stay legal. An entry with no `pronouns` reads `they/them`. A `pronouns` value that
  is not a string refuses the load as `CF608`, naming the file and the key.
- **Lab.** The DM's `names` member is a string or `{name, pronouns}`; `lab.created` records both pronouns,
  `they/them` when the DM sent none. The naming prompt asks for pronouns explicitly, and a member with no
  pronoun still gets `they/them` rather than a guess.
- **Addressing.** Every skill's boot reads names and pronouns together; the `Name (pronouns)` form is used
  in messages, PR bodies and reports; the User is addressed only by the Term Set's value for the User.

## Risks

- **The config entity change.** `TermSet.names` is already `Mapping[str, object]`; the risk is a reader that
  assumes `str` (`display_name`, `seed_lists`). Grep every `term_set.names`/`display_names` user and keep
  `name_of` the only normaliser; test a `{name: 3}` object as `CF608`.
- **The naming prompt parse.** The DM's answer is model text; the request schema validates the shape, and a
  pronoun longer than 40 characters must refuse `CF101` at the request rather than at the record.
- **Every skill's text.** Seven Role skills; the pronoun sentence must be identical where it is repeated, and
  the skill-text tests pin it. A skill left unchanged is a Story defect, not a doc nit.
- **The contacts file.** Do not write pronouns into `may_message`: it maps to fixed ids and a round trip
  through the name index would break `SendMessage`.

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"` — the installer copies `runtime/config/term-sets/`; a changed
   shipped file must not break the preset test.

UAT: on `factory-lab`, a Lab is created and every Agent refers to its peer and to the User with the right
pronouns in one message and one PR body. BLOCKED until a court exists; the product's report is never the
observation.
