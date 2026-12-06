# Review round 3 — Blind Hunter, Story 9.10

- Object: `git diff 9945f7c2..fc54119a` on `feat/9-10-pronouns`; context `git diff c787d40c..fc54119a`.
- Story: `epics.md:2444-2459`, CAP-10, FR-37, D20. Model deepseek-v4.1-flash, effort high.
- Session `review-blind-hunter-r3-s9-10`. Lens: Blind Hunter only. No file edited.
- Finding floor: the diff is 45,547 bytes = 44.48 kB; `sqrt(44.48) = 6.67`; `floor(6.67 + 1) = 7`;
  `min(7, 10) = 7`. Found 7 new defects and 4 round-2 rows still open.
- Checks: 164 tests in the four touched config/reconcile modules, 281 in
  `test_execute_request_usecase.py`, all pass; `--collect-only` prints **6730**, matching the spec.
  `render_records.py` on a copy of `designs/` produces no diff; `check_records_negative.py` reports
  `negative cases 459, wrongly accepted 0`. Full-suite time was not repeated.
- Reproductions ran the real loader, the real record repository and the real use case under `/tmp`.

Counts: **0 high, 1 medium, 6 low**, plus 4 round-2 lows still open.

---

## Medium

### M1. The parenthesis rule covers Lab member names only, so a Term Set name can still equal a member's prose form and take its message

`runtime/celestia/shared/config/load_config.py:170-186` (no parenthesis check), and
`runtime/celestia/shared/domain/rules/display_names.py:35`

```python
    names = {name: fixed_id for fixed_id, name in term_set.display_names.items() if _is_agent(fixed_id)}
```

The round-3 guard sits in `_lab_names` only:

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1877`

```python
            if key in ("dev", "validator") and ("(" in name or ")" in name):
```

**What is wrong.** A Term Set is User-editable (FR-37), and the skill now teaches `Name (pronouns)`
as the prose form, so a User can plausibly write the pronoun into the name. The loader accepts it.
Measured with the real loader and a real `lab.created` row:

```text
loaded po name: 'Product Owner (they/them)'
to='Product Owner (they/them)' routes to: po
```

The lab member is named `Product Owner`, which `_reserved_names` allows because the reserved value is
the parenthesised string. The Validator's prose form is exactly the PO's display name, so an Agent
that copies the prose form into `to` delivers to the PO. This is the same misdelivery the guard was
added to stop (round-2 edge-case M1); the guard closes one name source and leaves the other open.

**Smallest fix.** Apply the same `(`/`)` refusal to every Term Set display name in `_load_term_set`
(`CF608`, naming the file and key), or add each Term Set entry's `Name (pronouns)` form to
`_reserved_names` so no member can take the prefix. State the rule in `term-set.schema.json`.

---

## Low

### L1. The rebuild cannot replay a `request.submitted` row the previous commit of this Story wrote

`runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:177-180`

```python
    The record keeps the bare names and the two pronouns apart, so the rebuild puts the object form back
    and the replayed ask writes the same record. A record written before the pronoun fields keeps its bare
    names and replays without them, so its identity does not change.
```

**What is wrong.** A row written by `9945f7c2` holds `names = {"dev": "Keqing (she/her)", ...}` and no
pronoun fields. `carried` is `False`, so the names pass through unchanged and the new guard refuses
them in `_lab_names`. Measured with the real use case:

```text
execute round1 -> FactoryError: names.dev: a member name may not hold parentheses; the prose form reads `Name (pronouns)`
```

`_replay` catches the error and logs it, no `request.done` is written, and every loop repeats. The spec
says "An old record without the fields replays with bare names and no pronoun fields"
(`spec-9-10-…:70`), which is false for that row shape. A main-era row is also affected if a DM ever
sent a parenthesised member name; main accepted one. No installed factory has a `9945f7c2` row, so the
impact is narrow.

**Smallest fix.** In `_request_from`, when a member value holds the exact round-2 form
`Name (x/y)`, split it there and set `carry_pronouns=False` for the rest, or version the row and let
the guard apply to new asks only.

### L2. A row with one pronoun field is accepted by the schema and refused forever by the rebuild

`runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:189`

```python
    carried = all(isinstance(fields.get(f"{member}_pronouns"), str) for member in ("dev", "validator"))
```

`P_REQUEST_SUBMITTED.schema.json:50-59` makes each pronoun field optional on its own, with no
dependency. Measured with a row that holds only `dev_pronouns`:

```text
partial same: False
stored: {...'dev_pronouns': 'she/her'}
again : {...}           # both pronoun fields dropped
```

`append` then raises `CF104` on every replay, and no outcome is ever written. No current writer emits
one field alone, so this is a contract/consumer mismatch, not a live failure today.

**Smallest fix.** Rebuild each member from its own field and carry only the fields the row holds
(per-member carry, not one `all`), or make the two fields required together in the schema.

### L3. A whitespace-only pronoun passes both schemas and is refused `CF101`, so the domain is still stricter than the schemas

`runtime/celestia/shared/domain/entities/config.py:136-140`

```python
def pronouns_are_valid(value: object) -> bool:
    """True for the 1-to-40-character string both request schemas accept, once surrounding space is gone."""
    if not isinstance(value, str):
        return False
    return 0 < len(value.strip()) <= 40
```

**What is wrong.** The ingress schema (`agent_command_catalog.py:1110-1112`) and the Term Set schema
have `minLength: 1`, so `" "` is valid to both. Measured: `schema accepts pronouns=' '` is `True`,
`pronouns_are_valid(" ")` is `False`. The DM validates, sends, and gets `CF101` "must be a string of
1 to 40 characters" for a string that is 1 character. The spec's row "Domain rule vs schemas | one
1-to-40 rule in the domain and both schemas' bounds" is therefore false for the whitespace case.

**Smallest fix.** Add `"pattern": "\\S"` to `pronouns` in the ingress schema, the Term Set schema and
the two record schemas, and keep the domain strip as the one rule. Or accept the value.

### L4. A display name of only zero-width characters loads and maps to an invisible key

`runtime/celestia/shared/config/load_config.py:172`

```python
        if not name:
```

`name_of` strips spaces, not format characters, and the duplicate check below computes `lab_name_key(name)`,
which does remove them. Measured with the real loader: `po = { name = "\u200b", … }` loads and
`display_names["po"] == "\u200b"`. The PO is then addressable only by a string that renders as
nothing, and no error says so. The check is the one r2 edge-case L1 touched; it still uses the wrong
predicate.

**Smallest fix.** `if not lab_name_key(name):`, and use `lab_name_key(name)` as the stored key, so the
check, the duplicate check and the routing key agree.

### L5. The strip in `name_of` leaves the file the DM reads and the routing map out of step

`runtime/celestia/shared/domain/entities/config.py:108-120`

```python
    if isinstance(value, str):
        return value.strip()
```

The loader stores the raw value in `TermSet.names`; only `display_names` strips. The DM skill tells
the DM to read the raw file (`skills/factory-delivery-manager/SKILL.md:25`:

```markdown
   display names and their pronouns in `.factory-runtime/config/term-sets/<active_term_set>.toml`.
```

Measured: `po = { name = " Nahida " }` loads, the file shows ` Nahida `, and
`display_names["po"] == "Nahida"`. A DM that copies the file's string passes padding and the exact
lookup misses. The r2 L1 fix moved which side misses; it did not close the gap.

**Smallest fix.** Refuse a padded display name at load (`CF608`, "must not be padded"), or write the
stripped form back so the file and the map hold one string.

### L6. Two docstrings still state the removed pair rule

`runtime/celestia/shared/domain/entities/config.py:127` and `:137`

```python
    The loader refuses a `pronouns` value that is not a `she/her` string as `CF608` before a reader sees it.
```

```python
    """True for the 1-to-40-character string both request schemas accept, once surrounding space is gone."""
```

`pronouns_of` no longer describes the rule it enforces, and `pronouns_are_valid` is also the loader's
rule for `term-set.schema.json`, not only a request schema. `_check_same_lab`'s docstring
(`execute_request_usecase.py:1688`) also says "the three names" and omits the two pronouns it now
compares. A reader will implement the old rule from these.

**Smallest fix.** State the 1-to-40-character rule in `pronouns_of` and `_check_same_lab`, and say
"the request and Term Set schemas" in `pronouns_are_valid`.

---

## Round-2 rows still open (not fixed in this round)

| id | Where | Still true |
| --- | --- | --- |
| r2-blind L2 | `runtime/config/term-sets/enterprise.toml:5-6` | The prompt orders `<Squad> Engineer` / `<Squad> QA`, then shows `{ name = "Ada Lovelace", … }`; `test_default_config.py:183-184` checks the placeholder for Teyvat only. |
| r2-blind L4 | `runtime/celestia/shared/config/load_config.py:177-182` | The duplicate-name guard still covers `user`, `factory`, `lab` and `factory-wiki`, which `display_name_index` never routes. |
| r2-blind L5 | `runtime/celestia/shared/config/load_config.py:194-201` | The blank and length pronoun branches stay shadowed by the schema for `""` and 41 characters, and the two new tests assert them through `AcceptingValidator`. |
| r2-blind L7 | `runtime/config/test_default_config.py:170`, `:176` | `TERM_SETS` enumerates the directory but `_expected_term_sets()[name]` builds only the two PRD rows, so a third shipped set raises `KeyError`. |

---

## Checked and sound

- The round-2 H1 fix holds: a current row's `names` are bare, the two pronouns sit beside them, and
  `_request_from(record).submitted_fields() == record.fields` for a current row and for a main-era row
  (measured). A real `lab-create` replay of each opens the Lab with the same record, no `CF104`.
- `_check_same_lab` compares the pronoun tuple positionally, and
  `test_should_accept_a_replay_when_each_members_pronouns_match_their_own_name` fails if either
  position is swapped, so the r2 edge-case F3 mapping gap is closed.
- The `CF101` message prints both pronoun pairs; `test_should_refuse_cf101_when_a_replay_changes_a_pronoun`
  asserts each.
- The design `P_REQUEST_SUBMITTED.schema.json` and the runtime copy are byte-identical, the generated
  md matches `render_records.py`, and `check_records_negative.py` is clean.
- `_PRONOUNS_FORM` has no remaining import; `pronouns_are_valid` keeps one caller in `_lab_names` and
  one in the loader; no orphan test or symbol.
- `test_should_match_prd_names_and_ask_for_pronouns_when_a_term_set_ships` now uses `startswith`, so
  the PRD prefix rule is enforced again (r2 blind L6 closed).
- The UAT case's Given names the two shipped files and its Then raises on a failure; the case no
  longer depends on the file count in the product's config directory (r2 blind M2 closed).
- Focused runs: 164 + 281 passed; no flake.
