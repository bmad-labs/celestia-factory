# Build report — Story 9.14

Story: 9.14 Guards judge the command, not its text (`epics.md:2522-2540`; CAP-14 `SPEC.md:175-181`;
AD-9, AD-10, D12). Plan: `plan-9-14.md`. Branch `feat/9-14-guards-judge-command`, from `main` at
`19186d1e`.

## Commit

Commits on this branch: `c7ebf6e4` (the Story), `12cc2297` (fix round 1), and the fix-round-2 commit on
top. `git log --oneline main..HEAD` is the evidence.

## Files

- `runtime/celestia/shared/domain/rules/gh_write_command.py` — `GhCommand` (`write`, `read`,
  `unparseable`) and `gh_command`; a newline separates commands; heredoc openers come from the line's
  own tokens, so quoting, `<<<` and arithmetic shifts are text; the `run` read group; one follow of
  `sh`/`bash`/`zsh`/`dash`/`ksh -c` with flags in front; `is_gh_write` deleted.
- `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py` — branches on the verdict:
  `write` → `CF204` plus alert, `unparseable` → `CF209` with no alert; `_check_write` answers `CF210`
  before the Protected row.
- `runtime/celestia/shared/domain/rules/protected_path.py` — `inside_worktree`.
- `runtime/celestia/utils/error_codes.py` — `OUTSIDE_WORKTREE` (`CF210`), the design's sentence.
- Tests: `test_gh_write_command.py` (rewritten for the tri-state), `test_protected_path.py`,
  `test_check_tool_use_usecase.py`.
- `spec-9-14-guards-judge-the-command.md`, `TC-9.14-01-guards-judge-the-command.md`, one
  `test-plan.md` row.

## Gates

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1141 files already formatted |
| 2 `ruff check` | All checks passed! |
| 3 `pytest` | **6484 passed, 0 failed** (6 min 02 s) |
| 4 `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## Blockers

None. UAT `TC-9.14-01` is `NOT RUN` (drivable, unscheduled); no VM and no `tests/uat/run/` folder was
used. A second nested shell (`bash -lc "bash -c '… gh …'"`) is not followed, by design, and is not
proven.


## Fix round 1

| Row | Fix | Test that fails when reverted |
| --- | --- | --- |
| Newline boundary | A physical line is one command line: `_line_words` lexes each line, so a newline separates commands, and a trailing `\` or an open quote joins the next line as the shell does | `git status\ngh pr merge 42`, `gh pr view 42\ngh pr merge 43`, `cat <<EOF\nx\nEOF\ngh pr merge 42`, the `\`-continuation and the two multi-line commit-message rows |
| Quote-aware `<<` | Heredoc openers come from the line's own `shlex` tokens, not a text regex; `((` … `))` is tracked so a shift is not an opener; `<<<` stays its own token; `<< EOF`, `<<-` and quoted delimiters are read; an opener with no closing word is `UNPARSEABLE` | `echo "a <<EOF"`, `git commit -m 'prose <<EOF here'`, `grep -n "<<EOF" design.md`, `python3 -c "print(1<<2)"`, `grep x <<<"$y"`, `echo $((1<<3))`, `echo $(( 1 << 3 ))`, `celestia wiki write << EOF …`, `celestia wiki write << "MD" …` |
| Nested shells | `SHELLS` gains `zsh`, `dash`, `ksh`; `_shell_line` skips value-taking flags (`-o`, `-O`, `-C`, `--rcfile`), follows `-lc`/`-ec` and a glued `-c'…'`, and keeps one level | `zsh -c 'gh pr merge 42'`, `dash -c …`, `bash -o pipefail -c …`, `sh -lc …`, `sh -c'gh pr merge 42'` |
| AC4 relative path | Two use-case rows pin a relative inside path (allow) and `../po/epics.md` (`CF210`) through `_check_write`; resolving the path against the process cwd fails the inside row | `test_should_allow_a_relative_path_when_it_stays_inside_the_worktree`, `test_should_refuse_cf210_when_a_relative_path_walks_out_of_the_worktree` |
| Text | Gate 1 count is the repo-root answer `1141`; the Story commit is `c7ebf6e4`; the UAT precondition now greps the deployed parser (`GhCommand.UNPARSEABLE`), and scenario 4 pins `ROLE=po` so the inside path is Protected | the records and the case |

**Mutation evidence.** Joining every physical line back into one fails the three newline rows and the
after-terminator row; never tracking arithmetic fails the two `$((…<<…))` rows; dropping `zsh` from
`SHELLS` fails the `zsh -c` row; not skipping `-o` fails the `bash -o pipefail -c` row; resolving the
write path against the process cwd fails the relative-inside row.

**Gates (round 1):** `ruff format --check` 1141 files already formatted; `ruff check` All checks passed!;
`pytest` **6463 passed, 0 failed** (7 min 53 s); `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail.

**New tests:** 21 rule rows plus 4 use-case tests; the suite grew by 25 (6438 to 6463).


## Fix round 2

| Row | Fix | Test that fails when reverted |
| --- | --- | --- |
| Quoted `<<` | openers come from a raw-line scan that tracks quotes, escapes, comments, `$((…))`, `$[…]` and `<<<`, because `shlex` strips the quoting that decides an operator | `grep -F '<<' a\ngh pr merge 42\na`, the double-quoted form, `grep -n '<<' design.md`, `echo '<<'`, and the use-case lone-quoted row |
| Shell flags | `-C` is no longer a value flag; a value flag skips its word only when that word is not a `-c` flag; a glued tail is a command only when it holds a blank | `bash -C -c`, `dash -C -c`, `zsh -C -c`, `zsh -O -c`, `ksh -o -c`, `bash -O extglob -c`, `sh -ce`, `sh -cl` |
| Backslash join | only an odd trailing run of backslashes joins the next line | `echo done \\\ngh pr merge 42` |
| Arithmetic | the raw scan skips `$[…]`, `${…}` and quoted `((`/`$((…))` before an opener, so none masks a real heredoc | `echo $[1<<2]…`, `echo ${x:-<<EOF}…`, `echo "((" ; cat <<EOF…`, `echo "$((1))" ; cat <<EOF…` |
| Escaped `<<` | a backslash-escaped `<<` is text; an ambiguous opener answers `UNPARSEABLE` | `echo a \<\< b\ngh pr merge 42\nb` |
| Quoted dash delimiter | only the attached `<<-` strips tabs; `<<'-EOF'` keeps its dash | `cat <<'-EOF'\nx\n-EOF` |
| Text | the report names `12cc2297`; the UAT precondition expects the measured `3`, and the runner is stopped so the no-alert checks read the spool | the records and the case |

**Mutation evidence.** Removing the quote branch fails 9 rows (the two quoted-`<<` holes, the prose rows
and both quoted-arithmetic cases); removing the `$[` skip fails its row; removing the `${` skip fails its
row; forcing an odd trail fails the even-backslash row among 18; removing the value-flag guard fails the
`zsh -O` and `ksh -o` rows; widening the glued rule fails `sh -ce` and `sh -cl`.

**Gates (round 2):** `ruff format --check` 1141 files already formatted; `ruff check` All checks passed!;
`pytest` **6484 passed, 0 failed** (6 min 02 s); `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail.

**New tests:** the suite grew by 21 (6463 to 6484).
