# Blind review 9.26x — the Setup merge proof reads `main`

Range: `9fd9b8e7..49ff55c5` (2 commits: `204bbfad`, `49ff55c5`). Read at `49ff55c5`.
Basis: `.ai-aftifacts/implementation-artifacts/uat-9-26-run3.md` scenario 2, issue #191,
`spec-9-26-a-setup-pr-carries-product-files-only.md` `## Verification`, `report-9-26x.md`.
Lens: blind (find 10 defects in this small change).
Own copy: `$TMPDIR/celestia-review-blind-9-26x`, detached at `49ff55c5`. No VM, no product edit,
no planning edit. Probes live in that copy as `test_zz_blind_probe.py` and
`test_zz_blind_api_probe.py`; they are not part of the product tree.

## Result

FAIL. One high defect is proven: a Setup Story can be closed by **another** Story's Setup PR.
The shipped tests are green (see Gates); they do not cover the failing shape.

Counts: high 1, medium 6, low 3.

## Findings

| # | Sev | Where | Line | Fix |
| --- | --- | --- | --- | --- |
| H1 | high | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:390` | `elif state.head_branch.startswith(SETUP_BRANCH_PREFIX):` | Do not accept a bare `setup/` prefix. Recover the Story's own branch from its `branch.pushed` record (the proof `announce_setup_ready_usecase.py:172-182` already uses) and require `state.head_branch == branch`; when no branch can be recovered, close nothing and open one Escalation. |
| M2 | medium | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:316` | `document, _, _ = load_worktrees(self._snapshots)` | The `readable` flag from `load_worktrees` is discarded, though `setup_worktree.py:4-6` says the caller decides. An unreadable `worktrees.json` empties `branches` for every Setup Story and sends all of them down the H1 fallback. Read the flag; skip the merged-PR probe when the document is not readable. |
| M3 | medium | `runtime/celestia/shared/api/impl/github_gh_api.py:373` | `return max(merged)[1] if merged else None` | One number only, always the newest merge. When two merged PRs into `main` carry the same commit (its Setup PR and a later PR that includes it — the docstring's "release PR"), the Setup PR is unreachable and the Story stays `validating`: the #191 symptom returns. Return every merged number for the base, or take the expected head as an argument. |
| M4 | medium | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:380-381` | `for commit in self._git.commit_ids(self._gate, sha, head):` / `number = self._github.pull_for_commit(commit, base=MAIN_BRANCH)` | One `gh api` call per commit from the claim to the current `main` tip, for every Setup Story, on every 60 s sync, with no cursor and no cache, and it also runs for Stories already `merged`. Fix: skip a Story whose run is `merged`; bound the range to this sync's own commits or a saved cursor; or list merged Setup PRs once per sync. |
| M5 | medium | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:371` | `"recorded branch, the PR's head must be it; with no recorded branch, a \`setup/\` head names the` | False claim. The canon at `shared/domain/rules/setup_worktree.py:1-3` says a Setup branch "carries no Story id, so its one branch is the record that proves which Story owns it". The docstring must state the accepted false positive, or the code must change (H1). |
| M6 | medium | `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py:2226-2244` | `assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)` | The no-branch test asserts only `done` and `MERGED`. It does not pin `github.bases == ["main"]`, does not pin the PR number, and no test exercises the `state.merged_at is None` guard (`sync_staging_handler.py:385`) or a foreign `setup/` head. Add: another Story's `setup/` head refused; closed-unmerged PR refused; `plan/` head refused. |
| M7 | medium | `runtime/celestia/shared/api/impl/test_github_gh_api.py:625-732` | `number = target.pull_for_commit("abc123")` | All 10 impl tests call the default base, so the new `_merged_into(entry, base)` filter has no test at the impl. Change `ref != base` back to `ref != STAGING_BRANCH` and all 164 pass. Add `test_should_read_the_main_pr_when_the_base_is_main`, plus a list with one `staging` and one `main` PR. |
| L8 | low | `runtime/celestia/modules/delivery/usecases/test_grade_readiness_usecase.py:704-708` | `class _BaseRecordingGitHub(FakeStagingGitHub):` | Duplicated Code. `FakeStagingGitHub.pull_for_commit` now records `bases` (`usecases/fakes.py:113-115`), so the subclass is redundant, and its `base=None` diverges from the interface. Use `FakeStagingGitHub(checks=GREEN)` and assert `github.bases`. |
| L9 | low | `runtime/celestia/modules/github_writes/usecases/fakes.py:87-89` | `return self.pull` | The fake ignores `base`, so no test that uses it can detect a wrong base. `test_execute_request_usecase.py:6880` (`def pull_for_commit(self, sha, base="staging"):`) ignores it too and repeats the literal. Filter on the fake's own base and import `STAGING_BRANCH`. |
| L10 | low | `runtime/celestia/shared/domain/apis/github_api.py:116` | `def pull_for_commit(self, sha: str, base: str = STAGING_BRANCH) -> int \| None:` | A defaulted branch on the port encodes one caller's policy. A forgotten argument silently reads `staging`, which is exactly the #191 failure. Make `base` required in the protocol, the impl and the fakes. |

### H1 evidence

Probe on `49ff55c5`, run in the review copy, `FakeMergedPull(branch="setup/some-other-story")`,
no `worktrees.json` entry, run `4-2` seeded at the claim's `main` SHA:

```
E  AssertionError: another Story's setup PR closed 4-2
E  assert <RunState.MERGED: 'merged'> is not <RunState.MERGED: 'merged'>
E   + where <RunState.MERGED: 'merged'> = Run(story_id='4-2', state=<RunState.MERGED: 'merged'>,
E     lab_id='lab-1', ..., pr=7).state
```

Effect: `_done_on` writes `status: done` into `4-2`'s spec **on `staging`** while `main` never held
that Story's work, and the run records another Story's PR number (`pr=7`). `_add_done_setup_stories`
then keeps `4-2` merged on every later sync. Data corruption, not a stuck Story.

Trigger in the real run: `worktrees.json` has no entry for a parked or validating Story (the exact
case `204bbfad` set out to fix), and any other Setup Story's PR merged into `main` after this Story's
claim. `commit_ids` is newest-first (`git_cli_api.py:316`), so the newest foreign Setup PR wins.

Why the branch record matters: the module docstring at `setup_worktree.py:1-3` states the rule the
fix breaks. `Worktrees` is the only owner proof for a `setup/<slug>` name; a prefix is not an owner.

### M3 evidence

Probe `test_probe_two_merged_prs_into_main_hide_the_setup_pr`, two entries both `base.ref == "main"`:

```
assert target.pull_for_commit("abc123", base="main") == 191   # 187 (the Setup PR) is unreachable
```

## Checked, no defect

Each item below was probed or traced; none needs a change.

| Case | Result |
| --- | --- |
| A PR into `main` that is not a Setup Story | With a recorded branch, head equality holds. With no branch, a `staging` head is refused (shipped test `test_should_not_take_a_merged_pr_into_staging_for_a_setup_story`, PASS). |
| A commit associated with two merged PRs, one `staging` and one `main` | The `base` filter picks the `main` PR (probe PASS). Only the two-into-`main` shape fails (M3). |
| A closed, unmerged Setup PR | `merged_at is None` skips it; probe PASS. Untested in the shipped suite (M6). |
| A PR merged into `main` after the Story was already `merged` | `_write_merged_states` skips a `MERGED` run and `_done_on` writes nothing on a `done` spec: no second record, no second commit. Only the wasted probe (M4). |
| `pull_for_commit` on a sync push | The sync's merge commit exists only on `staging`; the probe walks `main` commits only, so it never sees one. |
| Squash merge path | `_setup_origin(merge_commit=True)` is an addition; the squash default and its subject proof are unchanged and their tests pass. |

## Gates at `49ff55c5`, review copy

1. `pytest .../test_sync_staging_handler.py` — `86 passed in 53.78s`.
2. `pytest .../test_grade_readiness_usecase.py .../test_github_gh_api.py` — `164 passed in 0.56s`.
3. `ruff check` on the three changed modules — `All checks passed!`.

Not run: the full suite, the installer gate, and any UAT. The report's `7472 passed` and the red/green
history were not re-verified.

## Verdict

FAIL. H1 must be fixed and covered by a test before this reaches `staging`: a Setup Story closed by
another Story's PR writes a false `done` and a false `merged`.
