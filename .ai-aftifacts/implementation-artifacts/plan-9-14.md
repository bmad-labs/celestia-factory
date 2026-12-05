# Plan — Story 9.14: Guards judge the command, not its text

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** A guard refuses what a command does, never words in its data, and its refusal names the real
reason (CAP-14, `SPEC.md:175-181`; `epics.md:2522-2540`; J2, J3, J4; AD-9, AD-10, D12).

**Done.** Each of the four criteria has a test that fails before the change; the four gates pass; the one
contract gap (G2) is approved before AC4 code.

## Current state

- `is_gh_write` (`gh_write_command.py:26-39`) lexes the whole line with `shlex`, heredoc body included, so
  `celestia wiki write <<'MD' … The User's board … MD` raises `No closing quotation` and answers "write"
  (`:34-38`). A command it cannot read is refused as a `gh` write, which is `CF204` (J3).
- `READ_SUBCOMMANDS` (`:8-15`) has no `run` group, so `gh run list` and `gh run view` are writes (J2).
- `CF209 GUARD_UNPARSEABLE` already exists in `error-codes.md:26` and `error_codes.py:79-80`; nothing
  raises it.
- The exclude-pathspec half is already built: `strip_exclude_pathspecs` (`holdout_path.py:29-64`) and
  `holdout_target` (`check_tool_use_request.py:85-88`) drop `:!`/`:(exclude)` words, so 9.1's AC5 is not
  this Story's work.
- A write outside the worktree answers `CF202` with the Protected sentence: `may_write` returns False for
  both cases (`protected_path.py:111-138`), and `_check_write` (`check_tool_use_usecase.py:64-79`) has one
  answer for both (J4).

## Gaps (flag, do not invent)

**G1 — none for J2 and J3.** The `run` group is a table row, and `CF209` already exists. Only the parser's
shape changes: a tri-state answer (`write`, `read`, `unparseable`) so the hook can name the third.

**G2 — no code or sentence for "outside the worktree".** `error-codes.md:45-49` fixes `CF202`'s sentence
("This path is Protected for your Role and PR kind"), and AC4 forbids that sentence for a path outside the
worktree. `HookDecisionResponse.denied` takes an `ErrorCode` only (`hook_decision_response.py:20-30`).
Recommendation: one new refused row `CF210 OUTSIDE_WORKTREE` — "This path is outside your worktree; write
only inside `<worktree>`" — and a `denied` call with it; contract tier, `bmad-correct-course` and the
User's approval **before AC4 code**. The alternative (compose a custom `CF202` sentence) rewrites a fixed
row, so it is not cheaper.

**G3 — `hooks.md:33` is stale.** It lists `CF204` as the `gh` tripwire's only answer; after this Story an
unparseable command answers `CF209`. Tier detail; add it to the pending clause list, not before the code.

## Files

| File | Change |
| --- | --- |
| `shared/domain/rules/gh_write_command.py` | `GhCommand` verdict: `write`, `read`, `unparseable`. Strip heredoc bodies before lexing (`<<'X'`, `<<X`, `<<-X`, closing word at line start); add `"run": frozenset({"view", "list"})` to `READ_SUBCOMMANDS`; recurse one level into `sh -c`/`bash -c` words; an unreadable command answers `unparseable`, never `write`. |
| `modules/guarding/usecases/check_tool_use_usecase.py` | Branch on the verdict: `write` → `CF204` + `guard.alert` `gh-write`; `unparseable` → `CF209` and no alert (no rule value exists for it); `read` → allow. |
| `shared/domain/rules/protected_path.py` | `inside_worktree(worktree, path) -> bool`, the containment `_relative` already computes, so the hook can tell "outside" from "Protected" (G2). |
| `modules/guarding/usecases/check_tool_use_usecase.py` | `_check_write`: outside first → `CF210` (G2), then the existing Protected answer. |
| Tests | `test_gh_write_command.py`, `test_check_tool_use_usecase.py`, `test_protected_path.py`. |

No new dependency; no change to `holdout_path.py` or the settings templates.

## First failing test

`runtime/celestia/shared/domain/rules/test_gh_write_command.py`:

`test_should_allow_a_wiki_write_with_a_heredoc_body_when_the_body_holds_an_apostrophe`

Arrange: the exact line from J3 —
`celestia wiki write <<'MD'\nThe User's board is missing.\nMD`. Act: `verdict = gh_command(line)`. Assert:
`verdict is GhCommand.READ` (no `gh` in command position), and the same line with `gh pr merge 42` before
the heredoc answers `WRITE`. It fails today because `is_gh_write` returns `True` (`:34-38`).

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 a heredoc body is data; `celestia wiki write` with an apostrophe passes | the first test; a `<<-EOF` case and a body that itself holds `gh pr merge` (still a read) |
| 2 an unparseable command is refused with its own code and message, not `CF204` | `test_should_refuse_cf209_when_the_guard_cannot_parse_the_command` in `test_check_tool_use_usecase.py`, plus a rule case for an unclosed quote outside a heredoc |
| 3 `gh run list` and `gh run view` are reads | `test_should_allow_gh_run_reads_when_the_command_names_them`; `gh run cancel` still writes |
| 4 a `Write` outside the worktree says so, not "Protected" | `test_should_name_the_worktree_when_a_write_falls_outside_it` and `test_should_keep_the_protected_message_when_the_path_is_inside` in `test_check_tool_use_usecase.py` (after G2) |

## Behaviour

- **Command position only.** A `gh` token counts when it starts a command, after assignments or a wrapper,
  as today; a word inside a heredoc body, a quoted string, or a file argument never counts. Heredoc
  detection is textual and line based: an opener `<<[-]?('X'|"X"|X)` and the first line that is exactly the
  closing word end the body.
- **Unparseable.** A quote the lexer cannot close, or a heredoc with no closing word, answers
  `unparseable`. The hook refuses it `CF209` with no `guard.alert`: `P_ALERT.rule` has no value for it and
  the refusal is its own record (the message the Agent reads).
- **Nested shell.** `sh -c '<line>'` and `bash -c '<line>'` are lexed once more with the same rule, so a
  wrapped `gh` write is caught; a second level is not followed (state the limit in the Story record).
- **Outside the worktree.** Containment is decided before the AD-23 row; the refusal names the worktree
  path, and the `guard.alert` still records `protected-path` with the path as its target.

## Risks

- **The parser is the whole Story.** A heredoc stripper that is wrong either denies prose (the old bug) or
  lets `gh` through (a guard hole). Table-test the openers, the closing word at column 0, `<<-` with tabs, a
  body holding quotes, and an unclosed heredoc. Prefer `unparseable` when in doubt.
- **A nested shell.** One level is caught; `bash -lc "bash -c '… gh …'"` is not. A guard hole by design,
  recorded, not silently ignored.
- **A quoted `<`.** `<file` is a redirection, not a heredoc; the stripper must key on `<<` only, or every
  `sort < in.txt` loses its argument and may look unparseable.
- **The alert.** An unparseable command writes no `guard.alert`; a test asserts the spool stays empty, so a
  future rule value cannot silently start recording prose.

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

UAT: the honest case is a court run on `factory-lab` where the Operations Director writes a Wiki page with an
apostrophe and the Delivery Manager reads `gh run list` with no refusal. BLOCKED until a court exists; the
product's report is never the observation.
