# Sprint change proposal — payload schemas close the record they sit in

Date: 2026-12-07
Source tree: `f218e9fc`
Status: **C1 applied-pending-approval** (committed `78671b30`). **C2 applied in the working tree, uncommitted** — the
builder went one clause past the leader's necessity decision. Both clauses are **detail** tier.
Owner: the build leader. Writer: correct-course subagent.
Trigger: Story 9.20 UAT run `tests/uat/run/2026-12-07-01` — the sweep could not write `obligation.overdue`; Story 9.19
needs `turn.ended`.
Review pack: `sprint-change-proposal-2026-12-07-payload-envelope-schemas.html`.

Two clauses, one defect, four files:

| Clause | Artifact | Tier | Applied | Blocks 9.20 | Blocks 9.19 |
| --- | --- | --- | --- | --- | --- |
| C1 | `P_OBLIGATION_OVERDUE.schema.json` (design + shipped) | detail | Yes — `78671b30` | Yes, already blocked the UAT | No |
| C2 | `P_TURN_ENDED.schema.json` (design + shipped) | detail | Yes — working tree only | No | **Yes** — 9.19 writes `turn.ended` |

Contract: `designs/02-factory-records/README.md:90-91`, `designs/02-factory-records/tools/render_records.py:7-8`,
AD-5, D6, D20.
ACs: `epics.md:2651-2675` (9.19), `epics.md:2676-2700` (9.20).

## 1. Issue summary

A payload schema ends with `"additionalProperties": false`. The payload is not a record: it is one part of a record
that `obligation.overdue.schema.json` / `turn.ended.schema.json` build under `allOf` beside `_envelope.schema.json`.
Under `allOf`, each part is evaluated on its own, so the payload's closer sees the envelope keys `id`, `time`,
`agent`, `kind` and `request_id` as unknown and rejects the whole record.

The record schema already states which object is closed, at `turn.ended.schema.json:20` and
`obligation.overdue.schema.json:20`:

```json
  "unevaluatedProperties": false
```

That keyword is the only closer in the composition, and it is enough: removing the payload's nearer does not loosen
the writer. Measured on the fixed tree: a `turn.ended` record with an extra field `bogus` is still refused,
`turn.ended record: Unevaluated properties are not allowed ('bogus' was unexpected)`.

### Evidence

| # | Observation | Where |
| --- | --- | --- |
| E1 | The real writer refuses both kinds. Reproduced by appending one valid record through `JsonlRecordRepository` with the `42232b30` payloads | `turn.ended: REFUSED turn.ended record: Additional properties are not allowed ('agent', 'id', 'kind', 'request_id', 'time' were unexpected)`; same for `obligation.overdue` |
| E2 | The 9.20 UAT never reached E1: the kind check runs first | `tests/uat/run/2026-12-07-01/evidence/s1-sweep-errors.log:1` — `FactoryError('obligation-overdue is not a known record kind')`, 83 lines over 36 minutes |
| E3 | The six `validate_json` failures named in `deferred-work.md:551-553` are the same defect, not a payload-versus-example mismatch | At `42232b30`: `BAD 6` — 2 on `obligation.overdue.examples.json[0]`, 4 on `turn.ended.examples.json[0..1]`. On the fixed tree: `BAD 0` |
| E4 | The design package already forbids the nearer in a payload schema | `designs/02-factory-records/README.md:90-91`; `tools/render_records.py:7-8`; every other `P_*.schema.json` obeys it (the five `additionalProperties` hits there are nested inside `items`, never at the payload root) |
| E5 | The byte-equality gate already ships the two copies in step | `runtime/celestia/shared/files/repositories/test_schemas.py:47-55` |

The `deferred-work.md:552` diagnosis — "a full-record example is validated against the payload schema" — is wrong in
one point: the example is a correct full record. The payload schema closes an object it does not own. Fixing the
examples, or the validator, would have hidden a writer that cannot append.

## 2. Impact analysis

### Epic and Stories

Epic 9 is not re-sliced. No AC changes. No Story is added or removed.

| Story | Clauses | Effect |
| --- | --- | --- |
| 9.19 | C2 | ACs 3 and 4 write `turn.ended` to `<agent-dir>/turns.jsonl` (`spec-9-19:165-166,180`). Without C2 every such append raises `CF101` |
| 9.20 | C1 | AC 2 writes `obligation.overdue` for each action. Without C1 the sweep logs one warning per obligation per minute and writes no record (E2) |

### Artifacts

| Artifact | Change | Note |
| --- | --- | --- |
| `designs/02-factory-records/P_OBLIGATION_OVERDUE.schema.json` | one line removed | C1, applied |
| `designs/02-factory-records/P_TURN_ENDED.schema.json` | one line removed, one comma removed | C2, applied |
| `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_OBLIGATION_OVERDUE.schema.json` | same, byte for byte | C1, applied |
| `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_TURN_ENDED.schema.json` | same, byte for byte | C2, applied |
| `<kind>.schema.json`, `<kind>.examples.json`, `<kind>.md` | none | Generated from `_catalog.json`; the `$ref` and the `unevaluatedProperties` line do not depend on the payload's body |
| `deferred-work.md:551-553` | close the entry | Implementation artifact; the leader closes it |
| PRD, spine, intent, `epics.md` | none | No rule states that a payload closes itself; the README states the opposite |

### Design checks

| Check | Before | After |
| --- | --- | --- |
| `validate_json.py 02-factory-records .` | `BAD 6` | `BAD 0` |
| `check_records_negative.py` | passes | `negative cases 492, wrongly accepted 0` |
| `test_schemas.py` byte equality | passes | passes |
| Renderers | not needed | not needed; a diff in a generated file after `render_records.py` would be a finding |

## 3. Recommended approach

**Direct adjustment.** Keep both applied clauses. No rollback, no scope change, no code change, no example change.

The two files are the only places where a payload schema closed itself. C1 cost Story 9.20 a live UAT round; C2 would
cost Story 9.19 the same on ACs 3 and 4. Both edits are one line each, and both are what the design package already
requires of every payload schema.

Effort: none — applied. Risk: low, measured (E1, the `bogus` case, `BAD 0`, 492 negative cases). No timeline change.

## 4. Detailed change proposals

Tier for both clauses: **detail**. Boundary citation: the record schema's own `unevaluatedProperties: false` states
that the record schema is the closer, and `designs/02-factory-records/README.md:90-91` states the rule in prose —
"Payload schemas carry no `additionalProperties`: a record is flat, so each generated record schema closes the object
with `unevaluatedProperties: false` instead." No new contract is introduced; a contradiction with an existing one is
removed. The stored-record validation contract keeps the same strictness (E1, the `bogus` refusal).

### C1 — `P_OBLIGATION_OVERDUE` stops closing the record

Tier: detail. Owning Story: **9.20** (AC 2). Blocks 9.20: **yes**, already observed in the 9.20 UAT. Status:
**applied-pending-approval**, commit `78671b30`, design and shipped copy.

#### C1.1 — `designs/02-factory-records/P_OBLIGATION_OVERDUE.schema.json:51-53` (at `42232b30`)

OLD:

```json
  },
  "additionalProperties": false
}
```

NEW:

```json
  }
}
```

#### C1.2 — `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_OBLIGATION_OVERDUE.schema.json:51-53`

Same OLD, same NEW. `test_schemas.py:47-55` requires the two files to be identical, so C1.1 and C1.2 are one clause.

Evidence: E1 (writer refusal), E2 (UAT log line 1), E3 (2 of the 6), E4.

### C2 — `P_TURN_ENDED` stops closing the record

Tier: detail. Owning Story: **9.19** (ACs 3 and 4). Blocks 9.19: **yes** — `spec-9-19:165-166` writes `turn.ended` on
the eighth block, `:180` writes it on `celestia turn done`. Status: **applied in the working tree, uncommitted**;
design and shipped copy both carry the edit. The leader's necessity decision named C1 only, so this clause needs the
User's word before it is committed with C1.

#### C2.1 — `designs/02-factory-records/P_TURN_ENDED.schema.json:54-56` (at `f218e9fc`)

OLD:

```json
  ],
  "additionalProperties": false
}
```

NEW:

```json
  ]
}
```

#### C2.2 — `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_TURN_ENDED.schema.json:54-56`

Same OLD, same NEW. Identical-copy gate as C1.2.

Evidence: E1 (`turn.ended: REFUSED …`), E3 (4 of the 6), `spec-9-19:63-64` AC map rows 3 and 4.

## 5. Implementation handoff

Scope: minor. Developer agent and leader, no further edit needed.

1. Confirm C1 and C2 as applied. C1 is already committed; C2 needs the commit that carries the turn.ended half.
2. Close `deferred-work.md:551-553`. Its "Blocker: a design decision on payload versus full-record examples" is
   answered: no example and no validator change; the payload schema was the fault.
3. Run the design checks from the `designs/` folder:

```sh
python3 tools/render_records.py
uv run --with jsonschema --with referencing --with rfc3339-validator --with rfc3987 \
  python <skill>/scripts/validate_json.py 02-factory-records .
uv run --with jsonschema --with referencing --with rfc3339-validator --with rfc3987 \
  python tools/check_records_negative.py
```

4. Then the four repo gates (`AGENTS.md` §9). The 9.20 UAT case that exposed C1 stays valid; rerun it only if the
   leader wants the sweep write observed after the fix. Story 9.19 starts with C2 in place.

Success criteria:

- `validate_json.py 02-factory-records` reports `BAD 0`, in particular no `ok` line lost.
- `check_records_negative.py` reports the same negative case count, `0` wrongly accepted.
- `test_schemas.py` passes, so the shipped copies stay byte-identical.
- A `turn.ended` and an `obligation.overdue` record appended through `JsonlRecordRepository` are accepted; a `bogus`
  field is refused.
- `git diff` on the two files shows one removed line each and no other change.

## 6. Checklist record

| Section | Result |
| --- | --- |
| 1. Trigger and context | Done — 9.20 UAT, 9.19 need, E1-E5 |
| 2. Epic impact | Done — Epic 9 unchanged, no re-slice |
| 3. Artifact conflicts | Done — 4 schema files, one deferred-work entry; PRD, spine, examples, code none |
| 4. Path forward | Done — direct adjustment, both clauses already applied |
| 5. Proposal content | Done — this document |
| 6. Final review | Open — the User confirms that both applied removals stay and are committed |
