---
title: 'Story 1.3: Validated Factory settings'
type: 'feature'
created: '2026-10-31'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'f00a992f250518d795ec939d72de2efb23740d9b'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The Factory reads `factory.toml`, Profiles, Term Sets and `quality.toml`, but nothing checks them. A wrong or empty setting would fail late, deep inside a run.

**Approach:** Add `shared/config/`: load the 4 kinds of files from `.factory-runtime/config/`, check them against their design schemas, and return one typed, read-only `Config`. Refuse with a clear code and a message that names the file and key.

## Boundaries & Constraints

**Always:** Empty required key (missing or `""`, any type) → `CF604` naming the key, checked before any schema type check. Stack settings (`app_start_command`, `quality.toml` `command`) may be `""` and load as not set (D28). `allow_main_merge` / `allow_production_deploy` = `true` → refused with a post-MVP message. Display name for a fixed id comes from the active Term Set; stored ids never change. `Config` and its parts are frozen. D18: `shared/domain/` stays stdlib only; third-party code only in `shared/transports/` or `shared/api/impl/`.

**Decisions (agent, from investigation):**
- `Config` and its parts (`FactorySettings`, `Profile`, `TermSet`, `QualityCheck`) are frozen dataclasses in `shared/domain/entities/config.py` (design: `Config` is a domain entity). The loader (file I/O, TOML) lives in `shared/config/`.
- Schemas ship with the code: copies of the 4 design schemas in `runtime/celestia/shared/config/schemas/`, and a test fails when a copy differs from `designs/06-data-modeling/`.
- Every Role needs its Profile file (`po`, `architect`, `operations-director`, `review-lead`, `delivery-manager`, `dev`, `validator`), and `active_term_set` must name a file in `term-sets/`. A missing one is a config error.
- `display_name(fixed_id)`: the 5 shared Roles and the terms come from the Term Set `names`. `lab-<n>-dev` / `lab-<n>-validator` take their name from a caller-given map (Lab names are generated in a later Epic, stored in `labs.jsonl`). With no entry: `<names.lab> <n> Dev Agent` / `<names.lab> <n> App Validator` (Teyvat: `Domain 1 Dev Agent`).
- Load errors raise one exception type that carries an `ErrorCode` and the message; callers turn it into a `Response`.

**Decisions (User, 2026-10-31):**
- Schema check: a `SchemaValidator` interface in `shared/domain/apis/`, implemented with `jsonschema` (draft 2020-12) in `shared/api/impl/`; the loader takes it by constructor argument. The test command adds `--with jsonschema`. Story 1.4 reuses it.
- A setting that is wrong, not empty (wrong type, unknown key, missing Profile or Term Set, post-MVP switch) fails with a new `CF608 CONFIG_INVALID`, status `refused`, exit 3, added to `error-codes.md` through the approved `sprint-change-proposal-2026-10-31-cf608.md` (done).
- The spec stays above 1600 tokens by User choice.

**Never:** build `celestia start`, the runner or any caller (Story 1.6, 1.7); fill not-set stack settings (Story 3.4); edit the design schemas.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Valid | installed defaults with the 6 User keys filled, `--stack node` | `Config` returned, frozen | N/A |
| Empty required | `github_app_id = ""` | refused, message names `github_app_id` | `CF604` |
| Missing required | `user_github_login` line absent | refused, names `user_github_login` | `CF604` |
| Stack not set | `other` preset | loads; `app_start_command` and the 5 checks marked not set | N/A |
| Post-MVP switch | `allow_main_merge = true` | refused, says post-MVP | `CF608` |
| Wrong type | `max_labs = "five"` | refused, names `factory.toml` and `max_labs` | `CF608` |
| Unknown key | `budget = 5` in `factory.toml` | refused, names the key | `CF608` |
| No Profile | `profiles/dev.toml` missing | refused, names the file | `CF608` |
| Display | `po`, Teyvat | `Nahida`; `lab-1-dev` with no map entry → `Domain 1 Dev Agent` | N/A |

</frozen-after-approval>

## Code Map

- `designs/06-data-modeling/{factory-config,profile,term-set,quality}.schema.json` -- the 4 schemas to copy; `app_start_command` and `command` have no `minLength` (D28)
- `runtime/config/` -- installed defaults (Story 1.2); tests load them as the valid fixture
- `installer/presets/<stack>/quality.toml`, `installer/presets/stacks.json` -- preset values for the "valid" and "not set" cases
- `runtime/celestia/utils/error_codes.py` -- `ErrorCode` (`CF604`; add `CF608`); `utils/response.py` -- `Response.failure`
- `runtime/celestia/shared/domain/test_domain_imports.py` -- must stay green: entities import stdlib only
- `runtime/celestia/shared/domain/constants/` -- pattern for frozen, full-word names

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/entities/config.py` -- frozen `Config`, `FactorySettings`, `Profile`, `TermSet`, `QualityCheck`; not-set stack settings as `None`; `display_name(fixed_id, lab_names=None)`
- [x] `runtime/celestia/shared/config/schemas/*.schema.json` -- copies of the 4 design schemas
- [x] `runtime/celestia/shared/config/load_config.py` -- `load_config(config_directory, validator) -> Config`: read TOML, empty-required check first (`CF604`), post-MVP switches, schema check, Profiles per Role, active Term Set present; `ConfigError(error_code, message)`
- [x] `runtime/celestia/shared/domain/apis/schema_validator.py` (interface: validate a document against a schema, return the first error's key path and reason) and `runtime/celestia/shared/api/impl/jsonschema_validator.py` (`jsonschema` `Draft202012Validator`)
- [x] `test_*.py` beside each file -- one test per matrix row; schema copies equal the design files
- [x] `runtime/celestia/utils/error_codes.py` -- add `CF608 CONFIG_INVALID` exactly as the approved `error-codes.md` row
- [x] `AGENTS.md` Running and verifying, §9 Commands -- test command `uv run --no-project --with pytest --with jsonschema pytest`

**Acceptance Criteria:**
- Given the code tree, when the domain import test runs, then it passes.
- Given each matrix row, when its test runs, then the code and the message match the row.

## Spec Change Log

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|--------|---------|---------|----------|-------|
| 1 | edge-case, blind | `active_term_set` can hold `../` and read a file outside `term-sets/`; a Term Set whose `name` differs loads silently | medium | Schema has only `minLength: 1`; path built by string format | patch |
| 2 | edge-case | Non-UTF-8, directory or unreadable file escapes as a raw exception (CF999) | low | `_read_toml` catches only `FileNotFoundError`; direct widening | patch |
| 3 | edge-case, blind | Whitespace-only required value passes CF604 and `minLength` | low | Direct `strip()` | patch |
| 4 | edge-case | Whitespace-only stack command counts as set | low | Direct `strip()` | patch |
| 5 | blind | `allow_main_merge = "true"` skips the post-MVP message | low | `is True` check; direct change | patch |
| 6 | edge-case, blind | `deploy_*` [POST-MVP] keys accepted and dropped silently | medium | `_factory_settings` filters them; refuse like the switches | patch |
| 7 | edge-case, blind | Lab id regex accepts `lab-0-dev`, `lab-01-dev`, trailing newline | low | Direct regex change | patch |
| 8 | verification-gap, blind | Tests missing: QualityCheck fields, nested frozen collections, optional defaults, python/go stacks, Profile schema violation | medium | Pre-verified; mutations keep tests green | patch |
| 9 | blind | Result variables named `target` in tests | low | AGENTS.md §9; direct renames | patch |
| 10 | edge-case | `nan`/`inf` floats pass the schema | low | TOML allows them; nobody types `nan` for a budget; fix adds a walk over every file | rejected |
| 11 | edge-case | `claude_code_version` with a trailing newline passes the pattern | low | Needs a multi-line string for a version; fix needs a schema change | rejected |
| 12 | edge-case | `display_name("dev")` raises | false | `dev`/`validator` are Roles, not fixed ids; fixed ids are `lab-<n>-dev`/`-validator` | rejected |
| 13 | edge-case | `TermSet` built without `names.lab` gives `KeyError` | low | Schema requires `lab`; only a hand-built object hits it | rejected |
| 14 | blind | `jsonschema` not pinned; tests assert its English messages; no app declares it | medium | Fix edits AGENTS.md; the runner app (Story 1.6) must declare it | defer |
| 15 | blind | Missing `factory.toml`/`quality.toml` gives CF608, not CF604 | low | CF608 covers files; CF604 is for empty keys | rejected |
| 16 | blind | AC5 "stored records keep the fixed id" untested | false | No record store exists until Story 1.4; display only changes text | rejected |
| 17 | blind | `display_name` parses a raw string; `AgentId` value object planned | low | `AgentId` does not exist yet; no second parser today | rejected |
| 18 | blind | Missing or corrupt shipped schema file escapes `ConfigError`; schemas read per call | low | Shipped files are tested equal to the design; not reachable in use | rejected |
| 19 | blind | Error path shows `always_review.0`, not TOML `[0]` | low | Cosmetic | rejected |
| 20 | blind | Required-key list repeated in tests; repo paths computed in 3 tests | low | Test-only duplication | rejected |

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` then `ruff check` -- expected: clean
- the pytest command from `AGENTS.md` -- expected: all pass
- `node --test "installer/**/test_*.mjs"` -- expected: all pass
