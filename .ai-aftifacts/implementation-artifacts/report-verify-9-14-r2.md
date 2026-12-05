# Verify report — Story 9.14, round 2

Story: 9.14 Guards judge the command, not its text (`epics.md:2522-2540`; CAP-14 `SPEC.md:175-181`;
AD-9, AD-10, D12). Branch `feat/9-14-guards-judge-command`, head `12cc2297`, base `main` at
`19186d1e`. Round-1 fix commit: `12cc2297`.

**Verdict: PASS. Safe to merge.** The four gates pass, each AC still fails under a targeted mutation,
and the round-1 finding F1 (a quoted `<<EOF`) is closed. Three low findings remain; none fails an AC.

## Gates

Run from the repo root on `12cc2297`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1141 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6463 passed in 424.94s` |
| 4 | `node --test "installer/**/test_*.mjs"` | `pass 36`, `fail 0` |

All four counts match `report-build-9-14.md:32-35` and the spec's gate table.

## Behaviour checks

Live probes on the head code (export below).

| Area | Input | Answer | Shell |
| --- | --- | --- | --- |
| Newline | `git status\ngh pr merge 42` | write | same |
| Newline | `echo hi\ngh run list` | read | same |
| Join, `\` | `gh pr \\\n merge 42` | write | same |
| Join, quote | `git commit -m "subject\n\nbody"\ngh pr merge 42` | write | same |
| After body | `cat <<EOF\nx\nEOF\ngh pr merge 42` | write | same |
| Quoted opener | `echo "a <<EOF"`, `echo 'a <<EOF'`, `git commit -m 'prose <<EOF here'` | read | same |
| Here-string | `grep x <<<"$y"` | read | same |
| Arithmetic | `echo $((1<<3))`, `echo $(( 1 << 3 ))` | read | same |
| Delimiters | `<< EOF`, `<< "MD"`, `<<-EOF` with tabs | read | same |
| Unclosed | `cat <<'MD'\nbody\n` | unparseable | shell waits for the word |
| Shells | `zsh`, `dash`, `ksh`, `bash -o pipefail -c`, `bash --norc -c`, `sh -lc`, `sh -ec`, `sh -c'…'` | write | same |
| Shell file | `bash deploy.sh`, `bash -x deploy.sh`, `bash -c` | read | no nested line to read |
| Depth 2 | `zsh -lc "bash -c 'gh pr merge 42'"` | read | documented limit |

Implementation: `_line_words` splits physical lines and drops each body (`gh_write_command.py:76-105`);
`_continued` joins a `\` and an open quote (`:108-118`); openers come from the line's tokens, so quotes
and `<<<` need no second rule (`:129-151`); `((` … `))` is tracked (`:154-160`); five shells are
followed with value flags skipped (`:22-25`, `:206-227`).

**AC4 relative path.** `_relative` joins the path onto the worktree and normalizes `..`
(`protected_path.py:219-229`). `../po/epics.md` answers `CF210`
(`test_check_tool_use_usecase.py:721-734`); `src/a.py` is allowed (`:737-748`).

## Mutations

Export: `git archive HEAD | tar -x -C /tmp/verify914r2`. Each mutation restored from a backup; after
restore the three modules ran `339 passed`.

| # | Mutation | Failing tests |
| --- | --- | --- |
| M1 | newline dropped: `_line_words(command.replace('\n', ' '))` | **11 failed**, including the three newline rows, the after-terminator row, both spaced/quoted-delimiter rows and the use-case later-line test |
| M2 | quote-aware off: any word holding `<<` that is not the operator answers unparseable | **4 failed**: the two quote rows, the `grep`-quoted row and the Python shift row; arithmetic and `<<<` rows stayed green |
| M3 | `zsh` removed from `SHELLS` | **1 failed**: `zsh -c 'gh pr merge 42'` |
| M4 | `..` allowed: a path part `..` skips the outside check | **1 failed**: `CF210` row; the relative-inside row stayed green |

Each mutation moves only the behaviour it names. M4 leaves the inside row green, so it is specific.

## AC result

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.14-1 | PASS | `test_gh_write_command.py:94-124` (apostrophe, prose `gh`, `<<-` tabs), `:57-65` (quoted opener, `<< EOF`, quoted delimiter), `:127-135` (write before a body); `test_check_tool_use_usecase.py:571-584`, `:687-700` (quoted opener allowed by the hook) |
| 9.14-2 | PASS | `test_gh_write_command.py:138-158` (unclosed quote, no closing word); `test_check_tool_use_usecase.py:587-608`: `CF209`, no runner call, empty spool |
| 9.14-3 | PASS | `test_gh_write_command.py:20`, `:49-50`; `test_check_tool_use_usecase.py:611-624` (allow), `:627-641` (`CF204` plus one `gh-write` alert) |
| 9.14-4 | PASS | `test_check_tool_use_usecase.py:644-666` (`CF210` plus `protected-path` alert), `:669-684` (`CF202` inside), `:721-748` (relative out/in); `test_protected_path.py:113-127` |

## Records and contract

- Suite grew by 25 (6438 to 6463): 21 rule rows plus 4 use-case tests. Each count matches the run.
- `CF209` (`error_codes.py:79-85`) and `CF210` (`:87-91`) still equal `error-codes.md:26-27` word for
  word. `hooks.md:33` names both.
- `TC-9.14-01` is `NOT RUN`, priority Critical; the `test-plan.md:637` row matches. The UAT now checks
  the deployed parser for `GhCommand.UNPARSEABLE` and pins `ROLE=po` for the inside-Protected scenario.
- The report names the Story commit `c7ebf6e4` and says the fix sits on top. It does not name the
  fix commit `12cc2297` (F4).
- The records keep the round-1 text about the fix; the current gates and counts agree.

## Findings

**F1 — an escaped trailing backslash joins the next line (P3, no AC).**
`_continued` tests `line.endswith("\\")` (`gh_write_command.py:112`) and does not count the
backslashes. For the file `echo a\\` + newline + `gh pr merge 42`, bash and zsh run both commands and
print `a\` then run `gh`; the guard answers `read`:

```text
$ od -c /tmp/bs.sh
e c h o   a \ \ \n e c h o ...
$ bash /tmp/bs.sh    -> a\  then SECOND
$ gh_command(...)    -> read
```

Fix: join only when the run of backslashes before the newline is odd. Add one row.

**F2 — a spaced `<< -EOF` is read as `<<-` (P3, no AC).** `_heredocs:146-147` takes any delimiter
starting with `-` as the tab form, but the shell strips tabs only for the attached `<<-`. The line
`cat << -EOF` then ends its body at `EOF` and judges the following line, which can answer a false
`write`. `<< -EOF` is not used in the Factory's own commands.

**F3 — `-ec` is claimed but not tested (P3).** The docstring (`gh_write_command.py:54-55`) and spec
name `-ec`; the rows at `test_gh_write_command.py:67-71` cover `-lc`, `-c'…'` and `-o pipefail -c`.
A probe confirms `-ec` follows; no test pins it.

**F4 — the report does not name the head commit (P3).** `report-build-9-14.md:9` names `c7ebf6e4`
and says a fix commit sits on top; `12cc2297` is not named. No false claim, only a missing SHA.

**F5 — pre-existing, not this Story's.** `tests/uat/testcases/TC-1.10-02-…:22` still cites the
deleted `is_gh_write`.

## Not verified

- A second nested shell (`zsh -lc "bash -c '… gh …'"`), documented limit.
- A live court's prose write and CI read; `TC-9.14-01` is `NOT RUN`.
- A CRLF command line: a heredoc terminator with `\r` would not match; Claude Code sends `\n`.
