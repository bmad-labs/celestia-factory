# Verify report — Story 9.14, final

Story: 9.14 Guards judge the command, not its text (`epics.md:2522-2540`; CAP-14 `SPEC.md:175-181`;
AD-9, AD-10, D12). Branch `feat/9-14-guards-judge-command`, head `d7476728`, base `main` at
`19186d1e`.

**Verdict: PASS. Safe to merge.** The four gates pass, every AC holds, and each round-2/3 behaviour
fails under a targeted mutation. No false refusal and no missed write was found in the assigned set.
One record nit remains (F1). The crafted-obfuscation residue is covered by the Story's accepted-risk
note.

## Gates

Run from the repo root on `d7476728`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1141 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6484 passed in 374.65s` |
| 4 | `node --test "installer/**/test_*.mjs"` | `pass 36`, `fail 0` |

All four match `report-build-9-14.md:31-34` and the spec's gate table. The suite grew by 21 (6463 to
6484), which the report states.

## Behaviour checks

Live probes on the head code (export below); shell column is the real `bash`, `zsh`, `ksh` on the host.

| Area | Input | Answer | Shell |
| --- | --- | --- | --- |
| Quoted `<<` | `echo '<<'`, `grep -n '<<' design.md`, `echo "a <<EOF"`, `git commit -m 'prose <<EOF here'` | read | same |
| Escaped `<<` | `echo a \<\< b` | read | same |
| `$[…]` | `echo $[1<<2]` | read | arithmetic, same |
| `${…}` | `echo ${x:-<<EOF}` | read | parameter text, same |
| `$((…))` | `echo $((1<<3))`, `echo $(( 1 << 3 ))` | read | same |
| Quoted `((` | `echo "((" ; cat <<EOF\n…\nEOF` | read | real body, same |
| Quoted arithmetic | `echo "$((1))" ; cat <<EOF\n…\nEOF` | read | same |
| Quoted dash | `cat <<'-EOF'\nx\n-EOF` | read | delimiter `-EOF`, same |
| Spaced dash | `cat << -EOF\nEOF\ngh pr merge 42\n-EOF` | read | body holds the `gh` line, same |
| Real body | `cat <<EOF\nx\nEOF\ngh pr merge 42` | write | same |
| `-C` | `bash -C -c`, `dash -C -c`, `zsh -C -c`, `zsh -O -c` | write | runs the command |
| Combined `c` | `sh -ce`, `sh -cl` | write | runs the command |
| Glued | `sh -c'gh pr merge 42'` | write | runs the command |
| `-O` value | `bash -O extglob -c` | write | runs the command |
| `ksh -o` | `ksh -o -c` | write | ran on the host |
| Join, odd | `echo a\` + newline, `echo a\\\` + newline | read | continuation, no `gh` |
| Join, even | `echo a\\` + newline + `gh pr merge 42` | write | two commands |

Implementation: `_openers` scans the raw line and skips escapes (`gh_write_command.py:152-154`),
quotes (`:155-157`), comments (`:158-159`), `$[…]` (`:160-162`), `${…}` (`:163-165`), `$((…))`
(`:166-168`), bare `((` (`:169-171`) and `<<<` (`:172-174`); `_delimiter` names the attached dash only
(`:240-245`). `_continued` joins on an odd backslash run (`:111-119`, `:126-128`). `_shell_line` skips
a value flag only when the next word is not a `-c` flag (`:317-325`, `:342-344`).

Some rows are fail-closed rather than shell-accurate: this macOS `bash` 3.2 rejects `bash -c'…'`
("invalid option"), and the guard answers `write` anyway. A refusal that is stricter than the shell is
safe.

## Mutations

Export: `git archive HEAD | tar -x -C /tmp/v914f`. Each mutation restored from a backup; after restore
the three modules ran `360 passed`.

| # | Mutation | Failing tests |
| --- | --- | --- |
| M1 | remove the quote skip in `_openers` | **11 failed**: the quoted-`<<` rows (single, double, grep, `echo '<<'`), the Python shift row, both quoted-arithmetic rows, and two use-case quoted-marker rows |
| M2 | a value flag always takes the next word | **2 failed**: `zsh -O -c`, `ksh -o -c` |
| M3 | a glued `-c` tail needs no blank | **2 failed**: `sh -ce`, `sh -cl` |
| M4 | any trailing backslash joins | **1 failed**: `echo done \\` + newline + `gh pr merge 42` |

M2 and M3 leave the other flag rows green, so each mutation is specific.

## AC result

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.14-1 | PASS | `test_gh_write_command.py:114-156` (apostrophe, prose, `<<-` tabs, write before body), `:64-65`, `:72-82` (quoted, escaped, `$[…]`, `${…}`, quoted `((`, quoted dash), `:83-91` (flags and glued); `test_check_tool_use_usecase.py:571-584`, `:687-700`, `:703-716` |
| 9.14-2 | PASS | `test_gh_write_command.py:158-178` (unclosed quote, no closing word); `test_check_tool_use_usecase.py:587-608`: `CF209`, no runner call, empty spool |
| 9.14-3 | PASS | `test_gh_write_command.py:20`, `:49-50`; `test_check_tool_use_usecase.py:612-624` (allow), `:627-641` (`CF204` plus one `gh-write` alert) |
| 9.14-4 | PASS | `test_check_tool_use_usecase.py:644-666` (`CF210` plus `protected-path` alert), `:669-684` (`CF202` inside), `:737-750` (relative out), `:753-764` (relative in); `test_protected_path.py:113-127` |

## Records and contract

- Gate counts in the report and the spec match this run: 6484 passed, 1141 formatted.
- `CF209` (`error_codes.py:79-85`) and `CF210` (`:87-91`) still equal `error-codes.md:26-27` word for
  word. `hooks.md:33` names both.
- UAT precondition count: `grep -c "GhCommand.UNPARSEABLE"` on the parser prints **3**, as the case
  now says. The case also requires the runner stopped, so the alert checks read `spool/hooks.jsonl`.
  `TC-9.14-01` is `NOT RUN` (drivable, unscheduled); `tests/uat/test-plan.md:637` matches.
- The accepted-risk note matches the spine: AD-9 relies on the hook until the sandbox exists, and the
  sandbox profiles are `[POST-MVP]` and cover `Bash` (`ARCHITECTURE-SPINE.md:301`, `:303`).

## Findings

**F1 — the report still does not name the head commit (P3).** `report-build-9-14.md:9-10` names
`c7ebf6e4` and `12cc2297` and says "the fix-round-2 commit on top"; `d7476728` is not named. No false
claim, only a missing SHA. It is the same nit as round 2.

**Accepted residue, not a defect.** A form built to hide a `gh` call from a static scan (encoded text
piped to a shell, a dynamic `$(…)` command, a crafted escape sequence) is outside a token-level scan.
The Story records this as AD-9's accepted tripwire risk, with the sandbox `[POST-MVP]`. The guard stays
fail-closed on every such form found here.

## Not verified

- A second nested shell (`zsh -lc "bash -c '… gh …'"`), documented limit.
- A live court's prose write and CI read; `TC-9.14-01` is `NOT RUN`.
