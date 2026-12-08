# Story 9.26 blind review, round 3

Base `a4710e9c`, fix diff head `13e989d8` (code `86553873`, docs `13e989d8`), Story base `c3955cc1`.
Lens: blind hunter. Read at `13e989d8`; tests ran only in my export,
`$TMPDIR/celestia-review-blind-9-26-r3/src`. No VM, no `tests/uat/` edit, no planning artifact touched.

Gates I ran in the export:

- `pytest runtime/celestia/shared/api/impl/test_git_cli_api.py
  runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py
  runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py
  runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py` — 205 passed, 44.57 s.
- Not run: the full 7206-test gate (recorded at `86553873`), ruff, node.

Five probes, in scratch repos under `$TMPDIR/celestia-review-blind-9-26-r3/probes*`:

1. PR #159 shape on a setup branch (docs/spec commit first, product commit second), then the new
   remedy `git reset --soft HEAD~1`: `git log --oneline main..HEAD` keeps only
   `docs(spec): add Implementation Notes…`; `git diff --name-only main...HEAD` still lists
   `.ai-aftifacts/implementation-artifacts/spec-setup.md`; `git status --porcelain` shows `A .gitignore`.
2. The same branch, `git rebase -i origin/main` with no editor and stdin `/dev/null`: Vim starts, prints
   `Vim: Warning: Output is not to a terminal`, and the process was killed at 8 s (`exit=142`).
3. `merge_keeping_ours` on `docs/two words.md`: `left == []`, content `staging`, subject
   `Merge main into staging; keep staging's Ticket Tree for docs/two words.md` — a path with a space works.
4. `merge_keeping_ours(merge, "origin/main", (), AUTHOR)` on a real conflict: `left == ['docs/a.md']`,
   `git status --porcelain == ""` — the abort path and the empty-`paths` commit are sound.
5. Write guard against `/tmp`: `inside_worktree(...) == False`, `may_write(Role.DEV, …, '/tmp/notes.md') == False`;
   the allowed outside folder is `/tmp/claude-<uid>/<slug>/<session>/scratchpad` (`scratchpad.py:1-3`).

## Findings

| # | Sev | Where | One line |
| --- | --- | --- | --- |
| H1 | high | `push_own_branch_usecase.py:102-103` | The new remedy drops the tip (the product commit) on PR #159's shape, keeps the offending commit, and no longer says to re-commit product files |
| M1 | medium | `bmad-custom/bmad-build-auto.toml:21`, `skills/factory-dev/SKILL.md:69-71` | Both tell the Dev to write the notes to a file outside the worktree; the guard refuses that write (`CF210`) |
| M2 | medium | `bmad-custom/bmad-build-auto.toml:21` | The exception reads the live checkout, while the branch rules and `worktrees.json` use the recorded branch; a side branch or detached HEAD takes the feature rule and commits the spec |
| M3 | medium | `sync_staging_handler.py:268` | The mixed Escalation's `context` states "`staging` keeps its side of: X" as a fact, but the merge was aborted and nothing was kept |
| M4 | medium | `test_bmad_build_auto_override.py:133-142` | The R2-2 test is a string-presence check; it cannot fail for the rule it names, and the tracked-spec setup case is untested |
| M5 | medium | `push_own_branch_usecase.py:103` | `git rebase -i origin/main` is interactive; an Agent's shell has no editor and hangs (probe 2) |
| L1 | low | `report-9-26.md:206`, `triage-9-26-r2.md:28` | "the N+1 reads removed by R2-1" is false: `_has_ours` still runs one `git ls-files -u` per named path |
| L2 | low | `sync_staging_handler.py:255` | `kept: list[str] = ()` — a list annotation with a tuple default |
| L3 | low | `error_codes.py:227`, `designs/01-project-structure/error-codes.md:57` | The new `CF609` row says "a product file conflicts", but `_refuse_unsettled` raises the same code on a Ticket Tree-only leftover |
| L4 | low | `bmad-custom/bmad-build-auto.toml:22` | "For any other dirty path, write `status: blocked`" still sits on the `setup/` bullet that says the tree may be dirty for any reason |
| L5 | low | `git_cli_api.py:155`, `git_api.py:100` | Both docstrings still say "keep HEAD's version of each named path"; the method now acts only on paths the merge left unmerged |

### H1 — `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:102-103`

> `"Drop the commit that adds it: `git reset --soft HEAD~1` when it is the branch tip, else "`
> `"`git rebase -i origin/main`. Keep the spec uncommitted and push again.",`

The Story exists because of PR #159, which held the spec commit first and the product commit second
(`spec-9-26-…md:30-35`). On that shape the offending commit is **not** the tip, so the primary remedy
drops the wrong commit. Probe 1 shows the result: `git log --oneline main..HEAD` holds only the docs
commit, `git diff --name-only main...HEAD` still lists the spec, and the next push answers `CF202`
again. The Dev has also lost the product commit: `.gitignore` is staged, not committed.

The old message closed with "then re-commit the product files". The new one dropped that clause, so even
when the offending commit **is** the tip and that commit held product files, "Keep the spec uncommitted
and push again" ships a PR with the product work still in the index.

The tip case is the only one the UAT case exercises: `TC-9.26-01:95` has the operator commit the spec
"as its own commit" (the tip) and then reset it back. The two-commit shape is never run.

Fix: give a recipe that works from any commit position and keeps the spec file present:

1. `git reset --soft $(git merge-base origin/main HEAD)` — the branch point, never `origin/main`, so no
   newer `main` commit is reversed.
2. `git restore --staged -- <spec>` — the file stays in the worktree, untracked, which is the state the
   runner reads (`AD-23`).
3. Re-commit the product files: `git commit -m "<the product change>"`, then push.

Probe for that recipe: one product commit, `git diff --name-only main...HEAD` lists no
`.ai-aftifacts/` path, `git status --porcelain` shows `?? .ai-aftifacts/`. Keep the message short; the
three steps fit. Update the two quoted copies: `spec-9-26-…md:82` (Implementation Notes) and
`:154-155` (`## Verification`), and the UAT case's remedy read (`TC-9.26-01:16,47,95,106`).

### M1 — `bmad-custom/bmad-build-auto.toml:21` and `skills/factory-dev/SKILL.md:69-71`

> `write the notes to a temp file outside the worktree, so a backtick or `$(…)` in them is never run as a command`

> `--text "$(cat <a file outside the worktree>)"`

The Factory's own write guard refuses that file. `check_tool_use_usecase.py:84-86` denies any `Write`
path that is not inside the worktree with `CF210`, and the only outside carve-out is the session
scratchpad (`:81-83`). Probe 5: `may_write(Role.DEV, …, '/tmp/notes.md') == False`. A Dev that follows
the skill with the `Write` tool gets a denial on the one step AC 1 needs; the same Dev that writes the
file with `Bash` passes only because `Bash` writes are not path-checked.

Fix: name the allowed folder — "write it in the session's scratchpad (the temp folder Claude Code names;
the guard allows it)". The `"$(cat <file>)"` form and the 20000 cap stay.

### M2 — `bmad-custom/bmad-build-auto.toml:21`

> `read the branch with `git rev-parse --abbrev-ref HEAD`, and when it starts with `setup/`, commit nothing under `.ai-aftifacts/``

The live checkout is not the authority elsewhere. `setup_worktree.py:74-80` records that a Dev may
switch to a side branch and still own the recorded branch, and `own_branch`/`_refuse_ticket_tree_commit`
both test the **recorded** `setup/<slug>`. The template tests the checkout instead:

- a detached HEAD answers `HEAD` (probe 5 of round 2; `git rev-parse --abbrev-ref HEAD` → `HEAD`), so a
  setup Story takes the feature rule and commits the spec — then `celestia push` refuses `CF202`;
- a Dev on a side branch for a test (the R2-15-1 case) does the same.

Fix: fail closed — treat the branch as setup unless it starts with `story/`, i.e. "commit nothing under
`.ai-aftifacts/` when the branch does not start with `story/`". A feature Story is always on
`story/<id>-*`, so the rule stays exact and the false negative disappears. A pointer to the recorded
branch is better still, but the template cannot read `worktrees.json`.

### M3 — `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:268`

> `context += f" `staging` keeps its side of: {', '.join(kept)}."`

The sync has just refused; `merge_keeping_ours` never ran (`:218-230`). The Escalation's `context` is the
fact record the DM reads, and it states a keep as already done. The `CF609` text has the same shape
(`:225`, "`{spec}` stays staging's"). A DM that answers "I merged main into staging by hand" after a
plain merge has taken `main`'s side for the spec, and the next sync refuses again — the loop this Story
exists to end.

Fix: keep the fact and the instruction apart. Context: "`staging` did not move. `main` and `staging`
also changed `<spec>`, which `staging` must keep." Recommendation keeps "keep `staging`'s side for
`<spec>`". In `CF609`, make it imperative: "keep `staging`'s `<spec>`".

### M4 — `runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py:133-142`

> `keyed_on_tracked_state = "git ls-files" in on_complete` … `assert keyed_on_tracked_state is False`

The triage asked for "tracked spec + `setup/` branch → no commit; feature branch → the current commit
rule stands". The test asserts that one command name is absent and that step 3 still starts the same way.
A template that removes the conditional ("when it is any branch, commit nothing") keeps both assertions
green; the tracked-spec setup case from PR #159 is never exercised. Mutant (j) in
`report-9-26-verify.md:287` kills only the literal `setup/` word.

Fix: pin the conditional text (the "unless it starts with `story/`" clause from M2) in the wording list,
and add a case that a tracked setup spec is named as the exception. A text template cannot be executed,
so the test must pin the exact rule sentence, not a command name.

### M5 — `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:103`

> ``else `git rebase -i origin/main` ``

An interactive rebase needs an editor. Probe 2: with `EDITOR`/`GIT_SEQUENCE_EDITOR` unset and stdin
`/dev/null`, git launches Vim, prints `Output is not to a terminal`, and does not return; it was killed at
8 s. An Agent's `Bash` tool runs that way, so the fallback recipe cannot run for the caller it addresses.
`--disallow-*` and AD-26 aside, the Agent would sit in an editor or a hang.

Fix: hand out a non-interactive form, e.g. `git rebase --onto <commit>^ <commit>` after
`git log --oneline origin/main..HEAD`, and say to restore the spec file afterwards
(`git checkout <commit> -- <spec>` then `git reset -- <spec>`), or use H1's one-step recipe instead.

### L1 — `report-9-26.md:206`, `triage-9-26-r2.md:28`

> `the N+1 reads removed by R2-1, and the second-note headings (kept by R2-7's form).`

`_has_ours` still spawns one `git ls-files -u -- <path>` per named path
(`git_cli_api.py:170` → `:197`). The unmerged set is read once for the membership test, but the stage-2
test is still per path. A sync that conflicts on fifty spec files still runs fifty extra git processes.
Fix the record ("the stale-name delete is fixed; the per-path reads remain"), or index one
`ls-files -u -z` read by path as round 2 suggested.

### L2 — `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:255`

> `kept: list[str] = ()`

A tuple default under a `list[str]` annotation. `', '.join(kept)` works, but the type is wrong and the
signature invites a mutable default later. Use `kept: tuple[str, ...] = ()`, matching
`merge_keeping_ours`'s `paths: tuple[str, ...]`.

### L3 — `runtime/celestia/utils/error_codes.py:227`, `designs/01-project-structure/error-codes.md:57`

> ``main` does not merge into `staging`: a product file conflicts; the message names the files; merge by hand, push `staging`, and start again`

`_refuse_unsettled` (`:245-252`) raises `CF609` with "Ticket Tree paths could not be settled" and no
product file at all. The definition row now states a cause that one of the two raisers does not have.
Fix: "`main` does not merge into `staging`: the message names the conflicting file and the keep rule;
merge by hand, push `staging`, and start again". The design row is a planning artifact: propose it with
`bmad-correct-course` rather than editing it in the build (AGENTS.md Policy).

### L4 — `bmad-custom/bmad-build-auto.toml:22`

> `Those paths stay dirty by design, so do not treat that dirty tree as `blocked`. For any other dirty path, write `status: blocked``

On a `setup/` branch the first sentence exempts the tree "for any reason", so "any other dirty path" has
no referent there; a literal reader can still take it as "other than the spec, the unit path copies,
the notes" and end `blocked` — the R2-3 freeze. Fix: "On any other branch, a dirty path writes
`status: blocked`…", which names the branch as the condition.

### L5 — `runtime/celestia/shared/api/impl/git_cli_api.py:155`, `git_api.py:100`

> `"""Keep HEAD's version of each named path through a merge, so a Ticket Tree conflict settles (AD-7)."""`

> `"""Merge `ref` into HEAD, keep HEAD's version of each named path, then commit.`

The round-3 change is precisely that a named path the merge did not leave unmerged is **not** touched,
and a named path ours deleted is removed. The contract text still promises an action on every named
path. Say "of each named path the merge leaves unmerged", so a future caller does not pass a list and
expect a keep.

## What I checked and did not

- Read the whole round-3 diff and the wider Story diff for context: `git_cli_api`, `sync_staging_handler`,
  `push_own_branch_usecase`, `protected_path`, `git_api`, `error_codes`, the template, the skill, and the
  new tests.
- Verified by probe, not by reading: the wrong-commit outcome on PR #159's shape (H1), the interactive
  rebase hang (M5), the path with a space (holds), the empty-`paths` abort (holds), the guard's refusal
  of `/tmp` (M1), and the replacement recipe (one product commit, spec untracked, no Ticket Tree path).
- Verified as sound: the unmerged snapshot and the `if path not in unmerged` skip (no path can become
  unmerged inside the loop; only resolutions happen between the two reads), the subject naming `kept`
  only, `ls_tree -z` and its raw names, the `git rm` failure now raising `CF999` with git's stderr, the
  product-only `CF609`, the abort path leaving a clean tree, and `FACTORY_RESULT` unchanged.
- Not verified: the red-first claim for each test (report only), the full suite, the round-3 mutants, the
  UAT case run (`NOT RUN`, and its scenario 1 cannot see H1 by construction).

**Verdict: FAIL.** One high, five medium, five low. H1 is the one that matters: the AC 2 remedy is
harmful on the Story's own evidence shape, and the UAT case is written so it cannot catch it.
