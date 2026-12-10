# Story 9.26 round 3: edge-case review

Reviewer: Edge Cases Hunter. Model `deepseek-v4.1-flash`, effort high. Fresh context.
Head `13e989d8` (fix diff `a4710e9c...13e989d8`), Story base `c3955cc1`. Product code not edited.
Lens: forgotten corner cases in this round's change. An old finding repeats only when its fix is wrong
or incomplete.

Read at the head: `git_cli_api.py`, `git_api.py`, `protected_path.py`, `push_own_branch_usecase.py`,
`sync_staging_handler.py`, `bmad-custom/bmad-build-auto.toml`, `skills/factory-dev/SKILL.md`,
`error_codes.py`, `check_tool_use_usecase.py` (`CF210`), `build_result.py`, the round-3 tests,
`triage-9-26-r2.md`, `report-9-26.md` `## Round 3`, `report-9-26-verify.md`,
`designs/01-project-structure/error-codes.md:57`, `04-egress-api/git.md:42`, AD-7, AD-23, D31.

Method: read the diff, then trace every listed corner against a real git repository in an exported
copy (`$TMPDIR/celestia-review-edge-9-26-r3/`), probe files `probe_a_glob.py`,
`probe_b_state.py`, `probe_c_lstree.py`, `probe_d_abort.py`, `probe_e_empty_merge.py`, plus raw git
scratch repos. Local only: no VM, no network, no product edit. The four gates are the verifier's job;
the six touched test files pass in the copy: `402 passed in 39.82s` at `13e989d8`.

The six round-2 findings are closed (`E2-1` re-probed: a stale name is skipped, a live file survives;
`E2-2`/`E2-3` fixed at `bmad-build-auto.toml:21-22`, `SKILL.md:65-75`; `E2-4`..`E2-6` accepted).

## Findings

| # | Severity | Where | One line |
| --- | --- | --- | --- |
| R3-1 | medium | `push_own_branch_usecase.py:102-103` | The non-tip drop recipe `git rebase -i origin/main` cannot run in the dirty tree AC 1 mandates |
| R3-2 | low | `bmad-build-auto.toml:21-22`, `skills/factory-dev/SKILL.md:69` | The notes temp file is placed "outside the worktree", which the guard denies with `CF210` |
| R3-3 | low | `sync_staging_handler.py:245-252` | A settled-neither case raises `CF609`, whose text now means "a product file conflicts", and labels any leftover path a Ticket Tree path |
| R3-4 | low | `git_cli_api.py:176-183` | An already-merged ref with `paths=()` reaches `git commit`, which fails with an empty reason (`CF999`) |
| R3-5 | low | `git_cli_api.py:163-175` | A name that appears twice in `paths` deletes the file the first pass kept |

No high finding.

### R3-1 (medium) The drop recipe for the non-tip commit cannot run with an uncommitted spec

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:102-103`

```python
            "Drop the commit that adds it: `git reset --soft HEAD~1` when it is the branch tip, else "
            "`git rebase -i origin/main`. Keep the spec uncommitted and push again.",
```

Input: a `setup/` branch with the PR #159 shape — commit 1 adds the Story spec, commit 2 is product
work — and the worktree in the state AC 1 requires, the spec's `in-review` flip uncommitted. The
offending commit is not the tip, so the Dev takes the else branch. Real output:

```
$ git rebase -i origin/main
error: cannot rebase: You have unstaged changes.
error: Please commit or stash them.
```

The natural repair is the same wall: `git rebase -i --autostash origin/main` runs, and when the
dropped commit is the one that added the spec, the autostash applies as a modify/delete conflict:

```
Applying autostash resulted in conflicts.
$ git status --porcelain=v1
DU .ai-aftifacts/implementation-artifacts/spec-9-99-x.md
```

The message never mentions a stash or that unmerged index, and its own last sentence ("Keep the spec
uncommitted") is the condition that stops the recipe. The likely Dev recovery — commit the spec, then
push — re-offends and answers `CF202` again. Probes: `$TMPDIR/reb`, `$TMPDIR/reb2`.

Fix: prescribe a form that tolerates the dirty spec, and name the leftover state in one clause, for
example: ``else `git rebase -i --autostash origin/main`; when the dropped commit added the spec, a
`git status` that shows `DU` is the stashed flip — `git add` it, not the spec's old text``. Prove with
a test that pins `--autostash` and keeps the empty-worktree shape out of the message.

### R3-2 (low) The notes temp file is placed where the Factory refuses a write

`bmad-custom/bmad-build-auto.toml:21`, `skills/factory-dev/SKILL.md:69`

```
commit nothing under `.ai-aftifacts/`: write the notes to a temp file outside the worktree, so a backtick
```

`bmad-custom/bmad-build-auto.toml:22` then lists "the notes" among the paths that make the tree dirty,
which only a file inside the worktree can do. The guard denies the first location for every write tool:

`runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:84-86`

```python
            if not inside_worktree(request.worktree, Path(path)):
                self._report(request, RULE_PROTECTED_PATH, path)
                return HookDecisionResponse.denied(ErrorCode.OUTSIDE_WORKTREE)
```

Input: a Dev at `Write /tmp/setup-notes.md`; answer `CF210 This path is outside your worktree; write
only inside the worktree the runner gave you` (`error_codes.py:87-91`). The one allowed
outside-the-worktree place is the session's own scratchpad (`is_own_scratchpad`,
`protected_path.py:126-146`), which Claude Code's own instruction already names (R4), so a Dev that
follows the platform convention escapes the deny. A literal Dev does not.

Impact: one refused write in the AC 1 path, then a recovery the skill does not describe. Not a state
fault.

Fix: name the allowed place in both texts — "write the notes to a file in your own scratchpad
(outside the worktree)" — and drop "the notes" from step 4's dirty-path list, or say the notes stay
outside the tree.

### R3-3 (low) The unsettled case reuses `CF609`, whose documented meaning is now product-only

`runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:245-252`

```python
    def _refuse_unsettled(self, head: str, staging_sha: str | None, paths: list[str]) -> None:
        """AD-7: one Escalation, then `CF609` naming the Ticket Tree paths the keep-ours merge left."""
```

`error_codes.py:224-229` and `designs/01-project-structure/error-codes.md:57` now read "a product file
conflicts", and the row's action is "`start`". This call raises the same code for Ticket Tree paths,
and `paths` is whatever `merge_keeping_ours` left — which can hold a product path if the second merge
conflicted on one the first did not (not reachable from today's single caller, because both merges
compute the same tree; say so rather than trusting it). The Escalation built here also omits the
"`staging` keeps its side of: …" clause that the ordinary mixed-conflict Escalation carries.

Input: `merge_keeping_ours` returns `["README.md", "spec-9-26-…md"]`; the DM reads "Ticket Tree paths
could not be settled (README.md, …)" and the code table says `CF609` is a product-file conflict.

Fix: one sentence in the raised message per class ("product paths …, Ticket Tree paths …"), and add
the keep-instruction to this Escalation through `_ask_to_merge(..., kept=…)`. Or give the unsettled
case its own code.

### R3-4 (low) An already-merged ref reaches `git commit` and raises `CF999` with no reason

`runtime/celestia/shared/api/impl/git_cli_api.py:176-183`

```python
        left = self._unmerged(worktree)
        if left:
            ...
        message = "Merge main into staging"
```

Input, probed in `probe_b_state.py` CASE2: `merge_keeping_ours(merge, "origin/main", (), author)` on a
worktree already at `origin/main`. `git merge --no-commit` answers "Already up to date" with return
code 0, `paths` is empty, `left` is empty, so `git commit` runs and fails. The answer is
`CF999 git commit failed: ` with an empty reason, because "nothing to commit" is written to stdout and
`_local` reports stderr. A fast-forward merge with `--no-commit` reaches the same line.

Reachability: the handler calls this method only after a conflict, so no caller reaches it today. The
protocol (`git_api.py:97-103`) accepts an empty `paths` and a clean merge.

Fix: read `rev-parse --verify --quiet MERGE_HEAD`; when it is absent, there is no merge to commit —
return `[]`. Or check `git status --porcelain` before the commit. Test: the up-to-date case returns
`[]` and leaves `HEAD` alone.

### R3-5 (low) A name that appears twice in `paths` deletes the file the first pass kept

`runtime/celestia/shared/api/impl/git_cli_api.py:163-175`

```python
            if path not in unmerged:
                continue
            kept.append(path)
            if not self._has_ours(worktree, path):
```

`unmerged` is a snapshot read before the loop (`:157`). The second pass over a duplicate name passes
the guard, because the name is in the snapshot, and `_has_ours` then re-reads the index, finds no
unmerged entry, answers `False`, and `git rm --force` deletes the file the first pass just kept. The
commit subject names the path twice.

Input: `merge_keeping_ours(merge, "origin/main", ("docs/spec.md", "docs/spec.md"), author)` on a
content conflict. Not reachable from today's caller (`setup_pr_offenders` preserves git's unique path
list), so this is a contract gap, the same class R2-1 closed for a stale name.

Fix: `seen` set, or drop `path` from `unmerged` after it is resolved (`unmerged.remove(path)`) so the
loop reads one truth.

## Coverage of the hunt list

| Corner | Result |
| --- | --- |
| Second merge conflicts on a path the first did not | `left` returns it and aborts; both merges compute the same tree, so it is not reachable from this call site. Mislabel only: R3-3 |
| Second merge resolves a path the first conflicted on | Normal path; probed with three conflicts, one kept, one delete-kept, one left |
| `paths` empty | Loop no-op. A clean or up-to-date merge then hits R3-4 |
| `paths` holds a path already staged/not unmerged | Skipped by the snapshot check, not named in the subject; R2-1's test pins it. Duplicate name: R3-5 |
| Non-ASCII path name | `-z` on both `_unmerged` and `ls_tree`; `_has_ours` compares the same decoded text. Probed `docs/café.md` |
| A path with a glob character (`a[1].md`) | `ls-files -u -- <path>` matches pathspec globs: `_has_ours("a[1].md")` read `a1.md`'s stage 2. Probed `$TMPDIR/glob2`. Not reachable: plan ids (`plan_check.py:11-14`) allow no glob character in a spec name |
| Abort after a partial `checkout --ours` | Probed `probe_d_abort.py`: HEAD unmoved, `MERGE_HEAD` gone, worktree back to staging's pre-merge state |
| Subject: order / long list / comma / newline | Kept paths follow `paths` order; git accepts a long subject; a comma is cosmetic; a newline cannot appear in a plan-derived spec name and would only move the tail to the body |
| Template: detached `HEAD` at a setup worktree | `git rev-parse --abbrev-ref HEAD` prints `HEAD`, the exception is skipped, step 3 commits `.ai-aftifacts/`, and the push then refuses. Fail-closed; dispatch never detaches a setup worktree (`worktree_add` on `setup/<slug>`) |
| Template: `setup/` slug with a slash | `startswith("setup/")` in the code and "starts with `setup/`" in the text both hold |
| Template: `git rev-parse` failing | The text names no fallback; the Dev sees the error and the push gate still decides. Low, no action |
| Handover temp file on another volume | The command only reads it (`cat`); the volume does not matter. The location's real problem is R3-2 |
| Notes over 20000 characters | The request schema (`agent_command_catalog.py:74`) refuses it and the text states the cap; a Dev must trim, and no text says so. Low |
| Backslash, quote, `$(…)` or backtick in the notes | `--text "$(cat <file>)"` inserts the file verbatim; no re-expansion. The R2-7 fix holds |
| Push refusal: offending commit not the tip (PR #159) | R3-1 |
| Push refusal: a merge commit on the branch | `rebase -i` flattens merges by default, so a setup branch that carried one would lose it. A setup branch has none; not reported |
| Push refusal: `origin/main` moved | Three-dot diff starts at the merge base; dispatch fetches the work clone before it cuts `setup/<slug>` (`dispatch_story_usecase.py:326-327`), so the ref is current and staleness would not add another branch's paths |
| Mixed conflict: Ticket Tree path that is the Story's own spec | `setup_pr_offenders` flags it, the sync keeps `staging`'s side, and `_write_setup_done` flips that copy. Handled |
| Mixed conflict: `staging` deleted vs modified | `_has_ours` False → `git rm`; probed the empty-result merge (`probe_e_empty_merge.py`): git still writes the merge commit, `staging`'s delete stands |
| Escalation text with three paths | Names the product path only, plus "`staging` keeps its side of: …"; "stays staging's" is singular for a list. Cosmetic |
| `ls_tree -z`: empty tree / newline name / submodule | Probed `probe_c_lstree.py`: `()`, `we\nird.md`, `mod`. The old form returned `"we\\nird.md"` quoted |
| `git rm` failing (read-only worktree) | Raises `CF999` naming "unable to unlink" (loud, not a silent partial merge). `MERGE_HEAD` stays until the next sync, and the handler's own `reset_hard` clears it (probed `$TMPDIR/wedge`); a persistent cause loops `CF999` with no Escalation. Low |

## Verdict

**FAIL** for this round's rule: one medium finding (`R3-1`). No high finding. Four low findings.
