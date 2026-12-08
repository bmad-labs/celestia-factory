# Story 9.26 round 3 reviews: leader triage (final batch, fresh builder)

Base: `13e989d8`. Reports: `review-9-26-blind-r3.md`, `review-9-26-edge-r3.md`, `review-9-26-gap-r3.md`,
`report-9-26-verify.md` (`## Round 3`).

Three rounds have passed. The loop stops here: a fresh builder takes this batch, then the Verification Gap
Finder and the Blind Hunter review only this diff (no third lens, no further round). The findings share one
root cause: the push refusal tries to hand the Dev a git recipe, and every recipe tried so far is wrong in one
input shape. Stop varying the recipe.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R3-1 | blind H1, edge medium, blind M5 | `push_own_branch_usecase.py:102-103`: `git reset --soft HEAD~1` drops PR #159's **product** commit (the tip) and keeps the spec commit; `git rebase -i` needs a terminal (probed: Vim hang). Probed: still refused, `.gitignore` staged only. | One recipe, non-interactive and correct for any position: `git rebase --onto origin/main <offending-commit> <branch>` (the offending commit is the one the message names). Keep "the spec stays uncommitted in the worktree" and "re-commit the product files". Ban both earlier forms. Tests: the new primitive is present; `reset --soft origin/main`, `reset --soft HEAD~1` and `rebase -i` are absent; a real-repo test drops a middle wrong commit and the push then passes. Update the spec's quoted text and its deviation note. |
| R3-2 | blind M1, edge R3-2 | The Handover Note form writes a temp file "outside the worktree"; the guard refuses it (`CF210`). Only the session scratchpad is allowed outside. | Use no file at all: `--text "$(cat <<'EOF' … EOF)"` with a quoted delimiter (no expansion, safe for backticks and `$(…)`). State it in `skills/factory-dev/SKILL.md` and `bmad-custom/bmad-build-auto.toml`; keep the 20000-character sentence. Tests pin the heredoc form in both files. |
| R3-3 | blind M2, gap M2 | The template exception keys on the live checkout branch only: a detached HEAD or a side branch on a setup worktree commits the spec and answers `CF202`. The test only greps strings. | Key on either fact: the branch starts with `setup/`, **or** the spec is untracked in `HEAD`. Say both. Tests pin both keys, and pin that the dirty-tree sentence does not require the spec to be the only dirty path. |
| R3-4 | blind M3, edge R3-3 | `sync_staging_handler` mixed Escalation `context` says "`staging` keeps its side of X" as fact although the merge was aborted; the DM can hand-merge `main`'s side. | The context says the merge was aborted, `staging` still holds its side, and the hand merge must keep `staging`'s version of the Ticket Tree path while it takes `main`'s product change. Test pins the sentence. |
| R3-5 | edge R3-4 | Up-to-date ref with `paths=()` reaches `git commit` and raises `CF999 git commit failed:` with an empty reason. | Skip the commit when nothing is staged (`git diff --cached --quiet`); return `[]`. Test (fails first): an up-to-date ref returns `[]` and raises nothing. |
| R3-6 | edge R3-5 | A duplicate name in `paths` deletes the file the first pass kept. | Dedupe `paths`, keeping first-seen order. Test. |
| R3-7 | blind low, edge low | Docstrings still say "each named path"; the `CF609` row still reads "product file" while a Ticket Tree leftover also uses `CF609`. | Docstrings say the unmerged paths it acted on. Keep `CF609` (the code the spec names); the leftover message stays distinct, and the spec records it. |
| R3-8 | gap M1 | `bmad-build-auto.toml` `$(cat …)` half unpinned in its template test. | Covered by R3-2's test. |

## Not fixed, with the reason

- **The template is prose: no test can execute its rule.** The text tests pin every sentence; the behaviour is
  proved end to end by the RETRO-9-05 journey (a setup Story must reach `done`, with no `CF202` and no
  `CF609`). Recorded in the spec's `## Verification`.
- **Non-UTF-8, file→directory conflict, octopus merge**: outside the Factory's flows; recorded for the design
  pass.

## After the batch

Four gates with counts, then the Verifier re-runs gates and the row mutants, and two lenses (Gap + Blind) read
the batch diff `13e989d8...<new head>`. Anything of a new class stops the Story and comes to the User.
