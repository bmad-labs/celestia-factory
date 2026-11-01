---
title: 'Story 3.2 — PO plans a small requirement in the quick flow'
type: 'feature'
created: '2026-11-01'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - .ai-aftifacts/implementation-artifacts/epic-3-context.md
baseline_commit: '80d31305fd30c9a85565e902065ad963f1b2aacd'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `skills/factory-po/SKILL.md` says the PO "turns the Blueprint into the Ticket Tree", but no
section tells it how. The PO has no procedure for the quick flow, so a small requirement cannot become a
`bmad-spec` folder plus a plan entry without the User directing it by hand.

**Approach:** Add one `## Plan` section to the PO skill that names the flow choice, the quick-flow files,
the `factory-plan.yaml` entries that go with them, and the Plan PR that carries them. The Factory enforces
the result through the reader from Story 3.1; the skill carries the procedure.

## Boundaries & Constraints

**Always:** the PO picks the flow per requirement and writes one line of reason; a quick flow writes
`.ai-aftifacts/specs/spec-<slug>/` with `SPEC.md`, `stories.yaml` and `stories/<id>-<slug>.md`; `stories.yaml`
follows the installed `bmad-spec` schema and never holds a `status`; each Story entry in
`factory-plan.yaml` carries `blueprint_refs`, `depends_on`, `touches` and `kind`; the PO opens the branch
and the Plan PR itself, with `kind: plan`; the skill is prose in ASD-STE100, one instruction per sentence.

**Decided** (User, 2026-11-01): `ARCHITECTURE-SPINE.md:301` wins — Ticket Tree files stay unprotected, the
skill states the PO's write rule, and the gap is recorded in `deferred-work.md`.

**Never:** edit `_bmad/`, `.claude/skills/bmad-*` or any BMAD file by hand; hand-edit the generated
`<!-- commands:start -->` block; add rule text that contradicts `bmad-spec`'s own schema; promise hook
enforcement the design does not give (see Open Question 1).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| SMALL_REQUIREMENT | a requirement one `bmad-spec` folder can hold | the skill tells the PO to write `SPEC.md`, `stories.yaml`, the story specs and one `flow: quick` work unit | N/A |
| LARGE_REQUIREMENT | a requirement that needs several Epics | the section points to the project flow (Story 3.3) and does not duplicate it | N/A |
| NO_BLUEPRINT_SECTION | a Story with no Blueprint section to cite | the section forbids the entry: every Story names at least one `blueprint_refs` entry | N/A |
| OVERLAPPING_TOUCHES | two Stories declaring the same glob | the skill orders them one after another and says why | N/A |
| NO_STATUS | the PO writes a `status` into `stories.yaml` | the section forbids it; status lives in the story spec frontmatter | N/A |

</frozen-after-approval>

## Code Map

- `skills/factory-po/SKILL.md` — 111 lines: frontmatter, `# PO Agent`, `## Boot`, `## Ask for help`, `## Write to the User`, `## Record the User's answer`, `## Wiki`, `## Final save`, `## Commit trailers`, `## Commands` with a generated block. The new section goes after `## Boot`.
- `skills/factory-validator/SKILL.md` — 113 lines, the same shape and length band; copy its tone and sentence length.
- `.claude/skills/bmad-spec/SKILL.md:44-51` — the folder layout the skill must ask for: `SPEC.md`, `stories.yaml`, `.memlog.md`, story specs under `stories/`.
- `.claude/skills/bmad-spec/assets/stories-schema.md:18-21` — the schema a section must not contradict: `id`, `title`, `description` required; `spec_checkpoint`, `done_checkpoint`, `invoke_dev_with` optional; unique prefix-free ids; no `status`.
- `runtime/celestia/shared/domain/rules/protected_path.py:15-46` — `PROTECTED` and the PO's `WRITABLE` row; `.ai-aftifacts/specs/**` is writable by the PO but is not Protected, which is the Open Question.
- `runtime/celestia/shared/files/repositories/yaml_plan_repository.py:17` — `QUICK_SPECS` and the spec glob the reader uses; the skill's file names must match it.
- `runtime/celestia/shared/domain/rules/plan_check.py` — the rules the plan must satisfy, so the skill asks for a plan that passes on the first read.
- `tools/render_agent_commands.py` — renders the `## Commands` block from `agent_command_catalog.py`; never hand-edited.
- `tests/uat/testcases/TC-2.12-03-role-skills-writing-rules.md` — the grep style a skill UAT case uses.

## Tasks & Acceptance

**Execution:**
- [x] `skills/factory-po/SKILL.md` — add `## Plan` after `## Boot`: pick the flow and write the reason; for the quick flow, the exact files, the `stories.yaml` fields, the plan entries, the ordering rule, the Plan PR, and the prohibition on editing BMAD files — the PO needs the procedure in the skill it already loads.
- [x] `tests/uat/testcases/TC-3.2-01-po-plans-a-quick-flow-spec.md` — one Given/When/Then case that greps the section for the file names, the flow reason, the `blueprint_refs` rule, the no-`status` rule and the `kind: plan` PR — the skill text is the deliverable, so the case proves the text.
- [x] `tests/uat/test-plan.md` — add the case row and its harness verdict — the plan stays the record of what was tested.
- [x] `runtime/celestia/shared/files/repositories/test_po_skill_plan_example.py` — read the section's plan example and read it through `YamlPlanRepository` — the example is data the reader validates, so the suite must see it.

**Acceptance Criteria:**
- Given the `factory-po` skill loaded, when the PO reads it, then it finds the quick-flow files, the `stories.yaml` field rules, and the `factory-plan.yaml` entries it must write.
- Given a quick-flow Story, when the PO writes its plan entry, then the entry carries `blueprint_refs`, `depends_on`, `touches` and `kind`, and passes `PlanRepository` on the first read.
- Given the PO's plan PR, then the skill says to open it with `kind: plan`, and says the Protected Files hook is the only write gate.
- Given the skill text, then no sentence asks the PO to edit a BMAD file or to put a status in `stories.yaml`.

## Implementation Notes

- **The section sits after `## Boot`, before `## Ask for help`.** It stays outside the generated
  `<!-- commands:start -->` block, so `tools/render_agent_commands.py --check` still passes.
- **The PO writes `stories.yaml` itself.** `bmad-spec` runs its Story Breakdown only in a conversation
  ("Headless runs never do this"), so an unattended PO cannot get that file from the skill. The section
  says to run `bmad-spec` for `SPEC.md` and `.memlog.md`, and to write `stories.yaml` and the story specs
  from the schema's own field rules.
- **A new story spec starts at `status: 'draft'`.** `_bmad` routing sends `draft` to step-02 plan and
  `ready-for-dev`/`in-progress` straight to step-03 implement; a PO-written spec has no plan yet, so
  `draft` keeps the Dev Agent's planning step.
- **The plan example is proved, not described.** The YAML block in the section is a plan the Story 3.1
  reader accepts: one `flow: quick` unit and one Story whose `stories/<id>-<slug>.md` spec the reader
  resolves. TC-3.2-01 extracts that block and reads it through `YamlPlanRepository`, and
  `test_po_skill_plan_example.py` does the same in the suite, so a broken example fails a test.
- **A Story id drops the unit's `spec-` prefix.** The unit is `spec-password-reset` and its Story is
  `password-reset.1`, because `_common.schema.json` gives a quick Story id the form `<spec-slug>.<id>` and
  the reader splits on the first dot.
- **The section names only the guards that run.** AD-9 keeps Ticket Tree files out of `PROTECTED`
  (`ARCHITECTURE-SPINE.md:301`), so `may_write` lets every Role write them. The section therefore names
  the Plan PR paths, says the Protected Files write hook is the only guard today, says holdout files are
  write-only for the PO, and says the merge-time path check arrives with Story 3.5. The gap is in
  `deferred-work.md`.

## Spec Change Log

## Review Triage Log

| # | Finding | Severity | Route | Evidence |
| --- | --- | --- | --- | --- |
| 1 | The id rule contradicted the example: `<spec-slug>.<id>` read as `spec-password-reset.1`, the example wrote `password-reset.1` | medium | patch | `_common.schema.json` gives a quick Story id as `<spec-slug>.<id>` and the reader splits on the first dot, so `spec-password-reset.1` cannot be a unit id plus a Story id. The section now says the folder slug minus `spec-`. |
| 2 | Two guards were promised that do not run: the merge-time path check and a `CF203` holdout read refusal | high | patch | `HOLDOUT_READ_DENIED` is raised nowhere in `runtime/`; the Plan-PR path check is Story 3.5's. The section now names the one guard that runs and says when the other arrives. |
| 3 | The quick-flow steps were too thin to follow | medium | patch | The section gained the `stories.yaml` snippet, one clause per optional field, the spec template path, the Story-entry field table, the `version`/`flow` values, the anchor and hash rules, the slug rule, the one-spec-file rule, the repo-relative `touches` rule, and the append rule. |
| 4 | The commands named no arguments, so both calls would be `CF101` | high | patch | `agent.push` requires `request_id` and `branch`; `agent.pr.open` requires `request_id`, `kind`, `branch`, `title`, `summary` and `body`. The section now lists them. |
| 5 | `run-cases.sh` wrote `tee` evidence before `evidence/` existed, extracted every `yaml` fence, and was not executable | medium | patch | The script now makes the folder first, bounds `awk` to `## Plan` and selects the `version: 1` block, and is mode 755. |
| 6 | `env.sh` needed `RUN_DIR` set by the caller and had no git-aware `PROJECT_ROOT` | low | patch | `RUN_DIR` now defaults to the script's folder, and `PROJECT_ROOT` asks `git -C` before falling back four levels up. |
| 7 | The PASS could not be traced to the text it ran against | high | patch | `summary.md` now records the repo commit and the `SKILL.md` sha256, the guest records the same sha256 in `tc-3201-preconditions.txt`, and the run was made again on 2026-11-02 against the fixed text. |
| 8 | The case assumed `$RUN_DIR/evidence`, left the `uv` pins open, and read `tee`'s exit status | medium | patch | The block now runs `mkdir -p`, pins `pyyaml==6.0.2` with `jsonschema==4.26.0`, sets `set -o pipefail`, and asserts each `grep` count and both exit codes. |
| 9 | The plan example was proved by hand only | medium | patch | `test_po_skill_plan_example.py` reads the section's `version: 1` block through `YamlPlanRepository`, so a broken example fails the suite. |
| 10 | The deferred entry cited `protected_path.py:15-26` where the Code Map cites `:15-46` | low | patch | `:15-46` covers `PROTECTED` and the whole `WRITABLE` table; the entry now cites it. |

## Verification

**Result:** PASS (2026-11-02). UAT: `TC-3.2-01` PASS on `factory-lab`, `tests/uat/run/2026-11-01-21/`.

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check && uv run --no-project --with ruff==0.17.3 ruff check` — expected: no diff, no finding.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q` — expected: the suite still passes, including the new plan-example test.
- `node --test "installer/**/test_*.mjs"` — expected: 36 pass, 0 fail.
- `grep -n "bmad-spec\|factory-plan.yaml\|stories.yaml\|kind: plan" skills/factory-po/SKILL.md` — expected: the new section names each.

**Results (2026-11-02):**
- `ruff format --check`: no diff.
- `ruff check`: all checks passed.
- `pytest -q runtime/celestia/shared/files/repositories/test_po_skill_plan_example.py`: 1 passed.
- The `grep` prints the four names on lines 36-151 of `skills/factory-po/SKILL.md`.
- `tools/render_agent_commands.py --check` exits 0 with no output.
- TC-3.2-01 on `factory-lab`: `no-status=ok`, `refs=ok`, `touches=ok`, `plan-read=ok`, `render=ok`,
  `reader_rc=0`, `render_rc=0`. The reader prints `unit=spec-password-reset flow=quick` and
  `story=password-reset.1 unit=spec-password-reset kind=feature spec=1-reset-by-email-link.md`, and
  `SKILL.md` sha256 `821b8978…a3ab2ef` is the file that ran.

**Whole-tree run (leader, 2026-11-02):** `ruff format --check` 824 files, `ruff check` clean, `pytest -q`
2535 passed, installer 36 pass, `tart-box status` shows the VM off.
