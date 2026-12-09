# Blind review round 2 — 9.26x: is the merged Setup PR attributed to the right Story?

Range: `49ff55c5..f157bb21` (2 commits: `a40a383c`, `f157bb21`), base `9fd9b8e7`. Read at `f157bb21`.
Basis: round-1 review `review-9-26x-blind.md` (H1, M2–M7), `report-9-26x.md` `## Round 2`, UAT
scenario 2 (`uat-9-26-run3.md`), `spec-9-26-a-setup-pr-carries-product-files-only.md` `## Verification`.
Lens: attribution. An old finding is repeated only when its fix is wrong.
Own copy: `$TMPDIR/celestia-review-blind-9-26x-r2/wt`, detached at `f157bb21`. Probes:
`test_zz_blind_probe_r2.py` and `test_zz_blind_probe_api_r2.py` in that copy. No VM, no product edit,
no planning edit.

## Result

FAIL. H1 is fixed: another Story's Setup PR no longer closes this one, with or without a branch record
(2 probes pass). Two defects remain in the otherwise correct reasoning.

- The proof still matches a branch **name**. A renamed PR head, a newer push of another branch, or a
  stale `worktrees.json` entry leaves a merged Story `validating` — the reported #191 symptom.
- The round-1 M3 fix does not cover M3. It orders only by merge time, and the `setup/` tie-break
  applies only when two merges share one timestamp.

Counts: high 0, medium 2, low 2.

## Findings

| # | Sev | Where | Line | Fix |
| --- | --- | --- | --- | --- |
| M1 | medium | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py` | `branch = branches.get(story.id) or pushed.get(story.id)` (`:325`) and `if state.merged_at is not None and state.head_branch == branch:` (`:415`) | Match the merged PR by the commit, not only by the name. Accept when `state.head_sha` equals the `sha` of **any** `branch.pushed` record of the Story, or when `head_branch == branch` (today's rule). The SHA test is the one that survives a rename and a re-slug; a rename never changes `head_sha`. |
| M2 | medium | `runtime/celestia/shared/api/impl/github_gh_api.py` | `return max(merged, key=lambda item: (item[0], item[2]))[1] if merged else None` (`:373`) | Return **every** merged number for the base (`tuple[int, ...]`), or take the expected head (`state.head_sha`) and pick the entry that matches it; the handler then reads the candidates. Drop the `setup/` boolean from the max key: it decides nothing in a real repo. |
| L3 | low | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py` | `newest: dict[str, tuple[datetime, str]] = {}` (`:378`) | `Record.time` is a `str` (`shared/domain/entities/record.py:18`), so the stored value and the comparison are strings. Annotate `tuple[str, str]`, or compare `datetime.fromisoformat(record.time)`; the present code sorts correctly only because every time has the same fixed-width UTC form. |
| L4 | low | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py` | `The range starts at the claim's `main` SHA, so no commit before this Story can match.` (`:399-400`) | `sha` is `run.sha` (`:406`), and a `validating` move records the pushed branch tip (`run.py:82-83`). The guarantee holds only while the branch descends from the claim commit. Say "the last move's SHA (the claim's `main` SHA until a later move names its own)". |

M2's impact: the handler reads the newest PR, whose head is not the Story's branch, and answers None.

### M1 evidence

Each probe runs at `f157bb21`, `_setup_origin(..., merge_commit=True)` — the normal merge that started
#191 — no `worktrees.json` entry unless stated, and a PR merged into `main` after the claim.

| Probe | Branch in the record | PR head on GitHub | Result at `f157bb21` |
| --- | --- | --- | --- |
| rename | push `setup/stack` | `setup/stack-v2` | **no `done`**, spec stays `ready-for-dev` |
| two pushes | older push `setup/stack`, newer `setup/stack-v2` | `setup/stack` | **no `done`** (`setup/stack-v2` is the newest, so it is the branch asked for) |
| stale worktrees | worktrees `setup/old`, push `setup/stack` | `setup/stack` | **no `done`** (`branches.get(...) or pushed.get(...)` prefers the stale worktrees name) |

```
E  AssertionError: assert 'status: done' in '---\ntitle: Set the stack commands\nstatus: ready-for-dev\n---\n'
```

The rename needs nothing from the Factory: a User renames the branch on GitHub and merges it. The other
two need the slug to change once (a plan retitle or a rebuilt worktree), because `own_branch`
(`shared/domain/rules/github_writes.py:144-146`) refuses a Setup Dev any branch but the one
`worktrees.json` records.

Impact: the Story holds its Lab, the unit's next Story waits, and every 60 s sync walks
`run.sha..main` again with one `gh api` call per commit (M4) and never closes it. A human must fix it.
At least one of these shapes is the same false `done`/`merged` shape H1 fixed, in the other direction.

The three shapes share one cause: the branch name is the key, and the name in the record is not the
name in the PR. The push record already carries `sha`; `PullRequestState` already carries `head_sha`;
the comparison at `:415` ignores both. This is the defect class H1 named — a wrong outcome for a Setup
Story from its own merged PR — in the other direction.

Why the shipped tests miss it: all three new handler tests keep the two names equal
(`test_should_find_the_merged_setup_pr_when_only_the_push_record_names_its_branch`,
`test_should_not_take_another_setup_storys_merged_pr`, `test_should_not_take_a_merged_pr_whose_head_is_not_a_setup_branch`).

### M2 evidence

Round 1 said one merged number per commit loses the Setup PR when a later PR carries the same commit.
Round 2 changed the sort key to `(merged_at, setup_head)`. Two different merges never share
`merged_at`, so the boolean decides nothing; the later merge still wins.

Probe `test_probe_a_later_release_pr_hides_the_setup_pr`, one commit, both into `main`:

```
#40 setup/stack merged 08:50, #41 staging merged 09:10
assert target.pull_for_commit("abc123", base="main") == 40
E  assert 41 == 40
```

The handler then reads `#41`, whose `head_branch` is not the Story's branch, and answers None. The
Story stays `validating`: #191 returns. The added test
(`test_should_prefer_the_setup_head_when_two_merged_prs_share_a_merge_time`,
`test_github_gh_api.py:726`) pins a timestamp tie that two real merges cannot produce, and does not
pin the case the round-1 finding named. `report-9-26x.md` `## Round 2` states "prefers a `setup/` head
when two share the time" as the fix; that is not a fix for the stated case.

## Checked, no defect

| Case | Result |
| --- | --- |
| Another Story's push record names this Story's branch (H1's fallback removed) | Probe PASS: no `done`, `github.asked == []`. |
| No branch at all: no worktrees entry, no push record (H1's original trigger) | Probe PASS: no `done`, no `gh` read. |
| A Setup PR merged into `main` before the Story's claim SHA (`run.sha` = the merged `main`) | Probe PASS: no `done`, no PR read. |
| A closed, unmerged PR with only a push record | Probe PASS: `merged_at is None` refuses it. |
| Two Setup PRs merged in one sync, two Stories | Probe PASS: both specs `done`, runs carry PR 7 and 8, each commit answered its own Story. |
| A run already `merged` | Shipped test `test_should_skip_the_merged_pr_probe_when_the_run_is_already_merged` PASS. |
| A `worktrees.json` read fault | Shipped test PASS; the pushes fallback is skipped, so the sync waits. |
| A PR into `staging` | Shipped test PASS; the base filter answers none. |

## Gates at `f157bb21`, review copy, probes excluded

1. `pytest .../test_sync_staging_handler.py` — `91 passed in 44.08s`.
2. `pytest .../test_github_gh_api.py .../test_grade_readiness_usecase.py .../test_set_run_state_usecase.py` — `284 passed in 2.02s`.
3. `ruff check` on the five changed files — `All checks passed!`.
4. `ruff format --check` on the two changed sources — `2 files already formatted`.

Probe runs: handler `3 failed, 5 passed`; impl `1 failed, 2 passed`. The failures are M1 and M2.
Not run: the full suite, the installer gate, and any UAT. The report's `7478 passed` was not re-verified.

## Verdict

FAIL. Attribution is narrower than at `49ff55c5` and no longer corrupts another Story's spec, but it is
still wrong in both directions that matter: a merged Story can stay `validating` (M1: rename, second
branch, stale record) and the round-1 M3 case is still unreachable (M2). M1 must also match the pushed
SHA; M2 must return every merged candidate or match the expected head; each needs a test that fails
today.
