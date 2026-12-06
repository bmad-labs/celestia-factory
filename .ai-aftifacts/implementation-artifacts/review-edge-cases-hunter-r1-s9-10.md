# Review — Edge Cases Hunter, round 1, Story 9.10

Branch `feat/9-10-pronouns`, head `860edaaf`, base `c787d40c`. Lens: edge cases only. No file was edited.

Lens method: exhaustive path walk of the diff hunks in `display_names.py`, `config.py`, `load_config.py`,
`execute_request_request.py`, `execute_request_usecase.py` and the seven Role skills. Only unhandled paths are
listed. A path that code or schema handles is listed in the appendix, not as a finding.

Counts: **8 findings — 0 high, 2 medium, 6 low.**

---

## Findings

| id | Severity | Location | Quoted line | Real / theoretical |
| --- | --- | --- | --- | --- |
| E1 | medium | `runtime/celestia/shared/domain/rules/display_names.py:11`, `:66` | `pronouns[name] = value if isinstance(value, str) and value.strip() else THEY_THEM` | real |
| E2 | medium | `skills/factory-delivery-manager/SKILL.md:11`, `:135-139` (same clause in all 7 Role skills) | ``the Dev's is `dev_name` with `dev_pronouns` and the Validator's is `validator_name` with `validator_pronouns` `` | real |
| E3 | low | `runtime/celestia/modules/delivery/models/requests/execute_request_request.py:60`, `:68-74`; `execute_request_usecase.py:1696` | `fields["names"] = _submitted_names(self.names)` | real |
| E4 | low | `runtime/celestia/shared/config/load_config.py:175-178` | `f"{relative_path}: names.{fixed_id}.pronouns: the pronouns must be a string"` | real |
| E5 | low | `runtime/celestia/shared/domain/entities/config.py:131-132`; `execute_request_usecase.py:1869` | `pronouns[key] = pronouns_of(value)` | real |
| E6 | low | `runtime/celestia/shared/config/load_config.py:166-179`; `display_names.py:40` | `names = {name: fixed_id for fixed_id, name in term_set.display_names.items() if _is_agent(fixed_id)}` | theoretical |
| E7 | low | `runtime/celestia/shared/domain/rules/display_names.py:60-67` | `pronouns[name] = value if isinstance(value, str) and value.strip() else THEY_THEM` | theoretical |
| E8 | low | `runtime/celestia/shared/config/schemas/term-set.schema.json:86-90`; `agent_command_catalog.py:1110-1112` | `"pronouns": {"type": "string", "minLength": 1, "maxLength": 40}` | theoretical |

### E1 — A Lab member's pronouns lose their leading and trailing space

`display_names.py:66` keeps the recorded string as it is:

```python
pronouns[name] = value if isinstance(value, str) and value.strip() else THEY_THEM
```

`_lab_names` writes the same unstripped value to `lab.created` (`execute_request_usecase.py:1869`), and
`pronouns_of` returns the raw string (`config.py:131-132`). `_load_term_set` only calls `.strip()` to test for
blank, then stores the original.

**Failing scenario.** The DM sends `{"dev": {"name": "Keqing", "pronouns": " she/her "}}`, or the User edits
`teyvat.toml` to `pronouns = " she/her "`. Both schemas accept it (`minLength`/`maxLength` only). The skill then
says "Address an Agent as `Name (pronouns)`", so the Agent writes `Keqing ( she/her )`, and that spacing lands in
peer messages and PR bodies for the life of the Lab.

**Smallest fix.** Normalise once, in the two normalisers: return `pronouns.strip()` in `pronouns_of`, and use
`value.strip()` in `lab_pronouns`.

### E2 — A `lab.created` written before this Story has no pronoun field, and the skills give no fallback

The clause at `skills/factory-delivery-manager/SKILL.md:11` (the same sentence in all seven Role skills) tells the
Agent to read `dev_pronouns` / `validator_pronouns` from `lab.created`. It gives a `they/them` fallback for the
User entry, and none for a Lab member:

```text
read it from that Lab's `lab.created` record, where the Dev's is `dev_name` with `dev_pronouns` ...
Address an Agent as `Name (pronouns)`, and use the User's Term Set entry for the User's pronouns, or
`they/them` when it holds none.
```

`display_names.py` implements the fallback (`lab_pronouns` returns `they/them` when the field is absent), but no
skill reads through that function: each Agent reads `celestia records tail --record labs` and the raw record.

**Failing scenario.** A Lab opened before the upgrade (`lab.created` holds `dev_name` only) is still open. The DM
reads the row, finds no `dev_pronouns`, and has no instruction. FR-37 forbids guessing from the name, yet the
most likely LLM outcome is a guess (`Keqing` → she/her). The same happens for the Validator at
`factory-delivery-manager/SKILL.md:135-139`.

**Smallest fix.** Add to the clause and to the Labs section: "or `they/them` when the record holds no
`dev_pronouns`".

### E3 — A retry with corrected pronouns is answered "done" and the correction is dropped

`_submitted_names` removes the pronouns from `request.submitted`:

```python
return {key: name_of(value) for key, value in names.items()}
```

`jsonl_record_repository.py:75-82` uses that record for CF104 ("request id reused with other input"), and
`_check_same_lab` compares only `lab_name`/`dev_name`/`validator_name` (`execute_request_usecase.py:1690-1697`).

**Failing scenario.** The DM sends `lab-create` with `dev: {name: "Keqing", pronouns: "he/him"}`, then retries with
the same `request_id` and `pronouns: "she/her"`. The submitted record is identical, so `append` returns the first
record, `_outcome_of` finds the earlier outcome, and the DM gets "Lab opened" again. `lab.created` keeps
`he/him`, and no CF104 is raised. Before this Story the full `names` object was compared, so the same retry was
refused as other input. This is a regression the diff introduces.

**Smallest fix.** Add the two recorded pronouns to `_check_same_lab`'s comparison (`opened.fields.get(
"dev_pronouns")` against `create.pronouns["dev"]`, and the validator pair), so the replay refuses a changed
pronoun with CF101.

### E4 — The CF608 message is wrong for a blank `pronouns`

`load_config.py:175-178` refuses a value that is not a string **and** a blank string, with one message:

```python
if not isinstance(pronouns, str) or not pronouns.strip():
    ... f"{relative_path}: names.{fixed_id}.pronouns: the pronouns must be a string"
```

**Failing scenario.** The User writes `pronouns = ""`. The load fails with "the pronouns must be a string", which is
false and sends the User looking for a type error. `test_should_refuse_cf608_when_a_term_set_entry_has_pronouns_that_are_not_a_string`
covers only `5`.

**Smallest fix.** Split the two messages: "must be a string" for a non-string, "must not be blank" for a blank one.

### E5 — Lab-create pronouns have no length or shape guard in the domain, only in the transport

`pronouns_of` returns whatever string it finds, and `_lab_names` copies it:

```python
pronouns[key] = pronouns_of(value)
```

The 40-character cap lives only in the two schemas. A direct usecase call (a test harness, or a future transport
that skips the catalog) records any length. The record append then refuses it at `P_LAB_CREATED` (`maxLength 40`)
after `_create_lab` has already made the folder, the worktree and the Channel (`execute_request_usecase.py:1630-1645`),
which leaves an orphan slot that the retry finds.

**Theoretical** today: both live transports validate first. **Smallest fix.** Refuse in `_lab_names` when the
pronoun is longer than 40 or has no `/`, with the same CF101 shape as the blank-name branch.

### E6 — Two Term Set entries may carry the same display name, and the name map keeps one

No loader check compares the nine display names; the schema has no uniqueness constraint. `display_name_index`
builds a dict keyed by the name, so the last entry wins.

**Failing scenario.** An edited `teyvat.toml` gives `po` and `architect` the name `Zhongli`. `SendMessage` to
`Zhongli` reaches whichever fixed id the dict yields; the User cannot tell which Agent answered. The pronouns are
now also ambiguous for anyone joining the two maps by name. Pre-existing from Story 9.2 (see
`review-edge-cases-hunter-r2-s9-2.md`), not introduced here.

**Smallest fix.** In `_load_term_set`, refuse duplicate names with CF608, keyed with `lab_name_key` so that
zero-width and case variants also collide.

### E7 — `lab_pronouns` is keyed by display name, so a duplicate Lab name collapses to one entry

```python
if isinstance(name, str) and name:
    pronouns[name] = value if ...
```

Creation refuses a reused name (`used_names` + `_reserved_names`), so two Labs with one name can only come from a
hand-edited or older `labs.jsonl`. Then the second Lab's pronouns replace the first's, and an Agent addressing the
first Lab's Dev gets the second's pronouns. `display_name_index` has the same shape, so a fix must key both maps
by the Lab member id and render the name last.

**Theoretical.** **Smallest fix.** None until a record reader needs a name → pronoun join; keep as a known limit
in the function docstring.

### E8 — A pronoun value may hold anything, including a name

Both schemas admit any string, 1 to 40 characters. `_load_term_set` and `pronouns_of` add no shape check.

**Failing scenario.** A set holds `architect = { name = "Zhongli", pronouns = "Nahida" }`, or the DM returns
`{"name": "Ganyu", "pronouns": "she/her or Keqing"}`. The system accepts it and every Agent writes
`Zhongli (Nahida)`. No code can infer intent here, so this is a config-quality gap, not a crash.

**Theoretical.** **Smallest fix.** Add a shared `pattern` for the pair form (for example `^[a-z]{1,10}/[a-z]{1,10}$`,
case-insensitive) to `term-set.schema.json` and `agent_command_catalog.py`. This changes the accepted vocabulary, so
it needs a design decision before code.

---

## Appendix — hunted paths that are handled

| Hunted path | Handling |
| --- | --- |
| Role name with pronouns but no name | `term-set.schema.json:77-79` requires `name`; the loader also refuses `name_of(value) == ""` as CF608 (`load_config.py:168`). |
| A pronoun string with a name-like value | Accepted by design (see E8); no crash and no name inference. |
| The User entry as a bare string | `user_pronouns` returns `they/them` (`display_names.py:50-52`), tested. |
| A Lab member named like a role | `_reserved_names` includes `term_set.display_names.values()` (`execute_request_usecase.py:1707`), refused as CF407. |
| Two Labs with the same name | `used_names` plus `lab_name_free` refuse the reuse (same code path). |
| `pronouns` longer than 40 | Refused at both schemas (`CF101` / CF608). The domain gap is E5. |
| A skill reading a Lab member's pronouns from `lab.created` | New field present for new Labs; the missing-field case is E2. |
| An old `lab.created` without the fields, read by code | `lab_pronouns` falls back to `they/them`, and `_check_same_lab`/`_ensure_validator` read only the name fields. Tested in `test_display_names.py:143-160`. |
| `names` as a non-object on `lab-create` | Refused before `submitted_fields` runs (`execute()` validates at line 301, appends at line 304). |
| `{name}` without pronouns on `lab-create` | Refused as CF101 by the command schema (`agent_command_catalog.py:1113-1114`); the skill never promises that form. |
| A `lab` key sent as `{name, pronouns}` | Refused as CF101 (`agent_command_catalog.py:1080`). |
