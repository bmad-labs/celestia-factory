# Blind Hunter review — Round 1, Story 9.10

Object: `git diff c787d40c..860edaaf`, branch `feat/9-10-pronouns`. Story `epics.md:2444-2459`,
CAP-10, FR-37. Lens: Blind Hunter only. Session `review-blind-hunter-r1-s9-10`. No code edited.

Focus: the `nameEntry` normaliser, the shipped sets, the lab-create request and record, the naming
prompt, the User fallback, the Role skills. The question for each finding: what wrong implementation
still passes every test and gate.

Findings: 1 high, 4 medium, 5 low.

---

## 1. HIGH — the skill tells an Agent to address a peer as `Name (pronouns)`, and `SendMessage` routes on the exact bare name

`skills/factory-dev/SKILL.md:11` (same line in all seven Role skills)

```markdown
Address an Agent as `Name (pronouns)`, and use the User's Term Set entry for the User's pronouns, ...
```

`runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py:57`

```python
        receiver = names.get(request.to) or self._session_agent(request.to)
```

`names` is `display_name_index(...)` (`display_names.py:34-41`), keyed by the bare Term Set or
`lab.created` name: `{"Ganyu": "lab-1-validator", ...}`. The lookup is exact. An Agent that reads the
new sentence as the addressing format for the tool passes `Ganyu (she/her)` as `to`. The lookup misses,
`_session_agent` answers None because the value is not a `uds:` socket, so `_report_unnamed` runs:

```python
            f'{sender} messaged "{addressed}", but {reason}; the message is not recorded',
```

The DM is not written at all; one `dm-recipient` health item is the only trace. The message is lost
silently, which is the failure FR-37 and Story 9.10 exist to prevent. The sentence sits inside the
`SendMessage` paragraph, after "`SendMessage` takes a display name only", so it reads as a tool-call
rule. The new test only checks that the phrase is present
(`test_skill_sendmessage_names.py:66-78`), so the wrong reading passes every gate.

Smallest fix: separate prose from the argument. Replace the sentence with "In the text you send,
address an Agent as `Name (pronouns)`; the `to` argument of `SendMessage` takes the bare display
name." Update `FIXED_CLAUSE`/`LAB_CLAUSE` with it.

---

## 2. MEDIUM — the Teyvat naming prompt gives `Nahida` as the example, and the same prompt forbids `Nahida`

`runtime/config/term-sets/teyvat.toml:9` and `:7`

```toml
fixed Role names (Asmoday, Neuvillette, Nahida, Zhongli). If every fitting place or character is already used, invent \
...
Return each member's name with its pronouns (for example `{ name = "Nahida", pronouns = "she/her" }`); a character \
```

The prompt bans `Nahida` as a Lab member on line 7, then offers `Nahida` as the model answer on line 9.
A DM that copies the example creates a name already reserved by the Term Set, and `lab-create` refuses
`CF407` (`_reserved_names`, `execute_request_usecase.py:1703-1713`). No test reads the example, so the
defect ships green. `Nahida` is also the PO's display name, so this is the exact collision the sentence
before it tries to stop.

Smallest fix: use a neutral placeholder, for example `{ name = "<character>", pronouns = "she/her" }`,
or an invented character name that the prompt does not list.

---

## 3. MEDIUM — the UAT precondition counts 10 matches and demands 9, so the case fails on a correct install

`tests/uat/testcases/TC-9.10-01-agents-address-each-other-correctly.md:40-41`

```markdown
- [ ] The product's config is this branch's: `grep -c 'pronouns = ' "$CONFIG/term-sets/teyvat.toml"`
  prints `9`
```

Measured on this tree:

```text
$ grep -c 'pronouns = ' runtime/config/term-sets/teyvat.toml
10
```

`grep -c` counts lines. The nine `[names]` entries are nine lines, and the prompt's example on
`teyvat.toml:9` is a tenth line. The case stops at its own precondition before scenario 1. The
`enterprise.toml` file has the same shape (its prompt example is also a matching line).

Smallest fix: count the `[names]` section only, for example
`sed -n '/^\[names\]/,$p' "$CONFIG/term-sets/teyvat.toml" | grep -c 'pronouns = '` and keep `9`.

---

## 4. MEDIUM — no unit test says the shipped prompt asks for pronouns; AC2 rests on a NOT RUN case

`runtime/config/test_default_config.py:180-182`

```python
    assert target["lab_naming_prompt"].startswith(expected["lab_naming_prompt"])
    assert {fixed_id: entry["name"] for fixed_id, entry in target["names"].items()} == expected["names"]
    assert all(entry.get("pronouns") for entry in target["names"].values())
```

`startswith` keeps the PRD text and accepts any suffix. The three assertions prove the names carry
pronouns; none proves the prompt asks for them. A change that reverts either prompt to the PRD text
passes all 115 config tests. AC2, "the naming prompt returns pronouns for both members", is then
checked only by `TC-9.10-01` scenario 1, and that case is `NOT RUN`. The same hole exists in the DM
skill test, which checks the skill text, not the shipped prompt
(`test_skill_sendmessage_names.py:81-99`).

Smallest fix: add `assert "pronouns" in target["lab_naming_prompt"]` beside line 180. Optionally assert
the words "with its pronouns" or "with its pronouns" per set.

---

## 5. MEDIUM — `lab_pronouns` and `user_pronouns` have no production caller, so AC3's rule exists only as prose

`runtime/celestia/shared/domain/rules/display_names.py:50` and `:55`

```python
def user_pronouns(term_set: TermSet) -> str:
...
def lab_pronouns(lab_records: Iterable[Record]) -> dict[str, str]:
```

`grep -rn "lab_pronouns(\|user_pronouns(" runtime/celestia --include=*.py | grep -v test_` returns only
these two definitions. The only consumer of `TermSet.pronouns` is `user_pronouns`, which nothing calls.
The three new tests call the helpers directly, so they pass. In the product, "the User reads
`they/them` when the entry has none" and "never infer a pronoun from a name" are enforced only by the
skill sentence. A wrong implementation that renders no pronouns anywhere passes every gate. This is
Speculative Generality (`AGENTS.md` §10) until a caller exists: the status line still reads
`<display name> · <Role>` with no pronouns.

Smallest fix: either delete both helpers and their tests (the Story needs no product-side reader), or
wire `lab_pronouns`/`user_pronouns` into the one surface that renders an address. Do not ship an unused
pair and count its tests as AC3 coverage.

---

## 6. LOW — `pronouns_of` returns the stored value without stripping, and the loader accepts padded input

`runtime/celestia/shared/domain/entities/config.py:131-132`

```python
        if isinstance(pronouns, str) and pronouns.strip():
            return pronouns
```

Measured: `pronouns_of({"name": "X", "pronouns": "  she/her  "})` answers `'  she/her  '`. The loader
accepts the value because its check uses `pronouns.strip()` (`load_config.py:173-180`), and the schema
`minLength: 1` also accepts it. An Agent then writes `Name (  she/her  )`. `_lab_names` strips the
name (`name.strip()`, `execute_request_usecase.py:1868`) but not the pronouns.

Smallest fix: `return pronouns.strip()`.

---

## 7. LOW — a lab-create replay ignores changed pronouns and keeps the first record

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1696`

```python
        asked = (create.work_unit, create.names["lab"], create.names["dev"], create.names["validator"])
```

`_check_same_lab` compares unit and names only. A retry for the same `lab_id` with the same three names
and a different `dev_pronouns` passes the check and `_done` answers the first record. The DM sees
success and the new pronouns are silently dropped. For a lab-create replay the record id
`runner:lab-create:<lab_id>` is fixed, so the first value is the one that counts.

Smallest fix: add the two pronouns to `recorded`/`asked` so a changed value refuses `CF101`, or state in
the docstring that a replay never changes the recorded pronouns.

---

## 8. LOW — the "every shipped Term Set" test hard-codes two names

`runtime/celestia/shared/config/test_load_config.py:431`

```python
    for term_set_name in ("teyvat", "enterprise"):
```

`runtime/config/test_default_config.py:170` repeats the same pair. `DEFAULT_FILES` globs
`CONFIG.rglob("*.toml")` (`test_default_config.py:120`), so a third set is parsed but never checked for
pronouns. AC1 says "a shipped Term Set"; a new shipped set with bare names passes every test.

Smallest fix: iterate `sorted((CONFIG / "term-sets").glob("*.toml"))` and use the file stem as the
active set name.

---

## 9. LOW — `FIXED_CLAUSE` and `LAB_CLAUSE` are now byte-identical duplicates

`runtime/celestia/shared/files/repositories/test_skill_sendmessage_names.py:20` and `:32`

```python
FIXED_CLAUSE = (
...
LAB_CLAUSE = (
```

The two constants were already near-duplicates; this diff makes them identical. The next edit to one
role class will drift from the other silently, and the test cannot tell which class it checked.

Smallest fix: keep one constant and one expected clause while the classes are the same.

---

## 10. LOW — the `user_pronouns` docstring says the opposite of the code

`runtime/celestia/shared/domain/rules/display_names.py:51`

```python
    """The User's pronouns come only from the User's Term Set entry; no entry reads `they/them`."""
```

The clause "no entry reads they/them" is garbled. The intended rule is "an entry with no pronouns reads
`they/them`". The code (`term_set.pronouns.get(USER, THEY_THEM)`) does the right thing, so this is a
wording defect only.

Smallest fix: "The User's pronouns come only from the User's Term Set entry; an entry without pronouns
reads `they/them`."

---

## Checked and sound

- The `nameEntry` normaliser: `name_of` still reads both forms and `TermSet.names` keeps the raw value,
  so `pronouns` can read it. `Mapping` is imported in `load_config.py:4`.
- Both shipped sets: nine entries each, every one an object with a non-empty `pronouns`; the User entry
  is `they/them` in both. Teyvat gives `Neuvillette` he/him, `Nahida` she/her, `Zhongli` he/him.
- `lab-create` ingress: the generated catalog already allows `{name, pronouns}` for `dev`/`validator`
  and requires `pronouns` when the object form is used
  (`agent_command_catalog.py:1080-1145`), so the unit path matches the real socket path.
- `lab.created`: both pronoun fields are written on every create, `they/them` for a bare name, and the
  record schema allows them (`P_LAB_CREATED.schema.json:43,49`). Validation runs before
  `request.submitted`, so a refused ask writes no empty name.
- The loader check runs only when the entry is a `Mapping` with a `pronouns` key; a bare string falls
  back, which AC3 requires.
- Targeted run: `pytest -q runtime/celestia/shared/config/test_load_config.py
  runtime/celestia/shared/domain/entities/test_config.py runtime/config/test_default_config.py` → 115
  passed.
