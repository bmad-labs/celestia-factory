# Story 9.26 round 2: edge-case review

Reviewer: Edge Cases Hunter. Model `deepseek-v4.1-flash`, effort high. Fresh context.
Head `a4710e9c`, base `6847385a`, Story base `c3955cc1`. Product code not edited.
Lens: forgotten corner cases in this round's change. An old finding repeats only when its fix is wrong
or incomplete.

Read at the head: `git_cli_api.py`, `sync_staging_handler.py`, `bmad-custom/bmad-build-auto.toml`,
`skills/factory-dev/SKILL.md`, `agent_command_catalog.py`, `dispatch_story_usecase.py`,
`agent_command.py`, `protected_path.py`, the round-2 tests, `report-9-26.md` `## Round 2`.

Method: read the diff, then trace each path against a real git repository in an exported copy
(`$TMPDIR/celestia-review-edge-9-26-r2/`, probe file `probe_edge_r2.py`). Local only: no VM, no
network, no product edit. The four gates on the reviewed tree are not re-run here (round-2 verifier's
job); the four changed test files pass in the copy: `190 passed`.

## Findings

| # | Severity | Where | One line |
| --- | --- | --- | --- |
| E2-1 | medium | `git_cli_api.py:161-165,189-190` | A path that is not unmerged reads as "staging deleted it", so `git rm` deletes a live Ticket Tree file |
| E2-2 | medium | `bmad-build-auto.toml:22` | Step 4 excepts one untracked file; the dispatch leaves two, so a setup Story can still end `blocked` |
| E2-3 | medium | `bmad-build-auto.toml:21`, `skills/factory-dev/SKILL.md:70` | Notes go into a double-quoted `--text`; a backtick or quote in the notes is expanded by the shell |
| E2-4 | low | `bmad-build-auto.toml:21` | The setup exception is keyed on `git ls-files` failing, not on `kind: setup` |
| E2-5 | low | `git_cli_api.py:161-176` | A file/directory conflict keeps `staging`'s Ticket Tree content under a `~HEAD` name and drops the real path |
| E2-6 | low | `git_cli_api.py:178-181,348` | A non-UTF-8 conflict path stays undecodable, `git rm` fails silently, and every tick answers `CF609` |

No high finding.

### E2-1 (medium) A path that is not unmerged is deleted

`runtime/celestia/shared/api/impl/git_cli_api.py:161-165`

```python
        for path in paths:
            if not self._has_ours(worktree, path):
                # Ours deleted the path, so the delete wins: it leaves the index and the tree.
                self._call(worktree, ["rm", "--quiet", "--force", "--", path])
```

`_has_ours` (`:189-190`) answers `False` for two different states: "stage 2 is absent, so staging
deleted the path" and "the path is not unmerged at all" (`ls-files -u` prints nothing). Only the first
is a delete. The R1-8 fix removed the failed-`checkout` inference but keeps this one.

Input, proved in `probe_edge_r2.py::test_probe_a_clean_merge_with_a_stale_path_deletes_that_path`:
`merge_keeping_ours(merge, "origin/main", ("keep.md",), author)` on a merge that conflicts nowhere,
where `keep.md` is tracked and untouched by both sides. Real output:

```
LEFT []
KEEP EXISTS False
LS ['README.md', 'other.py', 'product.py']
LOG Merge main into staging; keep staging's Ticket Tree for keep.md
```

`keep.md` is gone from the commit, and the merge subject says the sync kept it. The same call in the
handler is safe today, because `paths` comes from the merge it just aborted (`sync_staging_handler.py:216-223`)
and the second merge is deterministic. The gap is the `GitApi` contract (`git_api.py:97`: "Keep HEAD's
version of each named path"): any caller that computes the paths before the merge, or reuses a list after
one, deletes Ticket Tree files on `staging` with no error.

Fix:

```python
            stages = self._stages(worktree, path)
            if not stages:
                continue  # not unmerged: nothing to keep and nothing to delete
            if "2" not in stages:
                self._call(worktree, ["rm", "--quiet", "--force", "--", path])
                continue
```

`_stages` returns the stage numbers of `ls-files -u -z`; `_has_ours` becomes `"2" in stages`. Test that
fails first: the probe above, asserting `keep.md` still exists after the merge.

### E2-2 (medium) Step 4 excepts one untracked file, the dispatch leaves two

`bmad-custom/bmad-build-auto.toml:22`

```
4. Verify the working tree is clean, except a setup Story's untracked spec and its `in-review` flip: those stay dirty by design, so do not treat that dirty tree as `blocked`. For any other dirty path, write `status: blocked` in `{spec_file}` frontmatter and use final status `blocked` in step 5.
```

The exception names the Story spec (`{spec_file}`) and the flip. A setup worktree holds one more
untracked Ticket Tree file by design: `_copy_setup_spec` (`dispatch_story_usecase.py:409-411`) copies
`unit.path` — a quick unit's `SPEC.md` — as untracked, and an existing test proves it
(`test_dispatch_story_usecase.py:250-272`: `SPEC in run_git("ls-files", "--others", ...)`).
`TICKET_TREE` holds `.ai-aftifacts/specs/**` (`protected_path.py:58-66`).

Input: a `kind: setup` Story in unit `spec-add-login`. `git status --porcelain` in the Lab worktree:

```
?? .ai-aftifacts/specs/spec-add-login/SPEC.md
?? .ai-aftifacts/specs/spec-add-login/stories/setup-gitignore-python-and-task-file.md
```

`SPEC.md` is not "a setup Story's untracked spec" in the sentence's own sense (the sentence explains
itself with `git ls-files --error-unmatch {spec_file}`), so a literal reading writes `status: blocked`.
That is the outcome AC 1 (`epics.md:2819-2821`) exists to remove, on the journey's own input, and the
Lab holds the one slot while it lasts.

Fix: except every untracked path under the Ticket Tree that the dispatch put there, not one name:

```
4. Verify the working tree is clean, except a setup Story's untracked files under `.ai-aftifacts/`
   (its spec, its unit's spec, and the `in-review` flip): those stay dirty by design, so do not treat
   that dirty tree as `blocked`. For any other dirty path, ...
```

Test that fails first: extend `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read`
with the wording `untracked files under `.ai-aftifacts/``.

### E2-3 (medium) The notes are interpolated into a double-quoted shell string

`bmad-custom/bmad-build-auto.toml:21` and `skills/factory-dev/SKILL.md:70`

```
`celestia handover write --scope story --story-id <id> --request-id <new id> --text "<your notes>"`
```

The notes are Markdown. A backtick, `"`, `$` or `\` inside a double-quoted argument is shell syntax, and
backticks are near-certain in notes about code.

Input: notes holding ``Run `uv run pytest` before the push.`` The Dev runs the template's command
literally; the shell executes `uv run pytest` and passes its output as `--text`. No error, one mangled
note, and AC 1's "the Story Handover Note carries the notes" silently fails. A `"` in the notes answers
`CF101` (unbalanced argument) with the notes lost from the command.

Same command, second trigger: `text` is `maxLength: 20000`
(`runtime/celestia/shared/domain/rules/agent_command_catalog.py:162-166`), so notes past 20 000
characters answer `CF101` and the template gives no other way to record them.

Fix: pass the notes without re-parsing them:

```
--text "$(cat .factory/notes.md)"
```

or the object the CLI already accepts on stdin (`agent_command.py:70-75`,
`{"request_id": …, "scope": "story", "story_id": …, "text": …}`), and say the note must be 20 000
characters or fewer. The flags themselves match the catalog: `--scope`, `--story-id`, `--request-id`,
`--text` are the required keys for `scope: story`, and `--story-id <id>` matches
`^([1-9][0-9]*-[1-9][0-9]*|[a-z0-9][a-z0-9-]*\.[A-Za-z0-9][A-Za-z0-9._-]*)$` for both `9-26` and
`todo-cli.setup-gitignore`.

### E2-4 (low) The setup exception reads the git state, not `kind: setup`

`bmad-custom/bmad-build-auto.toml:21`

```
A `kind: setup` Story is the exception, because the dispatch copies its spec in untracked, so `git ls-files --error-unmatch {spec_file}` fails: then commit nothing under `.ai-aftifacts/`
```

Input: a setup Story whose spec is tracked — the Dev committed it on an earlier session (the older skill
text told them to), or the Story was resumed after such a commit. `git ls-files --error-unmatch`
answers 0, step 3 commits `{spec_file}`, step 4 sees a clean tree, and `celestia push` on `setup/<slug>`
answers `CF202` (`push_own_branch_usecase.py:96`); the Story stays `in-review` and the template says
nothing about undoing that commit.

Fix: key the exception on the spec's own frontmatter — "`when `{spec_file}` frontmatter reads
`kind: setup`, commit nothing under `.ai-aftifacts/`, whether or not the spec is tracked`" — and keep the
`ls-files` sentence only as the reason the spec is usually untracked.

### E2-5 (low) A file/directory conflict keeps `staging` under `~HEAD`

`runtime/celestia/shared/api/impl/git_cli_api.py:161-176`

Input, proved in `probe_edge_r2.py::test_probe_b_file_becomes_a_directory_on_main`: `staging` modifies
`.ai-aftifacts/specs/spec-x/stories/conf.md`; `main` deletes it and adds `conf.md/inner.md`. Git
resolves the shape by renaming ours to `conf.md~HEAD`, so the conflict list is already the synthesized
name. Real output of `merge()` then `merge_keeping_ours()` over that list:

```
CONFLICTS ['.ai-aftifacts/specs/spec-x/stories/conf.md~HEAD']
LEFT []
LS ['.ai-aftifacts/specs/spec-x/stories/conf.md/inner.md',
    '.ai-aftifacts/specs/spec-x/stories/conf.md~HEAD', 'README.md']
```

So the sync answers `[]`, pushes `staging`, writes the Setup Story's `done`, and leaves the Ticket Tree
with main's directory at the real path, the spec content under a name no reader looks for, and a merge
subject that claims it kept `conf.md~HEAD`. AC 3 says "keeps `staging`'s side for them"; here staging's
path is deleted. Reachability is low: it needs a Ticket Tree file that becomes a directory on `main`.

Fix: refuse instead of pretending. A conflict path that HEAD does not hold (check
`git rev-parse --verify --quiet HEAD:<original>`) is a synthesized name, not a path to keep: return it in
`left` (abort) so the handler answers `CF609` with the Ticket Tree text and the User settles it. Test:
the probe above, asserting `CF609` and no push.

### E2-6 (low) A non-UTF-8 conflict path answers `CF609` on every tick

`runtime/celestia/shared/api/impl/git_cli_api.py:178-181` and `:348`

`_call` decodes git with `errors="replace"` (`:348`), so `_unmerged`'s "raw names" claim holds for
UTF-8 only. A Ticket Tree conflict path that holds a byte such as `0xff` (allowed on APFS) comes back
with U+FFFD. `_has_ours` then answers `False` (the replaced path matches nothing), `git rm --force --`
fails on a pathspec that names no file, the failure is ignored (`_call`, no return check), and `left`
still holds the replaced name: the merge aborts and the handler answers `CF609` with the Ticket Tree
text on every tick — R1-1's freeze, for a name the Factory itself cannot write. Low: only a hand-added
Ticket Tree file reaches it.

Fix: decode git with `errors="surrogateescape"` in `_call`; the path then round-trips through argv.
Second, smaller point in the same corner: the `checkout --ours` / `add` failure at `:166-167` is now
`_local`, which raises before `merge --abort` (`:170`), so the worktree keeps `MERGE_HEAD` until the
next sync's `reset_hard`. Abort there too, or resolve as the wrapper does.

## Checked, no finding

- `-z` parsing: a path with a newline, a tab, a space, or a quote — `_unmerged` splits on NUL only, and
  `_has_ours` splits the record on the first tab, so the path's own bytes never reach the parser.
- Non-ASCII path: the new test and the probe hold; `merge` returns the raw name and `setup_pr_offenders`
  names it.
- Empty conflict output: `if not conflicts:` aborts and answers `CF999` (`:143-147`).
- Merge that leaves only a submodule conflict: `git diff --name-only --diff-filter=U -z` lists `sub`,
  stages 1/2/3 are present, and a product path is refused as a product conflict (probed).
- Rename/rename inside the Ticket Tree: three unmerged paths (`f`, `g`, `h`); the loop keeps `g`, removes
  `f` and `h`, `left == []`, no `CF609` (probed).
- Rename on `main`, delete on `staging`: resolves to staging's delete, `left == []` (probed).
- Delete on `main`, modify on `staging`: stage 2 is present, `checkout --ours` keeps staging's version.
- A `left` that holds a Ticket Tree path and a product path: not reachable, `left` is a subset of
  `ticket`, and any product path in the first list refuses before the keep-ours merge.
- The `left` Escalation text and `CF609` text: truthful for both branches, one Escalation, no push, no
  `done` (`test_should_refuse_cf609_when_the_ticket_tree_merge_leaves_a_conflict`).
- Second sync after a refusal: `reset_hard` clears `MERGE_HEAD` and the unmerged index, and the
  Escalation request id names both heads, so no second issue.
- `ls-files -u -z` on a path with spaces: argv, not a shell string.
- Step 3 of the template (`FACTORY_RESULT`): still printed last, and the skipped commit leaves `head`
  as the last product commit, which the runner reads beside the worktree status.
- Flags against `agent_command_catalog.py:135-175`: required keys, `story_id` pattern and `text` bounds
  match (the 20 000 bound is E2-3's second trigger).
- A Note, not a finding: a mixed conflict names Ticket Tree paths inside "a product file conflicts
  (`a`, `b`)" (`sync_staging_handler.py:240`). The action the User takes is the same, so this is
  wording only.

## Not verified

- The four gates at `a4710e9c` (round-2 verifier's job). The four changed test files pass in the copy.
- The UAT (`TC-9.26-01`) and the RETRO-9-05 journey: no VM run in this review.
- `staging`'s real history: the D/F and rename probes use synthetic repositories.

## Verdict

FAIL. AC 1's effect can still end `blocked` on the journey's own quick-flow setup Story (E2-2), the
handover command corrupts notes that hold a backtick (E2-3), and a stale path list deletes Ticket Tree
files without an error (E2-1). All three are one-paragraph or one-helper fixes.
