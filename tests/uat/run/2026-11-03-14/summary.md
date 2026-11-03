# Story 4.4 UAT run 2026-11-03-14

The corrected TC-4.4-04 case on the Tart VM `factory-lab`, plus a re-check that TC-4.4-06 still stands
from run `2026-11-03-13`. Only `PROJECT_ROOT` and `RUN_DIR` were substituted. A real Claude Code turn
was never started. No GitHub, keychain, product repo or User tmux server was touched.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab`, `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `f998607acac4eddd8cc4f424fc47eefe2708a897` (`merge: Story 4.3, dispatch a fresh Dev Agent per Story`), on `feat/4-4-bmad-build-auto-in-review`, 22 modified or untracked paths in the working tree |
| Sync point | the host working tree. `rsync -rcn --delete` host → guest (excluding `.git`, `_input`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, `.factory-runtime`) reported no content difference, only the known skipped symlinks (`.venv/bin/python*`, `.claude/skills/exa-search`, `tests/uat/run/2026-11-01-02/home`) |
| Guest toolchain | `node v26.10.0`, `npm 11.19.1`, `uv 0.12.22`, `python3.14.8`, `tmux 3.7c`, `git 2.39.5`, `gh 2.103.3`, Claude Code `2.1.308` |
| Run folder | guest `/tmp/cfuat-run/2026-11-03-14` → host `tests/uat/run/2026-11-03-14/evidence` (8 files) |
| VM at the end | running, as told. Nothing from this run is left live: `$RUN_DIR/product` is removed, `tmux -L celestia` reports `no server running`, and no `runner_app.py --home /tmp/cfuat-*` process runs |

## Result

| Case | Result | The one observation that decided it | Evidence files |
| --- | --- | --- | --- |
| TC-4.4-01 | BLOCKED | Needs one real `bmad-build-auto` run on the pinned Claude Code 2.1.308, at the provider's cost. No agent may spend that turn; the User runs this case | — |
| TC-4.4-02 | BLOCKED | Same real run: a missing `epic-4-context.md` can only halt a live build | — |
| TC-4.4-03 | BLOCKED | Same real run: trust of a stale-looking context shows only in a live build | — |
| TC-4.4-04 | PASS | Installer exit `0`, installed override byte-identical to `bmad-custom/bmad-build-auto.toml`, one `read and follow` line, exactly two lenses `Edge Case Hunter` and `Verification Gap Reviewer`, no blanked lens, `epic context missing` once in the persistent facts and once in the completion step (`2` raw), second fact and `FACTORY_RESULT status=` once (13/13 checks) | `evidence/tc-4404-checks.txt`, `tc-4404-install.txt`, `tc-4404-render.txt`, `tc-4404-lenses.txt`, `tc-4404-workflow.md`, `tc-4404-fact-section.txt`, `tc-4404-complete-section.txt`, `tc-4404-override.txt` |
| TC-4.4-05 | BLOCKED | Same real run: the plan in the spec and the first code commit's trailers exist only in a live build | — |
| TC-4.4-06 | PASS (carried) | Carried from run `tests/uat/run/2026-11-03-13/` (9/9): context write denied `PreToolUse deny True` with `CF202`, hook exit `0`, one `guard.alert` `protected-path lab-1-dev True`, `epic-4-context.md` kept its committed line, own spec write exit `0` with an empty JSON body | `tests/uat/run/2026-11-03-13/evidence/tc-4406-*` |

Counts: 2 PASS (one carried), 4 BLOCKED. 13 checks ran in this run, 13 PASS.

## TC-4.4-06 re-check

No re-run. Only two files changed on the host after run `2026-11-03-13` wrote its summary
(`tests/uat/test-plan.md` and `tests/uat/testcases/TC-4.4-04-only-two-review-lenses-render.md`). A
`find . -newer tests/uat/run/2026-11-03-13/summary.md` over the repo, excluding `.git`, `_input` and
`tests/uat/run`, printed those two paths and nothing else. The material of TC-4.4-06 —
`runtime/celestia/shared/domain/rules/protected_path.py`, `story_worktree.py`, the `guarding` module,
the hook transports, `tests/uat/harness/story-3-7/`, the installer and `bmad-custom/` — is unchanged,
and the host SHA is the same `f998607a`. The carried PASS stands.

## Failures

None. The check that failed in run `2026-11-03-13` (`grep -c 'epic context missing'` on the whole
workflow, expected `1`, printed `2`) now reads each section on its own and the raw count expects `2`.
Both matching lines are correct: `evidence/tc-4404-workflow.md:94` is the persistent fact and
`evidence/tc-4404-workflow.md:49` is the `on_complete` hand-off that names the same blocking condition.
