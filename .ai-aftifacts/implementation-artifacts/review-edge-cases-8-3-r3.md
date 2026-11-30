# Edge cases hunter — Story 8.3, round 3 (closing)

Target: `git diff f617615..aab13f5` on `feat/8-3-plan-names-spec`. Lens: `edge-case-hunter`; scope is the
diff hunks and the callees they reach (`read_back`, `plan_pr_only`, `plan_check`, the plan schema,
`git_cli_api`, the UAT harnesses). No edits made to the repo. Each corner below was reproduced against
the real use case with the project's fakes (`/tmp/r3-probe/probe.py`, 14 fixtures), not read off the
source only. E2 and E3 of round 2 stay deferred and are not re-raised.

## Counts

| Severity | Count |
| --- | --- |
| HIGH | 0 |
| MEDIUM | 0 |
| LOW | 2 |
| Total | 2 |

Highest: the dotted-folder refusal — a remedy no commit can satisfy, and the J2 reason the report gives
for that split is false.

## Corner answers

| Corner | Answered? | Where |
| --- | --- | --- |
| A quick unit whose `path` is `SPEC.md` itself | Yes | `named in head` opens it; absent answers the file message naming the path, `SPEC.md` in the text, "commit it and push the branch". Probed both ways. The `spec = "<…>/SPEC.md/SPEC.md"` it also builds is never matched — harmless |
| A `path` that names a folder with `SPEC.md` in a subfolder | Yes, refused, message true | Probed: folder + `v1/SPEC.md` + `stories.yaml` answers "holds no `<folder>/SPEC.md`". Literal and correct: `bmad-spec` writes `SPEC.md` as a sibling of `.memlog.md`, so a nested spec is not that layout. Remedy "commit that file" is odd for a PO that already wrote one deeper, but the layout is the rule |
| A plan that names the spec as `specs/<unit>/SPEC.md` while `path` is `specs/<unit>` | Yes | Probed: opens when the head holds `specs/<unit>/SPEC.md`; the body lists the folder under `**The spec**` and says "the PR already holds the `SPEC.md` it wrote", which the new check now guarantees. Names a folder where the User reads a file — a wording choice, not a false claim |
| A folder that holds only `.memlog.md` | Yes | Probed: refused with the folder message. Same for `stories.yaml` only, which the new test pins |
| A refusal message that names a push the User has already done | Yes, in court | `celestia push` is `git push origin HEAD:refs/heads/<branch>` (`git_cli_api.py:197-198`), so a named-remote push updates `origin/<branch>` and the refusal's "push the branch" is true for the branch it read. Outside the court, a push from another clone leaves `origin/<branch>` stale and the message names a push that exists; `pr open` fetches nothing (`own_worktree_for_branch` has no `fetch`, and the use case has no token to fetch with), so the only remedy in the message that works there is "correct the plan" |
| Two units sharing a folder | Yes | Probed: both checked against the same `<folder>/SPEC.md`, the first absent one refused with its own id. The body prints the folder twice (F5, unchanged by J1); a folder unit plus a `…/SPEC.md` unit prints both spellings. Known, not fixed, and no J row changed it |

## Findings

| # | Kind | Sev | Location | Trigger | Fix |
| --- | --- | --- | --- | --- | --- |
| 1 | edge | LOW | `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:162` | `path.suffix` splits file from folder, but `path` is free text (`factory-plan.schema.json` `path` is `{"type":"string","minLength":1}`; `plan_check.py:70-72` constrains the unit **id** only), so a folder whose last segment holds a dot (`path: .ai-aftifacts/specs/spec-v1.2`) takes the file branch and is told "does not hold it; commit it and push the branch" — no commit of a folder can satisfy that, while the same plan opens as soon as `spec-v1.2/SPEC.md` is held (probed both ways) | Drop the suffix heuristic: `continue` when `named` or `<named>/SPEC.md` is in the head, else answer one message naming both shapes — "commit `{named}`, or `{named}/SPEC.md` for a spec folder, and push the branch". This is not round 2's E2: it says the signal that picks between the two existing messages is wrong, and asks for no third rule |
| 2 | claim | LOW | `.ai-aftifacts/implementation-artifacts/report-build-8-3-r3.md:15` | The J2 row says "a spec folder id can hold no dot (`spec-[a-z0-9-]+`), so the file half never takes a folder". The id is constrained, the `path` is not, so the file half does take a folder; `confidence: high` | Reword to what holds: "a well-formed plan names `SPEC.md`, whose suffix is `.md`; a plan that names its spec folder takes the file half when the folder name holds a dot" — or remove the branch as finding 1 asks |

## Verified, no finding

- The check runs on affected units before `find_pr`, so a refusal never follows a GitHub write.
- Both refusal strings name the unit id, the path and the remedy, and both keep the "correct the plan"
  exit that AC 3 asks for; the file half no longer promises "a file under it".
- The two new tests pin their half of the split: `test_open_pr_usecase.py:414` the `stories.yaml`-only
  folder, `:434` the absent folder. `pytest` on the two touched test files: 57 passed.
- The `TC-3.5-01`, `TC-6.2-02` and `TC-8.3-03` pushes reach local bare origins
  (`UAT_ORIGIN=/tmp/cfuat-37/origin.git`; TC-3.5-01's harness origin), so J4's plain `git push` needs no
  credential helper, and each push precedes the `celestia pr open` it feeds. The branch TC-3.5-01 pushes
  stays on the scratch origin after cleanup; that home is thrown away.
- `TC-8.3-03`'s fixture path `src/uat-spec.md` is refused by the Plan-row rule, not by the new folder
  rule, so the pushed branch and the message its Then block reads are consistent.
- Downstream readers of `unit.path` (`sync_board_handler.py:201-208`, `dispatch_prompt.py:30`,
  `plan_retro.py:38`) still treat it as a file; a folder `path` was accepted before J1 too (H5), so this
  is pre-existing and unchanged, not a J-row corner.

## Deletion check

J1 replaced the folder floor "any file under it" with "`<folder>/SPEC.md`". The behaviour it retired is
the defect J1 names, and the read-back sentence it protects is now true of the approved head. J2 replaced
one message with two; the removed "nor a file under it" clause described a rule that no longer exists.
No symbol, import or test left orphaned; no reference to the old wording remains in `runtime/`, `tests/`
or `skills/`.

## Claims check

The r3 report's fix claims hold except the one in finding 2: J1's `named in head or spec in head` is the
code, J2's two messages are the code, J3's two skill sentences are in `SKILL.md:407-410` and `:453-454`,
J4's pushes push the branch each case opens, J5's `zsh -lic` lines are the Given push and the cleanup
delete. The r3 test counts (+2, 5,916) match the two tests added.

## Not verified

The UAT cases were not run: no VM was started this round, and the three touched cases stay `NOT RUN`.
The skill sentence at `SKILL.md:91` still says only "Commit `SPEC.md` before the Plan PR opens"; a PO that
reads only the quick-flow section commits and no push, and then meets the refusal that says push — the
`### The Plan PR` section it reads at PR time carries the push. Not a finding here, because round 2's F2
was closed at the section the PR step points at.
