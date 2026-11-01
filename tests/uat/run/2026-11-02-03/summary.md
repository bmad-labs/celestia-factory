# UAT run 2026-11-02-03 — TC-3.3-01

Story 3.3: PO plans a large requirement in the project flow.
Guest: `factory-lab`, `192.168.64.50`, account `admin`, checkout `/Users/admin/celestia-factory`.
Run folder in the guest: `/Users/admin/celestia-factory/tests/uat/run/2026-11-02-03`.

This run supersedes `2026-11-02-02`, because `skills/factory-po/SKILL.md` and the case changed after it.

## Result

| Part | Case | Verdict |
| --- | --- | --- |
| 1 | The section names every project-flow step, and the mixed example reads | PASS |
| 2 | The generated command block stays the renderer's | PASS |
| 3 | The `epics.md` skeleton generates sprint keys, and the context file keeps its first line | PASS |

No part is BLOCKED. No part failed.

## Harness

- Control: the agent drives the guest over SSH (`bash`, `uv`, `node`). The product here is a skill file
  and a script, so the shell is the real control surface.
- Observation: the agent reads the script's JSON report, the generated `sprint-status.yaml`, the reader's
  stdout and the renderer's exit code. None of these is the skill's own claim.
- Guest text is byte-identical to the host: see the hash table below.

## Hash parity, host vs guest

| File | Host sha256 | Guest sha256 |
| --- | --- | --- |
| `skills/factory-po/SKILL.md` | `331f8a87aea3296217d75cdd426142f50d668406aa43ca33765629200d0e6ea8` | `331f8a87aea3296217d75cdd426142f50d668406aa43ca33765629200d0e6ea8` |
| `.claude/skills/bmad-sprint-planning/scripts/sprint_plan.py` | `c4e4daf4200f233501a069a43db56d097c5d4e71f74cd29f132f88b83c2fc95f` | `c4e4daf4200f233501a069a43db56d097c5d4e71f74cd29f132f88b83c2fc95f` |

## Setup commands

```bash
~/bin/tart-box start
rsync -a --delete --exclude .git --exclude _input --exclude __pycache__ \
  --exclude .pytest_cache --exclude .ruff_cache --exclude .factory-runtime \
  -e "ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts" \
  /Users/tannt/Work/GIT/Personal/Sources/celestia-factory/ \
  admin@192.168.64.50:/Users/admin/celestia-factory/
```

The `-e` ssh wrapper is required: the section 15 command without it fails with
`Received disconnect ... Too many authentication failures`, because the host ssh-agent offers too many
keys. The destination and the exclude list are the section 15 values.

`$RUN_DIR` must be exported before a block runs, because each block's first line is
`. "$RUN_DIR/env.sh"`. `$RUN_DIR/env.sh` then sets `PROJECT_ROOT` and `RUN_DIR` and puts
`/opt/homebrew/bin` on `PATH`; a non-interactive SSH login has no `uv` without it.

```bash
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-03
bash "$RUN_DIR/part1.sh"
```

`part1.sh`, `part2.sh` and `part3.sh` are the case's three bash blocks, extracted verbatim. `cleanup.sh`
is its Cleanup block.

## Part 1 — PASS

Observed, `evidence/transcript-part1.txt`: 17 of 17 step lines print `ok`, then the reader's output.

```
.ai-aftifacts/planning-artifacts/epics.md=ok
bmad-create-epics-and-stories=ok
.claude/skills/bmad-create-epics-and-stories/templates/epics-template.md=ok
### Story <N>.<M>: <title>=ok
.claude/skills/bmad-sprint-planning/scripts/sprint_plan.py generate=ok
--epic-file=ok
--status-file=ok
--stories-dir=ok
--project=ok
--date=ok
.ai-aftifacts/implementation-artifacts/sprint-status.yaml=ok
.claude/skills/bmad-build/compile-epic-context.md=ok
.ai-aftifacts/implementation-artifacts/epic-<N>-context.md=ok
flow: project=ok
spec-<epic>-<story>-<slug>.md=ok
A Lab never compiles epic context=ok
in the order its `### Story <N>.<M>` heading has in `epics.md`=ok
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

The block exits `0`. The reader returns the project unit then the quick unit, resolves
`password-reset.1` to `1-reset-by-email-link.md`, and `epic-order=ok` shows the plan order equals the
section's `### Story 4.M` heading order.

## Part 2 — PASS

Command: `uv run --no-project tools/render_agent_commands.py --check`.
Observed, `evidence/tc-3301-render.txt`:

```
exit=0
```

No other output, so the generated block is still the renderer's.

## Part 3 — PASS

Observed, `evidence/transcript-part3.txt`, `evidence/tc-3301-sprint-report.json`:

```
{"ok": true, "action": "generate", "epics": 1, "stories": 2, "warnings": [],
 "new_entries": ["epic-4", "4-1-send-an-email-when-a-build-fails",
                 "4-2-send-a-daily-digest", "epic-4-retrospective"],
 "dropped_orphans": [], "in_sync": false}
4-1-send-an-email-when-a-build-fails:=ok
4-2-send-a-daily-digest:=ok
1
1
sprint=ok
warnings=ok
```

- `"warnings": []`: the skeleton's headings parse, so the script has nothing to warn about.
- Both Story keys exist in `sprint-status.yaml`, so the keys come from BMAD's own headings.
- The two `1` lines: the compile-context file carries `# Epic {N} Context: {Epic Title}` once, and the
  section states the first line once.

## Defects this run was asked to re-cover

### Warning count has a test, and the test can fail

`runtime/celestia/shared/files/repositories/test_po_skill_project_flow.py:176`
`test_should_report_the_stated_warning_count_when_the_section_command_runs_on_the_template` reads the
count word from the skill and compares it with `len(report["warnings"])`.

Mutation `two` → `three` at `skills/factory-po/SKILL.md:167`, behaviour unchanged:

```
>       assert len(report["warnings"]) == stated
E       AssertionError: assert 2 == 3
```

Restored byte-for-byte: sha256 before and after `331f8a87aea3296217d75cdd426142f50d668406aa43ca33765629200d0e6ea8`.

Vacuity check — the guard fails, it does not skip, when the sentence is absent or renamed:

| Mutation | Result |
| --- | --- |
| sentence deleted | `AssertionError: ### Project flow needs the sentence '<count> `warnings` are expected'` |
| `are expected and ignored` → `may appear and are ignored` | same assertion, same message |

### The case's `steps=` check fails closed

`tests/uat/testcases/TC-3.3-01-po-plans-a-large-requirement-in-the-project-flow.md:107` now reads:

```bash
if [ -s "$EVID/tc-3301-steps.txt" ] && ! grep -q "=FAIL" "$EVID/tc-3301-steps.txt"; then
  echo "steps=ok"
else
  echo "steps=FAIL"
fi
```

Run as written, on the host and in the guest:

| Input | Output |
| --- | --- |
| no evidence file | `steps=FAIL` |
| empty evidence file | `steps=FAIL` |
| file holding `a=ok` / `b=FAIL` | `steps=FAIL` |
| control: file holding `a=ok` / `b=ok` | `steps=ok` |

The control proves the check is not stuck on `FAIL`. The defect from run `2026-11-02-02` is closed.

### The empty template is described

`skills/factory-po/SKILL.md:169` states that an untouched template has no Epic and no Story, so the
script writes no report and exits `1` with `{"ok": false, "error": "no epics or stories parsed …"}`.
Part 3 ran on a file with one Epic and two Stories, which is the case's input, so the sentence is read,
not run.

## Finding not fixed by this pass

- `tests/uat/testcases/TC-3.3-01-po-plans-a-large-requirement-in-the-project-flow.md:114` — the Then
  line claims the step lines prove "the two heading shapes", but the `for step in` list at `:35-48`
  greps only `### Story <N>.<M>: <title>`. `## Epic <N>: <title>` is absent from the list, though the
  unit test's `STEPS` at `test_po_skill_project_flow.py:26` does check it. Low severity: the automated
  test covers the gap, so the case under-asserts rather than passing on missing text.

## Cleanup

Guest: `bash "$RUN_DIR/cleanup.sh"` ran (`cleanup_rc=0`); `spec-tree` and `epics` are gone and the run
folder holds `env.sh`, `part1.sh`, `part2.sh`, `part3.sh`, `cleanup.sh` and `evidence/`. Evidence was
copied to the host before cleanup. No threshold, profile or config value was changed, so nothing needed
restoring.

## Secrets

No key, token or PEM was copied into the guest and none was printed. The run used no GitHub, keychain or
Claude call.
