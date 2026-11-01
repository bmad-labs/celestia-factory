# UAT re-run 2026-11-02-04 — TC-3.3-01 part 1

Story 3.3: PO plans a large requirement in the project flow.
Guest: `factory-lab`, `192.168.64.50`, account `admin`, checkout `/Users/admin/celestia-factory`.
Guest run folder: `/Users/admin/celestia-factory/tests/uat/run/2026-11-02-04`.

## Why this run exists

`tests/uat/testcases/TC-3.3-01-po-plans-a-large-requirement-in-the-project-flow.md` gained one line in
its step list, `"## Epic <N>: <title>"` at `:39`. Its `Then` at `:115` claimed the step lines prove
"the two heading shapes", but the loop grepped one shape only. The case text changed, so part 1 was
run again. Parts 2 and 3 are untouched by the change and keep their `2026-11-02-03` verdict.

## Result

| Part | Case | Verdict |
| --- | --- | --- |
| 1 | The section names every project-flow step, and the mixed example reads | PASS |

No `=FAIL` line. `steps=ok`, `plan-read=ok`, reader `exit=0`, block `part1_rc=0`.

## Harness

- Control: the agent drives the guest over SSH (`bash`, `uv`, `node`). The product is a skill file and
  a script, so the shell is the real control surface.
- Observation: the step evidence file, the reader's stdout, and the block's exit code. None of these is
  the skill's own claim.

## Setup commands

```bash
~/bin/tart-box start
rsync -a --delete \
  --exclude .git --exclude _input --exclude __pycache__ \
  --exclude .pytest_cache --exclude .ruff_cache --exclude .factory-runtime \
  -e "ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts" \
  /Users/tannt/Work/GIT/Personal/Sources/celestia-factory/ \
  admin@192.168.64.50:/Users/admin/celestia-factory/
```

The `-e` ssh wrapper is required. The section 15 command without it fails with `Too many authentication
failures`, because the host ssh-agent offers too many keys. Destination and exclude list are the
section 15 values.

Run command:

```bash
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-04
bash "$RUN_DIR/part1.sh"; echo "part1_rc=$?"
```

`part1.sh` is the case's first bash block, extracted verbatim from `:31`–`:113`. `env.sh` sets
`PROJECT_ROOT`, `RUN_DIR` and puts `/opt/homebrew/bin` on `PATH`; a non-interactive SSH login has no
`uv` without it.

Preconditions observed in the guest: `uv 0.12.22`, `node v26.10.0`,
`grep -c '^### Project flow$'` prints `1`, `test -f "$RUN_DIR/env.sh"` prints `ok`.

## Part 1 — PASS

18 of 18 step lines print `ok`. Evidence: `evidence/tc-3301-steps.txt`, `evidence/transcript-part1.txt`.

```
.ai-aftifacts/planning-artifacts/epics.md=ok
bmad-create-epics-and-stories=ok
.claude/skills/bmad-create-epics-and-stories/templates/epics-template.md=ok
## Epic <N>: <title>=ok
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
```

The new line `## Epic <N>: <title>=ok` is the one this run was asked to establish.

Reader output, `evidence/tc-3301-plan-read.txt`:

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
```

Block totals:

```
steps=ok
plan-read=ok
part1_rc=0
```

So the two heading shapes are both asserted, the mixed plan reads on the first try, and the `epic-4`
Story order equals the section's `### Story 4.M` heading order.

## Hash parity, host vs guest

| File | Host sha256 | Guest sha256 |
| --- | --- | --- |
| `skills/factory-po/SKILL.md` | `331f8a87aea3296217d75cdd426142f50d668406aa43ca33765629200d0e6ea8` | `331f8a87aea3296217d75cdd426142f50d668406aa43ca33765629200d0e6ea8` |

Match. The guest ran the same bytes the host holds.

## Cleanup

The case's Cleanup block ran in the guest: `rm -rf "$RUN_DIR/spec-tree" "$RUN_DIR/epics"`,
`cleanup_rc=0`. The guest run folder keeps `env.sh`, `part1.sh` and `evidence/`. Evidence was copied to
the host before cleanup. No threshold, profile or config value was changed. No secret was copied into
the guest and none was printed.

## Teardown

`~/bin/tart-box stop` ran; `~/bin/tart-box status` reports `tart-box: factory-lab is off`.
