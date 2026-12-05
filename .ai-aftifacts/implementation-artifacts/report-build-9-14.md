# Build report — Story 9.14

Story: 9.14 Guards judge the command, not its text (`epics.md:2522-2540`; CAP-14 `SPEC.md:175-181`;
AD-9, AD-10, D12). Plan: `plan-9-14.md`. Branch `feat/9-14-guards-judge-command`, from `main` at
`19186d1e`.

## Commit

One commit on this branch: `d17172bf`; `git log --oneline main..HEAD` is the evidence.

## Files

- `runtime/celestia/shared/domain/rules/gh_write_command.py` — `GhCommand` (`write`, `read`,
  `unparseable`) and `gh_command`; heredoc bodies are dropped before `shlex`; the `run` read group;
  one follow of `sh -c`/`bash -c`; `is_gh_write` deleted.
- `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py` — branches on the verdict:
  `write` → `CF204` plus alert, `unparseable` → `CF209` with no alert; `_check_write` answers `CF210`
  before the Protected row.
- `runtime/celestia/shared/domain/rules/protected_path.py` — `inside_worktree`.
- `runtime/celestia/utils/error_codes.py` — `OUTSIDE_WORKTREE` (`CF210`), the design's sentence.
- Tests: `test_gh_write_command.py` (rewritten for the tri-state), `test_protected_path.py`,
  `test_check_tool_use_usecase.py`.
- `spec-9-14-guards-judge-the-command.md`, `TC-9.14-01-guards-judge-the-command.md`, one
  `test-plan.md` row.

## Gates

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1128 files already formatted |
| 2 `ruff check` | All checks passed! |
| 3 `pytest` | **6438 passed, 0 failed** (7 min 23 s) |
| 4 `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## Blockers

None. UAT `TC-9.14-01` is `NOT RUN` (drivable, unscheduled); no VM and no `tests/uat/run/` folder was
used. A second nested shell (`bash -lc "bash -c '… gh …'"`) is not followed, by design, and is not
proven.
