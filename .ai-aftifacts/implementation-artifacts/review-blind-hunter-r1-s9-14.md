# Blind Hunter review — Story 9.14, round 1

Object: `git diff 19186d1e..c7ebf6e4` (`feat/9-14-guards-judge-command`). Lens: Blind Hunter only.
Model: deepseek-v4.1-flash, effort high. Session `review-blind-hunter-r1-s9-14`. No edits made.

Finding floor: diff = 48,878 bytes = 47.73 kB; sqrt(47.73) = 6.91; floor = 6; +1 = 7; N = min(7, 10) = 7.
Findings delivered: 14.

Method: read the diff, then ran the parser and the guard on inputs the diff does not test. Every
reproduction below was executed against the branch tree (`PYTHONPATH=runtime`) and its verdict is quoted.

---

## F1 — A command on line 2 of a Bash call is never judged (high)

`runtime/celestia/shared/domain/rules/gh_write_command.py:110`

```python
        if word in SEPARATORS:
```

`shlex(..., whitespace_split=True)` returns `\n` as whitespace, not as a token, and `\n` is not in
`SEPARATORS` (line 20). Words from every line therefore land in one command list, and only its first word
is examined.

```text
'git status\ngh pr merge 42'        -> read
'gh pr view 42\ngh pr merge 43'     -> read
'cat <<EOF\nx\nEOF\ngh pr merge 42' -> read
```

Pre-existing (the old `_commands` is the same) but this diff rewrites the parser and claims a verdict for
"a `Bash` command line". A normal multi-line script with a write on any line but the first is allowed.

Smallest fix: after `_without_heredocs`, lex each physical line separately and merge the per-line verdicts
(`WRITE` wins, then `UNPARSEABLE`). `tests/.../test_gh_write_command.py` has no multi-line read-then-write
row, so nothing catches this.

## F2 — Heredoc detection is textual, so a quoted `<<` swallows later real commands (high)

`runtime/celestia/shared/domain/rules/gh_write_command.py:282` and the pattern at line 30

```python
        for dash, single, double, bare in HEREDOC.findall(line):
```

```python
HEREDOC = re.compile(r"<<(-?)(?:'([^']*)'|\"([^\"]*)\"|([A-Za-z0-9_]+))")
```

`findall` sees `<<` inside a double-quoted argument, inside a comment, in a here-string, and in arithmetic
shift. A match is then treated as an opener and the following lines are dropped as body.

```text
'git commit -m "see <<EOF docs"\ngh pr merge 42\nEOF' -> read
'cat <<<x\ngh pr merge 42\nx'                         -> read
'cat <<EOF\nx\nEOF\ngh pr merge 42'                   -> read   (F1 again)
```

The first two are guard holes: bash runs `gh pr merge 42` on the second line; the guard dropped it. The
regex also fires on `$((1<<2))` (see F8).

Smallest fix: take openers from `shlex` tokens (`<<` and `<<-` arrive as punctuation words) and drop the
lines after each until its word, instead of regexing raw text; if the regex stays, require `(?<!<)<<(?!<)`
and skip matches inside quote runs.

## F3 — `zsh -c` is not a shell to the guard (high)

`runtime/celestia/shared/domain/rules/gh_write_command.py:24`

```python
SHELLS = frozenset({"sh", "bash"})
```

zsh is the default login shell on the guest and on macOS; `dash` and `ksh` are also POSIX shells.

```text
"zsh -c 'gh pr merge 42'" -> read
```

The `-c` follow added by this Story is therefore one word away from being useless.

Smallest fix: `SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ksh"})`.

## F4 — Declining to follow a nested shell answers "allow" (medium)

`runtime/celestia/shared/domain/rules/gh_write_command.py:124`

```python
        if depth >= NESTED_DEPTH:
            return GhCommand.READ
```

```text
'bash -c \'bash -c "gh pr merge 42"\'' -> read
```

The spec records this as a known limit, but the answer chosen for a line the guard declines to inspect is
`READ`, the same answer as a proven read. Fail-closed would answer `UNPARSEABLE` (`CF209`), which the hook
already denies with a message that tells the Agent how to proceed.

Smallest fix: return `GhCommand.UNPARSEABLE` at the depth limit, and keep `READ` only for the "runs a file"
case that was actually inspected as a non-shell.

## F5 — `_shell_line` breaks on a flag that takes a value (medium)

`runtime/celestia/shared/domain/rules/gh_write_command.py:145-150`

```python
        if word.startswith("-") and not word.startswith("--") and "c" in word[1:]:
            return arguments[index + 1] if index + 1 < len(arguments) else None
        if not word.startswith("-"):
            return None
```

```text
"bash -o pipefail -c 'gh pr merge 42'" -> read
```

`-o` is skipped as a flag, then `pipefail` does not start with `-`, so the loop answers "runs a file" and
the nested line is never lexed. `-O extglob`, `-C`, `--rcfile` fail the same way.

Smallest fix: skip the following word for the options that take one (`-o`, `-O`, `-C`, `--rcfile`,
`--init-file`) before looking for `c`.

## F6 — `exec`, `command`, `eval` and `xargs` run a command but are not wrappers (medium)

`runtime/celestia/shared/domain/rules/gh_write_command.py:22`

```python
WRAPPERS = frozenset({"sudo", "env", "time", "nohup"})
```

```text
'exec gh pr merge 42'            -> read
'command gh pr merge 42'         -> read
'eval "gh pr merge 42"'          -> read
'xargs gh pr merge'              -> read
```

`exec` and `command` change nothing about the `gh` write; `eval` is a shell over a string. The set was
already incomplete, but the Story's subject is exactly "judge what the command does".

Smallest fix: add `exec` and `command` to `WRAPPERS`, and route `eval`'s first argument through `_verdict`
the way `SHELLS` does.

## F7 — `gh api -f` writes but reads as `GET` (medium, pre-existing)

`runtime/celestia/shared/domain/rules/gh_write_command.py:178-187`

```python
def _method(arguments: list[str]) -> str:
    """The method of `gh api`; GET when it names none."""
```

```text
'gh api repos/o/r/issues -f title=x'      -> read
'gh api repos/o/r/issues --input body.json' -> read
```

`-f`/`-F`/`--field`/`--raw-field`/`--input` make `gh api` POST, so this is the cheapest remaining write.
Not introduced here, but once `gh run` is read the tripwire's write coverage is what the Story rests on.

Smallest fix: any of `-f`, `--field`, `-F`, `--raw-field`, `--input` returns `WRITE` regardless of `-X`.

## F8 — Legal shell syntax is refused as unparseable, and the spec says otherwise (medium)

`gh_write_command.py:30` (regex) vs `spec-9-14-guards-judge-the-command.md:61`

> `<file` and `<<<` are not openers.

```text
'cat <<<hello'          -> unparseable
'cat << "MD"\nThe User\'s board\nMD' -> unparseable
'echo $((1<<2))'        -> unparseable
```

`<<<` *is* matched (the pattern finds `<<` one character in), a space before a quoted delimiter is not
matched, and an arithmetic shift is matched as an opener. Each turns an ordinary command into `CF209`.
The AC2 contract makes this a false refusal with a message that blames the Agent's syntax.

Smallest fix: `(?<!<)<<(?!<)(-?)\s*(?:'([^']*)'|"([^"]*)"|([A-Za-z0-9_]+))`, and drop the spec sentence
only after the regex actually behaves as written.

## F9 — UAT scenario 4 cannot show `CF202` with its default Role (medium)

`tests/uat/testcases/TC-9.14-01-guards-judge-the-command.md:32`, `:161`, `:184`

```bash
export ROLE="${ROLE:-operations-director}"
```

```bash
export INSIDE="$WORKTREE/.github/workflows/ci.yml"
```

AD-23 gives the Operations Director `.github/workflows/**` (`protected_path.py:83-88`), so `may_write`
answers `True`:

```text
od in workflows: True
po in workflows: False
```

The inside write will be allowed, and the scenario's "keeps `CF202`" step fails against correct product
behaviour. The case is `NOT RUN`, so this is not caught yet.

Smallest fix: pin `ROLE=po`, `AGENT=po` for scenario 4 (or use a path that is Protected for the role the
case sets).

## F10 — The UAT "no alert" check accepts an alert under another rule (low)

`tests/uat/testcases/TC-9.14-01-guards-judge-the-command.md:111`

```text
e.g. `grep -c "gh-write" "$FACTORY_HOME/spool/hooks.jsonl"` prints `0`
```

An alert written as `protected-path` or `not-factory-session` for the same call still passes the check,
although AC2 requires that no alert records the refusal.

Smallest fix: assert the spool file is absent or holds no line whose `params.session_id` is `$SESSION`.

## F11 — An empty `file_path` is inside the worktree and is allowed (low)

`runtime/celestia/modules/guarding/models/requests/check_tool_use_request.py:70`

```python
        found = [self.tool_input[name] for name in PATH_FIELDS if isinstance(self.tool_input.get(name), str)]
```

`isinstance("", str)` is true, `Path("")` is `.`, and `_below` answers `PurePosixPath(".")`, which is not
`None`:

```text
empty path inside: True True
```

`may_write` then finds `.` not Protected and allows. The docstring promises "a write tool that names none
is a refusal, not a pass".

Smallest fix: `if isinstance(value, str) and value.strip()` in the comprehension.

## F12 — The docstring says "unparseable, never write"; the code answers write first (low)

`runtime/celestia/shared/domain/rules/gh_write_command.py:68-71` against line 53-54

```python
    if GhCommand.WRITE in verdicts:
        return GhCommand.WRITE
```

> A line this parser cannot read ... answers `unparseable`, never `write`: the hook names that answer.

A line with one unreadable nested shell and one write answers `WRITE` (`CF204`), which is the code AC2
says must not be used for an unreadable line. The precedence is right for a guard; the sentence is not.

Smallest fix: say "a line with no write answers `unparseable`"; or check `UNPARSEABLE` first if AC2's
wording is the contract.

## F13 — Tests do not cover the cases the new parser must survive (low)

`runtime/celestia/shared/domain/rules/test_gh_write_command.py`

No row covers: a multi-line script whose write is not the first command (F1), a command after a heredoc
terminator (F1), `zsh -c` (F3), `exec`/`eval` (F6), a here-string or quoted `<<` (F2, F8), or
`gh run watch`/`gh run download`, which the new `run` row refuses as writes
(`gh_write_command.py:17`). Every hole above is a green suite.

Smallest fix: add one row per case above, expected `WRITE` for the first six and `READ` for the last two.

## F14 — The build report names a commit that is not on the branch (low)

`.ai-aftifacts/implementation-artifacts/report-build-9-14.md:9`

> One commit on this branch: `d17172bf`; `git log --oneline main..HEAD` is the evidence.

```text
c7ebf6e4 (HEAD -> feat/9-14-guards-judge-command) fix(9-14): judge the command a Bash call runs, not its text
```

`git log main..HEAD` has one commit and it is not `d17172bf`. The cited evidence contradicts the claim.

Smallest fix: replace the hash with `c7ebf6e4`.

---

## Highest finding

F1. A write on the second line of a normal multi-line `Bash` call is allowed, because a newline is not a
command separator to this parser. The same shape also drops a write that follows a heredoc terminator.
