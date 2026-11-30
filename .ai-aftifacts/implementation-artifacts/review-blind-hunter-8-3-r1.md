# Blind Hunter review — Story 8.3, round 1

Target: `git diff f7dafd3..11f6009` on `feat/8-3-plan-names-spec`. Lens: blind hunter, no spec-first reading.
Model: `deepseek-v4.1-flash`, effort `high`. Date: 2026-11-29.

Read for this review: the diff, the Story spec, `open_pr_usecase.py`, `read_back.py`, `plan_pr_only.py`,
`plan_repository.py`, `yaml_plan_repository.py`, `git_cli_api.py`, `plan_check.py`, `plan_change.py`,
`start_factory_usecase.py`, `runner_app.py`, `skills/factory-po/SKILL.md`, the three UAT cases.

## Gates re-run (host, tree at `11f6009`)

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1131 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5904 passed in 359.07s` |
| targeted `github_writes` + `read_back` + `plan_approval` | `84 passed` |

## Probes, answered

| Probe | Answer |
| --- | --- |
| `PlanRepository` right at both refs? | Yes. `entries(text)` is a pure parse (`yaml_plan_repository.py:49-52`), so the `merge_plan` instance is safe at `HEAD` and `origin/staging`. Two defects below (missing plan, base plan refused). |
| `_affected_units` — added units or every unit? | Correct: set difference by `(id, path)` (`open_pr_usecase.py:110-111`). The work clone's `origin/staging` only moves forward (`start_factory_usecase.py:233`), so the base is never behind the fork. One hole: `flow` is not part of the key. |
| Path check — `..`, trailing slash, symlink? | Trailing slash and `./` pass `plan_pr_only` (it normalises) then fail the raw string test; `..` passes the glob (verified) and only git's own path validation blocks it; a symlink passes both. |
| `_bmad_installed` — product repo or Factory checkout? | The product repo, but the **PO's worktree** of it, not the checkout the User sees. |
| Read-back placement, empty `spec_paths`? | Placed between `**Gaps**` and `**Always review**`, as the design says, and omitted cleanly when empty (`read_back.py:38-41`). The User is the reader; the DM never reads the read-back. |
| Skill text vs 8.2's ask → answer → PR order? | The order holds. Two text defects: the summary rule and the retry comment. |

## Findings

**High: 0. Medium: 4. Low: 7.**

### Medium

1. `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:115` — `return self._plan.entries(self._git.file_at(worktree, ref, PLAN_INDEX) or "")[0]` makes a **missing or empty plan at `HEAD` read as "no units"**, so `_refuse_unwritable_paths` passes and the body loses its spec part; `YamlPlanRepository._read` refuses the same empty file with `PLAN_INVALID` (`yaml_plan_repository.py:66-72`). Fix: raise `CF101` naming `PLAN_INDEX` when the head holds no plan text, and let only the base ref degrade to no units.

2. `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:137` — `return (worktree / ".claude" / "skills" / "bmad-spec" / "SKILL.md").exists()` tests the PO worktree, so a `bmad-spec` install present in the product root but untracked, or made after the worktree was created, reads as absent; the body then states as fact "BMAD is not installed in this repo" (`read_back.py:22-25`). Fix: answer from the head tree (`ls_tree(HEAD)`/`file_at`) so the claim matches the tree the User approves, or read both and name the difference.

3. `skills/factory-po/SKILL.md:73` — `Finish the split, ask the User one question in your own pane that names every work unit and Story, then` keeps the pre-8.3 rule in the `## Plan` summary the PO reads first, so the path and the `bmad-spec` source can be dropped while step 1 (`:433-437`) still reads as satisfied. Fix: add "its `path` and where `bmad-spec` comes from" to this sentence, as step 1 has it.

4. `skills/factory-po/SKILL.md:404` vs `:453-455` — `Do not write either part yourself.` contradicts `post the new read-back as a comment on it with celestia comment … text (the new read-back)`: the PO cannot reproduce the runner's spec part, so the retry comment that stands in for the body drops the path and the source. Fix: tell the PO to post the summary and the gaps as the comment, and state that the runner's parts stay in the body, or have `celestia comment` compose them.

### Low

5. `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:128` — `if unit.path not in head:` is a raw string test on `multi`-mode `ls-tree` names, so a plan path with a trailing slash, `//` or a `./` prefix passes `plan_pr_only` (it normalises: `.ai-aftifacts/specs/a/` matches `specs/**`) and then fails here with the remedy "commit that file", which no commit can satisfy. Fix: compare `PurePosixPath(unit.path).as_posix()` against the tree.

6. `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:128` — a symlink (mode `120000`) or gitlink at the named path is in `ls-tree`, so it passes both checks although the PR carries no `SPEC.md` content, and the body still says "the PR already holds the `SPEC.md` it wrote" (`read_back.py:18-21`). Fix: read the tree entry's mode, or resolve the blob, and refuse a non-blob.

7. `runtime/celestia/shared/domain/rules/plan_pr_only.py:44-46` — `candidate.full_match(glob)` over `f"{SPECS_ROOT}/**"` accepts `..` as a segment: `.ai-aftifacts/specs/../planning-artifacts/epics.md` matches (verified). Only git's refusal to store a `..` component stops the escape, so the rule itself accepts one. Fix: reject a path whose parts hold `.` or `..` before matching.

8. `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:110` — the base plan is parsed with the shipped schema and the cross-field rules, so a `origin/staging` plan the running Factory rejects raises `PLAN_INVALID` whose message names `factory-plan.yaml` (`yaml_plan_repository.py:83-90`), blaming a file the PO did not write, and no Plan PR can merge to fix it. Fix: catch the base-ref parse failure and treat it as no units, or name the ref in the message.

9. `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:110-111` — the key is `(unit.id, unit.path)`, so a unit whose `flow` changes from `project` to `quick` is not "affected", gets no spec path in the body and no `CF101` check, although it now needs a `SPEC.md`. Fix: include `flow` in the key.

10. `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:108` — `Comparison by (id, path) keeps a stale origin/staging from naming a unit an earlier PR merged.` is the reverse of the behaviour: a base ref behind the fork names exactly those units. What keeps it correct is the work-clone fetch discipline (`start_factory_usecase.py:233`), not this rule. Fix: say that, so a later fetch change is not read as safe.

11. `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py:274-391` — no case for a missing or empty plan at `HEAD`, none where an affected **project** unit's path is absent from the head, and none for a non-normalised path; `test_should_leave_a_project_unit_path_out_of_the_spec_part_when_the_plan_adds_one` (`:377`) holds the path, so the refusal half for project units is untested. Fix: add those three cases.

12. `tests/uat/testcases/TC-8.3-02-the-approved-head-holds-the-spec.md:137` — `stories = [f"{path.rsplit('/', 1)[0]}/stories.yaml" for path in specs]` asserts the head holds `stories.yaml` as part of criterion 2, but the runner checks only the unit `path`; a PO that commits `SPEC.md` and not `stories.yaml` passes the product and fails the case, so the case proves more than AC2 asks. Fix: state the extra check is a PO-skill rule, not an AC2 check, or drop it.

## What I checked and did not report

- Section order and the empty `spec_paths` branch: correct, and the existing order test still passes.
- The `CF101` raise site: before the GitHub lookup, as AC3 asks; `(github.lookups, github.pulled) == ([], [])` in both refusal tests proves it.
- The `plan` constructor argument: every construction site is updated (`runner_app.py:688-690`, the two controller tests, six use-case helpers). No caller was missed; `read_back` has one production caller.
- 8.2's ask → answer → PR order: step 1, step 2, step 3 and step 4 keep their order; the record still lands at the head the PR opened with.
- UAT index rows: three rows, status `NOT RUN`, matching the cases.

## Verdict for the leader

No high finding. The four medium items are fixable inside this Story. Items 1 and 2 touch the body the User reads and the plan the AC2 check depends on, so fix them before the UAT run; items 3 and 4 are skill text only.
