# Review — Verification Gap Finder, round 1, Story 9.14

Object: `git diff 19186d1e..c7ebf6e4` on `feat/9-14-guards-judge-command`. Story `epics.md:2522-2540`;
CAP-14. Method: `bmad-code-review`, lens `verification-gap` only. Read at commit `c7ebf6e4` in a detached
worktree. Measured gates: `pytest --collect-only -q` = 6438 collected; `ruff format --check` = 1141 files,
at both `19186d1e` and `c7ebf6e4`; `node --test "installer/**/test_*.mjs"` = 36 pass; one commit in
`main..HEAD` (`c7ebf6e4`).

AC-to-test status: AC1 covered (rule and use-case, exact AC command); AC2 covered (unclosed quote line and
unclosed heredoc); AC3 covered (both `gh run list` and `gh run view 12`, rule and use-case); AC4 covered
for an absolute sibling path, and `..` only in the `inside_worktree` table, never through `_check_write`.
Tree counts at `6438` match; the format count does not.

## Findings

### 1. A quoted `<<` is read as a heredoc opener, so ordinary commands answer `CF209`

- **Severity:** high
- **Changed surface:** `runtime/celestia/shared/domain/rules/gh_write_command.py:88`
  `for dash, single, double, bare in HEREDOC.findall(line):` (opener pattern at `:30`
  `HEREDOC = re.compile(r"<<(-?)(?:'([^']*)'|\"([^\"]*)\"|([A-Za-z0-9_]+))")`). Body dropping is textual
  and blind to shell quoting.
- **Impacted consumer:** the `PreToolUse` guard at
  `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:68-73`; every `Bash` line whose
  text holds `<<` inside quotes or as an arithmetic shift.
- **Existing test evidence (Regression gap):** the heredoc tests I read
  (`runtime/celestia/shared/domain/rules/test_gh_write_command.py:75-135`) use `<<` only as a real opener.
  None puts `<<` in a quoted argument or in `$((…))`. A repo search for `<<` under `modules/guarding`
  and `rules/test_gh_write_command.py` shows no such row.
- **Missing verification:** a row that a `<<` inside quotes is ordinary text.
- **Demonstration:** measured on `c7ebf6e4` with the real rule and use case:
  `grep -n "<<EOF" design.md` → `unparseable` → hook deny `CF209`;
  `python -c "print(1<<2)"` → `unparseable` → hook deny `CF209`;
  `git commit -m "explain <<EOF"` → `unparseable`. The old `is_gh_write` allowed all three (`shlex` read
  them, no `gh` in command position). The new scan returns `None` for the missing "closing word", so the
  whole line is refused.
- **Consequence:** AC1's goal — prose and CI reads without false refusals — regresses for a common
  character pair; the Agent sees `CF209` for a grep or a commit message.
- **Disposition:** `patch` — add table rows `'grep -n "<<EOF" design.md'` → `READ` and
  `'python -c "print(1<<2)"'` → `READ` in `test_gh_write_command.py`, plus one use-case allow row. Fix by
  scanning only `<<` outside quotes and not preceded by a word character.

### 2. `<< EOF` with a space is a valid heredoc and answers `CF209`

- **Severity:** medium
- **Changed surface:** `runtime/celestia/shared/domain/rules/gh_write_command.py:30` — the opener regex
  requires the closing word with no blank after `<<`.
- **Impacted consumer:** the same guard; a wiki or issue write that puts one space after `<<`.
- **Existing test evidence (Regression gap):** the heredoc rows at
  `test_gh_write_command.py:75-135` use `<<'MD'` and `<<-EOF` only. No row has `<< EOF`.
- **Missing verification:** a row for the blank form.
- **Demonstration:** measured: `celestia wiki write << EOF` with a body and `EOF` closing line →
  `unparseable`. `shlex` itself accepts that line; the shell runs the heredoc.
- **Consequence:** a valid write in the AC1 family is refused with "cannot be read by the guard".
- **Disposition:** `patch` — one row `"celestia wiki write << EOF\nThe User's board.\nEOF"` → `READ`; allow
  optional blanks before the word in `HEREDOC`.

### 3. `_check_write` relative paths are unpinned; a cwd-resolving variant passes every new test

- **Severity:** medium
- **Changed surface:** `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:78`
  `if not inside_worktree(request.worktree, Path(path)):` — the relative path is joined to `worktree`
  inside `protected_path._relative`.
- **Impacted consumer:** a `Write`/`Edit` whose `file_path` is relative (or walks up with `..`) reaches the
  new `CF210` branch.
- **Existing test evidence (Regression gap):** every use-case write test uses an absolute path
  (`test_check_tool_use_usecase.py:644-690` and the existing table at `:96-131`); a search of that file for
  a non-absolute `file_path` found none. The `..` rows at
  `runtime/celestia/shared/domain/rules/test_protected_path.py:111-126` call `inside_worktree` directly and
  never `_check_write`.
- **Missing verification:** one use-case write with `file_path="src/a.py"` (allow) and one with
  `file_path="../po/epics.md"` (`CF210`).
- **Demonstration:** replace `_check_write`'s call with `Path(path).resolve()` before the check (resolve
  against process cwd) and every new test passes, while a relative in-worktree write now answers `CF210`.
  No test I read would fail.
- **Consequence:** the AC4 branch can be wrong for relative paths while all verification stays green.
- **Disposition:** `patch` — add the two use-case rows above.

### 4. Nested-shell detection is pinned only for `sh`/`bash`, not for "is a shell"

- **Severity:** medium
- **Changed surface:** `runtime/celestia/shared/domain/rules/gh_write_command.py:146`
  `if word.startswith("-") and not word.startswith("--") and "c" in word[1:]:` under the `SHELLS` branch.
- **Impacted consumer:** any command with a `-c` flag that is not a shell, e.g. `grep -c "gh pr merge" log`.
- **Existing test evidence (Regression gap):** the nested rows
  (`test_gh_write_command.py:139-151`) cover only `sh -c` and `bash -c`. No row asserts a non-shell `-c`
  stays `READ`; a repo search found none.
- **Missing verification:** a row `'grep -c "gh pr merge" notes.md'` → `READ`.
- **Demonstration:** a variant that follows the word after any `-c` without checking the program name
  passes both new nested tests and the whole table, yet denies `grep -c "gh pr merge"` as `CF204`.
- **Consequence:** a read-only grep is refused with "write to GitHub through celestia", unverified.
- **Disposition:** `patch` — one table row; keep the `SHELLS` name check.

### 5. UAT precondition proves nothing about the parser under test, yet the row says "drivable"

- **Severity:** medium
- **Changed surface / site:** `tests/uat/testcases/TC-9.14-01-guards-judge-the-command.md:46`
  ``grep -c "GUARD_UNPARSEABLE" "$FACTORY_HOME/runtime/$(cat "$FACTORY_HOME/registry/runtime.json" | jq -r .sha)/celestia/utils/error_codes.py"``
  and the `test-plan.md:637` label `NOT RUN (drivable, unscheduled)`.
- **Existing test evidence (Broken-verification gap):** `git show 19186d1e:runtime/celestia/utils/error_codes.py`
  already holds `CF209` at line 80, while
  `git show 19186d1e:runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py` has no
  `GUARD_UNPARSEABLE` branch. The grep therefore passes on the deployed `main` runtime, whose hook still
  answers `CF204` for an unreadable line. The case's Scenario 2 would run old code after a green
  precondition.
- **Missing verification:** a precondition that the deployed tree holds this branch, e.g.
  `grep -c "GhCommand.UNPARSEABLE" …/gh_write_command.py` or a `celestia-hook` probe answering `CF209`.
- **Consequence:** the "drivable" label is false until the branch is deployed; a run can start against
  the pre-fix hook and the precondition will not say so.
- **Disposition:** `patch` — strengthen the precondition line (and state in the case that the branch must
  be deployed first); the row's label then stays `NOT RUN (drivable, unscheduled)`.

### 6. The format gate count is wrong in both records

- **Severity:** low
- **Site:** `.ai-aftifacts/implementation-artifacts/report-build-9-14.md:30` and
  `.ai-aftifacts/implementation-artifacts/spec-9-14-guards-judge-the-command.md:92`
  ``| 1 `ruff format --check` | 1128 files already formatted |``.
- **Existing evidence:** measured `1141 files already formatted` at `c7ebf6e4`, and also at `19186d1e`;
  the `.py` file count is 1343 at both.
- **Missing verification:** the gate output the record claims to quote.
- **Consequence:** the record's headline gate does not match what the command prints, so the record is not
  a trustworthy observation.
- **Disposition:** `patch` — replace `1128` with `1141`, or paste the command's own line.

### 7. The report names a commit that is not on the branch

- **Severity:** low
- **Site:** `.ai-aftifacts/implementation-artifacts/report-build-9-14.md:9`
  ``One commit on this branch: `d17172bf`; `git log --oneline main..HEAD` is the evidence.``
- **Existing evidence:** `git log --oneline main..HEAD` answers only `c7ebf6e4`; `d17172bf` does not
  resolve in this repo.
- **Missing verification:** the SHA the report cites as its own evidence.
- **Consequence:** the claimed evidence command contradicts the claim it is offered to support.
- **Disposition:** `patch` — name `c7ebf6e4`.

## Other findings

- `zsh -c 'gh pr merge 42'` and `dash -c …` answer `READ`; only `sh`/`bash` are followed. The old parser
  also missed these, so this is a fail-open hole in the new nested-shell rule, not a regression. The spec
  records only the second-level hole.
- The use-case write tests share the `review-lead` fixture, where no path is writable; the new
  `test_should_keep_the_protected_message_when_the_path_is_inside` duplicates the existing table row at
  `test_check_tool_use_usecase.py:96-131` and adds no discrimination.
