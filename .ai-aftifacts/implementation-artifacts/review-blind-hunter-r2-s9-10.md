# Review round 2 — Blind Hunter, Story 9.10

- Object: `git diff 860edaaf..9945f7c2` on `feat/9-10-pronouns`; `git diff c787d40c..9945f7c2` for context.
- Story: `epics.md:2444-2459`, CAP-10, FR-37, D20. Model: deepseek-v4.1-flash, effort high.
- Session: `review-blind-hunter-r2-s9-10`. Lens: Blind Hunter only. No file edited.
- Finding floor: diff is 71.2 kB, `sqrt(71.2) = 8.44`, `floor(8.44 + 1) = 9`, `min(9, 10) = 9`. Found 10.
- Re-ran the seven touched test modules: **450 passed** in 226 s. The round-1 rows are not re-reported.
  Each row below is a new defect, or a round-1 fix that is wrong.

Counts: **1 high, 2 medium, 7 low**.

---

## High

### H1. `request.submitted` stores `Name (pronouns)`, the crash replay feeds it back as a name, and the replay is refused `CF104`

`runtime/celestia/modules/delivery/models/requests/execute_request_request.py:74-76`

```python
    submitted = {key: name_of(value) for key, value in names.items()}
    for member in ("dev", "validator"):
        submitted[member] = f"{name_of(names.get(member))} ({pronouns_of(names.get(member))})"
```

`runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:132` and `:168-173`

```python
                self._execute_request.execute(_request_from(record))
...
    params.update({name: fields[name] for name in REQUEST_FIELDS if name in fields})
```

**What is wrong.** The round-1 fix for a corrected-pronoun retry put pronouns into the submitted
display name. The reconciler is the only reader of that record (`request.submitted.md:12`), and its
replay rebuilds the request from the record. The value is not idempotent: the second
`submitted_fields()` wraps the already-wrapped string. Measured with the real use case and the real
repository (script under `/tmp`, no repo edit):

```text
stored names: {'lab': 'Liyue', 'dev': 'Keqing (they/them)', 'validator': 'Ganyu (they/them)'}
replay request names: {'lab': 'Liyue', 'dev': 'Keqing (they/them)', 'validator': 'Ganyu (they/them)'}
replayed submitted_fields: {'lab': 'Liyue', 'dev': 'Keqing (they/them) (they/them)', ...}
REPLAY REFUSED: FactoryError ErrorCode.REQUEST_ID_REUSED ...
```

`JsonlRecordRepository.append` compares the fields under the same request id and raises `CF104`
(`jsonl_record_repository.py:75-82`). `_replay` catches it and logs. No `request.done` is written, so
the unanswered lab-create never clears; every loop logs the same refusal. This hits the common bare
name path, not only an explicit pronoun. No test covers it: `_submitted` in
`test_reconcile_runs_usecase.py:465` has no `names`, and the replay test at `:481` uses a merge.

The record also stops holding a display name. The design example and description say it does
(`request.submitted.md:31`, `:85-89`: `"dev": "Keqing"`).

**Smallest fix.** Make the submitted member round-trip. In `_request_from`, turn each `dev`/`validator`
string `Name (x/y)` back into `{"name": "Name", "pronouns": "x/y"}` before the call, or store the two
pronouns as separate submitted fields and rebuild the objects there. Add
`test_should_replay_a_lab_create_after_a_crash` to the reconciler suite.

---

## Medium

### M1. The new pair guard refuses a lab-create answer the shipped prompt invites, and no design states the rule

`runtime/celestia/shared/domain/entities/config.py:12`

```python
_PRONOUNS_FORM = re.compile(r"[A-Za-z][A-Za-z-]*(?:/[A-Za-z][A-Za-z-]*)+")
```

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1877-1884`

```python
                and not pronouns_are_valid(value["pronouns"])
...
                    f"names.{key}.pronouns: {value['pronouns']!r} is not a form like `she/her`",
```

`runtime/config/term-sets/teyvat.toml:9`

```toml
Return each member's name with its pronouns (for example `{ name = "<character>", pronouns = "she/her" }`); a character \
```

**What is wrong.** The prompt asks for "its pronouns" and bounds only the unclear case (`they/them`).
The ingress schema accepts any string of 1 to 40 characters
(`agent_command_catalog.py:1110-1112`), and so do `P_LAB_CREATED` and `term-set.schema.json`. The
domain now requires slash-separated ASCII words. A DM answer the prompt allows, such as
`{"pronouns": "any"}` or `{"pronouns": "she/her (preferred)"}`, passes the schema and is refused
`CF101` after the names were generated. `CF101` is final (`Status.INVALID`), so the DM must regenerate
and resend. The prompt gives no format, and round-1 E8 said this vocabulary change needs a design
decision first; the fix added it without one. No test feeds a prompt-legal non-pair value through the
real ingress.

**Smallest fix.** State the accepted form in both shipped prompts ("write the pronouns as a slash
pair, for example `she/her`") and add the same `pattern` to the ingress `names` schema and
`term-set.schema.json`. That is a design change: propose it with `bmad-correct-course`. If the rule is
not approved, remove `pronouns_are_valid` from `_lab_names`.

### M2. UAT scenario 1 now reads every installed Term Set but asserts shipped-set facts

`tests/uat/testcases/TC-9.10-01-agents-address-each-other-correctly.md:54` and `:57`, `:90-93`

```markdown
**Given** the two shipped Term Sets as the product installs them
for path in "$CONFIG"/term-sets/*.toml; do
...
shipped=$(ls "$CONFIG"/term-sets/*.toml | wc -l | tr -d ' ')
grep -c ' they/them True' "$RUN_DIR/evidence/tc-9101-sets.txt"
```

**What is wrong.** The unit test enumerates the *repo defaults* (`INSTALLED_DEFAULTS`), but the UAT
enumerates the *product's* config directory. FR-37 lets the User add a Term Set there. A custom set
with the User as `she/her`, or with a prompt that keeps the meaning but not the exact sentence, fails
`grep -c ' they/them True'` and the case fails on a correct product. The Given still says "the two
shipped Term Sets", and the precondition at `:40-41` still hardcodes `9`.

**Smallest fix.** Name the two shipped files in the loop (`for name in teyvat enterprise`) and keep
the per-file checks, or add a shipped-set list the case reads from the install.

---

## Low

### L1. The loader's pair guard stops a User's custom Term Set at startup

`runtime/celestia/shared/config/load_config.py:196-200`

```python
            if not pronouns_are_valid(pronouns):
                raise ConfigError(
                    ErrorCode.CONFIG_INVALID,
                    f"{relative_path}: names.{fixed_id}.pronouns: the pronouns must be a form like `she/her`",
                )
```

**What is wrong.** `term-set.schema.json:86-90` still accepts any 1-to-40-character string. A User
who copies a shipped set and writes `pronouns = "any"` gets `CF608` and the Factory does not start.
No shipped file, PRD line or design doc names the pair vocabulary. This is the startup surface of M1,
and the schema and loader disagree about what a valid file is.

**Smallest fix.** Put the same `pattern` in the Term Set schema and document the rule (with
`bmad-correct-course`), or drop the loader check until the design approves it.

### L2. The Enterprise prompt's example contradicts its own naming rule, and the new test pins the placeholder only for Teyvat

`runtime/config/term-sets/enterprise.toml:5-6`

```toml
not used yet in this project. Name its members `<Squad> Engineer` and `<Squad> QA`. Return each member's name \
with its pronouns (for example `{ name = "Ada Lovelace", pronouns = "she/her" }`); a member with no clear pronouns \
```

`runtime/config/test_default_config.py:187-188`

```python
    if name == "teyvat":
        assert '`{ name = "<character>", pronouns = "she/her" }`' in target["lab_naming_prompt"]
```

**What is wrong.** The round-1 fix removed the banned Role name from the Teyvat example and added a
guard, but left the sibling defect in Enterprise: the prompt says to name the members
`<Squad> Engineer` and `<Squad> QA`, then shows a person's name. A DM can copy `Ada Lovelace` and break
the scheme. The new test checks only Teyvat, so the Enterprise example can stay wrong.

**Smallest fix.** Use `{ name = "<Squad> Engineer", pronouns = "she/her" }` in the Enterprise prompt
and assert the placeholder for both sets.

### L3. `_check_same_lab` can refuse a retry that differs only by pronoun, and prints the same names on both sides

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1706-1712`

```python
        if recorded != asked:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"lab_id: Lab {create.lab_id} is recorded for {recorded[0]} as "
                f"{recorded[1]}/{recorded[2]}/{recorded[3]}, and this retry names {asked[0]} as "
                f"{asked[1]}/{asked[2]}/{asked[3]}",
            )
```

**What is wrong.** The fix added `recorded[4]`/`[5]` and `asked[4]`/`[5]` to the comparison, but not
to the message. A replay that changes only a pronoun gets `CF101` saying the recorded names and the
retry names are the same. The DM cannot see what to change. This is the exact retry the fix added.

**Smallest fix.** Add the two pronouns to the message, for example
`... as Liyue/Keqing (she/her)/Ganyu (he/him), and this retry names ...`.

### L4. The duplicate-name guard covers entries that no `SendMessage` can reach

`runtime/celestia/shared/config/load_config.py:177-182`

```python
        key = lab_name_key(name)
        if key in seen:
            raise ConfigError(
                ErrorCode.CONFIG_INVALID,
                f"{relative_path}: names.{fixed_id}: the display name repeats names.{seen[key]}",
            )
```

`runtime/celestia/shared/domain/rules/display_names.py:35`

```python
    names = {name: fixed_id for fixed_id, name in term_set.display_names.items() if _is_agent(fixed_id)}
```

**What is wrong.** The guard compares every entry, including `user`, `factory`, `lab` and
`factory-wiki`, which `display_name_index` never routes. A custom set that gives the User the PO's
name now refuses to load, although no `SendMessage` can reach the User. It casefolds too, so
`Nahida`/`nahida` is refused even though routing matches exact strings.

**Smallest fix.** Apply `seen` only to fixed ids that are Agents (Role values and `lab-*`), or state
in the Term Set docs that all display names, including the User's, must be unique.

### L5. The new blank and length loader messages are unreachable in production

`runtime/celestia/shared/config/load_config.py:191-199`

```python
            if not pronouns.strip():
                raise ConfigError(
...
            if not pronouns_are_valid(pronouns):
```

`runtime/celestia/shared/config/schemas/term-set.schema.json:86-90`

```json
            "pronouns": {
              "type": "string",
              "minLength": 1,
              "maxLength": 40
            }
```

**What is wrong.** `_validate` runs before the loop (`load_config.py:162`). The schema already
refuses a blank value and a value over 40 characters, so the User sees the JSON-schema message, not
"the pronouns must not be blank". The new tests use `AcceptingValidator`, so they pass while the real
loader never reaches those two branches. The pair check is reachable; the blank and length checks are
not.

**Smallest fix.** Put the blank and length rules in the schema and keep one message per failure, or
remove the duplicate loader branches and test the schema message instead.

### L6. The prompt test no longer enforces the prefix the spec promises

`runtime/config/test_default_config.py:183`

```python
    assert expected["lab_naming_prompt"] in target["lab_naming_prompt"]
```

**What is wrong.** `in` passes when the PRD text appears anywhere. The Story spec says "The PRD text
stays the prefix of each prompt"
(`spec-9-10-…md:60`). A later edit can put the pronoun sentence first and the PRD text second; the
test stays green. The round-1 fix replaced `startswith` to add the new assertion, but the prefix rule
was lost.

**Smallest fix.** Keep both: `assert target["lab_naming_prompt"].startswith(expected["lab_naming_prompt"])`
and the new pronoun assertion.

### L7. A third shipped Term Set makes the new parametrized test raise `KeyError`

`runtime/config/test_default_config.py:170`, `:176`, and `:110`

```python
TERM_SETS = sorted(path.stem for path in (CONFIG / "term-sets").glob("*.toml"))
...
    expected = _expected_term_sets()[name]
...
    term_sets: dict[str, dict] = {"teyvat": {"names": {}}, "enterprise": {"names": {}}}
```

**What is wrong.** The round-1 F4 fix made the test enumerate every shipped set, but
`_expected_term_sets` still builds only Teyvat and Enterprise from the PRD. Add a third set and the
test raises `KeyError` before any assertion. It does fail, but the failure names no set and says
nothing about the missing PRD row; the new set is never checked against the PRD.

**Smallest fix.** Build `_expected_term_sets` from the same shipped list, or `pytest.skip` with a
clear message when the PRD has no row for a set.

---

## Checked and sound

- The seven Role skills carry the merged `CLAUSE` byte for byte; the prose form and the `to`
  argument are now separate sentences, and the boot line is asserted.
- `user_pronouns`, `lab_pronouns`, `LAB_MEMBER_PRONOUNS`, `USER` and `TermSet.pronouns` have no
  remaining caller; the deletion leaves no import or test behind.
- `pronouns_of` strips, and `_check_same_lab` reads an old `lab.created` without the pronoun fields
  as `they/them`, so a bare replay of an old Lab still matches.
- The Teyvat example no longer names a banned Role, and the exact-sentence assertion catches a
  removed pronoun sentence in both sets.
- The seven touched test modules: 450 passed.
