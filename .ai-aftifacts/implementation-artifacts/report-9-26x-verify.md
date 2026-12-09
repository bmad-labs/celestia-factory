# Verification report: Story 9.26 follow-up — the Setup merge proof reads `main`

Branch `fix/setup-merge-proof-main`, head `49ff55c5` (code `204bbfad`, docs `49ff55c5`), base `9fd9b8e7`.
Verifier copy: detached worktree of `49ff55c5` under `$TMPDIR/celestia-verify-9-26x/`. No product code was
edited.

## Contract

- UAT finding: `uat-9-26-run3.md`, scenario 2. TC-9.26-01 scenario 2 FAIL at `9fd9b8e7`, issue #191: a Setup
  PR merged into `main` by a normal merge commit never moved the Story to `done` / `merged`.
- Story 9.26 spec `## Verification` addendum: `spec-9-26-a-setup-pr-carries-product-files-only.md`, section
  "Setup merge proof (UAT run `2026-12-09-10`, scenario 2)".
- `epics.md:2811-2831`, Story 9.26 AC 4: "Given the 2026-12-08-02 evidence (Setup PR #159 merged with its
  Story spec) Then the sync merges with no User git step".
- Build report: `report-9-26x.md`.

## Harness gate

- **Control: NO.** This verification may not boot the VM and does not touch the User's GitHub repo, so it
  cannot merge a real Setup PR. The end-to-end control stays with TC-9.26-01.
- **Observation: YES for the code path.** The delivery tests build real git origins on disk and observe the
  spec on `staging` and the `runs/<id>/state.jsonl` records. Only the GitHub API is faked. The observation is
  the artifact, not the handler's own report.

## Gates at `49ff55c5`

Run in `AGENTS.md` section 9 order, in the verifier copy.

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1186 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `7472 passed in 616.63s (0:10:16)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The count matches `report-9-26x.md` (7472). The wall time differs (616 s against 518 s): the host held other
agents' runs during this pass.

## Red proof

The four tests at `49ff55c5` were applied to a tree checked out at `9fd9b8e7` (product code unchanged, the four
test files from `49ff55c5`), then run:

```
4 failed in 5.27s
FAILED ...test_sync_staging_handler.py::test_should_write_one_done_and_merged_when_a_setup_pr_merged_into_main_with_a_merge_commit
FAILED ...test_sync_staging_handler.py::test_should_find_the_merged_setup_pr_when_no_branch_is_recorded
FAILED ...test_sync_staging_handler.py::test_should_not_take_a_merged_pr_into_staging_for_a_setup_story
FAILED ...test_grade_readiness_usecase.py::test_should_ask_for_the_staging_base_when_the_readiness_grade_reads_the_pull
```

The grade failure is the missing argument, not a coincidence:

```
>       assert github.bases == [STAGING_BRANCH]
E       AssertionError: assert [None] == ['staging']
```

Green at `49ff55c5`: `4 passed in 5.43s`.

## Mutants

Each mutant was applied to the verifier copy, the named tests were run, then the file was restored from
`49ff55c5`.

| Mutant | Edit | Tests run | Result |
| --- | --- | --- | --- |
| a. `pull_for_commit` ignores `base` | `pull_for_commit(commit, base=MAIN_BRANCH)` → `pull_for_commit(commit)` | T1, T2, T3 | RED: `3 failed` |
| b. `_merged_pr` asks `staging` again | `base=MAIN_BRANCH` → `base=STAGING_BRANCH` | T1, T2, T3 | RED: `3 failed` |
| c. no-branch probe skipped | `if not found:` → `if not found and branch is not None:` | T2, T1 | RED: T2 `1 failed`, T1 `1 passed` |
| c2. `setup/` fallback removed | `elif state.head_branch.startswith(SETUP_BRANCH_PREFIX)` → `else: pass` | T2 | RED: `1 failed` |
| d. grade asks `main` | `pull_for_commit(staging_sha, base=STAGING_BRANCH)` → `base=MAIN_BRANCH` | T4 | RED: `1 failed` |
| e. impl ignores `base` (extra) | `_merged_into(entry, base)` → `_merged_into(entry, STAGING_BRANCH)` | whole `test_github_gh_api.py` | SURVIVES: `101 passed` |

T1 = `test_should_write_one_done_and_merged_when_a_setup_pr_merged_into_main_with_a_merge_commit`,
T2 = `test_should_find_the_merged_setup_pr_when_no_branch_is_recorded`,
T3 = `test_should_not_take_a_merged_pr_into_staging_for_a_setup_story`,
T4 = `test_should_ask_for_the_staging_base_when_the_readiness_grade_reads_the_pull`.

Finding from mutant e: no test asserts the base filter at `GitHubGhApi` level. All four new tests use the fake.
A regression that hardcodes `staging` inside `_merged_into` would pass the whole suite and break the product.
This is a coverage gap, not a behaviour defect in this diff.

## Fixtures are real, and their shape is a merge commit

`test_sync_staging_handler.py:1389-1428`, `_setup_origin` gained `merge_commit`:

```python
    merge_commit=False,
):
...
    if merge_commit:
        run_git("merge", "--quiet", "--no-ff", "-m", subject, "setup/stack", cwd=scratch)
    else:
        run_git("merge", "--quiet", "--squash", "setup/stack", cwd=scratch)
        run_git("commit", "--quiet", "-m", subject, cwd=scratch)
    run_git("push", "--quiet", "origin", "main", cwd=scratch)
```

Every new test passes `merge_commit=True` and an id-less subject, so neither the squash content proof nor the
commit-subject proof can close the Story. Only the PR proof can:

```python
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
```

The content proof refuses a branch whose tip is already in `main`, so the `--no-ff` merge cannot pass it
(`sync_staging_handler.py:347-355`):

```python
            if base == tip:
                # True for a normal merge, but also for a branch created at `main` with no commit of its
                # own. The content cannot tell those apart, so only the merged-PR proof may close it.
                return False
```

The fake filters by base, so a wrong base answers none (`test_sync_staging_handler.py:2106-2140`):

```python
class FakeMergedPull:
    def __init__(self, branch="setup/stack", base="main"):
        self.branch = branch
        self.base = base
...
    def pull_for_commit(self, sha, base=STAGING_BRANCH):
        self.asked.append(sha)
        self.bases.append(base)
        return 7 if base == self.base else None
```

and T1 asserts the base it was asked for:

```python
    assert github.bases == ["main"]
```

The UAT case's own merge is the same shape: `tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md`
runs `gh pr merge '$PR' -R '$PRODUCT_REPO' --merge`, a merge commit.

## Other callers of `pull_for_commit`

`grep -rn pull_for_commit runtime/` at `49ff55c5`:

- Production callers, two:
  - `modules/delivery/commands/handlers/sync_staging_handler.py:381` — `base=MAIN_BRANCH`.
  - `modules/delivery/usecases/grade_readiness_usecase.py:153` — `base=STAGING_BRANCH`, explicit, same value
    as the new default.
- No other production caller exists.
- `shared/domain/apis/github_api.py:116` and `shared/api/impl/github_gh_api.py:356` default to
  `STAGING_BRANCH`, so any caller not named above keeps the old behaviour.
- Fakes updated to take `base`: `modules/delivery/usecases/fakes.py:113` (records `bases`),
  `modules/github_writes/usecases/fakes.py:87` (ignores it). Test-local fakes:
  `test_sync_staging_handler.py:2118` (filters by base), `test_grade_readiness_usecase.py:705` (records it),
  `test_execute_request_usecase.py:6880` (ignores it, `base="staging"`).
- `_merged_into` has one caller: `pull_for_commit`.

No caller changed behaviour.

## UAT

This fix has no UAT case of its own. `204bbfad` and `49ff55c5` touch no path under `tests/uat/`. The proof is
TC-9.26-01 scenario 2 in the next journey, on the VM: a Setup PR merged into `main` must reach `done` on
`staging` and `merged` in the run state with no Escalation and no User git step. That scenario was not run
here: this verification may not boot the VM. Until it runs, the fix is verified at the code path only, and
scenario 2 stays FAIL from run `2026-12-09-10`.

## Residual risks

- With no recorded branch, any merged `setup/*` PR inside the claim range names the Story. Two Setup Stories
  claimed at the same `main` SHA could close each other. The spec addendum states this rule on purpose, and no
  test covers it. The recorded-branch path, which the UAT shape used, is exact.
- The `GitHubGhApi` base filter has no direct test (mutant e). A follow-up test that asks `base="main"` and
  one that asks `base="staging"` at the API level would close it.

## Verdict

PASS with two findings. Four gates green at `49ff55c5`, the four new tests are red at `9fd9b8e7` and green at
the head, every required mutant turns a new test red, the fixtures are merge commits with id-less subjects,
and no other caller changed behaviour. The end-to-end proof stays with TC-9.26-01 scenario 2.

## Round 2

Head `f157bb21` (code `a40a383c`, docs `f157bb21`), base `9fd9b8e7`. Verifier copy: detached worktree under
`$TMPDIR/celestia-verify-9-26x-r2/`. No product code was edited. The round-2 change removes the `setup/`
prefix fallback, takes the Story's branch from the newest `branch.pushed`, honours `load_worktrees`'
`readable` flag, skips an already-`merged` run, and breaks a merge-time tie towards a `setup/` head.

### Gates at `f157bb21`

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1186 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `7478 passed in 506.38s (0:08:26)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

`7478` matches `report-9-26x.md` Round 2 (six tests more than round 1). Baseline of the seven round-2 tests:
`7 passed in 32.75s`.

### Mutants

| Mutant | Edit | Test | Result |
| --- | --- | --- | --- |
| a. branch equality removed | `if state.merged_at is not None and state.head_branch == branch:` → `if state.merged_at is not None:` | `test_should_not_take_another_setup_storys_merged_pr` (+ the non-setup-head test) | RED: `2 failed` |
| b. `readable` guard removed | `pushed = self._pushed_branches() if readable else {}` → `pushed = self._pushed_branches()` | `test_should_skip_the_merged_pr_probe_when_worktrees_json_did_not_read` | RED: `1 failed` |
| c. setup-head tie-break removed | `max(merged, key=lambda item: (item[0], item[2]))` → `max(merged)` | `test_should_prefer_the_setup_head_when_two_merged_prs_share_a_merge_time` | RED: `1 failed` |
| d. already-`merged` skip removed | drop `if run.state is RunState.MERGED: return None` | `test_should_skip_the_merged_pr_probe_when_the_run_is_already_merged` | RED: `1 failed` |

The mutant runs used `sync_staging_handler.py:415`, `:319`, `:404` and `github_gh_api.py:373`.

### Base-filter gap named in round 1 is closed

Round-1 mutant e was `_merged_into(entry, STAGING_BRANCH)`, which survived the old suite. The new test asks for
`main` and pins the answer (`test_github_gh_api.py:726-753`):

```python
    number = target.pull_for_commit("abc123", base="main")
...
    assert number == 40
```

Both directions are now pinned at the API layer:

- Asking `main`: the new tie test (`2 entries`, `"base": {"ref": "main"}`). Round-1 mutant e now reddens it,
  re-checked: `1 failed, 1 passed`.
- Asking `staging`: `test_should_answer_no_pr_when_the_merged_pr_targets_main` (`test_github_gh_api.py:678`)
  holds one `main`-base entry and expects `None`. Dropping the `ref != base` check reddens it (`1 failed,
  101 passed`).

### Branch source is a real record

The sync reads the branch from `pushes.jsonl`, and the producer writes both fields
(`modules/github_writes/usecases/push_own_branch_usecase.py:121-127`):

```python
        fields: dict[str, object] = {"branch": request.branch, "sha": sha}
        story_id = story_id_of(worktree)
        if story_id:
            fields["story_id"] = story_id
```

The handler falls back to it only when `worktrees.json` holds no entry and read cleanly
(`sync_staging_handler.py:317-332`):

```python
        document, readable, _ = load_worktrees(self._snapshots)
        branches = setup_branches(document)
        pushed = self._pushed_branches() if readable else {}
...
            branch = branches.get(story.id) or pushed.get(story.id)
...
            if not found and branch is not None:
                pr = self._merged_pr(story.id, branch, head)
```

With neither source, `branch` is None and no PR proof runs, so another Story's PR cannot close this one. That is
the defect the round-1 report named as a residual risk, and it is now closed.

### Callers

- Production callers of `pull_for_commit` are still two: `sync_staging_handler.py:411` (`base=MAIN_BRANCH`) and
  `grade_readiness_usecase.py:153` (`base=STAGING_BRANCH`).
- `_merged_into` has one caller. The tie-break is global to `pull_for_commit`; a `staging` read can only meet
  a `setup/` head if a PR into `staging` came from a `setup/` branch, which no Factory path creates.
- The default base stays `STAGING_BRANCH`.

### UAT

Unchanged. This fix has no case of its own: `a40a383c` and `f157bb21` touch no path under `tests/uat/`. The
proof is the journey's TC-9.26-01 scenario 2, on the VM. It was not run here, and scenario 2 stays FAIL from
run `2026-12-09-10` until it runs.

### Verdict

PASS. Four gates green at `f157bb21`, every required mutant turns its named test red, the round-1 base-filter
gap is closed, the branch source matches the real `branch.pushed` record, and the round-1 residual risk
(cross-Story PR) is removed rather than documented. The end-to-end proof stays with TC-9.26-01 scenario 2.

## Round 3

Head `417af1f0` (code `41fcad2b`, docs `417af1f0`), base `9fd9b8e7`. Verifier copy: detached worktree under
`$TMPDIR/celestia-verify-9-26x-r3/`. No product code was edited. The round-3 change accepts a merged PR when
its head branch equals the Story's branch **or** its head SHA is one the Story pushed, and
`pull_for_commit` prefers a `setup/` head before it takes the newest merge.

### Gates at `417af1f0`

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1186 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `7481 passed in 543.41s (0:09:03)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

`7481` matches `report-9-26x.md` Round 3. Baseline of the five round-3 tests: `5 passed in 26.49s`.

### Mutants

| Mutant | Edit | Test | Result |
| --- | --- | --- | --- |
| a. head-SHA acceptance removed | `if state.head_branch == branch or state.head_sha in pushed_shas:` → `if state.head_branch == branch:` | renamed head, newer push, stale `worktrees` | RED: `3 failed` |
| b. setup-head pre-filter removed | `candidates = setup_merges or merged` → `candidates = merged` | `test_should_choose_the_setup_head_over_a_later_pr_when_both_name_the_commit` | RED: `1 failed` |
| c. push-SHA set unioned across Stories | each Story gets `frozenset().union(*shas.values())` | `test_should_not_take_another_setup_storys_merged_pr` | **SURVIVES**: `4 passed`, and `196 passed` over both test files |

Mutant c is the required proof for per-Story SHA ownership and it does not turn red. The foreign fixture
seeds one push only (`test_sync_staging_handler.py:2388`):

```python
    _seed_setup_push(records, branch="setup/stack", sha="a" * 40)
```

and the foreign PR answers a SHA that belongs to no push record at all (`:2396`):

```python
        github=FakeMergedPull(branch="setup/another", head_sha="c" * 40),
```

So the union mutant and the per-Story code both answer `None`: the fixture cannot tell them apart. The branch
half of the guard is what this test pins; the SHA half is unpinned.

The remedy is one fixture line, and it was proven in the verifier copy: seed a push for the foreign Story with
the fake's head SHA.

```python
    _seed_setup_push(records, story_id="4-3", branch="setup/another", sha="c" * 40)
```

With that line, the union mutant turns the test red (`1 failed in 2.90s`) and the real code still passes
(`1 passed in 2.20s`).

### The three shapes

All three exist and each is red under mutant a:

| Shape | Fixture | PR answer |
| --- | --- | --- |
| renamed PR head | push `setup/stack` at `"a"*40`; `worktrees` branch `setup/stack` | head `setup/renamed`, `head_sha="a"*40` |
| newer push of another branch | push `setup/stack` at `"a"*40`, then `setup/other` at `"b"*40` | head `setup/stack`, `head_sha="a"*40` |
| stale `worktrees` entry | `worktrees` branch `setup/stale`; push `setup/real` at `"a"*40` | head `setup/real`, `head_sha="a"*40` |

`_merged_pr` (`sync_staging_handler.py:423-428`):

```python
                if state.merged_at is None:
                    continue
                if state.head_branch == branch or state.head_sha in pushed_shas:
                    return number
```

### Other checks

- Pre-filter semantics (`github_gh_api.py:373-375`): `setup_merges = [item for item in merged if item[2]]`,
  `candidates = setup_merges or merged`, then `max` by merge time. A `staging` read can only meet `setup/`
  heads if a PR into `staging` came from one, which no Factory path creates.
- Production callers of `pull_for_commit` stay two (`sync_staging_handler.py:421`, `base=MAIN_BRANCH`;
  `grade_readiness_usecase.py:153`, `base=STAGING_BRANCH`).
- `_pushed_refs` reads the real record shape: `push_own_branch_usecase.py:121-127` writes `branch`, `sha` and
  `story_id`.

### UAT

Unchanged. This fix has no case of its own: `41fcad2b` and `417af1f0` touch no path under `tests/uat/`. The
proof is the journey's TC-9.26-01 scenario 2, on the VM. It was not run here.

### Verdict

FAIL, on one point only: the required mutant c survives. The product code scopes the pushed-SHA set per Story
and behaves correctly; the committed foreign test cannot prove it. Add the `4-3` push line to that fixture, or
an equivalent that puts another Story's SHA in the file, then re-run mutant c. Gates and mutants a and b pass,
and the three shapes are pinned.

## Round 4

Head `8c9d0de8` (code `7055654a`, docs `8c9d0de8`), base `9fd9b8e7`. Verifier copy: detached worktree under
`$TMPDIR/celestia-verify-9-26x-r4/`. No product code was edited. The round-4 change drops a pushed SHA that
more than one Story pushed, reads every merged PR of a commit instead of one, and closes on the PR number the
Story recorded in `worktrees.json` at `agent.pr.open`.

### Gates at `8c9d0de8`

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1186 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `7486 passed in 520.09s (0:08:40)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

`7486` matches `report-9-26x.md` Round 4. Baseline of the five round-4 tests: `5 passed in 23.01s`.

### Mutants

| Mutant | Edit | Test | Result |
| --- | --- | --- | --- |
| a. shared-SHA exclusion removed | `unique = frozenset(sha for sha in ... if len(owners[sha]) == 1)` → `frozenset(shas.get(story_id, ()))` | `test_should_close_neither_story_when_two_stories_record_one_sha` | RED: `1 failed` |
| b. `merged_pulls_for_commit` returns one | API: `tuple(found)` → `tuple(found[:1])` | `test_should_answer_every_merged_pull_into_the_base_when_a_commit_lists_two` | RED: `1 failed` (handler test stays green: it fakes the API) |
| b2. handler checks only the first pull | `merged_pulls_for_commit(...)` → `...[:1]` | `test_should_check_every_merged_pull_when_one_names_the_story` | RED: `1 failed` |
| c. recorded PR number ignored | drop the `if recorded_pr is not None:` block | `test_should_close_on_the_recorded_pr_when_no_branch_or_sha_matches` | RED: `1 failed` |

Mutant b has two layers and only the pair covers both: the API's "return all" is pinned by the gh-api test,
and the handler's "check all" by the handler test. Each mutant reddens its own layer.

### Shared-SHA fixture exists, round-3 union mutant dies

The two-Story fixture seeds one SHA for Stories 4-2 and 4-3
(`test_sync_staging_handler.py:2428-2462`):

```python
    _seed_setup_push(records, branch="setup/stack", sha=shared)
    _seed_setup_push(records, story_id="4-3", branch="setup/another", sha=shared)
...
        github=FakeMergedPull(branch="setup/foreign", head_sha=shared),
```

The ownership map (`sync_staging_handler.py:398-406`) drops that shared SHA from both Stories:

```python
        owners: dict[str, set[str]] = {}
...
            unique = frozenset(sha for sha in shas.get(story_id, ()) if len(owners[sha]) == 1)
```

Round-3's union mutant (every Story gets `frozenset().union(*shas.values())`) now reddens the two-Story test:
`1 failed, 1 passed`. The round-3 gap is closed for that shape.

One narrower shape still survives, and it is named here rather than as a gate failure: a mutant that unions the
*unique* SHAs across Stories (`every_unique` for each Story) passes the two-Story, foreign and rename tests
(`3 passed`). The two-Story fixture has no unique SHA, and the foreign fixture's PR answers `"c"*40`, which no
push record holds. The same one-line remedy from round 3 closes it: add
`_seed_setup_push(records, story_id="4-3", branch="setup/another", sha="c" * 40)` to the foreign fixture.

### Recorded PR number

`OpenPrUseCase._record_pr` (`open_pr_usecase.py:137`) writes the number into the Story's worktree entry, and
`setup_pulls` (`setup_worktree.py:64`) reads it. `_merged_pr` checks it first (`sync_staging_handler.py:432`):

```python
            if recorded_pr is not None:
                state = self._github.read_pr(recorded_pr)
                if state.merged_at is not None and state.base_branch == MAIN_BRANCH:
                    return recorded_pr
```

`test_should_record_the_pr_number_in_the_storys_worktree_entry` pins the write; the rename/force-push test
pins the read with no branch or SHA match.

### Other checks

- Production callers: `merged_pulls_for_commit` only from `sync_staging_handler.py:441` (`base=MAIN_BRANCH`);
  `pull_for_commit` only from `grade_readiness_usecase.py:153` (`base=STAGING_BRANCH`).
- All four API fakes gained `merged_pulls_for_commit` (`delivery/usecases/fakes.py`,
  `github_writes/usecases/fakes.py`, `test_sync_staging_handler.py`, `test_execute_request_usecase.py`), and the
  full suite passes.

### UAT

Unchanged. This fix has no case of its own: `7055654a` and `8c9d0de8` touch no path under `tests/uat/`. The
proof is the journey's TC-9.26-01 scenario 2, on the VM. It was not run here.

### Verdict

PASS. Four gates green at `8c9d0de8`, every required mutant reddens its named test (with b split across the API
and handler layers), the shared-SHA fixture exists and kills round-3's union mutant, and the recorded-PR path
is pinned at write and read. One narrower union variant survives and is named above; it does not block this
fix. The end-to-end proof stays with TC-9.26-01 scenario 2.

## Final confirmation

Head `88d6ec95` (code `68c60e1f`, docs `88d6ec95`), base `9fd9b8e7`. Verifier copy: detached worktree under
`$TMPDIR/celestia-verify-9-26x-fin/`. No product code was edited.

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1186 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `7487 passed in 498.63s (0:08:18)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

The diff from `8c9d0de8` touches two files only: `open_pr_usecase.py` (the `_record_pr` body wrapped in
`try/except (FactoryError, OSError)` with a warning) and its test. The success path is unchanged;
`test_should_record_the_pr_number_in_the_storys_worktree_entry` still passes.

### The new test

`test_should_answer_the_pr_number_when_the_worktree_store_fails_to_record_it` passes at the head. Reverting the
guard (`except (FactoryError, OSError)` → `except FactoryError`) makes it red (`1 failed`), so the `pr=42` half
is real.

The log half is asserted but not discriminating. Replacing the `logger.warning(...)` call with `pass` leaves
the test green, because the same call also triggers `load_worktrees`' own warning
(`setup_worktree.py:35`, `worktrees.json did not read; a setup branch waits or is refused`), and
`assert "worktrees.json" in caplog.text` matches that line. The fault is logged by inspection
(`open_pr_usecase.py:166-172`), but the test would not notice if it stopped. To pin it, match the record's
logger instead of the message text, e.g. one record whose `name` ends `open_pr_usecase` and whose message
names the PR number.

This does not change the verdict: the guard is pinned, and no product behaviour changed.
