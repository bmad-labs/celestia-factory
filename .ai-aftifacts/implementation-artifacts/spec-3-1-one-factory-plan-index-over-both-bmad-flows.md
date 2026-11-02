---
title: 'Story 3.1 — One Factory plan index over both BMAD flows'
type: 'feature'
created: '2026-11-01'
status: 'done'
route: 'dispatch'
review_loop_iteration: 1
context:
  - .ai-aftifacts/implementation-artifacts/epic-3-context.md
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md
  - .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md
baseline_commit: '66ddacd0f55209d505fadad2998ace5cc7659464'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Epic 4 needs one ordered list of every Story in the product repo, whatever BMAD flow
each Story uses. Today no reader exists, so `can_claim` (Epic 4) and the board sync (Story 3.6) have
nothing to read.

**Approach:** Add a read-only `PlanRepository` over `.ai-aftifacts/implementation-artifacts/factory-plan.yaml`,
validated against `designs/06-data-modeling/factory-plan.schema.json`, plus the pure rules it needs: the
cross-field check and the Blueprint section hash. The repository never writes a plan or BMAD file.

## Boundaries & Constraints

**Always:** the plan keeps one global build order across both flows; Story ids are `project <epic>-<story>`
and `quick <spec-slug>.<id>`; a Story names at least one `blueprint_refs` entry; the Design wins over
`epics.md` where it is stricter (the schema also requires `unit` and `title`); `shared/domain/` stays
stdlib-only, so the YAML parser lives in the implementation only.

**Decided** (User, 2026-11-01): an invalid plan is refused with `CF610 PLAN_INVALID` (sprint change
proposal `sprint-change-proposal-2026-11-01-cf610-plan-invalid.md`); a missing plan file reads as empty
lists, and `story(id)` then raises `CF411`; `blueprint_refs` stays a section `sha256`, not a git SHA, as
AD-19 says.

**Hash rule** (AD-19, slice fixed at planning): `anchor` is the heading's GitHub slug (`fr-12-login`).
The slice starts at the heading line and ends before the next heading of the same or a higher level, so a
nested `###` stays inside. Whitespace is normalized: trailing spaces dropped per line, runs of blank lines
collapsed to one blank line, LF endings, no leading or trailing blank lines. `sha256` is over the UTF-8
bytes of that text.

**Decided** (User, 2026-11-01, review loop 1): the YAML parser sits behind a `YamlParser` port in
`shared/domain/apis/`, implemented in `shared/api/impl/`, and injected into the reader — the same shape as
`SchemaValidator`. `shared/files/` stays free of third-party imports (D18 layer rule).

**Never:** write `factory-plan.yaml`, `epics.md`, `sprint-status.yaml` or any story spec; edit BMAD's own
files; cache the plan across calls; add a CLI command or a runner tick in this Story; wire the repository
into `runner_app` (Story 3.6 is its first consumer).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| LOAD_VALID | valid plan, 2 units, 3 Stories | `work_units()` and `stories()` in file order, each Story carrying its spec path | N/A |
| DUPLICATE_ID | two Stories with one id | nothing is returned | `FactoryError` `CF610`, message names the id |
| DANGLING_DEP | `depends_on` names no Story | nothing is returned | `CF610`, message names both ids |
| CYCLE | A→B→A | nothing is returned | `CF610`, message names the cycle |
| SCHEMA_VIOLATION | `version: 2`, or a Story with no `blueprint_refs` | nothing is returned | `CF610`, message names the JSON path |
| MISSING_FILE | no `factory-plan.yaml` | `[]`, `[]`; `story(id)` → `CF411` | N/A |
| UNKNOWN_STORY | id not in the plan | N/A | `CF411 UNKNOWN_STORY` |
| SPEC_MISSING | no spec file for a Story | the Story loads with `spec_file=None` | N/A |
| SPEC_AMBIGUOUS | two `spec-<epic>-<story>-*` files | nothing is returned | `CF610`, message names both paths |
| HASH | a Blueprint document and an anchor | 64 lowercase hex characters, stable across runs | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/repositories/blueprint_repository.py` — Protocol style to copy: one class, `...` bodies, docstring says the Factory never writes it.
- `runtime/celestia/shared/domain/apis/schema_validator.py` — the port precedent: a stdlib-only Protocol, implemented in `shared/api/impl/`. The YAML parser copies this shape.
- `runtime/celestia/shared/api/impl/jsonschema_validator.py` — the only place a third-party library is imported for validation; `PyYamlParser` sits beside it.
- `runtime/celestia/shared/files/repositories/schema_files.py` — new: `SCHEMAS` and `bundled_schema()`, moved out of `jsonl_record_repository.py` (which keeps `RECORD_SCHEMAS` and `RECORD_KINDS`).
- `runtime/celestia/shared/files/repositories/test_schemas.py` — the parity test; import `SCHEMAS` from `schema_files`, and add the plan schema to both the shipped set and the design-parity parametrisation.
- `runtime/celestia/shared/domain/types/factory_home.py:111` — `work` is the Agent clone; the plan is read from `home.work / "staging" / ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"`.
- `runtime/celestia/shared/domain/rules/` — pure rules, one concern per file, table-tested (e.g. `prompt_draft.py`). No rule there imports `FactoryError`.
- `designs/06-data-modeling/factory-plan.schema.json` — copy into `schemas/06-data-modeling/` unchanged; `_common.schema.json` is already shipped.
- `runtime/celestia/apps/runner_app.py:1-4` — the PEP 723 header; leave it for Story 3.6, the first consumer.

## Tasks & Acceptance

**Execution:**
- [ ] `runtime/celestia/shared/files/repositories/schemas/06-data-modeling/factory-plan.schema.json` — copy from the design package, unchanged — the reader validates the real schema.
- [ ] `runtime/celestia/shared/files/repositories/schema_files.py` — `SCHEMAS` plus `bundled_schema()`, moving the `$ref` bundling out of `jsonl_record_repository.py` — record and plan readers share one bundler.
- [ ] `runtime/celestia/shared/files/repositories/schema_files.py` — merge a root schema's own `$defs` instead of overwriting them with the linked files — a root `$defs` must not vanish silently.
- [ ] `runtime/celestia/shared/files/repositories/test_schemas.py` — import `SCHEMAS` from `schema_files`, add the plan schema to the shipped set and the design-parity parametrisation — a drifting copy must fail the suite.
- [ ] `runtime/celestia/shared/domain/entities/work_unit.py` — `WorkUnit` frozen dataclass (`id`, `flow`, `path`, `reason`, `approved_by`) — one value object per work unit.
- [ ] `runtime/celestia/shared/domain/entities/story.py` — `BlueprintRef` and `Story` frozen dataclasses (plan fields, `order`, `spec_file: Path | None`) — the design says a Story is the plan entry plus its spec.
- [ ] `runtime/celestia/shared/domain/rules/plan_check.py` — `plan_problem(work_units, stories) -> str | None` reporting a duplicate Story id, a duplicate work-unit id, a Story naming an unknown unit, a dangling `depends_on`, a dependency cycle, and a `depends_on` listed after the Story that needs it — all six rules live here, pure and table-tested.
- [ ] `runtime/celestia/shared/domain/rules/blueprint_section.py` — `section_hash(document, anchor) -> str` and `slug(heading) -> str`; a heading may be indented up to three spaces, a closing `#` run is not part of the slug, a fenced code block holds no headings — the only place the hash rule lives.
- [ ] `runtime/celestia/shared/domain/repositories/plan_repository.py` — Protocol: `work_units()`, `stories()`, `story(story_id)` — read-only, stdlib types only.
- [ ] `runtime/celestia/shared/domain/apis/yaml_parser.py` — `YamlParser` Protocol: `parse(text) -> object`, refusing a repeated mapping key — the parser stays out of the file layer.
- [ ] `runtime/celestia/shared/api/impl/pyyaml_parser.py` — `PyYamlParser` over `yaml.safe_load` with a loader whose `construct_mapping` refuses a repeated key — one place imports the library.
- [ ] `runtime/celestia/shared/files/repositories/yaml_plan_repository.py` — reads the staging file, parses through `YamlParser`, validates schema then `plan_problem`, checks that the Story id form matches its unit's flow, resolves each Story's spec path by flow — the one place the plan is read.
- [ ] `runtime/celestia/utils/error_codes.py` — append `PLAN_INVALID = "CF610"` beside the other `CF6xx` members — the catalogue row needs its member.
- [ ] `runtime/celestia/shared/domain/rules/test_plan_check.py`, `.../test_blueprint_section.py`, `runtime/celestia/shared/files/repositories/test_yaml_plan_repository.py`, `runtime/celestia/shared/api/impl/test_pyyaml_parser.py` — every I/O matrix row plus: a diamond dependency, a duplicate work-unit id, an unknown unit, a dependency listed late, an id form that disagrees with its flow, an unreadable plan path, a repeated YAML key, an unterminated fence, a longer closing fence, a mismatched fence character, and a direct `slug` table — the ACs are proved without the real runner.
- [ ] `AGENTS.md` — add `--with pyyaml==6.0.2` to both pytest commands — the suite imports the YAML parser for the first time.

**Acceptance Criteria:**
- Given a valid `factory-plan.yaml` on `staging`, when `PlanRepository` reads it, then it is validated against `designs/06-data-modeling/factory-plan.schema.json` and both flows come back in one global order.
- Given a duplicate Story id, a `depends_on` that names no Story, or a dependency cycle, then the read fails with `CF610 PLAN_INVALID` and the message names the problem.
- Given a Story id, then its BMAD story spec is found by flow (quick `spec-<slug>/stories/<id>-<slug>.md`; project the prefix `spec-<epic>-<story>-`) and no plan or BMAD file is written.
- Given a `blueprint_refs` entry, then its hash is computed over the section text from its heading to the next heading of the same or a higher level, whitespace normalized.

## Implementation Notes

- **Spec resolution is lazy.** `work_units()` never touches a spec file; `stories()` and `story()` resolve
  the path after the plan passes every rule, so an ambiguous spec file cannot refuse a caller that only
  needs the order.
- **All plan rules are pure and in one place.** `plan_problem` holds the duplicate, unknown-unit,
  unit-id/flow, Story-id/flow, epic-number, dangling, late-dependency and cycle checks; the repository only
  parses, validates the schema and maps entries.
- **The parser is a port.** `YamlParser` in `shared/domain/apis/`, `PyYamlParser` in `shared/api/impl/`;
  `shared/files/` imports no third-party module.
- **An empty plan file is a fault, not an empty plan.** Only a missing file reads as empty lists, because a
  truncated write must not look like "the PO has not planned yet".
- **`section_hash` has no caller yet.** Story 3.7 and Epic 6 Story 6.6 consume it; today it is proved
  against a synthetic document and the real `AD-19` anchor.
## Spec Change Log

### Loop 1 — review findings 1–5, 8, 9, 12–14, 16, 28, 30, 31, 33, 35, 37

- **Trigger:** the review found `import yaml` inside `shared/files/`, which the layer rule forbids; the
  human chose a `YamlParser` port over a rule change. The same pass found five unchecked plan shapes and
  three test gaps.
- **Amended:** the Tasks list now carries the parser port and its implementation, the six pure plan rules
  (duplicate unit, unknown unit, late dependency added), the id-form/flow check, the heading-syntax fixes,
  the `$defs` merge, and the missing tests.
- **Known-bad state avoided:** a third-party import in the file layer; a plan whose id form silently yields
  no spec; a plan that dispatches a Story before its dependency; a hash that changes because a heading sat
  inside a fence or was indented.
- **KEEP:** the shipped schema copy with its byte-parity test; the entity shape (`Story` carries `order`
  and `spec_file`); reading the plan fresh on every call with no cache; `CF610` for every refusal the
  catalogue names; the decision that a missing plan file reads as empty lists and `story(id)` raises
  `CF411`.

## Review Triage Log

| # | Finding | Severity | Route | Evidence |
| --- | --- | --- | --- | --- |
| 1 | `import yaml` in `shared/files/` breaks "only `transports/` and `api/impl/` import third-party" | medium | intent_gap | `designs/01-project-structure/README.md:96` states the rule; the frozen Intent says "the YAML parser lives in the implementation only", which reads either way. Needs the human. |
| 2 | Story id form never checked against its unit's flow | medium | patch | `_spec_prefix` yields `-` for a project id on a quick unit, so `_spec_file` globs `-*.md` and returns `None`; reproduced by hand. |
| 3 | Duplicate work-unit id silently last-wins in `flows` | medium | patch | `flows = {unit.id: unit.flow ...}`; schema has no `uniqueItems`, `plan_problem` does not read units. |
| 4 | `plan_problem` carries an unused `work_units`, so the unit rules sit outside the pure layer | low | patch (grouped with 3) | Same root cause as 3: unit checks never reached the pure rule. |
| 5 | Plan order may contradict `depends_on` (dependency listed later) | medium | patch | `order` is file position and nothing rejects a Story whose dependency comes after it; Epic 4 would dispatch it early. |
| 6 | `section_hash` raises `ValueError`, not `FactoryError` | false | — | No rule under `shared/domain/rules/` imports `FactoryError` today; a pure rule that nothing calls yet keeps the domain stdlib-only. The caller wraps. |
| 7 | Duplicate heading slugs are unreachable (GitHub `-1`, `-2`) | low | rejected | Real GitHub behaviour, but a fix needs slug numbering, more than a direct correction, and no Blueprint here repeats a heading. |
| 8 | Indented ATX headings (`   ## X`) are not headings | medium | patch | `_HEADING` anchors at column 0 while `_FENCE` allows three spaces; a valid GitHub heading is swallowed. |
| 9 | ATX closing sequence not stripped (`## Reset ##`) | low | patch | `slug` turns it into `reset-`; one regex. |
| 10 | `blueprint_refs[].doc` is unconstrained (no Blueprint glob, no `..` check) | low | defer | The schema is design-owned and shipped byte-identical; changing it is a design change, and Story 6.6 is the consumer. |
| 11 | Cycle walk is recursive and can hit `RecursionError` | low | rejected | Needs a plan with ~1000 dependent Stories; no everyday harm, and an iterative walk is more than a direct correction. |
| 12 | No diamond (`A→B`, `A→C`, `B→D`, `C→D`) test | low | patch | The `settled` bookkeeping false-positive shape is untested. |
| 13 | Loaded `path`, `reason`, `title`, `kind`, `touches` are never asserted | medium | patch | The AC "each work unit has `flow`, its BMAD path, a one-line reason" has no test. |
| 14 | `CF610` row has no next step and lists four causes while the code raises more | low | patch | `error-codes.md:236` requires "what was wrong, and what to do next"; `CF608` and `CF609` both do it. |
| 15 | `sprint-status.yaml` `last_updated` moves backwards | low | rejected | The date is the system clock (2026-11-01); writing a later date would be invented. |
| 16 | Tracker says `in-progress` while the spec says `in-review` | medium | patch | The file's own legend reserves `review` for "Implementation complete, ready for review". |
| 17 | "All four commands pass" but three are listed | low | rejected | True, but the fix edits this build's spec, which triage rejects; the installer run is recorded in the session. |
| 18 | No UAT disposition | low | rejected | No user-visible surface in this Story; the fix edits this build's spec. |
| 19 | `context: []` though `epic-3-context.md` was loaded | low | rejected | The fix edits this build's spec. |
| 20 | Empty `## Spec Change Log` and `## Review Triage Log` sections ship | false | — | The template requires both as append-only sections; this table is the second one filling up. |
| 21 | Code Map cites line numbers the refactor moved | low | rejected | True; the fix edits this build's spec. |
| 22 | `BlueprintRef` sits in `entities/` not `types/` | false | — | `entities/config.py` already holds `FactorySettings`, `Profile`, `TermSet` and `QualityCheck`; the split is not enforced. |
| 23 | Story and unit ids are bare `str`, though the canon names `StoryId` | low | defer | The canon named `StoryId` before any Story entity existed; Epic 4's `can_claim` is the first consumer that needs `flow()`. |
| 24 | New rules (`plan_check`, `section_hash`) absent from `shared-domain.md` | low | defer | Design doc update; the canon is design-owned and changes by correction proposal. |
| 25 | `PlanRepository` is described as reading "BMAD files"; it only globs spec paths | low | defer | Design wording, same route as 24. |
| 26 | The precise hash rule lives only in this spec | medium | defer | AD-19 says "whitespace normalized" and nothing more; Story 6.6 would re-implement it from the design. Design correction needed. |
| 27 | `epic-3-context.md` does not mention `CF610` | low | rejected | Context is compiled, not hand-maintained; it regenerates when planning docs change. |
| 28 | `schema_files.bundled_schema` overwrites a root `$defs` | medium | patch | `schema["$defs"] = linked` discards any root-level `$defs`; no shipped schema has one today, so it fails silently the day one does. |
| 29 | Schema parity lists are hand-maintained in two places; test name is stale | low | rejected | Refactor and rename, more than a direct correction; the list is correct today. |
| 30 | `test_schemas.py` imports `SCHEMAS` through a re-export | low | patch | One import line; the re-export exists only for this test. |
| 31 | Proposal shows a table row broken across lines and says "four cases" | low | patch | The row is not copy-pasteable and undercounts the `CF610` paths. |
| 32 | Proposal lives at the root of `planning-artifacts/` | false | — | Every earlier proposal sits at that same root. |
| 33 | `slug` is only reached through `section_hash`; fence edges untested | low | patch | Unterminated fence, longer closer and mismatched character have no test. |
| 34 | Unknown unit is reported before a duplicate id or a cycle | low | rejected | The catalogue states no order; no wrong outcome shown. |
| 35 | A repeated YAML key silently drops the earlier value | medium | patch | Verified: `version: 1 / stories: [a] / stories: [b]` loads as `{stories: [b]}`. |
| 36 | A non-mapping document reaches `first_violation` typed as `Mapping` | false | — | Verified: `jsonschema` yields "is not of type 'object'" for `None`, a string and a list, so the read raises `CF610`. |
| 37 | The unreadable-plan branch has no test | medium | patch | Verification-gap layer, pre-verified: deleting the handler leaves the suite green. |
| 38 | An HTML comment holding a `#` line ends a section | low | rejected | No Blueprint here comments out a heading; a fix adds comment tracking, more than a direct correction. |


| 39 | A project Story's epic number is never compared with its unit | medium | patch | `2-1` under `epic-1` loaded clean and resolved no spec; probed by the reviewer. |
| 40 | `work_units()` is refused by another Story's ambiguous spec file | medium | patch | `_read` resolved every spec before returning; `work_units()` raised `CF610` for a spec it never reads. |
| 41 | An empty plan file reports a doubled "plan: None is not of type 'object'" | medium | patch | The `where` fallback produced `factory-plan.yaml plan: …`; the message never said the file is empty. |
| 42 | A YAML merge key (`<<`) raises a constructor error | medium | patch | The duplicate-key scan constructed `<<` before PyYAML's flatten step. |
| 43 | The `$defs` merge has no test | medium | patch | Verification-gap layer, pre-verified: restoring `$defs = linked` leaves the suite green. |
| 44 | `section_hash` has no real-document test | low | patch | Every hash test used a synthetic document; one real anchor is now covered. |
| 45 | `blueprint_refs[].doc` accepts any string | low | defer (row 10) | Same finding as row 10; the schema is design-owned. |
| 46 | Deferred design corrections have no owner | low | patch | The deferred-work register now carries them. |
| 47 | The `CF411` catalogue row names no plan reader | low | patch | Its raisers were `board status` and `request` only, though the plan read raises it. |
| 48 | The Story-id/flow rule sits in the file layer | medium | patch | Grouped with 39; the rule moved into `plan_problem`. |
| 49 | The tracker says `in-progress` while the spec says `in-review` | medium | patch | Set to `review`, which the file's own legend reserves for this state. |
| 50 | The triage table's "Verdict" column holds a severity | low | patch | Column renamed to `Severity`; the decision is the Route. |
| 51 | Row 1 still says the parser question needs the human | low | patch | The Spec Change Log records the answer: a `YamlParser` port. |
| 52 | Four rejections rest on "the fix edits this build's spec" | low | patch | The `context:` list now names the epic context and the two design docs. |
| 53 | `## Implementation Notes` ships empty | low | patch | Filled below. |
| 54 | `epic-3-context.md` cites a path above the architecture folder | medium | patch | `designs/../../../ARCHITECTURE-SPINE.md` does not exist; it now names the real file. |
| 55 | `epic-3-context.md` invents a `CF410` raiser | medium | patch | "the plan read path" dropped; the reader has no pause check. |
| 56 | `epic-3-context.md` repeats AD-23's bare `epics.md` | medium | patch | The real path is `.ai-aftifacts/planning-artifacts/epics.md`; the note now says so. |
| 57 | `epic-3-context.md` steps 7 and 8 contradict each other | medium | patch | Step 7 now says Epic 3 enforces no graded SHA, citing Gap G5. |
| 58 | `epic-3-context.md` undercounts the plan faults | low | patch | The definition of done now lists every catalogue cause. |
| 59 | `epic-3-context.md` demands a UAT case for every Story | medium | patch | The story with no user-visible surface is now the stated exception. |
| 60 | The proposal is narrower than the row it applies, and its row is split over five lines | low | patch | Row is one line; the trigger names every cause. |
| 61 | `.agents/skills/bmad-leader/` breaks the installer-ownership policy | false | — | Not part of this diff; the skill arrived as an external install in this session. Reported to the User. |
| 62 | The AC names the design schema path, the code loads the shipped copy | low | rejected | The AC is frozen and the byte-parity test keeps the two copies identical. |
| 63 | A work unit whose id form disagrees with its `flow` is accepted | medium | patch | Grouped with 39/48; refused by `plan_problem` now. |
| 64 | `Path.exists()` could read a permission error as a missing plan | false | — | The reader calls `read_text` directly and maps `FileNotFoundError` to empty lists; other `OSError` is `CF610`. |
| 65 | A hostile document can raise `RecursionError` or `MemoryError` from the parser | medium | patch | Both now become the parser's `ValueError`, so the reader answers `CF610`. |
| 66 | Setext headings are not recognised | low | defer | The spec fixes ATX rules; setext support is a design extension. |
| 67 | A backtick inside a fence's info string is not treated as text | low | rejected | CommonMark restricts backtick fences' info strings; no document here uses one. |
| 68 | `splitlines()` also splits on `\v`, `\f`, `\u2028`, `\u2029` | low | patch | Now split on `\n` only, matching the LF rule. |
| 69 | The cycle walk is recursive | low | rejected (row 11) | Same finding as row 11. |
| 70 | A missing or corrupt shipped schema surfaces as `CF999` | low | done (Story 3.8) | `_read_schema` now catches `OSError`, `TypeError` and `ValueError` and answers `CF610` naming the shipped schema path, so the install fault no longer reaches `CF999`. |

## Verification

**Result:** PASS (2026-11-01). No UAT: the Story adds no user-visible surface, only a reader and its
rules.

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check && uv run --no-project --with ruff==0.17.3 ruff check` — expected: no diff, no finding.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q` — expected: the whole suite passes, including the new test files.
- `node --test "installer/**/test_*.mjs"` — expected: 36 pass, 0 fail.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q runtime/celestia/shared/files/repositories/test_schemas.py` — expected: the shipped plan schema matches the design copy.

**Results (2026-11-01):**
- `ruff format --check`: 822 files already formatted.
- `ruff check`: all checks passed.
- `pytest -q`: 2523 passed.
- `node --test "installer/**/test_*.mjs"`: 36 pass, 0 fail.
- `pytest -q runtime/celestia/shared/files/repositories/test_schemas.py`: 82 passed; the shipped
  `factory-plan.schema.json` equals the design copy byte for byte.

**Covered by test:**
- Every row of the I/O matrix, plus the diamond, the duplicate work-unit id, the unknown unit, the
  late dependency, the id form that disagrees with its flow, the unreadable plan path, the repeated
  YAML key, the unterminated fence, the longer and the shorter closing fence, the mismatched fence
  character, and the `slug` table.
- The plan is read again after a rewrite, so no cache is proven.
- Reading the plan leaves every path under `staging` and the plan bytes unchanged.
