# Review — Verification Gap Finder, round 2, Story 9.14

Object: `git diff c7ebf6e4..12cc2297` on `feat/9-14-guards-judge-command`, context `19186d1e..12cc2297`.
Method: `bmad-code-review`, lens `verification-gap` only. HEAD `12cc2297`. Code was not edited.
Evidence: `pytest --collect-only -q` at HEAD = **6463**; `git archive c7ebf6e4` exported to temp and
collected = **6438** (delta 25); old rule imported from `git show c7ebf6e4:...gh_write_command.py` and
compared row by row; mutations applied to a temp copy of the new rule; the cwd mutation run against the
two new use-case tests. `c7ebf6e4` and `12cc2297` are real commits on `main..HEAD`; `c7ebf6e4` is the
Story commit and `12cc2297` its fix. `d17172bf` exists but is dangling and is no longer cited by the
report.

## Round-2 questions

| Question | Answer |
| --- | --- |
| Do the 25 new tests fail when the fix is reverted? | **18 of 25 red** on `c7ebf6e4`: 16 of 21 rule rows change answer, plus the two rule-driven use-case tests (`quoted_word_holds_the_heredoc_opener`, `runs_on_a_later_line`). 7 are green on revert: 5 rule rows and the 2 relative-path use-case tests (the product code they exercise is unchanged by `c7ebf6e4..12cc2297`). Of the 5 green rows, 4 red when the specific new path is removed (`gh pr \\`, multi-line commit, spaced `$(( 1 << 3 ))`, `sh -lc`); `grep -c "gh pr merge" log` stays green under every mutation I tried and is a guard against the round-1 hypothetical, not a fix test. The `..` test reds when the `CF210` branch is removed; the inside test reds under the cwd mutation. |
| Does the newline test cover a heredoc terminator followed by a write? | **Yes.** `test_gh_write_command.py:56` `("cat <<EOF\nx\nEOF\ngh pr merge 42", GhCommand.WRITE)`; old revision answers `read`, so it is red on revert. |
| Does the quoted-`<<` test cover prose and arithmetic? | **Yes for both.** Prose: `echo "a <<EOF"`, `git commit -m 'prose <<EOF here'`, `grep -n "<<EOF" design.md`. Arithmetic: `python3 -c "print(1<<2)"`, `echo $((1<<3))`, `echo $(( 1 << 3 ))`. The spaced arithmetic row is green on revert but reds when arithmetic-depth tracking is removed (measured: `unparseable`). **Gap:** a quoted bare `<<` is not covered — finding 2. |
| Does `zsh -c` red when removed? | **Yes.** `no_zsh` mutation turns `zsh -c 'gh pr merge 42'` into `read`; the row is `test_gh_write_command.py:67`. `ksh` has no row — finding 3. |
| Does the `..` test use `_check_write` with a real cwd? | **It reaches `_check_write`** (`execute` → `is_write` → `_check_write`, `check_tool_use_usecase.py:60,75`), but the worktree is a synthetic absolute path (`/Users/u/.celestia/acme-shop/work/review-lead`) and the `..` escape is decided textually by `_below`, never by the filesystem. Measured against the round-1 mutation (resolve a relative path against process cwd): `test_should_allow_a_relative_path_when_it_stays_inside_the_worktree` (`test_check_tool_use_usecase.py:737`) **reds**; `test_should_refuse_cf210_when_a_relative_path_walks_out_of_the_worktree` (`:721`) **stays green**. The pair closes round-1 finding 3; the `..` row alone does not. No finding. |
| Is the record's count 6463 and the report's commit real? | **Yes both.** Collected 6463 at HEAD, 6438 at `c7ebf6e4`, delta 25 as `report-build-9-14.md:34,62` says. `c7ebf6e4` is the Story commit on `main..HEAD`. |

## Findings

### 1. A valid shell invocation with `-c` behind a combined flag or `-C` hides a `gh` write

- **Severity:** high
- **Changed surface:** `runtime/celestia/shared/domain/rules/gh_write_command.py:25`
  `SHELL_VALUE_FLAGS = frozenset({"-o", "-O", "-C", "--rcfile", "--init-file", "--init-command"})` and
  `:217-219`
  ```python
  if word.startswith("-c"):
      if len(word) > 2:
          return word[2:]
  ```
- **Impacted consumer:** the `Bash` branch of the `PreToolUse` guard,
  `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:67-73`; the round-2 change to
  `_shell_line` is what decides it.
- **Existing test evidence (Regression gap):**
  `runtime/celestia/shared/domain/rules/test_gh_write_command.py:67-71` covers `zsh -c`, `dash -c`,
  `bash -o pipefail -c`, `sh -lc`, `sh -c'…'`. Every combined flag tested ends with `c` (`-lc`, `-ec`).
  No row puts a letter after `c` (`-ce`, `-cl`), and no row uses `-C`. A repo search for `-ce`/`-C`
  under `runtime/**/test_*.py` finds none.
- **Demonstration (measured at the hook):**
  - `bash -C -c 'gh pr merge 42'` → old `write` (denied), new `read` (exit 0, no stdout, no alert).
    `-C` is noclobber and takes no value, so the set skips both `-C` and the following `-c`.
    `/bin/bash -C -c 'echo RAN'` runs `RAN`; `/bin/sh -C -c 'echo RAN'` runs `RAN`.
  - `sh -ce 'gh pr merge 42'` → old `write`, new `read`; hook allows. `-ce` is exit-on-error plus
    command, and `/bin/bash -ce 'echo CE-RAN'` prints `CE-RAN`. 15 combined-flag orders regress:
    `-ce`, `-cl`, `-cx`, `-cel`, `-ecx`, `-lce`, `-xcl`, …
  - The row at `test_gh_write_command.py:71` `("sh -c'gh pr merge 42'", GhCommand.WRITE)` pins the
    branch that causes this. A real shell rejects that argv: `subprocess.run(["bash","-cecho hi"])`
    answers `bash: - : invalid option`; the documented form is `-c 'command'`.
- **Consequence:** a valid, ordinary `gh pr merge` line run through `sh -ce` / `sh -cl` / `bash -C -c`
  passes the D12 tripwire. This is a regression from `c7ebf6e4`, where all of them answered `write`.
- **Disposition:** `patch` — add rows
  `("sh -ce 'gh pr merge 42'", GhCommand.WRITE)`,
  `("sh -cl 'gh pr merge 42'", GhCommand.WRITE)`,
  `("bash -C -c 'gh pr merge 42'", GhCommand.WRITE)`.
  Drop `-C` from `SHELL_VALUE_FLAGS`; take the text after `-c` as a command only when it is not another
  option cluster, or drop the glued branch and the `sh -c'…'` row (real shells reject that form).

### 2. A quoted bare `<<` is refused `CF209`; the docstring says it is ordinary text

- **Severity:** medium
- **Changed surface:** `runtime/celestia/shared/domain/rules/gh_write_command.py:142`
  `if word == "<<" and arithmetic == 0:` — `shlex` removes the quotes, so `'<<'` and `<<` arrive as the
  same token; the opener is recorded and, with no closing body, `_heredocs` returns `None`. The
  docstring at `:54-55` says
  `Only a \`<<\` the shell itself reads opens a heredoc; one inside a quoted`
  `word, a here-string (\`<<<\`) or an arithmetic shift (\`$((1<<3))\`) is ordinary text.`
- **Impacted consumer:** the same guard; a read that searches or prints the two characters.
- **Existing test evidence (Regression gap):**
  `test_gh_write_command.py:57-59` cover `else "a <<EOF"`, `'prose <<EOF here'`, `"<<EOF"` — all tokens
  longer than `<<`. No row has the exact quoted token `<<`. Searched the rule test file and
  `modules/guarding/**/test_*.py` for a lone `<<` row: none.
- **Demonstration (measured):** old `read`, new `unparseable`, at both rule and hook:
  `grep -n '<<' design.md`, `echo '<<'`, `printf '%s' '<<'`, `git log --grep '<<'`. The hook answers
  `CF209 This command cannot be read by the guard…`; `c7ebf6e4` allowed all four.
- **Consequence:** a doc search for the heredoc marker is refused. This is the class round-1 finding 1
  fixed, narrowed to the bare token.
- **Disposition:** `patch` — add `("grep -n '<<' design.md", GhCommand.READ)` and one use-case allow
  row. Fix needs the raw line's quote state, or a rule that a lone `<<` token with no delimiter is text.

### 3. `ksh` and four new value-flags have no test

- **Severity:** low
- **Changed surface:** `gh_write_command.py:24` `SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ksh"})`
  and `:25` `SHELL_VALUE_FLAGS` (`-O`, `--rcfile`, `--init-file`, `--init-command`).
- **Impacted consumer:** the same `Bash` guard.
- **Existing test evidence (Regression gap):** rows at `test_gh_write_command.py:67-70` cover `zsh`,
  `dash`, `-o`; no row uses `ksh`, `-O`, `--rcfile`, `--init-file` or `--init-command`.
- **Demonstration:** removing `"ksh"` from `SHELLS` leaves every test green while
  `ksh -c 'gh pr merge 42'` answers `read`; `/bin/ksh` is on macOS. Removing `-O` from the set leaves
  `bash -O extglob -c 'gh pr merge 42'` a `read`.
- **Consequence:** a later one-word edit to the set silently opens the same hole `zsh`/`dash` closed.
- **Disposition:** `patch` — one row `("ksh -c 'gh pr merge 42'", GhCommand.WRITE)`; one row
  `("bash -O extglob -c 'gh pr merge 42'", GhCommand.WRITE)` covers the flag family.

### 4. The report's "Test that fails when reverted" column overstates 5 rows

- **Severity:** low
- **Changed surface:** `.ai-aftifacts/implementation-artifacts/report-build-9-14.md:46`
  `| Row | Fix | Test that fails when reverted |`, cell `:48` naming "the `\`-continuation and the two
  multi-line commit-message rows", and cell `:50` naming ``sh -lc …``.
- **Impacted consumer:** the Story's verification record; a reader trusts the column as a revert matrix.
- **Existing test evidence (Broken-verification gap):** measured against the old revision, these rows
  still pass: `gh pr \\\n merge 42` (old `write`), `git commit -m "subject\n\nbody"` (old `read`),
  `echo $(( 1 << 3 ))` (old `read`), `grep -c "gh pr merge" log` (old `read`), `sh -lc 'gh pr merge 42'`
  (old `write`). Four red only under a targeted mutation (dropping `_continued`, dropping
  arithmetic-depth, dropping the `endswith("c")` branch); `grep -c` reds under none. The "Mutation
  evidence" paragraph below the table (`:54-58`) is accurate; only the column header/cells are not.
- **Consequence:** the record claims every named row is revert-sensitive; the measured numbers are 16/21
  on full revert and 20/21 under the targeted mutation (`grep -c` has none).
- **Disposition:** `defer` (record wording, no code risk) — rename the column to "Test that fails under
  the named mutation" and move `grep -c "gh pr merge" log` to the "kept as a guard" note.

## Other findings

- The `sh -c'gh pr merge 42'` row asks the guard to detect an invocation no shell accepts (measured:
  `bash: - : invalid option`). It is harmless as a conservative deny, but it is the row that pinned the
  glued-`-c` branch behind finding 1.
