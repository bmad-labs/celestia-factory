# Edge cases hunter — Story 8.3, round 1

Target: `git diff f7dafd3..11f6009` on `feat/8-3-plan-names-spec`. Lens: `edge-case-hunter`, scope = the
diff hunks and the callees they reach. No edits made.

## Counts

| Severity | Count |
| --- | --- |
| HIGH | 1 |
| MEDIUM | 3 |
| LOW | 6 |
| Total | 10 |

## Corner answers

| Corner | Answered? | Where |
| --- | --- | --- |
| A plan adds no unit (fix-story PR) | Yes | `open_pr_usecase.py:110-111` gives no unit, so no spec part and no path check; `test_open_pr_usecase.py:362` pins it |
| A unit `path` is a directory that exists in the head but is empty | No | F4 — `ls_tree -r` never lists a directory, empty or not |
| A path in the head but not in the pushed branch's diff | No | F1 — the check reads local `HEAD`, not the pushed tip |
| A unit removed from the plan | Yes | a removed unit is absent from the head list, so it is never checked and never named |
| A path with a Windows separator or `..` | Partly | F6 — both are refused, but `..` passes `plan_pr_only` and is refused only by the head check, with the wrong message |
| An unreadable or invalid plan file at either ref | Partly | F7 (base ref blocks the PR), F8 (blank text is read as "no units"), F3 (a git failure reads as "no plan file") |
| `bmad-spec` installed but the spec not committed | Partly | the head check covers it only when `path` names the file exactly; F9 — the flag comes from the worktree, not the head tree |
| Two units adding the same path | No | F5 — two bullets for one path; `plan_problem` has no rule against it |
| A `CF101` raised after the PR was created | Yes, by design | `open_pr_usecase.py:84-85` runs before `find_pr` on purpose; F10 is the residual cost |
| The read-back with one path and with none | Yes | `read_back.py:38-41`; `test_read_back.py:66` and `:80` |

## Findings

| # | Sev | Location | Trigger | Fix |
| --- | --- | --- | --- | --- |
| F1 | HIGH | `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:119` | Head check reads local `HEAD`; a commit made after the push is in `HEAD` and not in the PR head | Compare the pushed tip too: refuse when `ref_sha(worktree, f"refs/remotes/origin/{request.branch}") != ref_sha(worktree, HEAD)`, or read `ls_tree` at `origin/<branch>` |
| F2 | MEDIUM | `open_pr_usecase.py:110-111` | Raw `origin/staging` comparison: a stale ref names a merged unit again, and a unit staging deleted after the branch point is refused `CF101` | Compare against `merge_base(worktree, REMOTE_STAGING_BRANCH, HEAD)`, the `base...head` shape `changed_paths` already uses; drop the docstring's claim that `(id, path)` handles a stale ref, it holds only a ref that is ahead |
| F3 | MEDIUM | `open_pr_usecase.py:115` | `file_at` returns `None` for any git failure (`git_cli_api.py:245-247`), so a missing or unfetched `origin/staging` reads as "plan holds no unit" and every head unit becomes affected | Tell the two apart: `ref_sha(worktree, REMOTE_STAGING_BRANCH)` first, and refuse `CF610`/`CF501` when the ref is absent instead of treating the base as empty |
| F4 | MEDIUM | `open_pr_usecase.py:128` | A unit `path` naming a folder (`.ai-aftifacts/specs/spec-x/`, `.ai-aftifacts/specs/spec-x`) passes `plan_pr_only` and can never be in `ls_tree`, so the message says "commit that file" for a path git cannot track | Require `path` to name a file: `PurePosixPath(unit.path).suffix` non-empty, or accept a folder by testing `any(entry.startswith(unit.path.rstrip("/") + "/") for entry in head)` |
| F5 | LOW | `open_pr_usecase.py:86` | Two quick units with the same `path` put that path in `spec_paths` twice, so `read_back` prints two bullets for one file | Dedupe in order: `tuple(dict.fromkeys(unit.path for unit in units if unit.flow == QUICK_FLOW))`, and add a repeated-`path` rule to `plan_problem` |
| F6 | LOW | `open_pr_usecase.py:121` | `.ai-aftifacts/specs/../../src/app.py` matches `.ai-aftifacts/specs/**` and is refused only by the head check, with the "commit that file" message; a backslash path is refused as "not a Plan path" | Normalise before either rule: refuse a path whose parts hold `..`, `.` or `\`, with the "not a Plan path" message |
| F7 | LOW | `open_pr_usecase.py:110` | A broken plan at `origin/staging` raises `CF610` from `pr open`, and the PO cannot fix a base ref from its branch | Scope the base read to a unit id list only: catch `FactoryError` on the base read, and fall back to "no base units" rather than failing the PR |
| F8 | LOW | `runtime/celestia/shared/files/repositories/yaml_plan_repository.py:45-47` | `entries("")` returns no units where `_read` raises `CF610` for an empty file, so a Plan PR that blanks `factory-plan.yaml` opens with no unit and no spec part | Have `entries` raise the same `CF610` for a file it was handed, and keep the `""` path for a ref with no plan file (pass `None` separately) |
| F9 | LOW | `open_pr_usecase.py:137` | `_bmad_installed` stats the worktree, so an uncommitted or locally deleted `.claude/skills/bmad-spec/` makes the read-back state a source the PR head does not hold | Read the head tree instead: `any(entry.startswith(".claude/skills/bmad-spec/") for entry in head)`, and pass `head` into `_bmad_installed` |
| F10 | LOW | `open_pr_usecase.py:88` | `find_pr` runs after the checks, so a retry of an already-open Plan PR whose plan gained an uncommitted unit answers `CF101` and hides the PR number and URL | Keep the refusal, and name the open PR in the message: `find_pr` first, then refuse with "PR #n is open at an earlier head" as the remedy text |

## Verified, no finding

- `read_back` order and the empty case: `**Gaps** < **The spec** < **Always review**`, and no spec part
  when `spec_paths` is empty (`read_back.py:37-41`, `test_read_back.py:66-89`).
- Every `OpenPrUseCase(` construction site is updated; the deployed copies under `tests/uat/run/` are
  history, not callers.
- `merge_plan` fits the new argument: `entries` is text-only and never touches `self._staging`
  (`yaml_plan_repository.py:45-48`), so a gate-rooted repository is correct here.
- No traversal escapes the Plan row: a `..` path is always refused, by one rule or the other.

## Deletion check

The diff replaces the skill's "The runner adds the third part" paragraph and the read-back signature.
No behaviour or contract is left un-re-established: the always-review part survives, and every caller of
`read_back` is updated. Nothing found.
