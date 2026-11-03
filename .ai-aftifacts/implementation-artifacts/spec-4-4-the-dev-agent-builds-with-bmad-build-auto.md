---
title: 'Story 4.4: The Dev Agent builds with `bmad-build-auto` and stops at `in-review`'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'f998607acac4eddd8cc4f424fc47eefe2708a897'
context:
  - '.ai-aftifacts/implementation-artifacts/epic-4-context.md'
deferred:
  - summary: >-
      A Lab can still write a Ticket Tree file through `Bash`, because the hook only inspects write
      tools.
    evidence: >-
      AD-9 gives that half to the Lab sandbox profile (`ARCHITECTURE-SPINE.md:301`, "Post-MVP, the Lab
      sandbox profile also denies them, which covers `Bash`"), and AD-15's profiles are [POST-MVP].
      Blocker: AD-15 sandbox profiles. Severity: medium.
  - summary: >-
      Nothing checks that `on_complete` really flipped the spec: the model performs the hand-off, and a
      run that skips it still ends at `done` on its own branch.
    evidence: >-
      R39 records the limit ("The model performs the flip. It is not a script", `research/bmad-flows.md:227`).
      The reader that turns a missing flip into `blocked` is `ReadBuildResultUseCase` (`epics.md:1319`).
      Blocker: Story 4.5. Severity: medium.
  - summary: >-
      A Ticket Tree deny reports `guard.alert` with `rule: protected-path`, although AD-9 calls those
      files not Protected.
    evidence: >-
      `P_ALERT.schema.json:12-20` closes `rule` to five values and no Ticket Tree value exists; adding one
      is a Protected schema change (`02-factory-records/`). The epic context already gives this deny
      `CF202` (`epic-4-context.md:393`). Blocker: a design change to `P_ALERT.schema.json` and `AD-9`.
      Severity: low.
  - summary: >-
      `designs/05-claude-code-integration/hooks.md:33` still says `protected_path` denies a Protected
      write only, while after this Story it also denies a Ticket Tree write that AD-9 calls not
      Protected.
    evidence: >-
      `hooks.md:33` reads "Denies a Protected write (`protected_path`, `CF202`)", and AD-9 `:301` keeps
      Ticket Tree files out of `PROTECTED` while denying Lab writes to them. One clause closes it, and
      the planning artifacts are read-only during build. Blocker: `bmad-correct-course` on
      `hooks.md:33`. Severity: low.
  - summary: >-
      The model still reads a compile bullet in step 1, so a run that follows it is stopped by the
      guard rather than by the fact, and no reader checks which of the two the model obeyed.
    evidence: >-
      `.claude/skills/bmad-build-auto/step-01-clarify-and-route.md:57-59` says to compile a missing epic
      context, the file comes from the installer and stays read-only (project Policy), and
      `resolve_customization.py` has no precedence key for facts. The override states the fact as an
      instruction, and `on_complete` maps a `context compilation verification failed` halt to `blocked`
      with `epic context missing`, so the run ends as the AC names; a Write the guard refuses halts the
      run before that mapping. Blocker: a BMAD change to step 1. Severity: medium.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A Lab build has no hand-off rule. `_bmad/custom/bmad-build-auto.toml` does not exist, so
`bmad-build-auto` ends at `done` (`step-04-review.md:111`), recompiles epic context because a fresh
worktree always looks stale (`research/bmad-flows.md:303-307`), and loads the Factory plan as intent. The
Protected Files hook also lets a Lab write every Ticket Tree file, so one Lab can rewrite
`epic-*-context.md` or another Story's spec (`epic-4-context.md:116,556`, Gap G13).

**Approach:** Author the shipped override `bmad-custom/bmad-build-auto.toml` (installed to
`_bmad/custom/`) with the hand-off `on_complete`, two persistent facts and two blanked review layers.
Extend `skills/factory-dev/SKILL.md` with the pre-code note, the trailer rule for build-run commits and
the per-session Handover Note. Make `may_write` deny both Lab Roles every Ticket Tree path except the
Story's own spec, found from the worktree's `story-<id>` folder.

## Boundaries & Constraints

**Always:** the override lives in `bmad-custom/` only (project Policy, `installer/install.mjs:17`); the
deny reuses `CF202` and the `protected-path` alert rule, so no error code, record kind or schema
changes; the own spec is the Story id the worktree folder carries, and no id means deny (fail closed);
`shared/domain/` imports the standard library only.

**Always (approved 2026-11-03):** the override ships as `bmad-custom/bmad-build-auto.toml` and this
repo's own `_bmad/custom/` does not gain it (D1); the Lab's own Story id comes from the `story-<id>`
folder, never the branch (D2); the deny covers `Role.DEV` and `Role.VALIDATOR`, and the Delivery
Manager keeps its Ticket Tree writes (D3); the deny answers `CF202` with `rule: protected-path` (D4);
the renderer proof is a test that runs `_bmad/scripts/resolve_customization.py` (D5); the commit-trailer
rule is `ARCHITECTURE-SPINE.md:605`.

**Never:** do not hand-edit `_bmad/`, `.claude/skills/bmad-*` or the Factory's own `_bmad/custom/`; do
not let the Lab write `done`; do not read `factory-plan.yaml` in the build; do not add a `Bash` half or
a sandbox profile; do not deny the Delivery Manager's `sprint-status.yaml` or the PO's plan files.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| HAPPY | the run ends `done` | `status: in-review` in a second commit with both trailers; one `FACTORY_RESULT status=in-review spec=… head=…` line | N/A |
| DIRTY | the flip leaves the tree dirty | frontmatter `status: blocked`, `FACTORY_RESULT status=blocked …` | N/A |
| OTHER STATUS | the run halted `blocked` | no flip, one `FACTORY_RESULT status=blocked …` line | N/A |
| CONTEXT MISSING | no `epic-4-context.md`, or one that does not start `# Epic 4 Context:` | HALT `blocked`, blocking condition `epic context missing`; never compiled | N/A |
| STALE CONTEXT | every planning file newer than the context | the context is trusted; no mtime comparison, no recompile | N/A |
| PLAN | `factory-plan.yaml` is present | never read, never edited | N/A |
| LAYERS | review step | only `edge-case-hunter` and `verification-gap` run | N/A |
| OWN SPEC | a Lab Dev writes `.ai-aftifacts/implementation-artifacts/spec-4-4-<slug>.md` | allowed | N/A |
| OTHER SPEC | another Story's spec, `spec-4-3-<slug>.md` | refused | `CF202`, one `guard.alert` |
| CONTEXT WRITE | a Lab Dev writes `epic-4-context.md`, `factory-plan.yaml`, `sprint-status.yaml` or `epics.md` | refused | `CF202`, one `guard.alert` |
| NO ID | a Lab Validator, or a path with no `lab-*/story-*` pair | every Ticket Tree path refused | `CF202` |
| OTHER ROLE | the DM writes `sprint-status.yaml`, the PO writes `factory-plan.yaml` | unchanged: allowed | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/protected_path.py:45-53` -- `TICKET_TREE` already lists `epics.md`, `.ai-aftifacts/specs/**`, `spec-*.md`, `sprint-status.yaml`, `epic-*-context.md`, `factory-plan.yaml`; `:116-118` returns True for every non-Protected path before the row, which is the hole G13 names.
- `runtime/celestia/shared/domain/rules/story_worktree.py:20-22` -- `story_worktree` already fixes the folder `work/<lab>/story-<id>`; the Story id reader belongs beside it.
- `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:53-64` -- `_check_write` passes `request.worktree` (the cwd, `check_tool_use_request.py:45`) and `branch_of(cwd)`; unchanged, because the rule reads the id from that same path.
- `runtime/celestia/modules/guarding/usecases/test_check_tool_use_usecase.py` -- `_use_case(branch=…)` and `_input(tool, input, cwd)` are the hook-level seams to reuse.
- `runtime/celestia/shared/domain/rules/test_protected_path.py` -- the table fixtures; the last test already pins "a Story's own spec on a story branch".
- `bmad-custom/` -- holds `.gitkeep` only; the override is the tree's first shipped file.
- `installer/install.mjs:17` -- `["bmad-custom", "_bmad/custom"]`; `:128-141` `copyTree` skips `.gitkeep`; `installer/test_install.mjs:83-100` is the first-install assertion block.
- `skills/factory-dev/SKILL.md` -- `## Boot`, `## Commit trailers` (`Factory-Agent`/`Factory-Role`), and the Handover sentence in the paragraph before `## Boot`.
- `runtime/celestia/shared/files/repositories/po_skill_section.py:9-24` -- `section(heading, path)` reads a shipped skill; `test_dev_skill_boot.py:1-40` is the precedent for asserting skill text.
- `_bmad/scripts/resolve_customization.py` -- runs on the standard library alone, so a test can merge the override with `sys.executable`; `.claude/skills/bmad-build-auto/customize.toml:42-119` holds the four layer ids and the three keys.
- `research/bmad-flows.md:231-274` -- the proposed file this Story ships, checked against the renderer here; `:196-229` holds the merge rules (empty `instruction` skips a layer, `{spec_file}` stays literal).

## Tasks & Acceptance

**Execution:**
- [x] `bmad-custom/bmad-build-auto.toml` -- the override: `persistent_facts` (trust the committed epic context; halt `blocked` with `epic context missing`; ignore `factory-plan.yaml`), `on_complete` (flip to `in-review` in a second commit with both trailers, verify clean, print one `FACTORY_RESULT` line), and `[[workflow.review_layers]]` entries for `blind-hunter` and `intent-alignment` with an empty `instruction` -- AD-6, AD-21 and R39 -- `runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py`.
- [x] `runtime/celestia/shared/domain/rules/story_worktree.py` -- add `story_id_of(path) -> str`: the `story-<id>` folder below a `lab-<n>` folder, `""` otherwise -- the Lab Story id the hook needs, from the path it already holds -- `test_story_worktree.py`, one row per layout.
- [x] `runtime/celestia/shared/domain/rules/protected_path.py` -- hold the Lab Roles in one tuple; before the non-Protected return, refuse when a Lab Role writes a `TICKET_TREE` path that is not its own spec, add `_own_spec(relative, story_id)` for the project form `spec-<id>-*.md` and the quick form `<id>-*.md` under `spec-<unit>/stories/`, and name the rule in the module docstring -- AD-9's Lab rule, G13 closed -- added tables in `test_protected_path.py`, `test_check_tool_use_usecase.py`.
- [x] `skills/factory-dev/SKILL.md` -- a `## Before you code` section (the understanding and the plan go under the Story spec's `## Implementation Notes` before implementation, committed first), a sentence in `## Commit trailers` covering every `bmad-build-auto` commit, and the Handover Note at the end of every Story session -- `epics.md:1304-1305`, NFR-6 -- `shared/files/repositories/test_dev_skill_story_handoff.py`.
- [x] `installer/test_install.mjs` -- one assertion that `_bmad/custom/bmad-build-auto.toml` lands with the package's bytes -- the ship path the AC's `_bmad/custom/` path names -- that test.
- [x] `.ai-aftifacts/implementation-artifacts/deferred-work.md` + `spec-3-2-…md` -- remove the G13 entry (`:73-75`) and the stale `## Implementation Notes` sentence it came from; add this spec's `deferred:` items -- the register rule -- the diff.
- [x] `tests/uat/testcases/TC-4.4-*.md` + `tests/uat/test-plan.md` -- one case per UAT line below -- `manual-testing` convention.

**Acceptance Criteria:**
- Given `_bmad/custom/bmad-build-auto.toml` (Protected), then `on_complete` flips the final `done` to `in-review` in a second local commit and prints one `FACTORY_RESULT status=… spec=… head=…` line (`epics.md:1299-1300`).
- Given its persistent facts, then the run trusts the committed epic context, halts `blocked` with `epic context missing` when it is absent or invalid, and ignores `factory-plan.yaml` (`epics.md:1301`).
- Given its review layers, then `blind-hunter` and `intent-alignment` are blank and the other two ship unchanged (`epics.md:1302`, AD-21 `:534`).
- Given the `factory-dev` skill, then before coding the Dev Agent writes what it understood and what it will build in the Story, commits with the Factory trailers, and writes a Story Handover Note at the end of the session (`epics.md:1304-1305`, NFR-6).
- Given the Protected Files hook, then a Lab write to a Ticket Tree file other than the Story's own spec is denied, `epic-*-context.md` included, and the Story's own spec is allowed (`epics.md:1306`, AD-9 `:301`).

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Design Notes

- **D1 -- the override lives in `bmad-custom/`, not in this repo's `_bmad/custom/`.** `installer/install.mjs:17` copies `bmad-custom/` to `_bmad/custom/`, and `designs/01-project-structure/README.md:89` names this exact file there. This repo's own `_bmad/custom/` holds the override for building the Factory itself; writing the Lab override there would stop this repo's own builds at `in-review`.
- **D2 -- the own spec comes from the worktree folder.** `story_branch` is `story/<id>-<slug>` (`story_worktree.py:25-27`), so the id cannot be split off when it holds hyphens or a dot. The folder is `story-<id>` (`:20-22`, AD-8) and keeps the id whole, so `story_id_of` reads it and the branch plays no part; a `setup/<slug>` Story therefore keeps its own spec.
- **D3 -- the deny is keyed by Role, not by path class.** AD-9 gives Ticket Tree files to the PO and the Retro row gives `sprint-status.yaml` to the Delivery Manager (`AD-23 :566-568`), so only `Role.DEV` and `Role.VALIDATOR` are refused. Both are Lab Roles (`enums/role.py:3-10`). The own-spec allow is a prefix match, `spec-<id>-*`, because BMAD picks the slug (`shared/domain/rules/story_spec.py:32-36`, `spec_pattern`); a second spec for the same Story therefore matches too, and the Delivery Manager's PR rule rejects it (`AD-6 :228`).
- **D4 -- reuse `CF202` and `protected-path`.** The epic context already assigns this deny `CF202` (`epic-4-context.md:393`); `P_ALERT.rule` has no Ticket Tree value and closing that is a Protected schema change (see `deferred:`).
- **D5 -- the shipped text is tested where the renderer is.** The TOML keys are asserted statically, one test merges the real file over `.claude/skills/bmad-build-auto/customize.toml` with `resolve_customization.py` under `sys.executable` and a temporary `_bmad/custom/`, and a second renders the skill with `render_skill.py`, so a BMAD upgrade that stops honouring the override in either step fails the suite. Verified now: the merge returns two active layers and both facts, and the rendered review step names `Edge Case Hunter` and `Verification Gap Reviewer` only.
- **Not a defect -- `bmad-custom/**` is not a Protected glob.** `PROTECTED` names `_bmad/custom/**`, the product-side path (AD-9 `:299`); the Factory's own tree is built by the User's agents, never by a Lab, so no Lab guard reads it.

## UAT cases

The verifier writes one case file per line.

- A real Dev Agent run ends with the Story spec at `in-review`, a last commit that changes only the status line and carries both trailers, and one `FACTORY_RESULT status=in-review spec=… head=…` line on screen.
- With the epic context deleted, the run halts `blocked` with `epic context missing`, the spec reads `blocked`, no file is compiled and no hand-off commit exists.
- A fresh worktree whose planning files are all newer than the context still loads it: the run reaches review instead of recompiling.
- The rendered skill inside the Lab session shows only `Edge Case Hunter` and `Verification Gap Reviewer` under its review step.
- The Story spec holds the understanding and the plan under `## Implementation Notes` before the first code change, and that commit carries both trailers.
- The Dev Agent `Write` on `epic-4-context.md` is refused `CF202` with one `guard.alert`, while the write to its own spec succeeds.

## Verification

**Commands:** run from the repo root.
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- files already formatted
- `uv run --no-project --with ruff==0.17.3 ruff check` -- all checks pass
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- 0 failed (baseline 3326 passed)
- `node --test "installer/**/test_*.mjs"` -- 0 fail
- `SCRATCH=$(mktemp -d); mkdir -p "$SCRATCH/_bmad/custom" "$SCRATCH/.claude/skills"; cp -R _bmad/scripts _bmad/config.toml "$SCRATCH/_bmad/"; cp -R .claude/skills/bmad-build-auto "$SCRATCH/.claude/skills/bmad-build-auto"; cp bmad-custom/bmad-build-auto.toml "$SCRATCH/_bmad/custom/"; uv run --no-cache "$SCRATCH/_bmad/scripts/render_skill.py" --project-root "$SCRATCH" --skill "$SCRATCH/.claude/skills/bmad-build-auto"` -- `grep -c '^#### ' <printed step-04-review.md>` answers 2, naming only `Edge Case Hunter` and `Verification Gap Reviewer`, and the printed `workflow.md` holds both facts and the `FACTORY_RESULT` line (measured now: 2 sections, both present)

**Results (2026-11-03):**
- `ruff format --check`: 879 files already formatted.
- `ruff check`: All checks passed.
- `pytest`: 3440 passed, 0 failed (baseline 3326; 114 new tests).
- `node --test`: 36 pass, 0 fail.
- The renderer command: `#### ` count 2, `Edge Case Hunter` and `Verification Gap Reviewer` only;
  `workflow.md` holds `epic context missing`, the `factory-plan.yaml` fact and `FACTORY_RESULT status=`,
  and `test_bmad_build_auto_override.py` runs it in a temporary project.
- Counterfactual, each fix reverted in turn and the suite re-run: the wildcarded quick unit fails the
  cross-unit row, the first-pair `story_id_of` fails the nested row, the raw `worktree` argument fails
  the alias row, the textual `_relative` fails the symlink deny, and the two-literal wording fails the
  flip rule-sentence row.

### UAT

Run `tests/uat/run/2026-11-03-14/` on the VM `factory-lab`: 2 PASS (1 carried from
`tests/uat/run/2026-11-03-13/`), 0 FAIL, 4 BLOCKED; 13 checks ran and 13 passed.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-4.4-01 | BLOCKED | none | Needs one real `bmad-build-auto` run on pinned Claude Code 2.1.308, at the provider's cost; the flip to `in-review` and the second commit happen only in a live build |
| TC-4.4-02 | BLOCKED | none | Same real run: a missing `epic-4-context.md` can only halt a live build with `epic context missing` |
| TC-4.4-03 | BLOCKED | none | Same real run: trust of a stale-looking context shows only when a live build reaches review |
| TC-4.4-04 | PASS | `tests/uat/run/2026-11-03-14/` | Installer exit `0`, installed override byte-identical to `bmad-custom/bmad-build-auto.toml`, one `read and follow` line, exactly two lenses `Edge Case Hunter` and `Verification Gap Reviewer`, `epic context missing` once per section (`2` raw), `FACTORY_RESULT status=` once (13/13) |
| TC-4.4-05 | BLOCKED | none | Same real run: the plan under `## Implementation Notes` and the first code commit's trailers exist only in a live build |
| TC-4.4-06 | PASS | `tests/uat/run/2026-11-03-13/` | Context write denied `PreToolUse deny True` with `CF202`, hook exit `0`, one `guard.alert` `protected-path lab-1-dev True`, own spec write exit `0` with an empty body (9/9); carried because no material file changed after that run |

Run `tests/uat/run/2026-11-03-13/` found one case-count defect and no product defect: `grep -c 'epic
context missing'` on the whole workflow expected `1` and printed `2`, because the persistent fact and the
`on_complete` hand-off both name the blocking condition on purpose; the check was corrected to count each
section and re-proven by TC-4.4-04 above.

To close TC-4.4-01, -02, -03 and -05, the User runs those four cases on the VM with the pinned Claude Code
and the guest LiteLLM key, spending four real `bmad-build-auto` turns; the override and hook behaviour stay
unit- and render-proved until then.

