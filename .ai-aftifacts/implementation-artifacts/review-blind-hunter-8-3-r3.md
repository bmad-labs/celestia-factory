# Blind Hunter review — Story 8.3, round 3 (closing)

Target: `git diff f617615..aab13f5` on `feat/8-3-plan-names-spec`, with `f7dafd3..aab13f5` for context.
Lens: blind hunter, no spec-first reading; r3 asked the four questions the triage J1–J5 leave open.
Model: `deepseek-v4.1-flash`, effort `high`. Date: 2026-11-29.

Read for this review: the diff, `open_pr_usecase.py` at `aab13f5`, `read_back.py`, `plan_pr_only.py`,
`story_spec.py`, `git_cli_api.ls_tree`/`push`, `factory-plan.schema.json`, `skills/factory-po/SKILL.md`
(`## Plan`, `### Quick flow`, `### The Plan PR`, `### The User's approval of the plan`), TC-3.5-01,
TC-6.2-02, TC-8.2-03, TC-8.3-03, the story-3-7 harness seed, the r1/r2 reviews, triage r2, build r3.

## Gates re-run (host, tree at `aab13f5`)

| Gate | Result |
| --- | --- |
| `pytest github_writes + test_read_back.py + test_po_skill_plan_approval.py` | `96 passed in 0.32s` |
| `pytest delivery/usecases/test_execute_request_usecase.py -k merge` | `63 passed` |
| `ruff format --check` on the changed packages | `319 files already formatted` |
| `ruff check` on the changed packages | `All checks passed!` |

The full suite was not re-run here; the r3 report's `5916 passed` stands unverified by this review.
Probes below used the real use case with `FakeGitHub`/`FakeGit` (script run, then deleted).

## Probes, answered

| Question | Answer |
| --- | --- |
| A unit whose `path` is a single spec **file** | Passes. `.ai-aftifacts/specs/spec-reset/SPEC.md` and a deeper `…/spec-reset/deep/SPEC.md` both open the PR; `named in head` covers the file spelling (`open_pr_usecase.py:160`). |
| A plan naming `SPEC.md` under a deeper folder | Passes when the folder **is** the unit path: `.ai-aftifacts/specs/spec-reset` with `spec-reset/SPEC.md` in the head opens (the existing folder param of the "another spelling" test, green). It is refused only when the SPEC.md sits one level **below** the named folder (`spec-reset/deep/SPEC.md`), which is not the layout `### Quick flow` (`SKILL.md:84-91`) prescribes. No defect. |
| The two branched messages | Neither names a command the User cannot run: both end at `celestia pr open`, which is the PO's own command (`agent-commands.md:44` holds `pr open`), and the push half is the PO's `push` row. The file branch reads "commit it and push the branch" (`:165-167`), the folder branch "commit that file and push the branch" (`:170-172`); both are actionable. The wrong branch is chosen only for a **glob** path (file message for `…/*.md`) and a **dotted folder** — both plans the skill forbids, and both are the triaged E2 wording gap, not new. |
| The skill's new "commit and push" against 8.2's merge step | No contradiction. Step 6 tells the Delivery Manager the PR's current head and runs `celestia request merge` at it (`SKILL.md:472-473`); step 7 already refuses a head the record does not cover (`:475-484`); step 3 already said "Write and push the plan" before 8.3. The new sentence adds the **reason** (the check reads `origin/<branch>`), not a new order. `### The Plan PR`'s first paragraph still holds the ask-before-push rule (`:380-385`). |
| Any `open_pr_usecase` path that now answers `CF101` for a correct plan | None found. The folder rule fires only where `plan_pr_only` already allows the path, and a correct quick plan names either `<folder>/SPEC.md` (file spelling, passes) or the folder itself with that file in the head (passes). A project unit's `path` is `epics.md`, a file in the head. Both regression cases J4 changed carry their units' paths: TC-3.5-01's fixture plan is a project unit on `epics.md` (`run/2026-11-02-09/setup.py:26-33`), TC-6.2-02's is a project unit on `epics.md` (`TC-6.2-02:50`) and the harness seed commits it (`harness/story-3-7/setup.py:167`). |

## Findings

**High: 0. Medium: 1. Low: 2.**

### Medium

1. `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:160` — `if named in head or spec in head:`
   still accepts **any** file the plan names for a quick unit, so the J1 lie survives the file spelling. A plan
   whose quick unit names `.ai-aftifacts/specs/spec-reset/stories.yaml` (a file the PO must write, per
   `SKILL.md:84-89`) opens the PR, and the body the User approves reads
   "**The spec** / `- .ai-aftifacts/specs/spec-reset/stories.yaml` / … the PR already holds the `SPEC.md` it
   wrote" (`read_back.py:18-21`) for a head that holds no `SPEC.md` — AC 2 false, the same defect J1 fixed one
   spelling over. Probed on `aab13f5`. Fix: for a `quick` unit require the spec itself — accept `named` only when
   it ends in `/SPEC.md`, else accept the folder only through `spec in head` (`QUICK_FLOW` is already imported,
   `:28`), and keep the project unit's `epics.md` on the plain `named in head` rule.

### Low

2. `skills/factory-po/SKILL.md:90-91` — "Commit `SPEC.md` before the Plan PR opens, so the head the User
   approves already holds it" is the commit-only claim J3 removed from the other two places: the approved head is
   the **pushed** head, so a commit alone leaves `celestia pr open` answering `CF101`. A PO that reads
   `### Quick flow` first (it is `:83`, before `### The Plan PR`) commits and opens, then recovers from the
   refusal. Fix: "Commit and push `SPEC.md` before the Plan PR opens, so the pushed head the User approves
   already holds it", and move the anchor the skill test indexes at
   `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:358` with it.

3. `tests/uat/testcases/TC-8.3-03-an-unwritable-path-is-refused.md:174-175` — the remote delete still ends
   `>/dev/null 2>&1 || true`, so a delete that fails for the very reason the `zsh -lic` wrap exists (no `gh`
   credential helper) leaves `plan/uat-bad-path` on the product repo without a word, and the next run's
   `-u` push is then a non-fast-forward that fails the Given, after which `pr open` answers `CF101` for the
   missing plan rather than the bad path. The r2 fix note asked to drop `|| true` or assert it; neither happened.
   Fix: drop `|| true`, or follow the delete with a `gh api repos/…/branches/plan/uat-bad-path` check that the
   case records.

## What I checked and did not report

- The folder message's grammar ("is the folder work unit N names") and the loss of the old "nor a file under
  it" hint: the hint is now wrong by design, and no criterion fixes the wording.
- The `path.suffix` branch for a **dotted** folder (`spec-8.3`) sends a folder to the file message; `### Quick
  flow` restricts the slug to "lowercase letters, digits and dashes" (`SKILL.md:85-86`), so no correct plan
  reaches it. Primitive Obsession, accepted by the r3 build report.
- TC-3.5-01's new push leaves `plan/epic-4` on the harness's local bare origin, and its cleanup does not delete
  it; the harness home is `/tmp` and fresh per run, so nothing leaks to GitHub.
- TC-8.3-03's fixture plan reaches `plan/uat-bad-path` only; its unit is refused by `plan_pr_only`
  (`open_pr_usecase.py:149`) before the folder rule, so the case still observes the message it asserts.
- TC-8.2-03's added unit names the folder `.ai-aftifacts/specs/spec-uat-second` (`TC-8.2-03:100`) with no
  SPEC.md, but that case never runs `pr open` — it pushes and asks for a merge, and the merge gate reads changed
  paths, so the folder rule does not reach it.
- TC-2.11-02 keeps its pre-3.5 body and its unpushed branch; both predate this Story (r2's note stands).
- The r2 code findings (r1's glob remedy, the symlink gap, the `flow` key in `(id, path)`, the base-ref parse
  fallback) are untouched by r3 and were triaged; this round reports only what the diff turns up.

## Verdict for the leader

No high finding. Item 1 is the AC2 lie J1 closed for the folder spelling and left open for the file spelling;
it needs a plan the skill does not prescribe, so it is not a blocker for the UAT run, but it is the one gap a
later Story would have to reopen. Item 2 is skill text only. Item 3 is case cleanup.
