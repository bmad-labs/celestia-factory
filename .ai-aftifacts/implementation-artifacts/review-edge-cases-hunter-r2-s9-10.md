# Review — Edge Cases Hunter, round 2, Story 9.10

Branch `feat/9-10-pronouns`, head `9945f7c2`, round-1 base `860edaaf`, context base `c787d40c`.
Lens: edge cases only. No file edited. Round-1 rows are not repeated; row E3's fix is checked and one part of it is wrong (H1).

Method: path walk of every changed hunk, plus three throwaway reproductions under the approved temp folder.
Targeted run of the six changed test modules: **420 passed**. Reproductions ran the real `_world` fixture and the real
config loader.

Counts: **5 findings — 1 high, 1 medium, 3 low.**

---

## Findings

| id | Severity | Location | Quoted line | Real / theoretical |
| --- | --- | --- | --- | --- |
| H1 | **high** | `runtime/celestia/modules/delivery/models/requests/execute_request_request.py:76`; `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:168-173` | `submitted[member] = f"{name_of(names.get(member))} ({pronouns_of(names.get(member))})"` | real |
| M1 | medium | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1874` | `if not name or not lab_name_key(name):` | theoretical today |
| L1 | low | `runtime/celestia/shared/config/load_config.py:172`, `:177` | `if not name:` | real |
| L2 | low | `runtime/celestia/shared/domain/entities/config.py:12`, `:143` | `_PRONOUNS_FORM = re.compile(r"[A-Za-z][A-Za-z-]*(?:/[A-Za-z][A-Za-z-]*)+")` | real |
| L3 | low | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1709-1714` | `f"lab_id: Lab {create.lab_id} is recorded for {recorded[0]} as "` | real |

### H1 — The lab-create record no longer replays: the pronoun is appended a second time, and `CF104` refuses the recovery

`_submitted_names` writes the rendered form into `request.submitted`:

```python
        submitted[member] = f"{name_of(names.get(member))} ({pronouns_of(names.get(member))})"
```

`ReconcileRunsUseCase._replay` rebuilds the ask from that same record and calls `execute` again
(`reconcile_runs_usecase.py:168-173`):

```python
def _request_from(record) -> ExecuteRequestRequest:
    ...
    params.update({name: fields[name] for name in REQUEST_FIELDS if name in fields})
```

`execute` then calls `request.submitted_fields()` (`execute_request_usecase.py:306`), which runs `_submitted_names`
on the already-rendered strings. The result is `"Keqing (she/her) (they/them)"`, not the record's
`"Keqing (she/her)"`. `append` compares the fields and raises before any action:

```text
FactoryError('requests.jsonl: request id delivery-manager:request:lab-create:epic-3 was used with different input; use a new request id')
```

**Failing scenario, measured.** The runner dies after `request.submitted` and before `request.done` of a lab-create.
On the next loop, `_replay` sends the record back, `append` raises `CF104`, and the Lab keeps its `lab.created` with no
App Validator: `_ensure_validator` is never reached. Every loop logs "was replayed and refused" and nothing recovers
it. The same happens to every `request.submitted` record written before this Story, because its bare `"Keqing"` also
re-renders to `"Keqing (they/them)"`. This contradicts `_create_lab`'s own docstring ("a retry answers it") and the
spec row "Submitted identity".

**Smallest fix.** Keep `names` bare in the record and carry the two pronouns beside it, then rebuild them in
`_request_from`:

- `submitted_fields`: `fields["names"]` stays `{key: name_of(value)}`, and add `fields["dev_pronouns"]`,
  `fields["validator_pronouns"]` (top-level; `P_REQUEST_SUBMITTED` has no `additionalProperties: false`).
- `_request_from`: turn `dev`/`validator` back into `{"name": …, "pronouns": …}` from those fields.
- Add a reconcile test that replays a submitted lab-create and asserts `request.done` plus a launched Validator.

Do not parse `" ("` out of the rendered string: a name may hold that text (M1).

### M1 — A generated member name may hold the `Name (pronouns)` address form, so a prose address can route to the wrong Agent

`_lab_names` accepts any name that is non-empty after `lab_name_key`:

```python
            if not name or not lab_name_key(name):
```

Measured: `_lab_names` accepts `dev = {"name": "Ganyu (he/him)"}` beside `validator = "Ganyu"`, and the two names
differ under `lab_name_key`. `display_name_index` keys the map by the bare name, so `"Ganyu (he/him)"` maps to
`lab-1-dev`, while the Validator's prose address is also `"Ganyu (he/him)"`. An Agent that passes the prose form as
`to` reaches the Dev, not the Validator. The same member renders as `"Ganyu (he/him) (he/him)"` in prose.

**Failing scenario.** The DM names a character with a parenthetical title. The message about the Validator lands in the
Dev's inbox. **Theoretical today**: the prompt asks for a character name, so a parenthetical is unlikely.

**Smallest fix.** Refuse a member name that holds `(` or `)` in `_lab_names` with `CF101`, and add each member's
rendered form to `_reserved_names`. Both are one line.

### L1 — A Term Set display name is neither stripped nor refused when blank, while the duplicate check strips it

`load_config.py:172` and `:177` disagree:

```python
        if not name:
            raise ConfigError(...
        key = lab_name_key(name)
```

Measured with the real schema: `po = { name = "   ", pronouns = "she/her" }` loads, and
`display_name("po")` answers `'   '`. A padded `name = " Nahida "` also loads. Its duplicate with `"Nahida"` is refused,
but alone it stays padded: `SendMessage` looks it up by exact string, so an Agent that writes `Nahida` misses an Agent
whose display name the file shows as `Nahida`. The duplicate check makes the padding invisible; the lookup does not.

**Failing scenario.** A User edits the Term Set and leaves a trailing space. The PO becomes unreachable by the name
the User reads in the file, and no error says why. **Real**, low impact.

**Smallest fix.** Refuse `not name.strip()` as blank, and store `name.strip()` in the `TermSet` (or in
`display_names`), so the check and the lookup agree.

### L2 — The pronoun shape rule is stricter than both schemas, so the DM validates a request that the usecase refuses

`pronouns_are_valid` accepts only ASCII words joined by `/`:

```python
    return 0 < len(text) <= 40 and _PRONOUNS_FORM.fullmatch(text) is not None
```

Measured: `"she / her"`, `"they"`, and `"она/её"` are all `False`. `term-set.schema.json:86-90` and
`agent_command_catalog.py:1110-1112` still accept any string of 1–40 characters, so a DM request passes the catalog
schema and then gets `CF101` from `_lab_names`; a User file passes the schema and gets `CF608` at load. The schemas
also still carry the old description that the loader no longer enforces.

**Failing scenario.** The DM sends `{"name": "Ganyu", "pronouns": "she / her"}`. The command schema says valid, the
usecase refuses, and the DM retries the same shape. **Real**, low impact; a design decision is needed.

**Smallest fix.** Put the same `pattern` and 40-character cap in both schemas, and return the schema's message. If a
space or a one-word set should pass, loosen `_PRONOUNS_FORM` instead.

### L3 — The `CF101` for a changed pronoun shows three identical names

`_check_same_lab` compares six values but prints three:

```python
                f"lab_id: Lab {create.lab_id} is recorded for {recorded[0]} as "
                f"{recorded[1]}/{recorded[2]}/{recorded[3]}, and this retry names {asked[0]} as "
                f"{asked[1]}/{asked[2]}/{asked[3]}",
```

**Failing scenario.** The DM replays with the same three names and another pronoun. The message reads
`Lab lab-1 is recorded for epic-3 as Liyue/Keqing/Ganyu, and this retry names epic-3 as Liyue/Keqing/Ganyu` — a
refusal with no visible difference. The DM cannot learn which field to fix. **Real**, low.

**Smallest fix.** Print the pronoun pair too, for example `… as Liyue/Keqing (she/her)/Ganyu (he/him) …`.

---

## Appendix — hunted paths that are handled

| Hunted path | Handling | Evidence |
| --- | --- | --- |
| A name that is exactly `Name (they/them)` as **input** to `_submitted_names` | No crash. It renders `Name (they/them) (they/them)`. The routing problem is M1. | measured |
| Pronouns with parentheses | Refused `CF101` in `_lab_names`, `CF608` in the loader | measured: `"she/her (they)"` is False |
| A role with a bare string and the User object | Loads; the User object keeps its pronouns, the bare role reads `they/them` | `test_should_name_the_entry_without_pronouns_when_a_term_set_holds_a_bare_name` |
| A Lab with one member string, one object | Both normalize; the bare member renders `Name (they/them)` and records `they/them` | measured |
| A duplicate Term Set name after stripping | Refused `CF608` through `lab_name_key` (NFC, casefold, no `Cf`, stripped) | measured: `" Nahida "` against `"Nahida"` refused |
| A 40-character pronoun with spaces | Refused; an internal space is not part of the form. The 40-cap is counted after strip. | measured |
| An old `lab.created` with one field only | `_check_same_lab` reads `dev_pronouns or THEY_THEM`; the skills now say `they/them` | code + skill text |
| A retry with the same pronouns | Answers the first outcome, no second Lab | measured |
| A retry with padded pronouns | Answers the first outcome, because `pronouns_of` strips | measured |
| A retry with a bare name versus explicit `they/them` | Answers the first outcome, because both render the same | measured |
| A retry with a changed pronoun, same request id | `CF104` | `test_should_refuse_cf104_when_a_retry_changes_a_pronoun` |
| A replay with a new request id and a changed pronoun | `CF101` | `test_should_refuse_cf101_when_a_replay_changes_a_pronoun` |
| A pronoun longer than 40, or not a pair, on lab-create | `CF101` before any record | two new tests |
| Two `lab.created` rows with one name | Creation refuses the reuse through `used_names` + `_reserved_names` | `lab_slot.py` |
| Deleted `user_pronouns`, `lab_pronouns`, `TermSet.pronouns` | No production caller remains; no orphan import or dead reference | `grep` + 420 tests pass |
