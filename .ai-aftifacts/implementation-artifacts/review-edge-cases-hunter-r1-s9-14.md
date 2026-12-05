# Edge Cases Hunter — Round 1, Story 9.14

Object: `git diff 19186d1e..c7ebf6e4` on `feat/9-14-guards-judge-command` (HEAD `c7ebf6e4`).
Lens: Edge Cases Hunter only. No edits made.

Method: every scenario below was run against the changed code, not read off the diff. Python 3.14
imports `celestia.shared.domain.rules.gh_write_command` and `protected_path`; baseline answers come from
`git show 19186d1e:runtime/celestia/shared/domain/rules/gh_write_command.py`. Shell idioms in the
scenarios were confirmed valid with `/bin/bash` where the shell's own answer decides the case.

**Counts: 2 high, 5 medium, 8 low (3 accepted by design).**

## High

### E1 — A newline is not a command boundary, so a second line's `gh` write passes

- `runtime/celestia/shared/domain/rules/gh_write_command.py:107-115`, line 110:
  `        if word in SEPARATORS:`
- Failing scenario: `git status\ ngh pr merge 42` (two lines, one `Bash` call). `shlex` treats the
  newline as whitespace, so the words are `git status gh pr merge 42` and one "command" starts at
  `git`. Result: `read`. Measured: `gh_command("git status\ngh pr merge 42") -> read`; baseline was
  also `read`. The write runs.
- Why it matters now: this Story makes multi-line `Bash` normal (`celestia wiki write <<'MD'`).
  Every heredoc example is a multi-line call whose second line can be a real command once the body
  ends.
- Smallest fix: add a newline token between lexed lines, and a `\n` member to `SEPARATORS`:

  ```python
  words = [word for line in text.split("\n") for word in (*_words(line), "\n")]
  ```

  Join a line that ends with `\` back onto the next one first, or `gh pr \` + newline + ` merge 42`
  becomes a missed call.
- Real / theoretical: real, pre-existing, refused by the old code too.

### E2 — The heredoc scan is quote-unaware and matches `<<<`, so a real command line is dropped as body

- `runtime/celestia/shared/domain/rules/gh_write_command.py:30`:
  `HEREDOC = re.compile(r"<<(-?)(?:'([^']*)'|\"([^\"]*)\"|([A-Za-z0-9_]+))")`
  and `:88`: `        for dash, single, double, bare in HEREDOC.findall(line):`
- Failing scenario, bypass: three `Bash` lines in one call:

  ```text
  echo "see <<END"
  gh pr merge 42
  END
  ```

  The `<<END` inside the double quotes is read as an opener, so line 2 — a real command — is dropped
  as body and line 3 closes it. Measured: `-> read`; baseline `-> False` (denied). The write runs.
  Same bypass with a comment opener `# note <<EOF`, and with a herestring (`read x <<<END`, then
  `gh pr merge 42`, then `END`) because offset 1 of `<<<` matches `<<` + a bare word. Measured:
  `gh_command('echo hi <<<EOF\ngh pr merge 42\nEOF') -> read`.
- Failing scenario, false refusal: `grep x <<<"$y"` and `python3 - <<<"print(1)"` answer `unparseable`
  (CF209 deny), and `echo $((1<<3))` answers `unparseable`, though bash runs all three (verified).
- The docstring at `gh_write_command.py:29` says `<file` and `<<<` stay; `<<<` does not stay.
  Measured: `HEREDOC.findall('echo hi <<<EOF') -> [('', '', '', 'EOF')]`.
- Smallest fix: make the opener scan quote- and operator-aware. At minimum:

  ```python
  HEREDOC = re.compile(r"(?<![<\w])<<(?!<)(-?)(?:'([^']*)'|\"([^\"]*)\"|([A-Za-z0-9_]+))")
  ```

  and skip a match that falls inside a quoted run on its line (walk the line tracking `'`, `"` and
  `\`, or lex the line prefix with `shlex` and count its open quotes). The `(?!<)` alone closes the
  herestring bypass; the quote walk closes the quoted/comment bypass.
- Real / theoretical: real, introduced by this diff (the pre-scan is new).

## Medium

### E3 — Only `sh` and `bash` are followed; `zsh -c` and `dash -c` are not

- `runtime/celestia/shared/domain/rules/gh_write_command.py:24`: `SHELLS = frozenset({"sh", "bash"})`
- Failing scenario: `zsh -c 'gh pr merge 42'` -> `read`; `/bin/zsh` is the macOS login shell and the
  shell a session on this host gets. `dash -c 'gh pr merge 42'` -> `read`.
- Smallest fix: `SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ksh"})`.
- Real / theoretical: real, pre-existing for `zsh` (no shell recursion existed at baseline, so the
  whole class is new in effect).

### E4 — `_shell_line` stops at an option that takes a value, so `bash -o pipefail -c` is a read

- `runtime/celestia/shared/domain/rules/gh_write_command.py:143-150`, lines 146-149:

  ```
          if word.startswith("-") and not word.startswith("--") and "c" in word[1:]:
              return arguments[index + 1] if index + 1 < len(arguments) else None
          if not word.startswith("-"):
              return None
  ```

- Failing scenario: `bash -o pipefail -c 'gh pr merge 42'` -> `read` (the loop skips `-o`, then sees
  the non-flag `pipefail` and answers `None`). Same for `bash -O extglob -c '…'` and
  `bash --rcfile f -c '…'`. Measured: `bash --norc -c` -> `write`, `bash -o pipefail -c` -> `read`.
- Smallest fix: treat the value-taking options (`-o`, `-O`, `--rcfile`, `--init-file`) as consuming
  the next word, then continue scanning.
- Real / theoretical: real, introduced by this diff.

### E5 — `-c` glued to its command word is a read

- Same lines, `runtime/celestia/shared/domain/rules/gh_write_command.py:146-147`.
- Failing scenario: `sh -c'gh pr merge 42'` -> `read`. Bash accepts it: the word is `-cgh pr merge 42`
  and it runs the write. Measured: `read`.
- Smallest fix: when a flag word starts with `-c`, return `word[2:]` if it is non-empty, else the next
  word.
- Real / theoretical: real, introduced by this diff.

### E6 — A second nested shell is a silent read

- `runtime/celestia/shared/domain/rules/gh_write_command.py:31-32` and `:124-125`:
  `        if depth >= NESTED_DEPTH:` / `            return GhCommand.READ`
- Failing scenario: `bash -c "bash -c 'gh pr merge 42'"` -> `read`. Measured. The spec records this
  hole (`spec-9-14-…md:62-63`), so it is known, not fixed.
- Smallest fix: answer `UNPARSEABLE` at the depth limit when a shell with `-c` is found, not `READ`;
  a guard that cannot follow the line should refuse it. Or raise `NESTED_DEPTH` to 2.
- Real / theoretical: real, acknowledged in the spec.

### E7 — A heredoc opener with a space after `<<` is not recognised, so AC1's own shape can refuse

- `runtime/celestia/shared/domain/rules/gh_write_command.py:30` (delimiter must follow `<<` directly).
- Failing scenario: bash accepts `cat << EOF` (verified: prints the body). The parser does not, so
  `celestia wiki write << MD\nThe User's board\nMD` -> `unparseable` (CF209 deny). Two lines of body
  prose holding `;` before a `gh` word also become a false `write`, because the body is lexed as
  commands.
- Smallest fix: `<<(-?)\s*(?:'…` — allow `\s*` between the operator and the delimiter.
- Real / theoretical: real, introduced by this diff; it refuses the exact prose write that AC1 exists
  to allow, when the Agent writes a space.

## Low

### E8 — Command substitution in a quoted string, and backticks, are not followed

- `runtime/celestia/shared/domain/rules/gh_write_command.py:118-129` (command position only).
- `echo "$(gh pr merge 42)"` -> `read`; `` echo `gh pr merge 42` `` -> `read` (the token is `` `gh ``);
  `cat <(gh pr merge 42)` -> `read`. All three run the write. The unquoted `out=$(gh pr merge 42)` is
  caught (`write`). Pre-existing; the old code had the same answers.
- Smallest fix: strip `"` before lexing, or lex the text inside `$(…)` and backticks as another command
  line (one level, like `sh -c`).

### E9 — `gh` reached through a variable, an alias, `exec`, `command` or `xargs` is a read

- `runtime/celestia/shared/domain/rules/gh_write_command.py:153-162` (`_after_prefix`) and `WRAPPERS`
  at `:22`.
- `CMD=gh; $CMD pr merge 42` -> `read`; `alias g='gh pr merge'; g 42` -> `read`;
  `exec gh pr merge 42` -> `read`; `command gh pr merge 42` -> `read`; `xargs gh pr merge` -> `read`.
  Pre-existing. A function body defined on the same line is caught (`g() { gh pr merge; }; g` ->
  `write`).
- Smallest fix: add `exec` and `command` to `WRAPPERS`. `$VAR`, `alias` and `xargs` need data flow the
  parser does not have; name the limits in the docstring.

### E10 — An encoded or decoded `gh` is a read

- `runtime/celestia/shared/domain/rules/gh_write_command.py:124-127`.
- `echo Z2ggcHIgbWVyZ2UgNDI= | base64 -d | sh` -> `read`. Static analysis cannot decode this. Accepted
  by design; the guard reads the line, not data it would have to execute.

### E11 — A Unicode lookalike is a read, and also not a `gh` call

- `ɡh pr merge 42` (U+0261) -> `read`. The shell does not resolve the lookalike to `gh` either, so this
  is not a bypass. No fix needed; recorded so the next round does not re-open it.

### E12 — An empty path is inside the worktree

- `runtime/celestia/shared/domain/rules/protected_path.py:111-113`:
  `    return _relative(worktree, path) is not None`
- `inside_worktree(wt, Path(""))` -> `True`, and `Path(".")` -> `True`. A `Write` whose `file_path` is
  `""` passes the outside check and `may_write`; the filesystem then refuses it. No escape found.
- Smallest fix: `if not str(path).strip(): return False` at the top of `inside_worktree`.

### E13 — `..` and symlink escapes are handled; the remaining path gap is a `cwd` that is a subdirectory

- `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:78`:
  `            if not inside_worktree(request.worktree, Path(path)):`
- Measured against a real temporary tree: `../other/a.py` -> outside; `escape -> /etc/passwd` ->
  outside; `etcdir/passwd` -> outside; `src/../src/a.py` -> inside; absolute inside -> inside;
  `story-9-14-evil/a.py` -> outside. Correct. `request.worktree` is the hook's `cwd`, so when a session
  runs with `cwd` one level down, a write to the worktree root reports CF210 "outside your worktree"
  though it is inside. Pre-existing containment (baseline answered CF202 for the same path); only the
  sentence changed. Theoretical: Claude Code passes the session root as `cwd`.

### E14 — The check and the write are separate events (symlink swapped in between)

- `runtime/celestia/shared/domain/rules/protected_path.py:219-227` (`_relative` resolves both forms).
- The guard resolves, then Claude Code writes later; a link swapped between the two writes outside
  with a clean answer. Theoretical; no fix inside a `PreToolUse` hook.

### E15 — A CRLF heredoc is refused

- `runtime/celestia/shared/domain/rules/gh_write_command.py:93`:
  `                if (body.lstrip("\t") if dash else body) == word:`
- `cat <<EOF\r\nx\r\nEOF\r\n` -> `unparseable`. Bash also fails to close that body, so the deny matches
  the shell. Low, no action.

### E16 — `UNPARSEABLE` writes no alert (accepted)

- `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:71-72`. By design (AC2, and
  `P_ALERT.rule` has no value). Consequence: an Agent can probe the guard with unparseable lines and
  leave no record. Accepted by the Story; named here only so the Review Lead knows the deny is silent.

## Deletion check

`is_gh_write` and `_writes` are gone; the one caller moved to `gh_command`. The old fail-closed
`except ValueError: return True` became `UNPARSEABLE` -> CF209 deny, so no contract was lost. No orphan
reference found.

## Claims check

One claim in the change's own text is false: `gh_write_command.py:29` says a `<file` redirect and
`<<<` are not openers, but `<<<` is matched at offset 1 (see E2). The other claims in the docstring and
the spec hold under test: the tri-state answer, the `run` group, one nested shell level, no alert for
CF209, CF210 with the worktree sentence, and a heredoc body with an apostrophe or a `gh` in prose.
