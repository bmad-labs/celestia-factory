# Story 9.26 final triage: Blind Hunter review

Model deepseek-v4.1-flash, fresh context. Diff `47ee2f32..f6447c43` (code head `dd495c3d`,
record `f6447c43`). Every run below used my own exported copy at `f6447c43` under
`$TMPDIR/celestia-review-blind-9-26-triage/`. No product file changed. No VM. Nothing left running.

Floor N for this diff (243 changed lines, 16 KB): `min(floor(sqrt(16) + 1), 10) = 5`. Found 7.

Verdict: **FAIL**. One high, three medium.

## Probe results

| Probe | Result | Evidence |
| --- | --- | --- |
| remedy, spec-first / spec-last / two offenders / path with a space | PASS | `exp-remedy`, `exp-remedy2`: command exits 0, every product subject stays in `origin/main..HEAD`, offenders empty, second push passes |
| remedy, path with a single quote `'` | PASS | `exp-remedy2`: `rm 'spec-it's.md'`, exit 0 |
| remedy, path with `$` or a backtick | **FAIL** (M2) | `exp-remedy`: `fatal: pathspec 'spec-/Users/tannt.md' did not match any files`, exit 128 |
| remedy, offender commit is a merge commit | PASS | `exp-merge3`: merge commit in history, command clears the spec, all commits stay |
| remedy, branch **modifies** a tracked Ticket Tree path | **FAIL** (H1) | `exp-mod`: after the printed command the diff holds `D .ai-aftifacts/implementation-artifacts/spec-9-1.md`; the second push refuses; a second run exits 128 |
| remedy, branch **deletes** a tracked Ticket Tree path | **FAIL** (H1) | `exp-mod`: `fatal: pathspec '…' did not match any files`, exit 128 |
| remedy, another change staged | commits it too (L5) | `exp-staged`: `staged.txt` lands in the "drop the Ticket Tree files" commit |
| `sed` form, spec path holds a space | PASS | `exp-sed`: `a dir/spec one.md` reads whole |
| `sed` form, spec has no `## Implementation Notes` | **FAIL** (M4) | `exp-sed`: output empty; `JsonschemaValidator` answers `SchemaViolation(path=('text',), reason="'' should be non-empty")` |
| `sed` form, notes over 20000 characters | fails as documented; splitting works | `exp-sed`: 25031 chars; `'' is too long`; `WriteHandoverUseCase.execute` appends each note, so "more than one note" is possible |
| `sed` form, notes hold `EOF`, `'`, backtick, `$VAR` | PASS | `exp-sed2`: recorded text equals the file's notes |
| `sed` form, CRLF notes | no failure | `exp-sed2`: `\r` survives into the text; rendered note is otherwise correct |
| AC 2 wording | partly (L6) | names the file yes; "drop that commit" no; spec uncommitted yes |
| Escalation context | PASS | facts only, recommendation keeps `staging`'s side; DM reads which product path conflicts |
| new branch without a test | yes (L7) | see L7 |

## Findings

### H1 — high — the remedy clears an added path only; a modified spec becomes a permanent deletion

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:99`

```
        # No history rewrite: the path leaves the index and stays on disk as an untracked file, so
        # every product commit of the branch survives and the diff stops touching the path.
```

Wrong behaviour: the claim holds for `A` (added) only. `_refuse_ticket_tree_commit` receives paths from
`changed_paths` (`:96`), which drops the status. For an `M` path, `git rm --cached` turns the change into
a **deletion**, so `origin/main...HEAD` still touches the same Ticket Tree path and the next
`celestia push` refuses again; the agent repeats the printed command, which now exits 128
(`pathspec … did not match any files`). For a `D` path the command exits 128 on the first run. For an
`R` path the old path is in `changed_paths` but not in `HEAD`, so it fails the same way.

Input: `origin/main` tracks the Story spec, and one commit on the setup branch modifies it. That is the
normal layout, not an exotic one: AD-23 (`ARCHITECTURE-SPINE.md:576`) says "the committed spec on `main`
stays `ready-for-dev`", and `origin/main` in this repository holds 96 `spec-*.md` files. So
`git commit -a`, the very accident this check catches, produces `M`. All four tests build `A`:
`test_push_own_branch_usecase.py:376` `ids=["spec-first", "spec-last", "two-offenders", "path-with-space"]`.

Observed (own copy, `exp-mod/work`):

```
$ git diff --name-status origin/main...HEAD     # branch modifies the tracked spec
M	.ai-aftifacts/implementation-artifacts/spec-9-1.md
M	product.txt
$ git rm --cached -- ".ai-aftifacts/implementation-artifacts/spec-9-1.md" && git commit -m 'drop…'
[setup/x c0812ac] drop the Ticket Tree files from the setup branch
$ git diff --name-status origin/main...HEAD
D	.ai-aftifacts/implementation-artifacts/spec-9-1.md
M	product.txt
```

`setup_pr_offenders((".ai-aftifacts/implementation-artifacts/spec-9-1.md",))` still returns that path, so
the second push refuses. The sentence at `:108` "The files stay on disk and uncommitted; push again"
hides that the branch now deletes the spec.

Fix: read statuses, not paths. Use `git diff --name-status -M origin/main...HEAD` (new API method) and
print one command per status group:

- `A`: `git rm --cached -- "<path>"` then one `git commit`.
- `M`: `git restore --source=origin/main --staged -- "<path>"` then one `git commit`. The restore takes
  the index only, so the Dev's uncommitted notes stay in the worktree (AC 1); `--worktree` would delete
  them.
- `D`: the same restore with `--worktree --staged`, then one `git commit`.
- `R`: restore both the old and the new path, then one `git commit`.

I verified the `M` and `D` forms: after the restore and the commit, `git diff --name-status
origin/main...HEAD` is empty, and the `M` worktree keeps the notes (`exp-mod`, `exp-fix2`).

Add a real-repo case for `M` and one for `D`; assert the second push passes and the spec still exists
with `origin/main`'s content.

### M2 — medium — double quotes do not stop `$` and a backtick in the printed path

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:101`

```
        quoted = " ".join(f'"{path}"' for path in offenders)
```

Wrong behaviour: `"…"` stops word splitting for a space, but not substitution. A path with `$NAME` is
replaced by the variable's value, and a backtick runs a command. The command then names no path, exits
128, and the branch clears nothing.

Input (own copy, `exp-remedy`): a branch that adds `spec-$HOME.md` and `` spec-`id`.md ``.

```
$ git rm --cached -- ".ai-aftifacts/implementation-artifacts/spec-9-a.md" "spec-$HOME.md" "spec-`id`.md" && git commit …
fatal: pathspec 'spec-/Users/tannt.md' did not match any files
```

Reachable under `.ai-aftifacts/specs/**`, whose inner names are free-form, and the message's own claim
in the spec (`spec-9-26-…md:84-86`, "every path quoted") and in the report ("each path is double-quoted")
is then false. My earlier F2 was "path is unquoted"; this fix closes the space case and leaves the
substitution case open, so the finding stands in a new form.

Fix: quote with `shlex.quote`, which yields `'spec-$HOME.md'` and `'spec-it'\''s.md'`. Add those two
names to the parameter list at `test_push_own_branch_usecase.py:376`.

### M3 — medium — the note runs to end of file, so later sections are swept in and can pass the 20000 cap

`skills/factory-dev/SKILL.md:70` and `bmad-custom/bmad-build-auto.toml:21`

```
`celestia handover write --scope story --story-id <id> --request-id <new id> --text "$(sed -n '/^## Implementation Notes/,$p' "<spec path>")"`;
```

Wrong behaviour: the range ends at EOF, not at the end of the section. The note therefore carries every
heading after `## Implementation Notes` (`## AC to test`, `## Pre-build probes`, `## UAT`,
`## Verification`, `## Review Findings`). AC 1 says the note carries the notes. Worse, the extra text can
push a small note over `text`'s 20000 cap and the hand-off fails, even though the notes fit.

Input: `.ai-aftifacts/implementation-artifacts/spec-9-19-every-turn-ends-with-an-outcome.md` at
`f6447c43`. Measured: 23723 chars from the heading to EOF; notes section alone 16614; tail from
`## Verification` 7109. The shipped command sends 23723 and gets
`'' is too long`. `spec-6-4-epic-restart.md` is the same shape (6214 notes, 33309 tail).

Fix: stop at the next `## ` heading, for example
`awk '/^## Implementation Notes/{f=1;next} f&&/^## /{exit} f' "<spec path>"`, or
`sed -n '/^## Implementation Notes/,/^## /p'` with the last line dropped. Add a test whose notes are
small and whose tail is over 20000 chars, and assert the recorded text equals the notes only.

### M4 — medium — a spec with no `## Implementation Notes` sends empty text and answers a bare CF101

`skills/factory-dev/SKILL.md:70` (same form in `bmad-custom/bmad-build-auto.toml:21`)

```
`celestia handover write … --text "$(sed -n '/^## Implementation Notes/,$p' "<spec path>")"`
```

Wrong behaviour: when the heading is absent (or the sed path is wrong), `sed` prints nothing, the
argument is `""`, and the call fails `CF101` with `text: '' should be non-empty; fix the named field and
call again`. The skill and the template give no fallback, so the agent loses the Story's only hand-over
note and gets no instruction that names the cause. A wrong path reads the same way.

Input (own copy, `exp-sed`): a spec whose notes heading is absent. `sed` output is empty;
`JsonschemaValidator` returns `SchemaViolation(path=('text',), reason="'' should be non-empty")`
(`agent_command_catalog.py:163` `'text': {… 'minLength': 1 …}`).

Fix: add one sentence to both files: when the spec holds no `## Implementation Notes` heading, write the
note from the build plan and say the spec had none. Add a test that runs the form over a heading-less spec
and asserts the refusal text names the missing heading, not just the field.

### L5 — low — the printed commit takes every other staged change

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:107`

```
            "git commit -m 'drop the Ticket Tree files from the setup branch'`. "
```

Wrong behaviour: `git commit -m` has no pathspec, so it commits whatever else is staged under the "drop
the Ticket Tree files" subject. Input (`exp-staged`): a staged product file `staged.txt`; the printed
command committed both `staged.txt` and the spec deletion. No one-line fix works: I verified that
`git commit -m '…' -- <paths>` does not commit the `rm --cached` deletions (exit 1, "nothing added to
commit"). Fix: state the fact in the message ("with nothing else staged"), or have the Dev skill commit
product work before `celestia push`.

### L6 — low — the message no longer says to drop a commit

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:105`

```
            "product files only. Drop them from the branch without a history rewrite: "
```

AC 2 (`epics.md:2824`) reads "a message that names the file and says to drop that commit". The message
names the file (yes), says to drop the *files* from the branch (no commit is dropped: the offending commit
stays in history), and says the files stay "on disk and uncommitted" (yes, for `A`). The spec records the
deviation at `spec-9-26-…md:161`, but `epics.md` is unchanged, so the Story no longer meets its written
AC 2. This needs `bmad-correct-course` for the planning artifact; a spec edit is not the fix.

### L7 — low — the new tests leave three branches of the new code untested

`runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py:376`

```
    ids=["spec-first", "spec-last", "two-offenders", "path-with-space"],
```

Wrong behaviour: every real-repo shape is `A`. No test covers an `M` or `D` offender (H1), a `$` or
backtick path (M2), an empty `sed` result (M4), or the range end (M3). The sed-argument test also
substitutes `"<spec path>"` with `"path"` at
`runtime/celestia/shared/files/repositories/test_dev_skill_story_handoff.py:113`, which yields `""path""`;
it passes but never runs the shipped form character for character.

Input: the four ids above. Fix: add one case per missing branch; run the emitted command through
`bash -c` from the `FactoryError` message in each, and assert the second push.

## Rejected

- CRLF notes: the recorded text keeps `\r`. Cosmetic, no caller fails. Not worth a change.
- Commit subject without a Conventional Commit prefix (`:107`): no check in the runtime enforces it;
  `done_commit.py:23` is the runner's own commit only.
- `test_should_read_the_notes_as_data…` regex nit: covered by L7, not a separate defect.
