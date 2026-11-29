# Verify report — Story 8.1, round 3 (closing)

Branch `feat/8-1-contacts-seed`, head `c7131d7`, base `06d22e1`. Independent of the round's builder.
Falsification ran in `/tmp/verify-8-1-r3/`, a `git archive c7131d7` export. No repo file was edited by
this round, nothing was committed, no VM was started.

## 1. Gates at `c7131d7`

| Gate | Output |
| --- | --- |
| `ruff format --check` | `1131 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5877 passed in 369.72s (0:06:09)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` |

Baseline `5,877` and `36`. Match.

## 2. Re-falsification

Four behaviours the builder claims are pinned. Each mutation applied to the export, the named test run,
the file restored. Three are red; Q5's fourth property has a gap.

### Q1 — a non-owned entry survives: RED

Mutation: `kept` restored to the validity filter on every key,
`{role: members for role, members in existing.items() if _is_id_list(members)}`.

```text
>       assert written["lab-1-dev"] == "lab-1-validator"
E       KeyError: 'lab-1-dev'
test_seed_contacts_usecase.py:177
FAILED ...::test_should_keep_an_entry_the_seed_does_not_own_when_its_value_is_no_id_list
1 failed in 0.48s
```

### Q2 — a truthy non-map body: RED

Mutation: the `isinstance(existing, dict)` guard replaced by `existing = current.get("may_message") or {}`.

```text
E       AttributeError: 'str' object has no attribute 'items'
seed_contacts_usecase.py:40
FAILED ...::test_should_seed_every_role_when_the_may_message_body_is_a_list
FAILED ...::test_should_seed_every_role_when_the_may_message_body_is_a_string
2 failed, 1 passed, 9 deselected
```

The `[]` case passes, as the triage said it would; the two truthy cases are the ones that pin the guard.

### Q3 — a list with a non-string member: RED

Mutation: `_is_id_list` relaxed to `isinstance(value, list | tuple)` with no member check.

```text
E       AssertionError: assert ['architect', 5] == ['architect', ...ons-director']
E         At index 1 diff: 5 != 'delivery-manager'
test_seed_contacts_usecase.py:200
FAILED ...::test_should_seed_a_role_when_its_list_holds_a_value_that_is_no_id
1 failed in 0.14s
```

### Q5 — the skill-text shape test: two of three properties red, one GAP

Test: `test_should_name_where_a_display_name_comes_from_when_every_role_skill_is_read`
(`shared/files/repositories/test_skill_sendmessage_names.py:45-61`), four properties, one assert each.

| Mutation (in the export's `skills/`) | Result |
| --- | --- |
| `factory-po` line 10: "comes from the active Term Set" → "comes from the session record" | RED: `no active Term Set source: ['po']` |
| `factory-validator` line 10: "read it from that Lab's `lab.created` record" → "read it from the Lab's panes" | RED: `no lab.created source: ['validator']` |
| `factory-architect` line 10: "lists fixed ids, and the display name" → "lists fixed ids and also lists names, and the display name" | **GREEN — gap** |

The third line claims the contacts file lists names, which Q5's fourth property exists to forbid, and the
test still passes: `1 passed in 0.01s`. Cause: `CLAIMS_FILE_NAMES` (`:18-22`) matches only three adjacent
phrasings, `contacts.json` lists the name`, `… lists a name`, `… lists names`. A names claim separated
from the path by other words is invisible. The old defect sentence is still caught, but by the Term Set
property, not by this one: it has no "active Term Set".

Severity **medium**, test-only. The shipped prose is correct today, and section 6 verifies it by hand, so
no wrong skill passes. A later reword that keeps the Term Set sentence and adds a names claim would pass.
Suggested fix for a later round: match `contacts\.json`[^.]{0,40}\bnames?\b` and keep the three exact
strings as well.

## 3. AC map at `c7131d7`

| AC | Criterion | Test | Result |
| --- | --- | --- | --- |
| 1 | Runner writes the file before the first Agent's first turn, one `may_message` list per started Role from the Term Set and the Role map | `test_seed_contacts_usecase.py:20`; `test_start_factory_usecase.py:198-209` (once, after `EnsureInterviewsChannelCommand`, before the first launch); `shared/domain/rules/test_contacts_seed.py:22,35,47`; `tests/e2e/test_factory_lifecycle.py:75-81` (file mtime ≤ earliest `session.started` `time`, comment says what it proves) | **PASS** |
| 2a | An Agent's first turn finds its own entry and its contacts | `test_seed_contacts_usecase.py:43`; `tests/e2e/test_factory_lifecycle.py:67-72` | **PASS** |
| 2b | No Agent reports the file missing | `TC-8.1-01:111-197` — AC 2 rule + self-check, **NOT RUN** | **GAP** — needs a live turn |
| 3 | DM lists kept, only missing Roles seeded, no write when nothing missing | `test_seed_contacts_usecase.py:59` (DM and `lab-1-dev` lists survive); `:86` (no change); `:108,133,158,181,204,224,244` (hand-edit variants: string, number, non-owned string, non-id member, `[]`, list body, string body) | **PASS** |
| 4 | A changed file is committed on `factory/state` | `test_seed_contacts_usecase.py:264` (real snapshot store + journal: `runner_wrote(".factory/contacts.json")` true); `modules/publishing/usecases/test_commit_state_usecase.py:34` (journaled `.factory/` path committed) | **PASS** by composition; live commit is `TC-8.1-03`, NOT RUN |

## 4. UAT cases at `c7131d7`

The three case files in the head are byte-identical to the tree (`git diff c7131d7 -- tests/uat/testcases`
is empty).

```console
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.1-*.md | grep -v '  $'
(no output)
```

```console
$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.1-*.md
(no output)
```

`bash -n` on all ten fences, host `/bin/bash` 3.2.57:

```text
TC-8.1-01 block 1: ok (22)   block 2: ok (122)   block 3: ok (5)
TC-8.1-02 block 1: ok (16)   block 2: ok (15)    block 3: ok (36)   block 4: ok (5)
TC-8.1-03 block 1: ok (6)    block 2: ok (34)    block 3: ok (5)
all blocks parse
```

AC 2 self-check, run from the rule the case itself writes:

```text
$ python3 rule.py --selfcheck
true-missing True expected True
benign-present False expected False
selfcheck-ok True
$ python3 rule.py sample.txt hits.txt        # D4 line + benign line
panes 2 hits 1
`.factory/contacts.json` is missing on a fresh court, so no Agent can message another.
```

So the rule still catches the D4 wording and clears "is present … nothing is missing".

V1's edits are consistent with what the case executes: the case writes
`$RUN_DIR/evidence/tc-8101-contacts-rule.py` (`:117-153`), runs it with `--selfcheck` into
`tc-8101-rule-selfcheck.txt` (`:157-158`), then over the pane capture into `-missing-hits.txt` (`:159-160`)
and counts it (`:161-162`). The checks block reads the self-check (`:175`) and gates `rule-selfcheck`
(`:182`); the `**And**` line (`:196`) names both. One rule, used twice — no second copy to drift.

## 5. Claim check

| Claim | Result |
| --- | --- |
| No new `CF` code | CONFIRMED: no `CF<NNN>` token in the added runtime lines |
| `contacts.schema.json` unchanged | CONFIRMED |
| No design document changed | CONFIRMED (no `designs/` path) |
| `epics.md` unchanged | CONFIRMED |
| `set_contacts_usecase.py` unchanged | CONFIRMED |
| Seed writes only through `SnapshotRepository.replace` | CONFIRMED: `seed_contacts_usecase.py:49` is the only write; `open(`, `write_text`, `write_bytes` appear nowhere in the file |

Changed paths for the whole Story: 28 files under `runtime/`, `skills/`, `tests/` and the three case
files. No schema, design, `epics.md` or DM path.

## 6. Prose check — the `SendMessage` sentence, all seven skills

All seven `skills/factory-*/SKILL.md:10` carry the same sentence. Its two source claims, read against
the real sources:

| Claim in the sentence | Source that holds it | Verdict |
| --- | --- | --- |
| A fixed Role's display name "comes from the active Term Set that Boot step 4 tells you to read" | `designs/06-data-modeling/term-set.schema.json` `properties.names.required` = `factory, operations-director, review-lead, delivery-manager, po, architect, user, lab, factory-wiki` — the five fixed Roles are keys, and their values are the display names | HOLDS |
| "A Lab Agent's display name is generated per Lab: read it from that Lab's `lab.created` record, where the Dev's is `dev_name` and the Validator's is `validator_name`" | `runtime/.../schemas/02-factory-records/P_LAB_CREATED.schema.json` requires `dev_name` and `validator_name`; `designs/02-factory-records/lab.created.md:30-31` documents both; `shared/domain/rules/display_names.py:18` maps `("dev","dev_name"),("validator","validator_name")`; `modules/delivery/usecases/execute_request_usecase.py:1575-1576` writes both | HOLDS |
| `.factory/contacts.json` "lists fixed ids" | `seed_contacts_usecase.py:40` seeds `role.value` ids; `contacts.schema.json` `may_message` holds id strings | HOLDS |
| "`celestia channel post --to` takes fixed ids; `SendMessage` does not" | AD-3; unchanged from earlier rounds | HOLDS |

Boot step 4 (`skills/factory-po/SKILL.md:24-25`) names
`.factory-runtime/config/term-sets/<active_term_set>.toml`, so the pointer in line 10 resolves.

**No medium prose finding.** Every source named does hold the name the sentence says it holds.

## 7. Verdict

**PASS**

Four gates at the expected counts; Q1, Q2 and Q3 each red under the mutation that removes them; the
shipped skill prose verified by hand against its real sources; V1's rule still catches the D4 wording and
clears the benign line; no schema, design, `epics.md`, DM path or `CF` change.

Carried out of this round, not product defects:

- **GAP, medium, test-only:** Q5's fourth property does not see a names claim worded apart from the path
  (`skills/factory-architect` mutation above stayed green). Section 6 verifies the prose itself is right
  today.
- **GAP, live:** AC 2b has no run proof until `TC-8.1-01` runs; AC 4's live commit proof is `TC-8.1-03`.

Exact unrun list:

- `TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md` — NOT RUN
- `TC-8.1-02-the-delivery-manager-list-survives-a-restart.md` — NOT RUN
- `TC-8.1-03-the-seeded-contacts-are-committed-on-factory-state.md` — NOT RUN

`/tmp/verify-8-1-r3/` is scratch and can be deleted.
