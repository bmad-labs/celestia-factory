# Blind review round 3 — 9.26x: is the merged Setup PR attributed to the right Story?

Range: `f157bb21..417af1f0` (2 commits: `41fcad2b`, `417af1f0`), base `9fd9b8e7`. Read at `417af1f0`.
Basis: round-2 review `review-9-26x-blind-r2.md` (M1, M2), `report-9-26x.md` `## Round 3`, UAT scenario 2,
`spec-9-26-a-setup-pr-carries-product-files-only.md` `## Verification`.
Lens: attribution. An old finding is repeated only when its fix is wrong.
Own copy: `$TMPDIR/celestia-review-blind-9-26x-r3/wt`, detached at `417af1f0`. Probes:
`test_zz_blind_probe_r3.py` and `test_zz_blind_probe_api_r3.py` in that copy. No VM, no product edit,
no planning edit.

## Result

FAIL. The rename fix is real: a PR whose head branch changed after the push now closes its Story by SHA
(3 shipped tests, probe PASS). Two defects remain, and both break attribution in a shape the shipped
tests do not cover.

- A SHA is not Story identity. `state.head_sha in pushed_shas` closes the Story of **any** Story that
  recorded that commit, so another Story's merged Setup PR answers for this one. This is H1's class back
  through the SHA door, and it also closes a Story on an older pushed tip while its newest push is not
  merged.
- Round-1 M2 is not fixed. `pull_for_commit` still answers one number; the fix only changes which one.
  When the Story's own merged PR and a later Setup merge both name the commit, the handler reads the
  later one and answers None. The Story stays `ready-for-dev`: the #191 symptom.

Counts: high 0, medium 2, low 1.

## Findings

| # | Sev | Where | Line | Fix |
| --- | --- | --- | --- | --- |
| M1 | medium | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py` | `if state.head_branch == branch or state.head_sha in pushed_shas:` (`:427`) | Do not treat a SHA as ownership. Index the SHA by Story in `_pushed_refs` (`:369-399`) and accept the SHA branch only when `state.head_sha` is in **no other Story's** push record, or when `state.head_branch` is a branch this Story pushed. A SHA two Stories recorded is ambiguous: refuse the probe and let the content proof or the next sync decide, never write `merged` on a guess. |
| M2 | medium | `runtime/celestia/shared/api/impl/github_gh_api.py` | `setup_merges = [item for item in merged if item[2]]` / `candidates = setup_merges or merged` / `return max(candidates, key=lambda item: item[0])[1] if candidates else None` (`:373-375`) | Return **every** merged number for the base (`tuple[int, ...]`), or add a second method that does. `_merged_pr` then reads each candidate and takes the one whose head is the Story's branch or SHA. Drop the `setup/` preference from the API: the API cannot know whose Story it is. Update `grade_readiness_usecase.py:153` to take the newest for `staging`. |
| L3 | low | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py` | `if state.head_branch == branch or state.head_sha in pushed_shas:` (`:427`) | A renamed head **and** a force-push the Factory never recorded leave both tests false. `agent.pr.open` holds the number and records none (`open_pr_usecase.py:111-121`). Record the opened number (`pr.opened`, Story id + sha) so attribution survives a rename plus a rewrite, or state this limit in the spec. |

### M1 evidence

Probe `test_probe_another_story_sharing_the_pushed_sha_is_closed_by_this_storys_pr`: two Setup Stories,
`4-2` and `4-3`, both record a push at the SHA of the merged PR (branch `setup/stack`, head SHA `pushed`);
`4-3`'s own branch is `setup/other` and nothing merged it.

```
E  AssertionError: assert <RunState.MERGED> is not <RunState.MERGED>
E   Run(story_id='4-3', state=MERGED, sha='ce55e2af…', pr=7)
WARNING … Story 4-3 holds 0 specs in the merged tree; no `done` is written
```

`4-3`'s run moves to `merged` with `pr=7`, the PR of Story `4-2`. The spec is not written because this
probe has no spec for `4-3`; a real Story would get its `done` from the same wrong answer. The same rule
also closes a Story whose older tip was merged while its newest push was not: `pushed_shas` holds every
tip the Story ever pushed (`:387-389`), and `:427` accepts any of them.

Reachability: the Factory derives `story_id` from the worktree path (`push_own_branch_usecase.py:91-93`),
so two Stories record one SHA only when their worktrees hold one commit — a Dev that resets to a sibling
branch, a copied worktree, or a hand push in the scratch repo. Rare, but the guard has no check: the
comment at `:405-407` states the SHA is proof of *this* Story's work, and the spec's claim "No recorded
branch closes nothing, so another Story's Setup PR cannot answer for this one" is now false. The run's
`pr` is the wrong PR, and `watch_github` reads `run.pr` for the parked rescue (`watch_github_usecase.py:314-318`).

### M2 evidence

Probe `test_probe_the_storys_older_setup_pr_hidden_by_another_setup_merge`: PR #40 (`setup/stack`, the
Story's own, merged 08:50) and PR #41 (`setup/other`, another Story, merged 09:10) both name the commit;
the reader answers only 41.

```
E  AssertionError: assert 'status: done' in '---\ntitle: Set the stack commands\nstatus: ready-for-dev\n---\n…'
```

API probe `test_probe_two_merged_setup_prs_name_one_commit_and_only_the_newest_answers`:

```
E  assert 41 == 40
```

and `test_probe_the_head_sha_is_neverread_so_a_renamed_head_cannot_choose_a_pr` shows the same loss when
the Story's own head left the `setup/` namespace (`assert 41 == 40`). `_merged_into` (`:776-794`) reads
`head.ref` only; the head SHA in the same payload is ignored, so the API has no fact with which to pick.

Two Setup merges that name one commit are possible: a later Setup branch starts on `main` after the first
merge, so its PR contains that commit. The later merge wins at `:375` and the handler answers None at
`:427`. The shipped test `test_should_choose_the_setup_head_over_a_later_pr_when_both_name_the_commit`
pins only the case where the later PR is **not** a Setup head — the case round-1 M2 named was "a later PR",
not "a later non-Setup PR". `report-9-26x.md` `## Round 3` states the filter "so an earlier Setup PR
answers for the commit even when another PR merged later"; that is false when the later PR is also Setup.

### L3 evidence

Probe `test_probe_a_renamed_force_pushed_head_is_not_attributed`: worktrees records `setup/stack` at push
SHA `pushed`; the PR head is `stack-v2` at `f`*40, a commit no push record holds.

```
E  AssertionError: assert 'status: done' in '---\ntitle: Set the stack commands\nstatus: ready-for-dev\n---\n…'
```

The Story stays `ready-for-dev` and holds its Lab. A rename alone is fixed; a rename plus a rewrite is
not. Nothing the handler holds names the PR.

## Checked, no defect

| Case | Result |
| --- | --- |
| A force-pushed branch, name unchanged | Probe PASS: `head_branch == branch` accepts it (`:427`). |
| A Story with two PRs, one closed unmerged then a reopened merged PR | Probe PASS: `merged_at is None` skips #7, #9 answers. |
| A Story with two PRs, closed unmerged only | Shipped test PASS. |
| A `pushes.jsonl` read fault, `worktrees.json` readable, name unchanged | Probe PASS: `_pushed_refs` logs and answers `{}`; the branch proof closes the Story. |
| A `pushes.jsonl` read fault, no worktrees entry | No proof that sync; the next sync reads again. Waits, no wrong outcome. |
| A `worktrees.json` read fault | Shipped test PASS; the pushes fallback is skipped, so the sync waits. |
| A PR into `staging`, a closed PR, a run already `merged` | Shipped tests PASS. |
| The round-2 L3 annotation and L4 docstring | Fixed: `newest: dict[str, tuple[str, str]]` (`:379`); `:409` says the range starts at the run's `sha`. |

## Gates at `417af1f0`, review copy, probes excluded

1. `pytest .../test_sync_staging_handler.py .../test_github_gh_api.py` — `196 passed in 53.67s`.
2. `ruff check` on the four changed files — `All checks passed!`.
3. `ruff format --check` on the two changed sources — `2 files already formatted`.

Probe runs: handler `3 failed, 2 passed`; API `2 failed, 1 passed`. The failures are M1, M2 and L3.
Not run: the full suite, the installer gate, and any UAT. The report's `7481 passed` was not re-verified.

## Verdict

FAIL. The SHA rule fixes the rename, and it confirms the merge when the Story's own branch is the PR
head. It is not correct in every shape. A shared SHA lets another Story's PR close this Story (M1), and
the API still answers one number, so a later Setup merge hides the Story's own PR (M2). M2 is the
round-1 finding with its second fix still wrong, and it is the #191 symptom: a merged Story stays
`validating`. M1 must cross-check the SHA against other Stories' pushes; M2 must return every candidate.
Each needs a test that fails today.
