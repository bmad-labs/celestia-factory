# UAT run 2026-11-02-02 — TC-3.3-01

Story 3.3: PO plans a large requirement in the project flow.
Guest: `factory-lab`, `192.168.64.50`, account `admin`, checkout `/Users/admin/celestia-factory`.
Run folder in the guest: `/Users/admin/celestia-factory/tests/uat/run/2026-11-02-02`.

## Result

| Part | Case | Verdict |
| --- | --- | --- |
| 1 | The section names every project-flow step, and the mixed example reads | PASS |
| 2 | The generated command block stays the renderer's | PASS |
| 3 | The `epics.md` skeleton generates sprint keys, and the context file keeps its first line | PASS |

No part is BLOCKED. No part failed.

## Harness

- Control: the agent drives the checkout over SSH in the guest (`bash`, `uv`, `node` on the login PATH).
  The product here is a skill file and a script, so the shell is the real control surface.
- Observation: the agent reads the script's JSON report, the generated `sprint-status.yaml`, the reader's
  stdout and the renderer's exit code. None of these is the skill's own claim.
- Host and guest text is byte-identical: see the hash table below.

## Hash parity, host vs guest

| File | Host sha256 | Guest sha256 |
| --- | --- | --- |
| `skills/factory-po/SKILL.md` | `cfd5a48d0159c855aee5162f7d21da4d88101acce2688cb840edf7702719adca` | `cfd5a48d0159c855aee5162f7d21da4d88101acce2688cb840edf7702719adca` |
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

`$RUN_DIR/env.sh` sets `PROJECT_ROOT` and `RUN_DIR`. `$RUN_DIR` must be exported before the case runs,
because the first line of each block is `. "$RUN_DIR/env.sh"`.

```bash
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-02
export PATH=/opt/homebrew/bin:$PATH
bash part1.sh
```

`part1.sh`, `part2.sh` and `part3.sh` are the case's three bash blocks, copied verbatim from
`tests/uat/testcases/TC-3.3-01-po-plans-a-large-requirement-in-the-project-flow.md`.

## Part 1 — PASS

Observed, `evidence/transcript-part1.txt`:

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

Exit code of the whole block: `0`. The reader exits `0`, returns the project unit then the quick unit,
resolves `password-reset.1` to `1-reset-by-email-link.md`, and `epic-order=ok` shows the plan order equals
the section's `### Story 4.M` heading order.

## Part 2 — PASS

Command: `uv run --no-project tools/render_agent_commands.py --check`.
Observed, `evidence/tc-3301-render.txt`:

```
exit=0
```

No other output, so the renderer reports the generated block is still its own.

## Part 3 — PASS

Observed, `evidence/transcript-part3.txt` and the files it wrote:

```
{"ok": true, ..., "epics": 1, "stories": 2, "warnings": [], ...,
 "dropped_orphans": [], "in_sync": true}
4-1-send-an-email-when-a-build-fails:=ok
4-2-send-a-daily-digest:=ok
1
1
sprint=ok
warnings=ok
```

- `"warnings": []`: the skeleton's headings parse, so the script has nothing to warn about.
- Both Story keys exist in `sprint-status.yaml`, so the keys come from BMAD's own headings.
- `1` and `1`: the compile-context file carries `# Epic {N} Context: {Epic Title}` once, and the section
  says the output's first line is `# Epic <N> Context: <title>` once.
- `sprint=ok` and `warnings=ok`.

## Case weakness found while running

`tests/uat/testcases/TC-3.3-01-po-plans-a-large-requirement-in-the-project-flow.md:107`
`grep -q "=FAIL" "$EVID/tc-3301-steps.txt" && echo "steps=FAIL" || echo "steps=ok"` prints `steps=ok`
when the steps file does not exist, because `grep` exits `2` on a missing file. The `cat` above it does
print the error, so a reader still sees the failure. Reported, not fixed.

## Cleanup

Guest: `rm -rf "$RUN_DIR/spec-tree" "$RUN_DIR/epics"` ran; the run folder now holds `env.sh`, `part1.sh`,
`part2.sh`, `part3.sh` and `evidence/`. Evidence was copied to the host before cleanup. No threshold,
profile or config value was changed, so nothing needed restoring.

## Secrets

No key, token or PEM was copied into the guest and none was printed. The run used no GitHub, keychain or
Claude call.
