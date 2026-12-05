---
id: '9.14'
title: 'Guards judge the command, not its text'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: '19186d1e'
---

# 9.14 Guards judge the command, not its text

Source: `epics.md:2522-2540`. Requirements: FR-1, FR-42. Capability: CAP-14
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:175-181`). Decisions: AD-9, AD-10, D12, G1-G3.

As the User,
I want a guard to refuse what a command does, not words in its data,
So that Agents can write prose and read CI without false refusals (AD-9, AD-10, D12).

## Story

The `gh` tripwire lexed the whole `Bash` line with `shlex`, heredoc body included. A Wiki page whose body
held `The User's board` raised `No closing quotation`, and the tripwire answered "a `gh` write" (`J3`).
The read table had no `run` group, so `gh run list` and `gh run view` were writes (`J2`). A line the lexer
could not read answered `CF204`, which names a `gh` write the Agent never made. A write outside the
worktree shared the Protected answer `CF202`, so the Agent read "Protected for your Role" about a path
that was not in its worktree at all (`J4`).

Now the parser answers a tri-state verdict, `write`, `read` or `unparseable`. A heredoc body is dropped
before the line is lexed; the read table gains the `run` group; `sh -c` and `bash -c` are lexed once more.
The hook refuses an unparseable line with `CF209` and writes no alert. A `Write` outside the worktree is
refused with `CF210` and its own sentence, and the alert keeps the `protected-path` rule.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | `celestia wiki write <<'MD'` whose body holds `The User's board` | the `gh` tripwire allows it | `epics.md:2530-2531` |
| 2 | a command the tripwire cannot parse | it is refused with its own code and message, not `CF204` | `epics.md:2533-2534` |
| 3 | `gh run list` or `gh run view` | the tripwire allows it | `epics.md:2536-2537` |
| 4 | a `Write` outside the session's worktree | the refusal says the path is outside the worktree | `epics.md:2539-2540` |

## AC to test

| AC | Test |
| --- | --- |
| 1 | `shared/domain/rules/test_gh_write_command.py` — `test_should_allow_a_wiki_write_with_a_heredoc_body_when_the_body_holds_an_apostrophe`, the body holding `gh pr merge`, the `<<-` tab body and the write before a heredoc; the `<< EOF`, quoted-delimiter and quoted-`<<` table rows; `modules/guarding/usecases/test_check_tool_use_usecase.py` — `test_should_allow_the_write_when_its_heredoc_body_holds_an_apostrophe` and `test_should_allow_a_bash_command_when_its_c_quoted_word_holds_the_heredoc_opener` |
| 2 | `shared/domain/rules/test_gh_write_command.py` — the unclosed-quote table and `test_should_answer_unparseable_when_a_heredoc_has_no_closing_word`; `test_check_tool_use_usecase.py` — `test_should_refuse_cf209_and_write_no_alert_when_the_guard_cannot_parse_the_command` |
| 3 | `test_gh_write_command.py` — the read table's `gh run list` and `gh run view 12` rows, and `gh run cancel 12` as a write; `test_check_tool_use_usecase.py` — `test_should_allow_gh_run_reads_when_the_command_names_them` and `test_should_deny_a_gh_run_cancel_when_the_command_writes` |
| 4 | `test_check_tool_use_usecase.py` — `test_should_name_the_worktree_when_a_write_falls_outside_it`, `test_should_keep_the_protected_message_when_the_path_is_inside`, `test_should_refuse_cf210_when_a_relative_path_walks_out_of_the_worktree` and `test_should_allow_a_relative_path_when_it_stays_inside_the_worktree`; `shared/domain/rules/test_protected_path.py` — `test_should_answer_whether_the_path_is_inside_the_worktree_when_it_is_checked` |

## Implementation Notes

- **Parser (G1).** `gh_write_command.gh_command` answers `GhCommand.WRITE`, `READ` or `UNPARSEABLE`;
  `is_gh_write` is deleted, since its one caller now needs the third answer. A physical newline is a
  command boundary; an odd trailing backslash, and a quote left open, join the next line. Heredoc
  openers come from a raw-line scan, because `shlex` strips the quoting that decides them: an unquoted,
  unescaped `<<` outside `$((…))`, `$[…]`, here-strings (`<<<`) and comments opens a body, while a quoted
  or escaped `<<` is text. The delimiter may carry a blank, quotes, or the attached `<<-`; only that
  attached dash strips tabs. The body ends at the first line that is exactly the closing word. A `<<`
  with no closing word, or a quote the lexer cannot close, is `UNPARSEABLE`.
- **Command position.** A `gh` token counts only where a command starts: first word, after an assignment,
  a wrapper, a separator or a newline. A word inside a heredoc body, a quoted string or a file argument
  never counts.
- **Nested shell.** `sh`, `bash`, `zsh`, `dash` and `ksh` with `-c` are lexed once more with the same
  rule, also with flags in front (`-lc`, `-ce`, `-c'…'`, `-o pipefail -c`, `-C -c`, `zsh -O -c`). A
  second level is not followed: `bash -lc "bash -c '… gh …'"` is a known hole, recorded here and not
  silently ignored.
- **Hook (AC1-AC3).** `CheckToolUseUseCase` branches on the verdict: `write` → `CF204` and a `gh-write`
  alert; `unparseable` → `CF209` with no alert (`P_ALERT.rule` has no value for it); `read` → allow.
- **Outside the worktree (G2, AC4).** `protected_path.inside_worktree` exposes the containment that
  `_relative` already computed. `_check_write` decides outside first and answers `CF210 OUTSIDE_WORKTREE`
  with the design's sentence; the alert still records `protected-path` with the path as its target. A path
  inside the worktree keeps the existing `CF202` answer.
- **Scope.** The exclude-pathspec half of 9.1 is built (`strip_exclude_pathspecs`, `holdout_target`); it is
  not part of this Story.
- **Accepted risk.** A form deliberately crafted to hide a `gh` call from a static scan (an obfuscated
  backslash or variable sequence, or encoded text piped to a shell) is AD-9's accepted tripwire risk; the
  sandbox profiles that would contain it are `[POST-MVP]`. The parser chases token-level forms only.

## Verification

Branch `feat/9-14-guards-judge-command`, from `main` at `19186d1e`.

**Red before the fix.** The old `is_gh_write` answered `True` for each J-line:

```text
wiki True
run list True
run view True
```

The new test module failed to import `GhCommand` before the parser change, then the rewritten table ran
green after it.

**Commands (after the fix):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1141 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6484 passed, 0 failed** (6 min 02 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**AC result:**

| AC | Result |
| --- | --- |
| 9.14-1 | PASS — a heredoc body is data; the apostrophe and a `gh` call in prose both pass |
| 9.14-2 | PASS — an unclosed quote or heredoc answers `CF209`, and the spool stays empty |
| 9.14-3 | PASS — `gh run list` and `gh run view` are reads; `gh run cancel` is a write |
| 9.14-4 | PASS — an outside path answers `CF210` with the worktree sentence; an inside path keeps `CF202` |

**UAT:** `TC-9.14-01` is `NOT RUN` (drivable, unscheduled). It drives the installed `celestia-hook`
with a `PreToolUse` JSON and needs this branch deployed to the runtime; no VM and no `tests/uat/run/`
folder was used.

**Not proven:** the nested-shell limit beyond one level, and a live court's prose write and CI read.


## Fix round 1

| Row | Fix | Test |
| --- | --- | --- |
| Newline boundary | each physical line is a command line; `\` and an open quote join the next line | the newline, after-terminator, continuation and multi-line-message rows |
| Quote-aware `<<` | openers come from the line's tokens; arithmetic shifts, `<<<`, quoted words are text; `<< EOF` and quoted delimiters read; unclosed is `UNPARSEABLE` | the quoted, here-string, arithmetic and spaced/`<<-` delimiter rows |
| Nested shells | `zsh`, `dash`, `ksh`; value-taking flags skipped; `-lc`, `-ec`, glued `-c'…'` followed, one level | the `zsh`, `dash`, `-o pipefail -c`, `-lc`, `-c'…'` rows |
| AC4 relative path | two use-case rows for a relative inside path and `../po/epics.md` through `_check_write` | `test_should_allow_a_relative_path_when_it_stays_inside_the_worktree`, `test_should_refuse_cf210_when_a_relative_path_walks_out_of_the_worktree` |
| Text | gate 1 count `1141`; the Story commit `c7ebf6e4`; the UAT precondition greps the deployed parser and scenario 4 pins `ROLE=po` | the records and the case |

**Gates (round 1):** `ruff format --check` 1141 files already formatted; `ruff check` All checks passed!;
`pytest` **6463 passed, 0 failed** (7 min 53 s); `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail.


## Fix round 2

| Row | Fix | Test |
| --- | --- | --- |
| Quoted `<<` | a raw-line scan takes openers, so quotes, escapes, comments, `$((…))`, `$[…]` and `<<<` are text | the two quoted-`<<` holes, `grep -n '<<'`, `echo '<<'`, the use-case row |
| Shell flags | `-C` is not a value flag; a value flag skips its word only when it is not a `-c` flag; a glued tail needs a blank | `bash -C -c`, `dash -C -c`, `zsh -C -c`, `zsh -O -c`, `ksh -o -c`, `bash -O extglob -c`, `sh -ce`, `sh -cl` |
| Backslash join | only an odd trailing run joins | `echo done \\\ngh pr merge 42` |
| Arithmetic | `$[…]`, `${…}` and quoted `((`/`$((…))` cannot mask a real heredoc | `echo $[1<<2]…`, `echo ${x:-<<EOF}…`, `echo "((" ; cat <<EOF…`, `echo "$((1))" ; cat <<EOF…` |
| Escaped `<<` | an escaped `<<` is text; an ambiguous opener is `UNPARSEABLE` | `echo a \<\< b\ngh pr merge 42\nb` |
| Quoted dash delimiter | only the attached `<<-` strips tabs | `cat <<'-EOF'\nx\n-EOF` |

**Gates (round 2):** `ruff format --check` 1141 files already formatted; `ruff check` All checks passed!;
`pytest` **6484 passed, 0 failed** (6 min 02 s); `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail.
