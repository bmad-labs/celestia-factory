# UAT run 2026-11-02-01 — Story 3.3

**Cases**: TC-3.3-01 (both parts, the indexed case) and TC-3.3-02 (same case file, not in the plan index)
**Verdict**: TC-3.3-01 PASS; TC-3.3-02 PASS (extra evidence, not an indexed case)
**Environment**: Tart VM `factory-lab` (guest `Manageds-Virtual-Machine.local`), checkout synced to
`/Users/admin/celestia-factory` with `rsync`, so the guest has no `.git`.

## What the PASS was run against

| Fact | Value |
| --- | --- |
| Repo commit of the host checkout | `c1d400a2dc6d1bfa6554f86046212af5e9b44d2e` (the Story 3.3 work is uncommitted on top of it) |
| `skills/factory-po/SKILL.md` sha256 | `05ca28a18015436eb8aeb3cc5c3aa50f6c3910d99c99f37c78427ab88f1e0835` |
| Where the sha256 is recorded | `evidence/tc-3301-preconditions.txt` (guest, at run time) |
| Case file | `tests/uat/testcases/TC-3.3-01-po-plans-a-large-requirement-in-the-project-flow.md` |
| Script that ran | `tests/uat/run/2026-11-02-01/run-cases.sh` (mode 755) |
| Guest toolchain | `uv 0.12.22`, `node v26.10.0`, `Darwin 24.6.0` |

The guest `SKILL.md` sha256 equals the host sha256 read before the run, so the text this PASS covers is
the text in the checkout.

**Not used**: runner, GitHub, keychain, Claude Code turns. The cases need only the skill file, the
installed BMAD script and the Story 3.1 reader.

## Preconditions

| Check | Command | Observed |
| --- | --- | --- |
| The section exists once | `grep -c '^### Project flow$' "$PROJECT_ROOT/skills/factory-po/SKILL.md"` | `project_section_count=1` |
| `env.sh` sets both paths | `test -f "$RUN_DIR/env.sh"` | `PROJECT_ROOT=/Users/admin/celestia-factory`, `RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-01` |
| `uv` and `node` on `PATH` | `uv --version`, `node --version` | `uv 0.12.22`, `v26.10.0` |

## Result per Then line — TC-3.3-01, first part

| Then line | Verdict | Evidence |
| --- | --- | --- |
| Every step line prints `ok` | PASS | `evidence/tc-3301-steps.txt` — 17 lines, all `=ok` |
| One `flow=project` unit and one `flow=quick` unit side by side, in that order | PASS | `evidence/tc-3301-plan-read.txt` — `flows=ok` |
| The reader exits `0` and lists `4-1`, `4-2`, `password-reset.1`, and finds the quick spec | PASS | `evidence/tc-3301-plan-read.txt` — `exit=0`, `quick-spec=ok` |
| The `epic-4` Stories follow the section's headings; `flows=ok`, `epic-order=ok`, `quick-spec=ok` print | PASS | `evidence/tc-3301-plan-read.txt` |

Observed output of the reader, verbatim:

```
unit=epic-4 flow=project reason=Notifications touch the whole app and need several Stories with one design.
unit=spec-password-reset flow=quick reason=One small, self-contained requirement.
story=4-1 unit=epic-4 kind=feature spec=none
story=4-2 unit=epic-4 kind=feature spec=none
story=password-reset.1 unit=spec-password-reset kind=feature spec=1-reset-by-email-link.md
bmad-order=['4-1', '4-2']
flows=ok
epic-order=ok
quick-spec=ok
exit=0
steps=ok
plan-read=ok
```

`spec=none` on both project Stories is the rule the section states: the Dev Agent writes
`spec-<epic>-<story>-<slug>.md` later. The plan the case extracted is `evidence/tc-3301-extracted-plan.yaml`.

## Result per Then line — TC-3.3-01, second part

| Then line | Verdict | Evidence |
| --- | --- | --- |
| The renderer exits `0` and prints nothing | PASS | `evidence/tc-3301-render.txt` holds only `exit=0` |

## Result per Then line — TC-3.3-02 (extra)

| Then line | Verdict | Evidence |
| --- | --- | --- |
| The script exits `0`, and its report has `"warnings": []` | PASS | `evidence/tc-3302-sprint-report.json` — `"warnings": []`, `"epics": 1`, `"stories": 2` |
| `sprint-status.yaml` holds `4-1-send-an-email-when-a-build-fails` and `4-2-send-a-daily-digest` | PASS | `evidence/tc-3302-keys.txt` — both `=ok`; full file in `evidence/tc-3302-sprint-status.yaml` |
| The compile-context file carries `# Epic {N} Context: {Epic Title}`, and the section says the output's first line | PASS | `evidence/tc-3302-context-format.txt` = `1`, `evidence/tc-3302-context-rule.txt` = `1` |

The skeleton the case extracted from the section is `evidence/tc-3302-epics.md`:

```markdown
## Epic 4: Notifications

### Story 4.1: Send an email when a build fails

### Story 4.2: Send a daily digest
```

## Cleanup

The case's cleanup ran: `spec-tree=removed`, `epics=removed`. The run folder holds only `env.sh`,
`run-cases.sh`, `evidence/` and this file. Nothing else on the guest was changed, and the VM was
stopped with `tart-box stop`.

## Files

| File | Content |
| --- | --- |
| `env.sh` | `RUN_DIR` defaults to this folder; `PROJECT_ROOT` from `git` when it can answer, else four levels up; Homebrew on `PATH` |
| `run-cases.sh` | The case's bash blocks, mode 755; makes `evidence/`, captures both exit codes, runs the cleanup |
| `evidence/tc-3301-preconditions.txt` | Host, kernel, both paths, section count, `SKILL.md` sha256, tool versions |
| `evidence/tc-3301-steps.txt` | The 17 step lines, each `=ok` |
| `evidence/tc-3301-extracted-plan.yaml` | The plan the case extracted from the section |
| `evidence/tc-3301-plan-read.txt` | Reader output and `exit=0` |
| `evidence/tc-3301-console.txt` | The whole first-part block, including `steps=ok` and `plan-read=ok` |
| `evidence/tc-3301-render.txt` | `exit=0`, nothing else |
| `evidence/tc-3302-sprint-report.json` | The script's JSON report |
| `evidence/tc-3302-sprint-status.yaml` | The generated status file |
| `evidence/tc-3302-keys.txt` | Both Story keys `=ok` |
| `evidence/tc-3302-context-format.txt` | `1` |
| `evidence/tc-3302-context-rule.txt` | `1` |
| `evidence/tc-3302-console.txt` | The whole TC-3.3-02 block |
