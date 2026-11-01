---
title: 'Story 3.3 — PO plans a large requirement in the project flow'
type: 'feature'
created: '2026-11-02'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
context:
  - .ai-aftifacts/implementation-artifacts/epic-3-context.md
baseline_commit: 'c1d400a2dc6d1bfa6554f86046212af5e9b44d2e'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `skills/factory-po/SKILL.md` gives the project flow seven lines: it names `epics.md`,
`sprint-status.yaml` and `epic-<N>-context.md`, but no step says how to write them, which heading shape
`sprint_plan.py` parses, how to compile the context, or how a project Story enters `factory-plan.yaml`.
The PO cannot turn a large requirement into Epics without the User directing each file by hand.

**Approach:** Make `### Project flow` the complete procedure: write `epics.md` in the
`bmad-create-epics-and-stories` format, generate `sprint-status.yaml` with the installed script, compile
one `epic-<N>-context.md` per new Epic, then add the `epic-<N>` work unit and its Stories. The section
carries one mixed plan example that the Story 3.1 reader accepts.

## Boundaries & Constraints

**Always:** `epics.md` keeps the `## Epic <N>: <title>` and `### Story <N>.<M>: <title>` headings that
`sprint_plan.py` parses; `sprint-status.yaml` comes from the script, never a hand edit; one compiled
context per new Epic, starting `# Epic <N> Context: <title>`; a project work unit is `epic-<N>` with
`flow: project` and one line of `reason`; a project Story id is `<epic>-<story>`, its seven Factory fields
are set, and its order inside the unit equals the `epics.md` heading order; quick and project units sit in
one `work_units` list in run order; the section stays outside the generated `<!-- commands:start -->`
block and is prose in ASD-STE100.

**Decided** (User, 2026-11-02): the PO writes `epics.md` itself from the installed template, because
`bmad-create-epics-and-stories` halts at every menu and forbids content without user input. The AC names
the format, not a run of the interactive skill. This follows Story 3.2's `stories.yaml` decision.

**Never:** edit `_bmad/`, `.claude/skills/bmad-*` or any BMAD file by hand; hand-edit `sprint-status.yaml`;
write a project Story's spec file (the Dev Agent writes `spec-<epic>-<story>-<slug>.md`); compile context
for an Epic that already has one; promise a hook or a gate that the design does not give; write
`last_updated:` in a `done` commit (Epic 5).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| LARGE_REQUIREMENT | a requirement that needs Epics | the section names the three files, the plan entries and the order rule | N/A |
| HEADING_SHAPE | an `epics.md` with `### Story 4.1` headings | the script writes `4-1-send-an-email-when-a-build-fails` | N/A |
| BAD_HEADING | a Story heading the script cannot parse | the script reports a `warnings` entry; the PO fixes the heading and reruns | N/A |
| MIXED_PLAN | one project unit and one quick unit | the reader returns both, in file order, and resolves the quick spec | N/A |
| EPIC_ORDER | project Stories listed out of heading order | the section's rule forbids it; the example follows the headings | N/A |
| PROJECT_SPEC_ABSENT | a project Story with no spec file | the Story loads with `spec_file=None`; the Dev Agent writes it later | N/A |
| EXISTING_EPIC | an Epic that already has its context | the section says to compile the new Epics only | N/A |

</frozen-after-approval>

## Code Map

- `skills/factory-po/SKILL.md:128-225` — `### Project flow`, the deliverable. Sits after `### Quick flow`
  and before `### The Plan PR`; the generated `<!-- commands:start -->` block is untouched.
- `skills/factory-po/SKILL.md:96-110` — the seven-field table the project section reuses by name.
- `.claude/skills/bmad-create-epics-and-stories/templates/epics-template.md` — the section headings the
  PO copies; the installed skill's steps halt at menus.
- `.claude/skills/bmad-sprint-planning/scripts/sprint_plan.py:44-49,196` — `EPIC_RE` and `STORY_RE`; the
  key is `<epic>-<story>-<slug of the title>`. PEP 723 header supplies `ruamel.yaml`.
- `.claude/skills/bmad-build/compile-epic-context.md:13-46` — the exact context format and its first
  line.
- `runtime/celestia/shared/files/repositories/yaml_plan_repository.py:87-104` — the project spec glob is
  `spec-<epic>-<story>-*.md`, so the section must not write one.
- `runtime/celestia/shared/domain/rules/plan_check.py:12-15` — `epic-<N>` and `<N>-<M>` are the only
  accepted project forms.
- `runtime/celestia/shared/files/repositories/po_skill_section.py` — reads one section of the skill and
  the one plan example in it; both PO-skill test modules use it, so the fence-aware scan lives once.
- `runtime/celestia/shared/files/repositories/test_po_skill_plan_example.py` — the Story 3.2 extractor,
  rescoped to `### Quick flow` because `## Plan` now holds two examples.
- `tests/uat/testcases/TC-3.2-01-po-plans-a-quick-flow-spec.md` — the case style to copy.

## Tasks & Acceptance

**Execution:**
- [x] `skills/factory-po/SKILL.md` — replace the seven-line `### Project flow` with the full procedure:
  the `epics.md` format and heading shape, the sprint script and its arguments, the context compile, the
  plan entries, the order rule, and the project spec rule — the PO needs each step in the skill it loads.
- [x] `runtime/celestia/shared/files/repositories/test_po_skill_project_flow.py` — five tests: every step
  named in the section; the mixed example read through `YamlPlanRepository`; the plan's Epic order equal
  to the section's heading order; the section's own command run on a template-shaped `epics.md`, which
  must warn about the title line and `## Epic List` only; a bad Story heading, which must warn — the
  skill text is the deliverable, so the suite must read it and run it.
- [x] `runtime/celestia/shared/files/repositories/test_po_skill_plan_example.py` — rescope the extractor to
  `### Quick flow` — `## Plan` now holds two `version: 1` examples.
- [x] `tests/uat/testcases/TC-3.3-01-po-plans-a-large-requirement-in-the-project-flow.md` — one case in
  three parts: the section and the mixed example; the renderer check; the sprint script on the heading
  skeleton and the context format.
- [x] `tests/uat/test-plan.md` — add the TC-3.3-01 row.

**Acceptance Criteria:**
- Given the `factory-po` skill, when the PO reads `### Project flow`, then it finds `epics.md` in the
  `bmad-create-epics-and-stories` format, the `sprint_plan.py` command with its five arguments, and the
  compile-context step for `epic-<N>-context.md`.
- Given a project requirement, when the PO adds its plan entries, then the work unit is `epic-<N>` with
  `flow: project` and a `reason`, and every Story carries the seven Factory fields.
- Given one project, when the plan holds a quick and a project unit, then the reader returns both side by
  side in run order.
- Given an Epic's Stories, when the plan lists them, then their order equals the `### Story <N>.<M>`
  heading order in `epics.md`.

## Implementation Notes

- **The section names the format, not a skill run.** `bmad-create-epics-and-stories` step 2 and step 3 say
  "ALWAYS halt and wait for user input after presenting menu" and "NEVER generate content without user
  input", so an unattended PO cannot finish it. The PO copies
  `.claude/skills/bmad-create-epics-and-stories/templates/epics-template.md`, which is what the AC's
  "in `bmad-create-epics-and-stories` format" asks for. `bmad-sprint-planning` is different: its script has
  a deterministic `generate` subcommand, so the section calls the script with every required argument
  (`--epic-file`, `--status-file`, `--stories-dir`, `--project`, `--date`), the failure Story 3.2's review
  found in its own commands.
- **The heading shape is load-bearing.** `sprint_plan.py` builds each key from
  `STORY_RE` (`^#{2,4}\s*Story\s+(\d+)\.(\d+[a-z]?)\s*:?\s*(.*?)\s*#*\s*$`) and `_slug` of the title. The
  section shows a three-line skeleton and says any other shape loses the Story, so the PO does not invent
  `## Story 4.1 — …`.
- **A project Story has no spec file yet.** The reader globs `spec-<epic>-<story>-*.md` in
  `implementation-artifacts` and allows `None`. The section says the Dev Agent writes that file, so the PO
  does not create a second spec or a `stories/` folder for an Epic.
- **The example is proved, not described.** The `version: 1` block in `### Project flow` holds one
  `epic-4` unit and one `spec-password-reset` unit side by side, and its `4-1`, `4-2` Stories follow the
  skeleton's headings. `test_po_skill_project_flow.py` reads that block through `YamlPlanRepository` and
  compares the order with the headings, so a broken example fails the suite.
- **Story 3.2's extractor is rescoped, not rewritten.** It now reads `### Quick flow` instead of `## Plan`,
  because the second example would otherwise break its "one plan example" assertion. Its own assertions
  are unchanged.
- **One Decision Record line, no promise of a command.** AD-6 gives a new Epic's approval to the User, and
  the section says so once (FR-5). The read-back and the merge path are Story 3.5's, so the section does
  not name a command that does not exist yet.

## Spec Change Log

## Review Triage Log

| # | Finding | Severity | Route | Evidence |
| --- | --- | --- | --- | --- |

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` — expected: `826 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` — expected: `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q` —
  expected: `2542 passed`.
- `node --test "installer/**/test_*.mjs"` — expected: `36 pass`, `0 fail`.
- `uv run --no-project tools/render_agent_commands.py --check` — expected: exit `0`, no output.
- `uv run --no-project runtime/celestia/apps/cli_app.py install-check` — not run: the change touches no
  runtime code.

**UAT:** TC-3.3-01 runs on `factory-lab` by the verifier, with `tart-box start` before the run and
`tart-box stop` before the summary.

**Results (2026-11-02):**
- `ruff format --check`: 826 files already formatted.
- `ruff check`: all checks passed.
- `pytest -q`: 2542 passed.
- `node --test "installer/**/test_*.mjs"`: 36 pass, 0 fail.
- `tools/render_agent_commands.py --check`: exit 0, no output.
- TC-3.3-01, all three parts: PASS on `factory-lab`, `tests/uat/run/2026-11-02-04/` (part 1 re-run
  after the step list gained the `## Epic <N>: <title>` assertion; parts 2 and 3 in
  `tests/uat/run/2026-11-02-03/`). Guest and host `skills/factory-po/SKILL.md` sha256
  `331f8a87…6ea8`.
- `tart-box status` after the run: `tart-box: factory-lab is off`.
- Independent review: `bmad-code-review` returned changes requested on one blocker and two majors; all
  fixed before this run. Two verification passes falsified the new tests with a real red assertion each
  time.
