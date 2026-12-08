# Story 9.26 remedy-by-status: Blind Hunter review

Model deepseek-v4.1-flash, effort high, fresh context. Scope: `f6447c43..9033ef53` (code head
`65ae70c6`, record `9033ef53`) and the message-building function it changes. Read at `9033ef53` only.
Every run used my own exported copy at `9033ef53` under
`$TMPDIR/celestia-review-blind-9-26-status/`. I mutated one file in that copy for a test-gap proof and
restored it. No product file changed in the repository. No VM. Nothing left running. No `tests/uat/`
change.

Floor N (349 changed lines, 36 KB): `min(floor(sqrt(36) + 1), 10) = 7`. Found 8.

Verdict: **FAIL**. One high, four medium, three low.

## Probe results

| Probe | Result | Evidence |
| --- | --- | --- |
| remedy, added / modified / deleted / renamed / rename-and-edit | PASS | `probe1.py`: every command exits 0, second `_refuse` raises nothing, product commit stays |
| remedy, path with a space / `$HOME` / backtick / single quote | PASS | `probe1.py`: `'spec-$HOME.md'`, `` 'spec-`id`.md' ``, `'spec-it'"'"'s.md'` all exit 0 |
| remedy, one commit mixing an added and a modified offender | PASS | `probe1b.py`: both commands exit 0, second check clean, both product commits stay |
| every product commit still there | PASS | `probe1.py`: `origin/main..HEAD` holds each product subject in all 10 shapes |
| printed command removes a **product** file (glob, directory, prefix) | no | `probe2.py`: directory and prefix paths are never offenders; a glob hits Ticket Tree files only |
| printed command removes **another tracked spec** by glob | **FAIL** (M1) | `probe2.py` `glob-star`, `glob-question`: `spec-9-1.md` and `spec-9-2.md` leave the index; the second check refuses again |
| `git restore --source=origin/main` after `origin/main` moved | **FAIL** (H1) | `probe2.py` `moved-deleted`, `moved-modified`, `moved-both-added`: wrong command or wrong content, second check refuses |
| branch rename is partial (rename with a rewrite) | PASS | `probe1.py` `renamed-and-edited`: both names handled |
| `awk` notes, fenced `## ` line | **FAIL** (L2) | `probe4.py` `fenced`: output stops at the fence's heading |
| `awk` notes, no heading / heading as last line | empty text | `probe4.py`: 0-byte substitution, so `CF101`; the fallback sentence covers only "no heading" (L3) |
| `awk` notes, CRLF | no failure | `probe4.py` `crlf`: `\r` survives into the text; same as the triage's rejected item |
| AC 2 wording and UAT wording | **FAIL** (M2) | message names the file; it says "Drop them", not "drop that commit"; it no longer says the spec stays uncommitted; UAT requires "drop that commit" |
| shipped tests at `9033ef53` | PASS | 114 passed in the three touched test files |

## Findings

### H1 — high — the remedy uses today's `origin/main`, not the branch point, so it cannot converge after a fetch

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:109` and `:116`

```
        on_main = set(self._git.ls_tree(worktree, REMOTE_MAIN_BRANCH))
```

```
            commands.append(f"git restore --source={REMOTE_MAIN_BRANCH} --staged -- {_quoted(restored)}")
```

The docstring at `:95-96` says: "The three-dot diff starts at the branch point, so no fetch is needed
however far `origin/main` moved since." That is true of the diff. The new code then compares against,
and restores from, the *current* `origin/main` ref, which is not the branch point after any fetch.

Wrong behaviour: `self._work` is one clone that holds every Story worktree. `dispatch_story_usecase.py:327`
fetches that clone on every dispatch, and `start_factory_usecase.py:344` fetches it at start, so another
Story's dispatch moves `origin/main` for this worktree. The Dev skill also tells the Agent to fetch and
rebase after `CF503`. When `main` touched the same Ticket Tree path, three shapes break:

- `main` deleted the path: `on_main` lacks it and `on_head` has it, so a modified path is classified
  `added`; the printed `git rm --cached` clears it, and the three-dot diff still shows `D` → the second
  push refuses.
- `main` modified the path: `git restore --source=origin/main --staged` stages main's *new* text; the
  three-dot diff against the old merge base still shows `M` → the second push refuses. The commit also
  carries content from a commit the branch never merged.
- both sides added the path: it is classified `restored`; the restore stages main's copy; the diff
  against the merge base still shows `A` → the second push refuses.

Input (`probe2.py`, own copy): seed `.ai-aftifacts/implementation-artifacts/spec-9-1.md` on `main`,
clone, modify it on `setup/probe`, advance `main` on the same path from a second clone, `git fetch` in
the worktree. Measured:

```
moved-deleted:  printed `git rm --cached -- …spec-9-1.md`; offenders after = (…spec-9-1.md,)
moved-modified: printed `git restore --source=origin/main --staged -- …`; offenders after = (…spec-9-1.md,)
moved-both-added: same; offenders after = (.ai-aftifacts/specs/spec-both.md,)
```

Fix: take the branch point once and use it for both trees and the restore source.

```
base = self._git.merge_base(worktree, REMOTE_MAIN_BRANCH, "HEAD")   # GitApi already has it
on_main = set(self._git.ls_tree(worktree, base))
...  f'git restore --source="$(git merge-base {REMOTE_MAIN_BRANCH} HEAD)" --staged -- {_quoted(restored)}'
```

Add a real-repo test that moves `origin/main` on the same path after the branch commit, fetches, runs the
printed commands, and asserts the second push passes and `HEAD`'s spec equals the merge-base version.

### M1 — medium — `shlex.quote` stops the shell but not git pathspec globbing

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:114` (same at `:116`)

```
            commands.append(f"git rm --cached -- {_quoted(added)}")
```

Wrong behaviour: git reads `*`, `?` and `[` in a pathspec as wildcards even when the shell already
removed the quoting. A Ticket Tree name that holds one of those characters makes the printed command
touch every tracked path that matches. Two consequences: an unrelated tracked spec leaves the branch,
and the three-dot diff now shows that spec deleted, so the second push refuses again.

Input (`probe2.py`, own copy): `main` holds `spec-9-1.md` and `spec-9-2.md`; the branch adds a file
named `.ai-aftifacts/implementation-artifacts/spec-*.md`. Measured:

```
$ git rm --cached -- '.ai-aftifacts/implementation-artifacts/spec-*.md'
rm '…/spec-*.md'
rm '…/spec-9-1.md'
rm '…/spec-9-2.md'
offenders after: (…/spec-9-1.md, …/spec-9-2.md)
```

The same happens with `spec-?.md`, which also removed `spec-8.md`. No product file was removed: a
directory cannot be an offender (`changed_paths` returns files), and a path that is a prefix of another
path is not printed (`spec-9-1.md.bak` is not a Ticket Tree match, so no command runs).

Fix: print `git --literal-pathspecs rm --cached -- …` and `git --literal-pathspecs restore …`, or
`:(literal)<path>`; I verified `git --literal-pathspecs rm --cached -- 'spec-*.md'` leaves `spec-9.md`.
Add both names to the parameter list.

### M2 — medium — the message lost "the spec stays uncommitted" and still does not say "drop that commit"; the UAT pins the old words

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:126`

```
                    "Drop them from the branch without a history rewrite, then push again:",
```

Wrong behaviour: AC 2 (`epics.md:2824`) reads "a message that names the file and says to drop that
commit". The message names the file (yes), says to drop the *files* (the commit stays, and the message
says so), and the diff removed the old sentence "The files stay on disk and uncommitted; push again".
So AC 2's stated action is unmet and the worktree state is no longer stated at all: for a modified
path the notes stay, for an added path the file stays untracked, and for a deleted or renamed-away path
the file is gone from disk (M3).

The UAT case at `9033ef53` would fail on its own pass condition. `tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md:78`:

```
  `s1-spec-path.txt`, and "drop that commit".
```

The current message holds no `drop that commit`; it also instructs the Dev to undo with
`git reset --soft HEAD~1` (`:68`), which the product no longer suggests. (I did not touch this file.)

Fix: restore one clause that says where the spec stays, for example "The files stay on disk and
uncommitted; push again". The "drop that commit" half is a planning-artifact change: `epics.md` and the
UAT must say "drop the file from the branch", or the message must change to say "drop the last commit"
with a command that does so. Either way it needs `bmad-correct-course`, not a silent spec edit. Add a
test that pins the AC 2 sentence so the next edit cannot drop it again.

### M3 — medium — a deleted or renamed-away offender leaves the Story spec absent from the worktree

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:116`

```
            commands.append(f"git restore --source={REMOTE_MAIN_BRANCH} --staged -- {_quoted(restored)}")
```

Wrong behaviour: `--staged` writes the index only. For `D` the worktree file stays missing; for `R` the
old path stays missing and the notes sit at an untracked new name. Measured in `probe1.py` after the
printed commands:

```
deleted:  D .ai-aftifacts/implementation-artifacts/spec-9-1.md   (file absent on disk)
renamed:  D .ai-aftifacts/implementation-artifacts/spec-9-1.md   + ?? …spec-9-9-renamed.md
```

The push then passes, but the Story spec is not at its Story path. The handover form
`--text "$(awk … "<spec path>")"` reads no file, sends `""`, and the call fails `CF101` with
`text: '' should be non-empty`; the runner cannot read the `in-review` flip from the worktree (AC 1).
The triage's H1 fix named `--worktree --staged` for `D`; this diff dropped it without saying so, and
the test now pins the loss (`test_push_own_branch_usecase.py:507` `… == expected`, with
`expected=set()` for `spec-deleted`).

Fix: use `--worktree --staged` for a deleted or renamed-away old path (nothing is on disk to lose),
keep `--staged` only for a modified path (where the notes are), and assert the old path exists on disk
with `main`'s content. If the team wants the index-only behaviour, the spec and the message must say
that the worktree keeps the deletion.

### M4 — medium — the tests cannot tell `--staged` from `--staged --worktree` for a modified path, so the notes claim is unproven

`runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py:507`

```
    assert {path for path in {*offenders} if (worktree / path).exists()} == expected
```

Wrong behaviour: for `spec-modified` the test asserts only that the path still exists. It does not read
the worktree file and does not read `HEAD`'s version. The report and the spec claim "the worktree keeps
the Dev's notes" (report `## Remedy by status`, `spec-9-26-…md:174-175`), and that claim is the whole
reason the code uses `--staged` rather than `--worktree`. I changed `--staged` to `--staged --worktree`
in my copy: `spec-modified` **passed**, so a mutant that deletes the Dev's notes survives the suite.
Only `spec-deleted` and `spec-renamed` failed (because the worktree file reappears).

Input: the mutant above. Fix: assert the worktree file equals the notes the shape wrote, and assert
`git show HEAD:<path>` equals `main`'s text, for `spec-modified`. That pair kills both mutants.

### L1 — low — the printed commit takes every other staged change (carry-over of blind L5)

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:117`

```
        commands.append("git commit -m 'drop the Ticket Tree files from the setup branch'")
```

Wrong behaviour: no pathspec and no note about other staged work. Measured in `l5/`: with `staged.txt`
staged, the printed commit contains `staged.txt` and both offender paths. A one-line `git commit -- <paths>`
does not work for `rm --cached` deletions, so this is a message change, not a command change: say "with
nothing else staged", or have the Dev skill commit product work before `celestia push`. Already recorded
as open in the report; not fixed here.

### L2 — low — the `awk` range stops at a `## ` line inside a fenced block in the notes

`skills/factory-dev/SKILL.md:70` (same form at `bmad-custom/bmad-build-auto.toml:21`)

```
--text "$(awk '/^## Implementation Notes/{f=1;next} f && /^## /{exit} f' "<spec path>")"
```

Wrong behaviour: the range ends at the first `## ` line, whether or not that line is inside a code
fence. A note that quotes a heading in a fence loses every later line. Measured (`probe4.py` `fenced`):

```
out=b'\nExample of a note:\n\n```markdown\n'   # stops at '## A heading inside the fence'
```

No current spec hits it: I scanned all `spec-*.md` and `.ai-aftifacts/specs/**/*.md` and none holds a
fenced `## ` inside its notes section, so this is latent, not live. Fix: skip fenced lines, for example
`awk '/^## Implementation Notes/{f=1;next} f&&/^```/{c=!c;print;next} f&&!c&&/^## /{exit} f'`, and add
a test with a fenced heading.

### L3 — low — an empty notes section sends empty text; the fallback covers only a missing heading

`skills/factory-dev/SKILL.md:73`

```
When the spec holds no `## Implementation Notes` heading, write one short note from the build plan and say the spec had none.
```

Wrong behaviour: `awk` prints nothing when the heading is the last line, when the section is empty, or
when the file is missing. The command substitution is then 0 bytes (`probe4.py`, `heading-last`,
`heading-empty-then-next`, `real-absent`), and `celestia handover write` answers `CF101`
`text: '' should be non-empty`, whose text does not name the cause. The fallback sentence covers only
"no heading", not "heading with no notes" and not a wrong path. Fix: extend the sentence to "no heading
or no text below it", and have the refusal name the spec path and the missing text when the command
takes a `--text-file` or the skill checks the text before the call.

## Rejected

- CRLF notes: `\r` survives into the text (`probe4.py` `crlf`); no caller fails. Same as the triage.
- A path holding a newline: `shlex.quote` makes one multi-line single-quoted word, which the shell
  accepts; the agent copies the block as a whole. Not worth a change.
- The message lists offenders with `", "`; a path that holds a comma reads ambiguously. Cosmetic.
- The message prints the restore source as `origin/main`, which is also the name the docstring promises
  will not matter. H1 changes that command anyway.

## Observation

The shipped tests for the three touched files pass in my copy (`114 passed`), the full suite is the
builder's claim (`7231 passed`), and I did not run it. H1 and M1 need a new test each; M2 needs a
planning decision; M3 and M4 contradict the report's own "notes stay in the worktree" claim.
