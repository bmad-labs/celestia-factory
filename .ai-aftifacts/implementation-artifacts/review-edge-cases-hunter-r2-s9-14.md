# Edge Cases Hunter — Round 2, Story 9.14

Object: `git diff c7ebf6e4..12cc2297` on `feat/9-14-guards-judge-command`; context
`git diff 19186d1e..12cc2297`. Lens: Edge Cases Hunter only. No edits made.

Method: every row was run against the branch tree (`PYTHONPATH=runtime`, Python 3.14) and the shell's
own answer was taken from `/bin/bash` or `/bin/zsh`, never assumed. Baseline answers come from
`git show 19186d1e:.../gh_write_command.py` (`is_gh_write`).

**Counts: 2 high, 2 medium, 1 low.**

Round-1 rows are not repeated. Two findings below are the round-1 fix being wrong, not a new class:
H1 is the quote-aware `<<` fix, M1 is the "trailing `\` joins the next line, as the shell does" fix.

---

## High

### H1 — A quoted `<<` word is still read as a heredoc opener, so later lines are dropped

- `runtime/celestia/shared/domain/rules/gh_write_command.py:142`:
  `        if word == "<<" and arithmetic == 0:`
- Failing scenario (guard hole, measured):

  ```text
  grep -F '<<' src/a.md
  gh pr merge 42
  src/a.md
  ```

  `shlex` removes the quotes, so `'<<'` arrives as the token `<<`
  (`_words("grep -F '<<' src/a.md") -> ['grep', '-F', '<<', 'src/a.md']`). `_heredocs` takes the next
  word, `src/a.md`, as the closing word and drops every line until a line equals it, so the real write
  on line 2 is body. Measured: `gh_command(...) -> read`; the use case then allows the call. Bash runs
  `gh pr merge 42` (verified). The same works with `"<<"` and with `echo '<<' x` as line 1.
- Why it is the round-1 fix: round 1 measured the old regex and this shape passed because
  `<<(-?)('…'|"…"|word)` found no match there; baseline `is_gh_write -> False` for another reason
  (line 2 was never judged). The new token rule makes the opener out of a quoted word.
- Smallest fix: get the opener from a lex that keeps quoting. `shlex.shlex(line, posix=False)` leaves
  `'<<'` as a quoted token, so only a bare `<<` matches. Or keep a `posix=True` lex and drop the
  opener rule when the raw line has no `<<` outside quotes and not glued to a word.
- Real / theoretical: real, introduced by this commit (the new token rule).
- Test that would catch it: `("grep -F '<<' a\ngh pr merge 42\na", GhCommand.WRITE)`.

### H2 — A combined `-c` flag is taken as the command line, so `bash -ce '…'` is a read

- `runtime/celestia/shared/domain/rules/gh_write_command.py:217-219`:
  `        if word.startswith("-c"):` / `            if len(word) > 2:` / `                return word[2:]`
- Failing scenario (guard hole, measured): `bash -ce 'gh pr merge 42'` -> `read`. Bash reads `-ce` as
  `-c -e` and runs the next word as the command (verified: `bash -ce 'echo CE_RAN'` prints `CE_RAN`).
  The parser returns `word[2:]` = `"e"` and judges the command `e`. Same for `-cl`, `-cE`, `zsh -ce`.
  The mirror form `-ec` is handled, because it ends with `c`, so the hole is asymmetric.
- Smallest fix: only treat a glued tail as the command when the tail is not shell letters, or better,
  follow the shell rule: a flag word is a set of single-letter flags; take the next word as the command
  when the word holds `c` and does not end with `c`:

  ```python
  if word.startswith("-") and not word.startswith("--"):
      if word.endswith("c"):
          return arguments[index + 1] if index + 1 < len(arguments) else None
      if "c" in word[1:]:
          return arguments[index + 1] if index + 1 < len(arguments) else None
  ```

  A glued `-c'…'` then needs its own branch before this, since `sh -c'gh …'` arrives as one word
  `-cgh pr merge 42`, whose tail holds a blank.
- Real / theoretical: real, introduced by this commit (the glued-`-c` branch).
- Test that would catch it: `("bash -ce 'gh pr merge 42'", GhCommand.WRITE)`.

---

## Medium

### M1 — `\\` at end of line joins the next line, but the shell does not

- `runtime/celestia/shared/domain/rules/gh_write_command.py:112`:
  `    while line.endswith("\\") and index < len(physical):`
- Failing scenario (guard hole, measured):

  ```text
  echo done \\
  gh pr merge 42
  ```

  Two backslashes: the first escapes the second, so no continuation, and bash runs both lines
  (verified: prints `done \` then the next line). `_continued` joins them anyway, drops one backslash,
  and lexes `echo done \gh pr merge 42` as one `echo` command -> `read`. The write runs. Four
  backslashes behave the same. An odd count is correct (`gh pr \` + ` merge 42` -> `write`).
- Smallest fix: continue only when the trailing run of backslashes is odd:

  ```python
  tail = len(line) - len(line.rstrip("\\"))
  while tail % 2 == 1 and index < len(physical):
  ```

  (recompute `tail` after the join). A `\` at end of line inside a single quote is also literal in the
  shell; the odd-count rule does not cover it, but no miss was found for that shape, because the
  quoted text is swallowed in both readings.
- Real / theoretical: real, introduced by this commit (the continuation loop).
- Test that would catch it: `("echo done \\\\\ngh pr merge 42", GhCommand.WRITE)`.

### M2 — `-C` is not a value-taking shell flag, so `bash -C -c '…'` skips the real `-c`

- `runtime/celestia/shared/domain/rules/gh_write_command.py:25`:
  `SHELL_VALUE_FLAGS = frozenset({"-o", "-O", "-C", "--rcfile", "--init-file", "--init-command"})`
  and `:211-212` (`if word in SHELL_VALUE_FLAGS: index += 2`).
- Failing scenario (guard hole, measured): `bash -C -c 'gh pr merge 42'` -> `read`. `-C` is noclobber
  in bash, zsh and sh and takes no value; `bash -C -c 'echo C_RAN'` and `zsh -C -c 'echo ZC_RAN'` both
  run the command (verified). The parser consumes `-C` plus `-c`, then stops on the command word and
  answers `None`.
- Smallest fix: remove `-C` from `SHELL_VALUE_FLAGS`. The other four are real value flags
  (`-o`/`-O` for bash and zsh, `--rcfile` bash, `--init-file`/`--init-command` zsh).
- Real / theoretical: real, introduced by this commit (the value-flag set).
- Test that would catch it: `("bash -C -c 'gh pr merge 42'", GhCommand.WRITE)`.

---

## Low

### L1 — A quoted `$((…))` word holds both parentheses, so the depth never returns to zero on that line

- `runtime/celestia/shared/domain/rules/gh_write_command.py:156-157`:
  `    if ARITHMETIC_OPEN in word:` / `        return depth + 1`
  (`ARITHMETIC_CLOSE` is only tested when the open test fails, line 158).
- Failing scenario (false refusal, measured): `echo "$((1))" ; cat <<EOF` — the quoted word `$((1))`
  holds `((` and `))`, so the depth stays 1 and the real `<<EOF` on the same line is not an opener.
  Body lines are then judged as commands: a body with `It's prose` answers `unparseable` (CF209 deny),
  and one with `Do not run; gh pr merge is prose` answers `write` (CF204 deny, plus an alert). Both are
  valid commands that the shell runs without a `gh` call.
- Smallest fix: close first when a word holds both, e.g. compare the counts in one token:

  ```python
  opens = word.count(ARITHMETIC_OPEN)
  closes = word.count(ARITHMETIC_CLOSE)
  return max(0, depth + opens - closes)
  ```

  (a token can hold more than one of each only as `$((…$((…))…))`, where the count is right).
- Real / theoretical: real; a quoted arithmetic expression and a heredoc on the same line is rare, and
  the answer is a deny, not a pass.
- Test that would catch it: `('echo "$((1))" ; cat <<EOF\nIt\'s prose\nEOF', GhCommand.READ)`.

---

## Checked, no finding

- `<<` opener whose delimiter is on the next line: `cat <<\` + `EOF` is joined and read (`write` when a
  write follows); `cat <<` + newline + `EOF` is `unparseable`, and bash also refuses it.
- `zsh -c 'echo $(gh pr merge 42)'` -> `write`; unquoted `${x:-$(gh pr merge 42)}` -> `write`
  (the `(` separator makes `gh` command position). The quoted `${x:-$(…)}` is round-1 E8, unchanged.
- `if …; then gh …; fi`, `case $x in a) gh …;; esac`, `while …; do gh …; done` -> `write`.
- Here-string `<<<` and a here-string holding a newline: `<<<` is one token and is not an opener;
  the newline inside it joins as a quoted line.
- CRLF: plain lines are judged (`gh pr merge 42\r\n` -> `write`); a CRLF heredoc is still
  `unparseable`, which is round-1 E15 (accepted, bash also cannot close it).
- `..` with a symlinked parent: `_relative` keeps both the written and the resolved form, so
  `link/../../etc/passwd` and `etcdir/passwd` -> outside. Round-1 E13/E14 hold; no new gap.
- `cd` before the write: the Write path is resolved against `request.worktree` (`check_tool_use_usecase
  .py:78`), never the process cwd; a `cd` in an earlier Bash call does not enter this check. Round-1
  E13's subdirectory-`cwd` note stands; no new gap.

## Deletion check

No removed code in this range beyond the regex constant and `_without_heredocs`; the tri-state answer,
the `run` rows and the CF204/CF209 branches are all re-established. No orphan reference found.

## Claims check

Two claims in the new docstring are false: "Heredoc openers come from the line's own tokens, so
quoting … need no second rule" (H1: a quoted `<<` is an opener) and "a trailing `\` joins the next
line, as the shell does" (M1: an even run does not). The other claims hold under test: one physical
line is one command line, `<<<` and a shift are text, one nested shell level, and `zsh`/`dash`/`ksh`
with flags in front are followed.
