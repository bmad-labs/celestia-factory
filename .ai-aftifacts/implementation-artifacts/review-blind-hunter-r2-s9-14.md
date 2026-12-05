# Blind Hunter review — Story 9.14, round 2

Object: `git diff c7ebf6e4..12cc2297` on `feat/9-14-guards-judge-command`; context
`git diff 19186d1e..12cc2297`. Lens: Blind Hunter only. Model: deepseek-v4.1-flash, effort high.
Session `review-blind-hunter-r2-s9-14`. No edits made.

Finding floor: diff = 29,660 bytes = 28.96 kB; sqrt(28.96) = 5.38; floor = 5; +1 = 6;
N = min(6, 10) = 6. Findings delivered: 8 (1 high, 4 medium, 3 low).

Method: read the diff, then ran the branch parser (`PYTHONPATH=runtime`) on inputs the diff does not
test. Every shell claim was checked against the real `/bin/bash`, `/bin/dash`, `/bin/ksh` and
`/opt/homebrew/bin/zsh` with a fake `gh` on `PATH` that logs each call. Each reproduction below quotes
the measured answer, parser first, real shell second.

Round-1 fixes re-checked: newline boundary, token-based `<<`, `zsh`/`dash`/`ksh`, `-o pipefail -c`,
AC4 relative paths, UAT `ROLE=po`. All hold except two rows: the value-flag fix is wrong for three
shells (F1), and the new UAT precondition counts lines, not occurrences (F5).

---

## F1 — `-C` (and `-O`, `-o` in some shells) is skipped as if it took a value, so `-c` is lost (high)

`runtime/celestia/shared/domain/rules/gh_write_command.py:25`

```python
SHELL_VALUE_FLAGS = frozenset({"-o", "-O", "-C", "--rcfile", "--init-file", "--init-command"})
```

and `:211`

```python
        if word in SHELL_VALUE_FLAGS:
            index += 2
```

`-C` is a shell option with no argument in every shell this guard names (`set -C` is noclobber), and
`-O` takes no argument in `zsh`, `-o` takes no argument in `ksh` when followed by `-c`. The skip eats the
`-c` that follows, the next word looks like a script file, and `_shell_line` answers `None`.

```text
"bash -C -c 'gh pr merge 42'"       -> read     bash runs gh
"dash -C -c 'gh pr merge 42'"       -> read     dash runs gh
"zsh -C -c 'gh pr merge 42'"        -> read     zsh runs gh
"zsh -O -c 'gh pr merge 42'"        -> read     zsh runs gh
"ksh -o -c 'gh pr merge 42'"        -> read     ksh runs gh
```

`bash -C -c 'echo A'` exits 0 and prints `A`, so `-C` consumed nothing; the write is real. R1 F5 added
the shared set to fix `bash -o pipefail -c` (still `write`), and introduced this hole.

Smallest fix: skip the next word only when it is not itself a `-c`-style flag, e.g. skip when
`arguments[index + 1]` does not match `-c*`/`*c`; or keep a per-shell table. Add one table row per form.

## F2 — A token `<<` that bash does not read as an operator still opens a body and swallows real lines (medium)

`runtime/celestia/shared/domain/rules/gh_write_command.py:142`

```python
        if word == "<<" and arithmetic == 0:
```

Two false openers are measured; `shlex` cannot tell them from the operator because it strips quotes and
escapes:

```text
"echo $[1<<2]\ngh pr merge 42\n2]"     -> read   bash runs gh (prints 16 for the shift)
"echo a \\<\\< b\ngh pr merge 42\nb"   -> read   bash runs gh
```

`$[1<<2]` is legal bash arithmetic (measured: `echo $[8<<1]` prints `16`), and `\<\<` is an escaped
literal. In both, the next word (`2]`, `b`) becomes the delimiter; when a later line equals it, the real
`gh` line between is dropped as body. Without that later line the answer is `unparseable`, so only the
triple-line shape is a bypass.

The docstring's own claim at `:53-54` — "Only a `<<` the shell itself reads opens a heredoc" — is false
for these inputs.

Smallest fix: take openers from a raw-line scan that tracks `'`, `"` and `\`, and open only at an
unescaped, unquoted `<<` (R1's quote fix stopped at quotes). Add both rows.

## F3 — A line with an even number of trailing backslashes is joined, so the next line's write is not judged (medium)

`runtime/celestia/shared/domain/rules/gh_write_command.py:112`

```python
    while line.endswith("\\") and index < len(physical):
        line = line[:-1] + physical[index]
```

A single `\` at end of line continues the line; two are a literal backslash and the newline ends the
command. The test sees only the last character, strips one backslash, and joins:

```text
"echo foo\\\\\ngh pr merge 42"   (text: echo foo\\ newline gh pr merge 42)
parser -> read
bash   -> runs gh (rc 0)
```

Smallest fix: count the trailing backslashes and join only on an odd count. Add the row.

## F4 — A quoted `((` stops a real heredoc from being dropped, so body prose answers `CF209` (medium)

`runtime/celestia/shared/domain/rules/gh_write_command.py:156-159`

```python
    if ARITHMETIC_OPEN in word:
        return depth + 1
    if ARITHMETIC_CLOSE in word:
        return max(0, depth - 1)
```

`shlex` strips quotes, so the token from `echo '(('` is exactly `((`, and the open branch wins over a
close in the same word. Arithmetic depth then stays 1, the following real `<<` is skipped, and the body
is lexed as commands. A body with an apostrophe is refused:

```text
"echo '((' ; cat <<EOF\nThe User's board is missing.\nEOF"  -> unparseable
bash                                                        -> runs, prints the body
```

`echo '((x))'` fails the same way. This is a fresh false refusal of the class AC1 exists to remove.

Smallest fix: derive the arithmetic depth from the raw line outside quoted and escaped runs (the token
text has lost that information), or compute a net count per token; add the row.

## F5 — The new UAT precondition expects `1`, but the file holds 3 matching lines (medium)

`tests/uat/testcases/TC-9.14-01-guards-judge-the-command.md:47-48`

```text
`grep -c "GhCommand.UNPARSEABLE" ".../gh_write_command.py"`
prints `1`
```

Measured on this branch: `grep -c "GhCommand.UNPARSEABLE"` prints `3` (lines 65, 71, 72 of the file).
On the correct deployed tree the precondition fails, so the case cannot start. This is the R1 row that
replaced the stale `GUARD_UNPARSEABLE` grep, and the replacement counts the wrong thing.

Smallest fix: use `grep -q "GhCommand.UNPARSEABLE" ... && echo present`, or change the expected count to
`3`.

## F6 — A quoted delimiter that starts with `-` is read as the `<<-` form (low)

`runtime/celestia/shared/domain/rules/gh_write_command.py:146`

```python
            dash = len(delimiter) > 1 and delimiter.startswith("-")
```

`<<'-EOF'` is a plain heredoc whose delimiter is `-EOF`; only the raw `<<-` operator strips tabs.
`shlex` gives `-EOF` for both, so the parser looks for a tab-stripped `EOF` and fails:

```text
"cat <<'-EOF'\nx\n-EOF"  -> unparseable
bash                     -> runs, body ends at -EOF
```

Smallest fix: read `<<-` from the raw line (the character after the operator) and strip the dash only
then. Add the row.

## F7 — The new "no alert" UAT check reads only the spool, not the runner's record (low)

`tests/uat/testcases/TC-9.14-01-guards-judge-the-command.md:111` and `:147`

```text
test ! -e "$FACTORY_HOME/spool/hooks.jsonl" || grep -c "$SESSION" "$FACTORY_HOME/spool/hooks.jsonl"
```

With the runner up, `_report` calls the runner and writes no spool line
(`check_tool_use_usecase.py:99-106`), so the check passes while a `gh-write` or `protected-path` alert
exists in the runner's `guard.alert` record. The round-1 wording named both places; the fix kept only
the spool, and scenario 4 still names both, so the case is inconsistent.

Smallest fix: also grep the runner's record for the session, or state that the step requires the runner
down.

## F8 — Two docstring claims are wider than the code (low)

`runtime/celestia/shared/domain/rules/gh_write_command.py:53-54`

```text
Only a `<<` the shell itself reads opens a heredoc; one inside a quoted
word, a here-string (`<<<`) or an arithmetic shift (`$((1<<3))`) is ordinary text.
```

False for `$[1<<2]`, `\< \<` and `${x:-<<EOF}` (F2 measured `read` and `unparseable`). And `:79`

```text
A physical line is one command line, so a newline separates commands
```

false after `|`, `&&`, `||`, where the shell continues the line, and for an even-backslash tail (F3).

Smallest fix: narrow both sentences to the forms the tests prove.

---

## Carried from round 1, not recounted

- An empty `file_path` is still inside the worktree and allowed
  (`check_tool_use_request.py:70`; R1 F11). No AC4 test covers it.
- A second nested shell is still `READ` (documented limit; R1 F4/E6).
- `exec`, `command`, `eval` and `xargs` are still not wrappers (R1 F6).
- `gh api -f` / `--input` still reads as `GET` (R1 F7).

## Highest finding

F1. `bash -C -c 'gh pr merge 42'` runs the write and the guard answers `read`, because the shared
value-flag set treats `-C` as taking an argument. The same skip loses `-c` for `dash -C`, `zsh -C`,
`zsh -O` and `ksh -o`.
