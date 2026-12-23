---
title: 'Configurable product layout: artifact folders and Blueprint parts'
type: 'feature'
created: '2026-12-23'
status: 'done'
baseline_commit: '08fc92dd2842b594deb7efafc250206069a0778b'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
  - '{project-root}/.ai-aftifacts/implementation-artifacts/spec-main-branch-setting.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The Factory hard-codes the product layout. The artifact folders are `.ai-aftifacts/planning-artifacts`, `.ai-aftifacts/implementation-artifacts` and `.ai-aftifacts/specs`, written in 5 to 15 places each. The Blueprint parts are `intent/`, `prds/`, `architecture/`, `design/` and `holdouts/` under the planning folder. A product whose BMAD config writes to `.ai-artifacts/`, or whose technical design sits in `docs/designs/`, cannot start. If it got past the start, its holdouts would not be guarded and its Plan PRs would be refused `CF412`.

**Approach:** Add one `[layout]` table to `factory.toml`. It holds the three artifact folders, the holdouts folder, and one glob list for each Blueprint part. All globs are relative to the repo root, so a part can sit outside the planning folder. One domain value object, `ProductLayout`, is the only place that knows the layout. Every rule, guard, schema, settings template, skill and prompt reads its paths from it. The defaults give the exact layout of today.

## Boundaries & Constraints

**Always:**
- Defaults equal today: `planning_artifacts = ".ai-aftifacts/planning-artifacts"`, `implementation_artifacts = ".ai-aftifacts/implementation-artifacts"`, `specs = ".ai-aftifacts/specs"`. When `holdouts` is `""`, it is `<planning>/holdouts`. When a part list is empty, it is `<planning>/intent/**`, `<planning>/prds/**`, `<planning>/architecture/**`, `<planning>/design/**` plus `<planning>/architecture/**/designs/**`, and `<planning>/**/SPEC.md`.
- A product with no `[layout]` table behaves exactly as today. Every existing test passes unchanged, or changes only to build its layout from the defaults.
- `ProductLayout` lives in `shared/domain/types/`, uses the standard library only, and is passed by constructor injection, like `MainBranch`.
- An invalid layout refuses with `CF608` at config load and names the key. Invalid means: an absolute path; a `..` part; a path inside `.git/`, `.factory-runtime/`, `.claude/` or `_bmad/`; an empty required part list after the defaults are applied; a holdouts folder that equals the repo root.
- The Protected Blueprint globs (AD-9) are the union of the intent, PRD, architecture and design globs, plus `<holdouts>/**`.
- The holdout guards (AD-10) use the configured holdouts folder: the `Read(//<abs>/<holdouts>/**)` deny rule in every non-Validator `--settings` file, the `PreToolUse` tripwire, and the runner's refusal of holdout paths in `celestia` commands.
- Agents learn the layout from environment variables set in every session: `CELESTIA_PLANNING_ARTIFACTS`, `CELESTIA_IMPLEMENTATION_ARTIFACTS`, `CELESTIA_SPECS`, `CELESTIA_HOLDOUTS`, and one `CELESTIA_BLUEPRINT_<PART>` per part, with a JSON array of globs. Role skills name these variables instead of literal paths.
- The design docs change in the same PR: spine AD-9, AD-10 and the BMAD layout table; `configuration.md`; `shared-domain.md`; the `factory-plan` schema source; the `control.start` contract when it changes. A correct-course note records the change, as for `main_branch`.

**Decisions (User, 2026-12-23):**
- **Folder source.** The runtime reads only `factory.toml [layout]`. On a new install, the installer seeds `planning_artifacts`, `implementation_artifacts` and `specs` (`<output_folder>/specs`) from the product's `_bmad/config.toml`, with `{project-root}/` removed. With no BMAD config, or a key it cannot read, the installer keeps the defaults and prints which. An existing `factory.toml` is never rewritten.
- **Start argument.** `celestia start [blueprint path]`: the path becomes optional. When given, it replaces `planning_artifacts` as the base of the default part globs for that start's Blueprint check (start check and readiness grade) only. Part lists set in `[layout.blueprint]` still win. The guards and Protected globs always use `[layout]`, as today, where they never followed the argument. With no path, the check uses `[layout]`.
- **File names configurable.** `[layout.files]` holds BMAD and Factory file names, with today's values as defaults: `epics = "epics.md"`, `sprint_status = "sprint-status.yaml"`, `stories = "stories.yaml"`, `stories_folder = "stories"`, `spec = "SPEC.md"`, `retrospective = "RETROSPECTIVE.md"`, `story_spec_prefix = "spec-"`, `epic_context = "epic-*-context.md"`, `epic_retro = "epic-*-retro-*.md"`, `change_proposal = "sprint-change-proposal-*.md"`, `factory_plan = "factory-plan.yaml"`. Each value is one path segment with no `/`. In `epic_context` and `epic_retro`, the first `*` is the epic number, and a value without `*` refuses `CF608`. The default spec part glob uses `files.spec`.
- **Spec size.** One spec and one PR, about 2,400 tokens; the User accepted the context risk.

**Never:**
- No company, product or private repo names in any file. Examples use `acme/shop`, `.ai-artifacts/` and `docs/designs/`.
- No layout path literal stays outside `ProductLayout` and its defaults, except in tests and in the design docs that state the defaults.
- No change to Factory branch names, record stream names, timings or `.factory-runtime/` paths. They are Factory-owned, not product layout.
- No migration of an existing product's files.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Default product | no `[layout]` table | Same paths, guards and start check as today | N/A |
| Renamed root | `planning_artifacts = ".ai-artifacts/planning-artifacts"`, parts empty | Parts, Protected globs, holdout deny rule and Plan PR paths all use `.ai-artifacts/...` | N/A |
| Design outside planning | `design = ["docs/designs/**"]` | Start check finds the design part. The Protected Files hook guards `docs/designs/**` | N/A |
| Hidden root folder | planning folder starts with `.` | The start check lists files under it; hidden entries below it are still skipped | N/A |
| Part not found | `intent = ["docs/intent/**"]`, no file there | Start refuses and names `intent` | `CF604` |
| Bad path | `specs = "../x"` or `"/abs"` or `".claude/x"` | Config load refuses and names the key | `CF608` |
| Bad file name | `[layout.files] epics = "a/b.md"` or `epic_retro = "retro.md"` | Config load refuses and names the key | `CF608` |
| Start with path | `celestia start .ai-artifacts/x`, parts empty | Check reads `.ai-artifacts/x/intent/**` etc.; guards keep `[layout]` | `CF604` names a missing part |
| Unknown key | `[layout] foo = 1` | Config load refuses and names the key | `CF608` |
| Holdout read | non-Validator `Read` on `<holdouts>/a.md` | Denied by the deny rule; the tripwire alerts | existing `holdout-read` alert |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/types/main_branch.py` -- pattern to copy for the new value object and its validation.
- `runtime/celestia/shared/domain/entities/config.py:59` `FactorySettings`; `shared/config/load_config.py:51`; `shared/config/schemas/factory-config.schema.json`; `runtime/config/factory.toml` -- add `[layout]`.
- `shared/domain/constants/branches.py:17-18`, `rules/protected_path.py:27-73`, `rules/story_spec.py:15-16`, `rules/plan_pr_only.py:12-32`, `rules/plan_retro.py:21`, `rules/staging_move.py:20-27`, `rules/retro_pr_only.py:29-30`, `rules/done_commit.py:19`, `files/repositories/yaml_plan_repository.py:17` -- duplicated folder constants. Replace each with a `ProductLayout` parameter.
- `rules/blueprint_parts.py:18-23`, `rules/staging_readiness.py:20`, `files/repositories/file_blueprint_repository.py`, `modules/control/usecases/start_factory_usecase.py:158,214-262`, `modules/delivery/usecases/grade_readiness_usecase.py:54,305,473-477` -- Blueprint check. Globs become repo-relative; list files only under each glob's literal prefix.
- `rules/holdout_path.py:13-17`, `modules/guarding/models/requests/check_tool_use_request.py:23,121-141`, `rules/render_settings.py:13,61`, `runtime/settings/{dev,po,architect,delivery-manager,operations-director,review-lead}.json:24-25` -- holdout guards. The settings templates get a `{{holdouts}}` placeholder.
- `rules/build_result.py:24-25`, `rules/board.py:23`, `modules/delivery/usecases/dispatch_story_usecase.py:58`, `rules/story_spec.py:115-123` -- file names; read them from `layout.files`.
- `rules/dispatch_prompt.py:15-17` -- example paths rendered from the layout.
- `modules/github_writes/usecases/open_pr_usecase.py:229`, `modules/delivery/usecases/execute_request_usecase.py:2237-2264`, `utils/error_codes.py:158,163,240` -- error texts name the configured folders.
- `shared/files/repositories/schemas/06-data-modeling/factory-plan.schema.json:107` and its design source -- drop the literal `pattern`; check Blueprint refs in code against the layout.
- `modules/sessions/.../launch_session_handler.py:357` and the session env writer -- add the `CELESTIA_*` variables.
- `skills/factory-*/SKILL.md`, `bmad-custom/bmad-build-auto.toml:21` -- replace literal paths with the variables.
- `installer/install.mjs`, `installer/presets/{go,python}/quality.toml:18` -- seed `[layout]` and render the jscpd ignore folder from the BMAD `output_folder`.
- `runtime/celestia/apps/cli_app.py:141,262-268`, `shared/transports/cli/runner_commands.py:113-155`, `modules/control/models/requests/start_factory_request.py` -- the start argument becomes optional; it overrides the base of default part globs for the check only.
- `modules/delivery/usecases/fakes.py:21-28` -- non-test fake; build from the default layout.
- Not layout, do not touch: the `HOLDOUTS = "holdouts"` record stream names in `execute_request`, `set_run_state`, `submit_verdict`, `record_holdout_result`, `announce_setup_ready`.

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/types/product_layout.py` + test -- `ProductLayout` with folders, part globs, defaults, validation and derived paths (Protected globs, plan index, sprint status) -- one owner of the layout.
- [x] config entity, schema, loader, `runtime/config/factory.toml` -- `[layout]` keys with defaults; `CF608` on bad values.
- [x] every rule and repository in the Code Map -- take `ProductLayout`; delete the duplicated constants.
- [x] start and readiness use cases, Blueprint repository -- repo-relative part check on the checkout and on `work/staging`.
- [x] holdout guards and settings templates -- configured folder in the deny rule, tripwire and runner refusal.
- [x] session env -- `CELESTIA_*` variables; Role skills and `bmad-build-auto.toml` use them.
- [x] composition roots `apps/*.py` -- build the layout once from config and inject it.
- [x] installer + presets + `test_install.mjs` -- seed `[layout]` from `_bmad/config.toml` on a new install; jscpd ignore folder.
- [x] design docs, `_api.json` re-render, correct-course note, `docs/setup-guide.md` -- new keys, defaults, start command.
- [x] tests for every I/O matrix row; a UAT case `tests/uat/testcases/TC-ly-01-configurable-layout.md`, BLOCKED until a VM run.

**Acceptance Criteria:**
- Given a product with `.ai-artifacts/` folders and `design = ["docs/designs/**"]`, when `celestia start` runs, then the Blueprint check passes and the Agents' deny rules name `.ai-artifacts/planning-artifacts/holdouts`.
- Given that product, when the PO opens a Plan PR that changes `.ai-artifacts/planning-artifacts/epics.md`, then the PR is not refused `CF412`.
- Given that product, when a Dev Agent `Edit` targets `docs/designs/x.md`, then the Protected Files hook denies it.
- Given the repo, when `grep -rn "\.ai-aftifacts" runtime/celestia skills bmad-custom installer workflows` runs excluding tests and `product_layout.py`, then it finds no match.

## Implementation Notes

## Spec Change Log

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 1 | blind, edge | Folder keys accept `.` and wildcards; `specs="."` makes Ticket Tree `**` | high | Ran `ProductLayout(specs=".")` and `planning_artifacts="docs/*"`: both accepted | patch |
| 2 | blind, edge | Part glob that starts with a wildcard (`**`) protects every file; roots collapse to `.` and the walk skips hidden folders | high | Ran `BlueprintGlobs(design=("**",))`: accepted; `literal_prefix` gives `.` | patch |
| 3 | blind, edge | No overlap refusal: holdouts inside a design glob, specs inside a part glob, specs and implementation nested | high | Ran `design=("docs/**",)`, `holdouts="docs/designs/holdouts"`: accepted; Architect row then writes holdouts | patch |
| 4 | edge | Literal file names accept wildcards; rules compare some literally and glob others | medium | `_path` checks only segments and `..` | patch (with 1) |
| 5 | edge | Specs inside implementation lists one spec twice; `implementation_artifacts="."` moves root `*.patch` files | medium | Both need a layout that 1 and 3 now refuse | patch (with 1, 3) |
| 6 | blind, edge | `is_holdout` misses an absolute path when the holdouts folder has one segment | high | Ran `is_holdout('cat /Users/a/.../s/holdouts/a.md', 'holdouts')`: `False`; the default folder gives `True` | patch |
| 7 | blind, edge | Common last segment (`qa/scenarios`) makes every `scenarios/` path a holdout read | low | Tripwire over-denies, fails safe; the User picks the name | reject |
| 8 | blind | `[layout.files]` names never reach the Agents; skills keep literal `epics.md`, `factory-plan.yaml`, `sprint-status.yaml` | high | `ProductLayout.environment()` exports folders and parts only; `skills/factory-po/SKILL.md:124,187,207` | patch (only reading of the frozen "file names configurable" decision) |
| 9 | blind | PO plan examples hard-code `prds/prd.md`; a moved PRD part gets `CF610` | medium | `skills/factory-po/SKILL.md:141` | patch |
| 10 | blind, edge | `_ref_problem` takes `..` segments and does not fold case like `protected_path._matches` | medium | `full_match` treats `..` as a segment | patch |
| 11 | blind, edge | Launch reads `config.factory.layout` per call; the runner reads it once | medium | `launch_session_handler.py:128,147` | patch: inject the runner's layout |
| 12 | blind, edge, vg | Runner falls back to `DEFAULT_LAYOUT` on an invalid config | false | Start refuses `CF608`, and every hook call refuses `CF608` on the same file (`config_paths.py`), so no Agent tool call or `celestia` command runs | reject |
| 13 | blind, edge | Start path outside the repo resolves configured globs under that folder; holdouts warning reads the base; `blueprint_relative_path` alone is ignored | medium | `start_factory_usecase.py:287-296`, `product_layout.py:126`, `start_factory_request.py:34-37` | patch |
| 14 | blind, edge, vg | Installer: no check of BMAD values (`..`, reserved roots); jscpd folder taken before seeding; `dirname` gives `.` | medium | `install.mjs:120-124,241` | patch |
| 15 | vg | Leaving out `layout=` in `runner_app.py` passes every test (mutation shown) | high | Pre-verified: 6 mutations, 698 tests green | patch: runner-built test |
| 16 | vg | Plan PR AC tested only at rule level | high | Pre-verified mutation of `execute_request_usecase.py:2247` | patch |
| 17 | vg | Talk, knowledge, RPC holdout refusal tested only at the default folder | high | Pre-verified mutation | patch |
| 18 | vg | Merge-path rules tested only with `DEFAULT_LAYOUT` | medium | Pre-verified: old depth rule in `story_of_spec` passes | patch |
| 19 | blind | Spine line 226 sentence breaks the AD-6 table | low | `ARCHITECTURE-SPINE.md:224-227` | patch |
| 20 | blind | AD-23 rows and the proposal miss the layout; moving `holdouts` silently drops the old folder's guards | medium | `ARCHITECTURE-SPINE.md:575-576`; proposal L1 row | patch |
| 21 | blind | UAT marked BLOCKED while its harness gate is FULL; missing rows and cleanup command | medium | AGENTS.md section 9: BLOCKED only for a missing harness | patch: NOT RUN, add rows |
| 22 | blind | Spec tasks unticked, Verification without results | false | Step 5 records them; the fix edits this spec | reject |
| 23 | blind | Same layout paragraph in eight skill files | low | Each Role skill loads alone; a pointer may not be followed | reject |
| 24 | blind | `CF412` catalog text names `sprint-status.yaml` | low | Static catalog text; the raised message names the path | reject |

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- expected: clean
- `uv run --no-project --with ruff==0.17.3 ruff check` -- expected: clean
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- expected: all pass
- `node --test "installer/**/test_*.mjs"` -- expected: all pass
- the grep in the last AC -- expected: no match

**Results (2026-12-23):**
- ruff format and check: clean.
- pytest: 7988 passed.
- node installer tests: 105 passed.
- AC grep for `.ai-aftifacts`: 0 matches.
- UAT `TC-ly-01`: NOT RUN, VM run pending.
