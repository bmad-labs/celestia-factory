# Story 9.26 final batch: Blind Hunter review

Head `47ee2f32` (code `27cf0c6b`), base `13e989d8`, Story base `c3955cc1`. Lens: what is still wrong in
this batch. An old finding appears again only when its fix is wrong.

- Own copy: `$TMPDIR/celestia-review-blind-9-26-final/` (`git archive 47ee2f32`), probes run there.
- Gates in the copy: `pytest` `7214 passed in 475.40s`. No edit to product code, `tests/uat/`, the VM or
  the planning artifacts.
- Removed my probe files from the worktree; `git status` shows no file of mine.

## Findings

| # | Severity | Where | What is wrong | Input that shows it | Fix |
| --- | --- | --- | --- | --- | --- |
| H1 | high | `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:104-105` | `git rebase --onto origin/main <offending> <branch>` replays only `<offending>..branch`, so every commit between the branch point and the offending commit leaves the branch, not just the offending one. The retained sentence cannot repair that: the dropped commits' files are gone from the worktree too. When the offending commit is the tip, the replayed set is empty and the branch is reset to `origin/main`; the whole setup work is gone. | Probe, real repo, `product → spec → product`: after the recipe `config/stack.toml` does not exist and `changed_paths("origin/main","HEAD") == (".gitignore",)`. Tip variant: `HEAD == origin/main`, `git log origin/main..HEAD` empty, exit 0. | Name the real target. Either `git rm --cached -- <path>` plus one commit (verified below: all product commits stay, spec stays on disk, push passes), or `git rebase --onto <offending>^ <offending> <branch>` when the history must not hold the spec. |
| H2 | high | `push_own_branch_usecase.py:105` | The path is interpolated raw into a shell command: `f"$(git log --format=%H -1 origin/main..HEAD -- {offenders[0]}) "`. A path with a space, `*`, `$` or a backtick splits or expands. The lookup then returns nothing, `$(...)` vanishes, and the command becomes `git rebase --onto origin/main <branch>`, where `<branch>` is the upstream: the branch is reset to `origin/main` with exit 0. Silent, total loss. | Offender `.ai-aftifacts/specs/spec-todo-cli/spec with space.md` (matches `.ai-aftifacts/specs/**`, so the guard accepts it): recipe exits 0, `HEAD == origin/main`, `config/stack.toml` gone. | Shell-quote the path in the printed text (single-quote with `'\''` escaping, or `git rev-parse --sq-quote`), and never emit a command whose second argument can collapse. |
| M1 | medium | `bmad-custom/bmad-build-auto.toml:21`, `skills/factory-dev/SKILL.md:70` | The heredoc delimiter `EOF` is not unique: a note holding a line that is exactly `EOF` ends the body there, the handover note is silently truncated, and the rest of the note runs as shell. | Note `Line one / EOF / echo PWNED > pwned.txt`: the fake CLI receives `Line one` (8 bytes), `pwned.txt` exists, `bash: Line: command not found`. | Use a delimiter a note will not hold (`EOF_HANDOVER`) and say so, or read the note from stdin, or write it to a file inside the worktree (the guard allows that, and step 4 now keeps any dirty path). |
| M2 | medium | `skills/factory-dev/SKILL.md:70`, `bmad-build-auto.toml:21` | A quoted heredoc inside `$(...)` fails to parse under `/bin/bash` 3.2 (macOS default; the shell the batch's own test uses) as soon as the body holds one apostrophe. "staging's" is normal note text. | `y="$(cat <<'EOF' / it's an apostrophe / EOF /)"` → `unexpected EOF while looking for matching \`''`, command never runs. Same text under zsh 5.9: fine. | Confirm the shell the Dev's Bash tool uses, and pick a form that works there; a file inside the worktree avoids the parser entirely. |
| M3 | medium | `bmad-build-auto.toml:21`, `SKILL.md:70`, `runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py:117-118` | The form is printed as one line with the body inline: ``--text "$(cat <<'EOF' <the notes> EOF)"``. Copied literally, the opening line is the body, the `)` is eaten, and the note is empty. The tests pin `"$(cat <<'EOF'"` and `'EOF)"'`, so the broken shape cannot be corrected without them. | Literal copy with stdin at EOF: `--text ""` (`BYTES=0`) and `bash: the: No such file or directory`. | Print a fenced block with `<the notes>` and `EOF` on their own lines; pin the line break. |
| M4 | medium | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:269-270` | ``f"\`staging\`'s version of {…} while it takes \`main\`'s product change."`` prescribes main's side for the conflicting **product** path. `designs/04-egress-api/git.md:42` gives that routing decision to the DM; the runner resolves nothing on a product path. A DM that follows the sentence drops staging's product change (a hotfix on staging, for example). | `mock_git.conflicts = [SETUP_SPEC, "README.md"]` → context ends "… while it takes `main`'s product change". | Keep the Ticket Tree instruction and drop the product clause: "keep `staging`'s version of <ticket paths>; resolve <product paths> as you decide." |
| M5 | medium | `push_own_branch_usecase.py:105` (`git log -1`) and the message at `:103` | Two shapes choose the wrong commit, or too few. (a) A second commit that touches the same path makes `-1` pick the *newest*, so more product commits are dropped than needed. (b) The message names every offender but the recipe drops only `offenders[0]`; when another offender's commit is newer, it survives and the push is refused again. | (a) `product → spec → product → spec edit` leaves only the tip. (b) `spec → epics.md`: after the recipe `git diff --name-only origin/main...HEAD` still shows `epics.md`. | Name the commit that *adds* the path (`--diff-filter=A`), and either emit one command per offender or forbid more than one in the message. |
| L1 | low | `bmad-build-auto.toml:21` | "a detached `HEAD` or a side branch in the setup worktree answers the second fact" is false for a spec that is tracked in `HEAD`. In that state neither key fires and step 3 commits the spec, which the push guard then refuses: the R3-3 loop remains for that shape. | Detached clone with the spec committed: `git rev-parse --abbrev-ref HEAD` → `HEAD`; `git cat-file -e HEAD:<spec>` → exit 0; a detached `git commit` is accepted. | Key on the worktree's *kind* (the snapshot the runner already holds), not on two git guesses. |
| L2 | low | `bmad-build-auto.toml:21-22` | The untracked-spec key over-matches: a feature branch whose spec is untracked in `HEAD` gets the whole setup exception (no spec commit, no flip, and step 4 tolerates any dirty path, so the `blocked` check is skipped). | A `story/*` branch cut before the spec was committed: `git cat-file -e HEAD:<spec>` fails → step 3 and step 4 treat it as setup. | Add the branch test: the exception needs the setup `kind`, or `setup/` in the branch name. |
| L3 | low | `sync_staging_handler.py:254-255`, `:267` | `_refuse_unsettled` calls `_ask_to_merge(head, staging_sha, paths)` with no `kept`, so its context never says whose side the Ticket Tree path keeps, although its comment claims a plain hand merge would take main's. The R3-4 sentence covers only the mixed path. | `left` non-empty from `merge_keeping_ours`: context stops at "The merge was aborted, so `staging` did not move." | Pass the left paths as `kept` too; they are staging's side by AD-7. |
| L4 | low | `spec-9-26-a-setup-pr-carries-product-files-only.md:163`, `report-9-26.md:222-223`, `:308-310` | The artifacts state the opposite of the measured behaviour: "it works at any position of that commit" (false at the tip and for a moved base) and ""re-commit the product files" is the instruction for that" (the files are not in the worktree to re-commit). | H1 and H2 probes. | Rewrite after the recipe is fixed; do not record a claim the batch's own test contradicts. |
| L5 | low | `push_own_branch_usecase.py:104-107` | When `origin/main` moved and the moved `main` touches a replayed product file, the rebase stops mid-flight: `UU stack.toml`, `hint: … git rebase --continue`, worktree left in `.git/rebase-merge`. The message promises a one-step fix and names no recovery. | Branch `P1 → spec → P2 edits stack.toml`, then `main` edits `stack.toml`: exit 1, conflict markers in the worktree. | Say what to do when the replay conflicts (`git rebase --abort` returns to the starting point), or avoid a rebase. |

## Checked, no defect

| Check | Result |
| --- | --- |
| A merge that stages a deletion only (`git diff --cached --quiet`) | Commits: `_staged()` returns 1 for a staged deletion; the merge commit is made and `old.txt` leaves the tree. |
| Paths with the same name in different case (`("docs/guide.md","docs/Guide.md")`) | Safe: `_unmerged` is read once, but the `path not in unmerged` test is case-sensitive, so the second spelling is skipped and `docs/guide.md` keeps `staging side`. |
| Exact duplicate path, dedupe `dict.fromkeys(paths)` (`git_cli_api.py:165`) | Correct, and the comment's reason is right: without it the second pass sees the path resolved, `_has_ours` false, and `git rm --force` deletes the kept file. |
| Up-to-date ref with `paths=()` | Returns `[]`, raises nothing; the two-condition guard is needed because a keep-ours merge whose tree equals `HEAD` still owes `MERGE_HEAD`. |
| `FACTORY_RESULT` line (`bmad-build-auto.toml:23`) | Unchanged, and consistent with the setup exception: `head` names the last product commit. |
| Heredoc body holding a backtick, `$VAR`, `$(…)`, a double quote or a line `EOF EOF` | Literal and safe (quoted delimiter). Under zsh, the apostrophe case is safe too. |
| A path touched by two commits, newest not the tip | All spec commits drop; the loss is product commits (H1/M5), not a leftover spec. |

## The recipe that survives, verified

`git rm --cached -- <path>` plus one commit removes the path from the tree and keeps the file in the
worktree as untracked. Probe (real repo, `product → spec → product`): the push passes,
`changed_paths("origin/main","HEAD") == (".gitignore","config/stack.toml")`, the spec still exists on
disk, and `origin/main..HEAD` keeps all four commits. Trade-off: the spec text stays in the branch
history, though not in the PR diff (the guard and the grade read the three-dot diff).

## Verdict

FAIL. H1 and H2 each lose the Dev's product work silently, and H1's new test asserts the loss as the
expected result, so the gate cannot catch it.

## Counts

high 2, medium 5, low 5 (total 12).
