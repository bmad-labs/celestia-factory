# Blind review round 4 — 9.26x: is the merged Setup PR attributed to the right Story?

Range: `417af1f0..8c9d0de8` (2 commits: `7055654a`, `8c9d0de8`), base `9fd9b8e7`. Read at `8c9d0de8`.
Round-4 fix, final round. Basis: `review-9-26x-blind-r3.md` (M1, M2, L3), `report-9-26x.md`
`## Round 4`, `spec-9-26-a-setup-pr-carries-product-files-only.md` `## Verification`, UAT scenario 2.
Lens: attribution. An old finding is repeated only when its fix is wrong.
Own copy: `$TMPDIR/celestia-review-blind-9-26x-r4/wt`, detached at `8c9d0de8`. Probes:
`test_zz_blind_probe_r4.py` in `handlers/`, `github_writes/usecases/` and `shared/api/impl/` of that
copy. No VM, no product edit, no planning edit.

## Result

FAIL. Round 3's two findings are closed: the SHA set is per Story, the handler checks every merged
candidate, and the recorded PR number survives a rename plus a rewrite. The attribution is still not
unambiguous in two shapes. A branch name is used as Story identity, so two Stories whose push records
name one `setup/<slug>` both close on one merged PR (M1). And the new writer reads a shared snapshot
without a guard after the PR exists, so a read fault turns a created PR into a failed request (M2).

Counts: high 0, medium 2, low 3.

## Findings

| # | Sev | Where | Line | Fix |
| --- | --- | --- | --- | --- |
| M1 | medium | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py` | `if state.head_branch == branch or state.head_sha in pushed_shas:` (`:448`) | Resolve the PR's head SHA before the branch name. Keep the `owners` map (`:398-401`) as `sha → Story id` for the whole sync and pass it in. When `state.head_sha` is in exactly one Story's push record, only that Story owns the PR; when it is in none, the branch name decides; when it is in two, the branch name decides and the shared SHA names neither. A Story whose pushed SHA is not the PR's head never closes on a branch-name match. |
| M2 | medium | `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py` | `document = self._snapshots.read(WORKTREES)` (`:139`) | Make the record best effort: take `document, readable, _ = load_worktrees(self._snapshots)`, return when `not readable`, and wrap the `replace` in `(FactoryError, OSError)` with a warning. The number only strengthens the proof, so its loss must never fail a request whose outside action already landed. |
| L3 | low | `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py` | `self._record_pr(worktree, existing.number)` (`:108`) | Record only the PR this call opened (`:134`), and on the lookup path record only when the entry already holds that number. A crash between open and record then loses the number, and the branch and SHA proofs answer instead. |
| L4 | low | `.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/worktrees.schema.json` | `"additionalProperties": false` (`:65`) | Propose the design edit with `bmad-correct-course`: add `pr` to the entry `properties` and the example, and add `merged_pulls_for_commit(sha, base)` and `pull_for_commit`'s `base` to `01-project-structure/shared-domain.md:133`. Until then the code writes a record field its schema forbids. |
| L5 | low | `runtime/celestia/shared/api/impl/github_gh_api.py` | `setup_merges = [item for item in merged if item[2]]` / `candidates = setup_merges or merged` (`:367-368`) | Drop the Setup preference. The sync now uses `merged_pulls_for_commit` (`sync_staging_handler.py:441`); the only caller left is the readiness grade on `staging` (`grade_readiness_usecase.py:153`), where a `setup/` head never appears. The docstring's "and a Setup PR when one names it" (`:359`) goes with it. |

### M1 evidence

Probe `test_probe_two_stories_naming_one_branch_close_once`: Stories `4-2` and `4-3`, both `validating`
at one base; `4-2` pushed `setup/stack`@`a…`, `4-3` pushed `setup/stack`@`b…` later; the merged PR 7 is
`setup/stack` with head SHA `a…`.

```
E  AssertionError: 4-3 never pushed the PR's head SHA
E  assert not [Record(… kind='run.state-ch…', 'sha': 'fe0dd1ed…', 'lab_id': 'lab-1', 'pr': 7))]
```

`4-3` moves to `merged` with `pr=7` and its tip `b…` is not in `main`; `_done_on` writes `4-3`'s spec
`done` on `staging` too when the merge tree holds it. The head branch is the only fact `4-3` shares
with PR 7, and that branch name is not a Story id (AD-23).

Probe `test_probe_three_pushes_with_a_shared_first_sha_still_close_the_branch_owner`: `4-2` pushed
`setup/stack`@`a…`, then `setup/second`@`b…`, then `setup/third`@`c…`; `4-3` pushed
`setup/another`@`a…`; the merged PR 7 is `setup/stack` with head SHA `a…`.

```
E  AssertionError: the Story that pushed the PR's head branch must close
```

`4-2` stays `ready-for-dev` (the #191 symptom) although its push record names the PR's head branch
`setup/stack`, because the shared SHA is dropped for both Stories (`:404`) and `branch` is only the
**newest** pushed branch (`:328`). The SHA says "nobody"; the branch says `4-2`. The code has both
facts and uses neither.

One rule fixes both probes: the head SHA decides first, the branch name second.

Reachability: `setup/<slug>` is the Story **title** slug (`story_worktree.slug_of`), so two Stories
with one title share a branch name. `dispatch_story_usecase.py:375` refuses a branch only while
another Story's entry records it, and `refresh_worktrees_usecase.py:98-102` drops the entry of a
destroyed Lab, while the run and the `branch.pushed` record stay. A parked Story keeps its run
(`run_state.py:18`), so the sync still evaluates it. This is not round 3's finding: round 3 checked
"a force-pushed branch, name unchanged" for **one** Story, and `worktrees.json` — round 2's source —
cannot name one branch for two Stories. Round 3's push-record source can.

### M2 evidence

Probe `test_probe_a_snapshot_fault_after_the_open_still_answers_the_pr`: `worktrees.json` answers
until `open_pr` returns, then raises `OSError`.

```
E  OSError: disk
   … open_pr_usecase.py:134 in execute → self._record_pr(worktree, pr.number)
   … open_pr_usecase.py:139 in _record_pr → document = self._snapshots.read(WORKTREES)
```

`github.pulled` holds the request, so `gh pr create` ran and the PR exists. The RPC turns the leak into
`Response.failure(ErrorCode.UNKNOWN)` (`rpc_server.py:179-181`). The retry finds the PR at `:101`, then
raises again at `:139`; the Dev never gets a successful `agent.pr.open` and the record never holds the
number. The file's other readers use `load_worktrees`, which catches both `ValueError` and `OSError`
(`setup_worktree.py:29-36`); this one does not.

### L3 evidence

API probe `test_probe_another_roles_open_pr_for_the_same_branch_is_recorded`: `find_pr("setup/stack")`
answers PR 40, so `execute` answers 40, `github.pulled == []`, and the entry gains `pr: 40`. Sync probe
`test_probe_a_foreign_recorded_pr_does_not_close_the_story`: that entry with `pr=40`, PR 40 merged into
`main`, head `setup/renamed`, SHA `d…` in no push record.

```
E  AssertionError: nothing in this Story's records names PR 40's head
E  assert not [Record(… 'pr': 40)]
```

The number's only link to the Story is that a call in this worktree wrote it, and `find_pr` resolves by
branch name alone (`github_gh_api.py:100-104`). A `setup/` slug reused from a Story whose entry was
dropped returns its open PR, and a later merge closes this Story. Narrow: it needs a live open PR under
the reused name plus a head rename. The fix above removes the mis-record at its source.

## Checked, no defect

| Case | Result |
| --- | --- |
| Two Stories, one SHA, PR head naming one Story's branch | Probe PASS: only that Story closes. |
| A Story with three pushes, merged from its first branch, unique SHA | Probe PASS: closes. |
| Renamed head plus a recorded PR number | Shipped test and probe PASS: closes, `run.pr` recorded. |
| Recorded PR merged into `staging` | Probe PASS: no proof, Story waits. |
| `worktrees.json` read fault during the sync | Probe PASS: nothing closes, the spec stays `ready-for-dev`. |
| `merged_pulls_for_commit` with three candidates | Probe PASS: `(40, 41, 42)`, order kept; open and wrong-base skipped; 404 answers `()`. |
| Three candidates, one foreign and named first | Shipped test PASS: the Story's PR 7 still closes it. |
| Round-3 M1 and M2 fixes | Probes PASS: shared SHA names neither; the later Setup merge hides nothing. |
| `_pushed_refs` annotations and range docstring | Unchanged from round 3, still correct. |

## Gates at `8c9d0de8`, review copy, probes excluded

1. `pytest` on `test_sync_staging_handler.py`, `test_github_gh_api.py`, `test_open_pr_usecase.py` —
   `258 passed in 55.99s`.
2. `ruff check` on the five changed sources — `All checks passed!`.
3. `ruff format --check` on the four changed sources — `4 files already formatted`.

Not run: the full suite, the installer gate, any UAT. The report's `7486 passed` was not re-verified.

## Proof of the round-4 tests

The five new tests at `8c9d0de8` applied to the product code of `417af1f0`: `5 failed in 4.21s`, one per
new test. Green at `8c9d0de8`.

Mutants, applied to the review copy and restored:

| Mutant | Edit | Result |
| --- | --- | --- |
| a. shared SHA accepted | `unique = frozenset(sha for sha in shas.get(story_id, ()) if len(owners[sha]) == 1)` → `unique = frozenset(shas.get(story_id, ()))` | RED: `test_should_close_neither_story_when_two_stories_record_one_sha` `1 failed`. Round 3's surviving mutant c is dead. |
| b. recorded PR skipped | `if recorded_pr is not None:` → `if False:` | RED: `test_should_close_on_the_recorded_pr_when_no_branch_or_sha_matches` `1 failed`. |
| c. one candidate | `merged_pulls_for_commit` breaks after the first entry | RED: `test_should_answer_every_merged_pull_into_the_base_when_a_commit_lists_two` `1 failed`. The handler's two-pull test uses a fake, so it stays green: the API half is pinned in the API test only. |

## Verdict

FAIL, on two mediums. Round 3's findings are fixed and their mutants die. The recorded number is real
proof for the rename-plus-rewrite shape it was written for. Two defects remain. M1 uses the branch name
as Story identity while the same payload holds the head SHA that settles it, in both directions: a
silent wrong close for the Story whose tip did not merge, and the #191 non-close for the Story that
pushed the head branch. M2 lets a snapshot read fault fail a request whose PR already exists. M1 needs a
test that fails today, one per direction; M2 needs a probe that turns the read fault into a warning.
