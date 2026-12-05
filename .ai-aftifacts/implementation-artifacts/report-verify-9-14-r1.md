# Verify report — Story 9.14, round 1

Story: 9.14 Guards judge the command, not its text (`epics.md:2522-2540`; CAP-14 `SPEC.md:175-181`;
AD-9, AD-10, D12). Branch `feat/9-14-guards-judge-command`, head `c7ebf6e4`, base `main` at
`19186d1e`. Verifier independent of the builder.

**Verdict: PASS.** AC 9.14-1 to 9.14-4 pass, and each one fails under a targeted mutation. Three
findings stay open; none of them fails an AC. F1 is a new false refusal on a quoted `<<WORD` and
needs a follow-up.

## Gates

Run from the repo root, on this branch, before any mutation.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1141 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6438 passed in 448.60s (0:07:28)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `pass 36`, `fail 0` |

Gate 3 matches the build report. Gate 1 does not: the report says `1128`. F2.

## Export and mutations

Export: `git archive HEAD | tar -x -C /tmp/verify914`. No git metadata, so no commit is possible
from the export. Each mutation is restored from a backup; after restore the three touched modules
ran `314 passed`.

| # | Mutation at | AC target | Test result |
| --- | --- | --- | --- |
| M1 | `gh_write_command.py:60` — `text = command`, so a heredoc body is not dropped | 1 | **2 failed**: both heredoc-apostrophe tests; the hook denied `CF209` |
| M2 | `gh_write_command.py:17` — delete `"run": frozenset({"view", "list"})` | 3 | **4 failed**: `gh run list`, `gh run view 12` in the rule table and the hook |
| M3 | `check_tool_use_usecase.py:71-73` — `UNPARSEABLE` returns `GH_WRITE_DENIED` and reports | 2 | **1 failed**: reason `CF204 …` where `CF209 …` is required |
| M4 | `check_tool_use_usecase.py:78-80` — delete the outside-worktree branch | 4 | **1 failed**: outside path answered `CF202`; the inside-path test stayed green |

M4 leaves the inside-path test green, so the mutation moves the one behaviour AC4 names. The other
three mutations each turn only their own AC red.

## AC result

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.14-1 | PASS | `test_gh_write_command.py:73-81` — the J3 line with `The User's board` is `READ`; `:84-92` a body holding `gh pr merge` is `READ`; `:95-103` `<<-` with tabs is `READ`; `:106-114` a real write before the heredoc is `WRITE`; `test_check_tool_use_usecase.py:571-584` — hook answers exit 0, no stdout, no alert |
| 9.14-2 | PASS | `test_gh_write_command.py:117-126` unclosed-quote table is `UNPARSEABLE`; `:129-137` a heredoc with no closing word is `UNPARSEABLE`; `test_check_tool_use_usecase.py:587-608` — reason `CF209 …`, runner and spool both empty |
| 9.14-3 | PASS | `test_gh_write_command.py:49-50` — `gh run list` and `gh run view 12` are `READ`; `:20` `gh run cancel 12` is `WRITE`; `test_check_tool_use_usecase.py:611-624` both reads allowed; `:627-641` cancel denied `CF204` with one `gh-write` alert |
| 9.14-4 | PASS | `test_check_tool_use_usecase.py:644-666` — `CF210 OUTSIDE_WORKTREE`, alert rule `protected-path` with the written path; `:669-684` an inside path keeps `CF202`; `test_protected_path.py:113-127` inside/outside matrix (relative, `..`, absolute, sibling prefix) |

**Tri-state.** `GhCommand` is `WRITE`, `READ`, `UNPARSEABLE` (`gh_write_command.py:35-40`). `_verdict`
answers `WRITE` first, then `UNPARSEABLE`, then `READ` (`:67-72`). The nested shell returns the same
verdict, so a nested unreadable line is refused `CF209` and no alert is written.

**Nested shell.** `sh -c 'gh pr merge 42'` and `bash -c "…"` are caught
(`test_gh_write_command.py:140-149`). Live probes also catch `bash -lc 'gh pr merge 42'` and
`sh -ec '…'`. The second level is `READ` (`bash -lc "bash -c 'gh pr merge 42'"`), as spec
`:61-63` states. See F4: no test pins the combined flags.

**Pathspec scope.** The 9.1 half is out and untouched: `holdout_path.py` and
`check_tool_use_request.py` are not in the diff, and `strip_exclude_pathspecs`
(`holdout_path.py:29`) still serves `holdout_target` (`check_tool_use_request.py:77`). The four
exclude-pathspec tests still pass.

## Contract

| Item | Result |
| --- | --- |
| `CF209` sentence | `error_codes.py:79-85` equals `error-codes.md:26` word for word |
| `CF210` sentence | `error_codes.py:87-91` equals `error-codes.md:27` word for word: "This path is outside your worktree; write only inside the worktree the runner gave you" |
| Hook row | `05-claude-code-integration/hooks.md:33` names `CF204`, `CF209`, `CF210` (added in base commit `19186d1e`) |
| `inside_worktree` | `protected_path.py:111-113` is the containment `_relative` (`:219`) already computed; one caller, `check_tool_use_usecase.py:78` |
| `is_gh_write` | deleted; no production caller. One stale UAT reference, F5 |

UAT `TC-9.14-01` exists, priority Critical, status `NOT RUN` (drivable, unscheduled); the
`tests/uat/test-plan.md:637` row matches. No `tests/uat/run/` folder belongs to this Story; the two
dirty submodules under `2026-11-10-01` pre-date the branch. Story spec lists 4 AC, 4 test groups, and
records the 4 gates; the counts agree except F2.

## Findings

**F1 — a quoted `<<WORD` is read as a heredoc (P2, no AC).**
`_without_heredocs` scans the line textually (`gh_write_command.py:88`) and does not skip quotes.
Live probes on this branch:

```text
echo "a <<EOF"                     -> unparseable
echo 'a <<EOF'                     -> unparseable
git commit -m 'prose <<EOF here'   -> unparseable
```

The shell runs all three as reads. The guard answers `CF209` and refuses them, which is a new false
refusal of the class this Story removes. Fix: track quote state while scanning, or accept an
opener only outside a quoted word. Add one table row.

**F2 — gate 1 count is stale (P3).** `report-build-9-14.md:30` and the spec's Verification say
`1128` files; the real count is `1141`. The gate passes.

**F3 — the report names a commit that is not on the branch (P3).** `report-build-9-14.md:9` says
`d17172bf`; head is `c7ebf6e4`. `d17172bf` is a dangling commit with the same parent and the same
tree except that one line: the amend wrote the pre-amend SHA into itself.

**F4 — combined shell flags are claimed but not tested (P3).** The docstring
(`gh_write_command.py:61-62`) and spec `:61` claim `-lc` and `-ec`; `test_gh_write_command.py:140`
covers only `-c`. Probes confirm the behaviour, but no test fails if it regresses.

**F5 — pre-existing stale reference, not this Story's (P3).** `tests/uat/testcases/TC-1.10-02-…:22`
cites `is_gh_write`, which this Story deletes.

## Not verified

- Nested depth beyond one level (documented limit, spec `:62-63`).
- A live court's prose write and CI read; the UAT is `NOT RUN`.
- The cause of the gate 1 count gap; the gate result itself is verified.
