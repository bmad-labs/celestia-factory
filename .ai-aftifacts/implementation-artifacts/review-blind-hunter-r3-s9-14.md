# Blind Hunter review — Story 9.14, round 3

Object: `git diff 12cc2297..d7476728` on `feat/9-14-guards-judge-command`; context
`git diff 19186d1e..d7476728`. Lens: Blind Hunter only. Model deepseek-v4.1-flash, effort high.
Session `review-blind-hunter-r3-s9-14`. No edits made.

Finding floor: diff = 25,472 bytes = 24.87 kB; sqrt(24.87) = 4.99; floor = 4; +1 = 5;
N = min(5, 10) = 5. Findings delivered: 6 (1 high, 1 medium, 4 low).

Method: read the diff, then ran the branch rule (`PYTHONPATH` import of `gh_write_command.py` at
`d7476728`) beside the round-2 rule at `12cc2297` on inputs the new rows do not cover. Every shell
claim is measured with the real `/bin/bash`, `/bin/zsh`, `/bin/dash` and `/bin/ksh` and a fake `gh`
on `PATH` that logs each call. `r3` is the head answer, `r2` the round-2 answer, `gh_called` the
shell's measured behaviour. Round-2 rows are re-checked at the end and hold.

---

## F1 — A `#` after a subshell-closing `)` is not a comment, so a false heredoc drops the real write (high)

`runtime/celestia/shared/domain/rules/gh_write_command.py:271`

```python
    return index == 0 or line[index - 1] in " \t\n;|&("
```

A `#` that follows a `)` operator begins a comment in every shell this guard names, but `)` is not
in the set, so `_openers` keeps scanning the comment, takes its `<<EOF` as an opener, and drops every
line up to the next `EOF` — including a real write. Measured:

```text
text:  (echo a)#x <<EOF
       gh pr merge 42
       EOF
r3:    read            r2: write
bash/zsh/dash/ksh: gh_called=True
```

This is a **new regression from this commit**: `12cc2297` used `shlex` tokens, whose comment rule
covered the case and answered `write`. The mirror form `echo $(date)#x <<EOF` must stay literal,
because there the `)` closes `$(` and `#x` is glued to the word; a one-character fix is therefore
not exact. Smallest fix: track the opening paren type in `_openers` (push `subshell` for `(`, `$(`-subshell
for `$(`, pop on `)`) and treat `#` after a popped `subshell` as a comment. The one-character
fallback, add `)` to the set, fails closed: it turns `echo $(date)#x <<EOF` into a false `write`
instead of a missed write. Add the row `("(echo a)#x <<EOF\ngh pr merge 42\nEOF", GhCommand.WRITE)`.

## F2 — A comment that ends in `\` still joins the next line, so a write is swallowed (medium)

`runtime/celestia/shared/domain/rules/gh_write_command.py:116`

```python
    while trail % 2 == 1 and index < len(physical):
```

The parity fix counts backslashes but not context. A backslash at the end of a **comment** is literal:
the comment ends at the newline and the next line runs. Measured:

```text
text:  echo start # note \
       gh pr merge 42
r3:    read            r2: read
bash/zsh/dash/ksh: gh_called=True
```

The same join on a heredoc **opener** line moves the real terminator into the body and drops a later
write (`cat <<EOF # note \` / `EOF` / `gh pr merge 42` / `EOF`: r3 `read`, all shells `gh_called=True`).
Smallest fix: before joining, ask the raw scanner whether the trailing backslash sits in a comment;
skip the join when it does. One helper reused by `_openers` (comment start) is enough. The docstrings
at `:52-53` ("a backslash before the newline joins the next line") and `:82-83` ("a trailing `\`
joins the next line, as the shell does") are false for this shape. Add both rows.

## F3 — `_after_braces` ignores quoting, so a quoted `}` in `${…}` desyncs the scan and a read is refused (low)

`runtime/celestia/shared/domain/rules/gh_write_command.py:212-215`

```python
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
```

The scan counts braces without the quote state, so a quoted `}` closes the expansion early; the rest
of the line is then read as quoted text, the real heredoc is missed, and the body is judged. Measured:

```text
text:  echo ${x:-'}'} <<EOF
       It's prose.
       EOF
r3:    unparseable      r2: read
bash/zsh: gh_called=False, prints }
```

`r2` allowed it; `r3` refuses a benign read with `CF209`. Smallest fix: give `_after_braces` the same
quote skip `_openers` already has (call `_after_quote` when `char in ("'", '"')`). Add the row.

## F4 — A value flag whose value starts with `-` and holds `c` is taken as `-c` (low)

`runtime/celestia/shared/domain/rules/gh_write_command.py:324`

```python
            takes_value = index + 1 < len(arguments) and not _command_flag(arguments[index + 1])
```

`_command_flag` (`:344`) answers true for any `-`word holding `c`, so the lookahead skips a legitimate
value and the next word is taken as the command. Only the `--` file/command flags can carry such a
value; `-o` and `-O` cannot. Measured:

```text
text:  bash --rcfile -config -c 'gh pr merge 42'
r3:    read            r2: write
bash:  gh_called=True (rc 0)
```

Same for `--init-file` and `--init-command`. This is a new regression from this commit. Smallest fix:
consume the next word unconditionally after `--rcfile`, `--init-file` and `--init-command`; keep the
`_command_flag` lookahead for `-o` and `-O` only. Add the row.

## F5 — ANSI-C quoting (`$'…\'…'`) is not tracked, so a normal quoted argument is `UNPARSEABLE` (low)

`runtime/celestia/shared/domain/rules/gh_write_command.py:185-195`

```python
def _after_quote(line: str, index: int, quote: str) -> int:
    """The index after the closing quote; the line's lex already proved every quote closes."""
```

`$'…'` is a standard form, not an obfuscation, and a backslash-escaped quote inside it is common in
messages: `git commit -m $'fix: don\'t break'`. The raw scan starts at the `'` after `$` and closes at
the escaped quote, and `shlex` desyncs the same way, so the line has no closing quote. Measured:

```text
text:  git commit -m $'fix: don\'t break' --allow-empty
r3:    unparseable      r2: unparseable     bash: runs (no gh)
```

Pre-existing, but the new scan is the place that now owns quote state. Smallest fix: one normalizer
that rewrites each `$'…'` to its literal before `_words`, shared with `_after_quote`; if a fix is not
in scope, name `$'…'` in the spec's "Accepted risk" paragraph, which today lists only obfuscated
sequences. Add the row.

## F6 — The `_line_words` docstring still says openers come from tokens (claim, low)

`runtime/celestia/shared/domain/rules/gh_write_command.py:83-84`

```text
    next line, as the shell does. Heredoc openers come from the line's own tokens, so quoting, a
    here-string and an arithmetic shift need no second rule.
```

The code at `:97` calls `_openers(line)` on the raw line; the token rule was removed by this commit.
The sentence is the round-2 claim that the round-3 fix was written to retire, and it now describes
the opposite mechanism. A reader who trusts it will change the raw scan back to tokens. Smallest fix:
replace it with the `_openers` wording ("openers come from a raw-line scan that tracks quotes,
escapes, comments, `$((…))`, `$[…]` and `<<<`") and drop the duplicated "trailing `\`" claim that F2
falsifies.

---

## Round-2 rows re-checked at this head (all hold)

| Round-2 row | Measured at `d7476728` |
| --- | --- |
| F1 `-C` value flag | `bash -C -c`, `dash -C -c`, `zsh -C -c`, `zsh -O -c`, `ksh -o -c`, `bash -O extglob -c`, `sh -ce`, `sh -cl` all `write`; the shells run the command. |
| F2 quoted `<<`, `$[…]`, `\< \<` | `grep -F '<<'` / `"<<"`, `$[1<<2]`, escaped `<<` all find the later write; bash matches. |
| F3 even backslash tail | `echo done \\` + `gh pr merge 42` is `write`; bash runs `gh`. |
| F4 quoted `((` / `$((…))` | quoted arithmetic no longer masks the heredoc; bash matches. |
| F6 quoted `-` delimiter | `cat <<'-EOF'` ends at `-EOF`; bash matches. |
| UAT precondition | `grep -c "GhCommand.UNPARSEABLE"` on this head prints `3`; `CF209` is `GUARD_UNPARSEABLE`; the case pins `ROLE=po` and reads the spool with the runner stopped. |

## Checked, no finding

- `[[ 'a' == '<<' ]]` now recovers where `r2` said `unparseable`; bash matches.
- `$'a'`, `$"a"`, `${x:-<<EOF}`, `<<<x`, `echo $(date)#c`, `echo a\#c`, `x=#c` all match the shell.
- `let x=1<<2` is a real heredoc in the shell (`1` + `<<` + `2`); `unparseable` is correct.
- `bash -o pipefail -c`, `bash --norc -c`, `env bash -c`, `sudo bash -c` keep the write.
- `_delimiter` stops at every operator that ends a shell word; `<<- EOF` and `<< -EOF` split correctly.
- No removed contract beyond the regex constant; `r2`'s `_arithmetic_depth` is fully replaced.

## Not covered

- A second nested shell (`zsh -lc "bash -c '…'"`), documented limit.
- `${x:-$(cat <<EOF … )}` (a real heredoc inside an expansion) and a heredoc inside double-quoted
  `$(…)` stay token-level limits; the spec's accepted-risk paragraph covers the class.
- A live court run; `TC-9.14-01` is `NOT RUN`.
