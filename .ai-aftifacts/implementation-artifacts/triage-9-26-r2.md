# Story 9.26 round 2 reviews: leader triage

Base: `a4710e9c`. Reports: `review-9-26-blind-r2.md`, `review-9-26-edge-r2.md`, `review-9-26-gap-r2.md`,
`report-9-26-verify.md` (`## Round 2`).
Each fix needs a test that fails first. This is the third review round; a high or medium finding after it stops
the loop and goes to the User.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R2-1 | blind M1, edge E2-1 | `git_cli_api.py:161-165` acts on every `paths` entry: `_has_ours` False means both "staging deleted it" and "it is not unmerged", so a stale or extra name makes `git rm -f` delete a live Ticket Tree file. Probed: `keep.md` gone, subject still claims it was kept. | Read the unmerged set once and act only on named paths that are unmerged: stage 2 present → `checkout --ours` + `add`; stage 2 absent → `rm`. A named path that is not unmerged is left alone and is **not** named in the commit subject. Tests (fail first): a named non-conflicting path keeps staging's file; the subject names only the paths actually kept; a kept path is still kept. |
| R2-2 | blind H1, edge low | `bmad-build-auto.toml:21` keys the exception on `git ls-files` (tracked-ness). A setup Story whose spec is already tracked on its branch (PR #159's shape) is not excepted, so the hand-off commits `.ai-aftifacts/` and the push answers `CF202`. | Key the exception on the branch: read `git rev-parse --abbrev-ref HEAD`; a `setup/` branch follows the setup rule whatever the tracked state. Tests (fail first): tracked spec + `setup/` branch → no commit; feature branch → the current commit rule stands. |
| R2-3 | blind M2, edge E2-2 | `bmad-build-auto.toml:22` excepts one untracked file, but the setup dispatch also copies the unit's `SPEC.md`/Epics untracked (`dispatch_story_usecase._copy_staging_file`), so a literal Dev still writes `blocked`. | On a `setup/` branch the tree may be dirty for any reason: the spec, the unit path copies, the notes. Step 4 does not apply there; say so in one sentence. Test pins the sentence. |
| R2-4 | blind M3, edge low | `git_cli_api.ls_tree` (`:302`) reads `ls-tree --name-only` without `-z`, so a C-quoted name never matches, and `plan_present`/`spec_paths` see an empty tree. | Use `-z` and split on NUL, `strip=False`, as `_unmerged` does. Test (fail first): a real repo with a non-ASCII file returns the raw name. |
| R2-5 | blind M4, edge low | `sync_staging_handler.py:239-240` labels a mixed conflict "a product file conflicts" and lists the Ticket Tree path too; the Escalation recipe tells a plain hand merge, which takes `main`'s side for the Ticket Tree path. | Name only the product paths in the `CF609` text; when a Ticket Tree path is also unmerged, the message says it stays `staging`'s and the Escalation keeps that instruction. Test (fail first): mixed conflict → the text lists `README.md` only and names the kept path as `staging`'s. |
| R2-6 | blind M5 | The AC 2 refusal tells the Dev `git reset --soft origin/main`, which stages the reversal of `main`'s newer commits (probed: `newer.txt` deleted in the staged diff). A harmful recipe in an error message is worse than none. | Tell the Dev to drop the offending commit: `git reset --soft HEAD~1` when it is the branch tip, else `git rebase -i origin/main`. The message still names the file, still says the spec stays uncommitted, and still says to push again. Update the spec's quoted text (a deviation from the pinned parenthetical; record it in `## Verification`). Test pins the new recipe and asserts the old one is gone. |
| R2-7 | edge E2-3 | `SKILL.md:70` and the template pass the notes in a double-quoted `--text`; a backtick or `$(…)` in the notes runs as a command and corrupts the note; `text` is capped at 20000. | Prescribe the safe form in both places: write the notes to a temp file outside the worktree, pass `--text "$(cat <file>)"`, keep it under 20000 characters. One test pins the `"$(cat` form and the cap sentence in the skill. |
| R2-8 | gap G1 | The API-level `if left:` in `merge_keeping_ours` has no test; mutant `left = []` leaves 129 green. | Test (fail first): a leftover unmerged path aborts the merge and returns that path. |
| R2-9 | gap G2 | The mixed-conflict product text is not pinned (mutant `product = not ticket` stays green). | Covered by R2-5's test; assert the product list explicitly. |
| R2-10 | blind low | The `git rm` return code is discarded. | Check it; a failure raises as the other git calls do. Assert with a fake or a real path that cannot be removed. |

## Not fixed, with the reason

- **file→directory conflict (a spec file on one side, a directory on the other) commits the spec under `~HEAD`
  and drops the real path**: a git corner that no Factory flow produces (a spec path never becomes a
  directory); recorded for the epic-close design pass instead of code now.
- **non-UTF-8 conflict path**: `-z` returns bytes; the CLI decodes with the locale. A non-UTF-8 path is outside
  the Ticket Tree's naming rules; accepted, noted in the spec.
- **`_has_ours` N+1 reads**: removed by R2-1, which reads the unmerged set once.
- **A second story handover note without the FR-35 headings**: the skill tells the Dev to use its own headings;
  R2-7's note form keeps that instruction.

## After the fixes

Four gates with counts at the new head, then round 3 with three fresh reviewers. If round 3 holds only low
findings, the Story closes; a high or medium stops the loop.
