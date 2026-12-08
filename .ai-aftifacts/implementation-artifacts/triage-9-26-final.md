# Story 9.26 final-batch reviews: leader triage (design correction + tests)

Base: `47ee2f32`. Reports: `review-9-26-blind-final.md`, `review-9-26-gap-final.md`,
`report-9-26-verify.md` (`## Final batch`).

The blind lens found the root cause the last three rounds were chasing: **no history rewrite belongs in this
message.** `git rebase --onto <sha> <branch>` drops every commit before the offending one (tip case: the branch
resets to `origin/main`), and the path substitution is unquoted, so a path with a space wipes the branch with
exit 0. The remedy that needs no rewrite is the one the lens verified: take the file out of the index and
commit the removal. That keeps every product commit, keeps the spec on disk and uncommitted, and makes
`main..HEAD` stop touching the path.

The note hand-over gets the same treatment: no heredoc. A note holding a line `EOF` truncates and runs the rest,
an apostrophe failed to parse under `/bin/bash` 3.2, and the one-line form shipped literally sends empty text.
Read the notes from the spec file instead, so the content is data and never shell syntax.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| F1 | blind H1 | `push_own_branch_usecase.py:104-105` `rebase --onto` drops earlier commits; tip case resets the branch to `origin/main`. Test `:378` asserts the loss. | Replace the recipe with the non-rewriting one: `git rm --cached -- "<path>"` for every offender, then `git commit -m "..."`. No `rebase`, no `reset`, no history change. The test asserts every product commit survives, the spec stays on disk and untracked, `main..HEAD` touches no Ticket Tree path, and a second push succeeds. |
| F2 | blind H2 | The path is interpolated unquoted; a space collapses the substitution. | Quote every path in the message (`"<path>"`), one `rm --cached` argument per offender. Test with a path holding a space; the printed command, run literally, must leave the branch intact. |
| F3 | blind M5 | `git log -1 <path>` picks one commit; only `offenders[0]` is handled, so the refusal repeats. | Name **every** offender path the check found and give one command covering all of them. Test with two offender paths; one run of the printed command clears both. |
| F4 | blind M1, M2, M3 | The heredoc note form: a line `EOF` truncates and executes the rest; an apostrophe fails under bash 3.2; the one-line form sends empty text. | Read the notes from the spec file: `--text "$(sed -n '/^## Implementation Notes/,$p' <spec path>)"`. Quote the spec path. Keep the 20000-character sentence (say what happens above it). Tests: the skill and the template hold the `sed` form, no `<<'EOF'`, no inline `--text "<words>"`; one test runs the form on a spec holding an apostrophe, a backtick, `$VAR` and a line `EOF`, and the recorded text matches the file. |
| F5 | blind M4 | `sync_staging_handler.py:269-270` tells the DM to take `main`'s product change; `git.md:42` leaves the resolution to the DM. | State the facts only: the merge was aborted, `staging` still holds its side of the Ticket Tree path, and a product file conflicts. Do not prescribe which side to take. Test pins the absence of the instruction. |
| F6 | gap medium 1 | The real-repo recipe test always puts the spec at `HEAD~1`, so a path-blind recipe passes. | Arrange product commit, then spec commit, then another product commit (the PR #159 shape) and one with the spec at the tip; both must end with every product commit kept. The test extracts the command **from the error message**. |
| F7 | gap medium 2 | `sync_staging_handler.py:272` the recommendation assert was lost; saying "keep `main`'s version" passes 83 tests. | Restore the assert on the recommendation's exact text and on the context's facts. |
| F8 | gap lows | The CF210/no-file sentence and the notes' cap sentence are unpinned in `SKILL.md:71-72` and `bmad-build-auto.toml:21`. | Pin each sentence. |

## Not fixed, with the reason

- A multi-offender branch that needs a second refusal after the first: F3's one command covers all offenders,
  so this closes with F3.
- The template stays prose: its behaviour is proved end to end in RETRO-9-05.
- Non-UTF-8 paths, file→directory conflicts: outside the Factory's flows; recorded for the design pass.

## After the batch

Four gates with counts, the Verifier re-runs gates and the row mutants, and the **Blind Hunter alone** reads
`47ee2f32...<new head>`. A new high finding of this class stops the Story and goes to the User.
