# Story 9.26 blind review, round 2

Base `6847385a`, fix diff head `a4710e9c` (`bfcf249b` code, `a4710e9c` docs), Story base `c3955cc1`.
Lens: blind hunter. Read at `a4710e9c` with `git show`. Tests ran only in my export,
`$TMPDIR/celestia-review-blind-9-26-r2`. No VM, no UAT folder, no planning artifact touched.

Gates I ran in the export:

- `pytest runtime/celestia/shared/api/impl/test_git_cli_api.py runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py runtime/celestia/shared/files/repositories/test_dev_skill_story_handoff.py runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py` — 190 passed, 43.40 s.
- `pytest runtime/celestia/shared/domain/rules/test_protected_path.py runtime/celestia/utils/test_error_codes.py runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py` — 204 passed, 0.52 s.
- Not run: the full 7195-test gate (already recorded at `bfcf249b`), ruff, node.

Three probes, run in scratch repos outside the export:

1. `merge_keeping_ours(merge, "origin/main", ("staging.txt",), …)` on a repo where the merge is clean:
   `left: []`, `staging.txt exists: False`, merge subject `Merge main into staging; keep staging's Ticket Tree for staging.txt`.
2. `ls_tree` of a commit holding `.ai-aftifacts/specs/spec-todo-cli/stories/café-setup-x.md`:
   `('".ai-aftifacts/specs/spec-todo-cli/stories/caf\\303\\251-setup-x.md"',)` and `spec_paths(...) == ()`.
3. `git reset --soft main` on a setup branch after `main` moved, then re-commit: `git diff --stat main HEAD` shows
   `newer.txt | 1 -`.

## Findings

| # | Sev | Where | One line |
| --- | --- | --- | --- |
| H1 | high | `bmad-custom/bmad-build-auto.toml:21` | The setup exception tests git tracking, not `kind: setup`, so the state PR #159 left behind still commits the spec |
| M1 | medium | `runtime/celestia/shared/api/impl/git_cli_api.py:161-167` | A named path that did not conflict is deleted, and the commit subject claims it was kept |
| M2 | medium | `bmad-custom/bmad-build-auto.toml:22` | The dirty-tree exception names one copied file; the dispatch copies two, so a literal Dev ends `blocked` |
| M3 | medium | `runtime/celestia/shared/api/impl/git_cli_api.py:302` | `ls_tree` still C-quotes, so a non-ASCII spec slug gets no `done` (AC 3) and no dispatch copy |
| M4 | medium | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:239-240` | A mixed conflict calls a Ticket Tree path "a product file", and the hand-merge recipe takes `main`'s side |
| M5 | medium | `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:102` | The AC 2 recipe `git reset --soft origin/main` stages the reversal of `main`'s newer commits |
| L1 | low | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:268-272` | The leftover `Ticket Tree` Escalation still recommends a plain hand merge |
| L2 | low | `runtime/celestia/shared/api/impl/git_cli_api.py:164` | The `git rm` result is discarded, so a refused removal reports `could not be settled` with no cause |
| L3 | low | `runtime/celestia/shared/api/impl/git_cli_api.py:189` | One `git ls-files` per named path |
| L4 | low | `skills/factory-dev/SKILL.md:69-70` | The notes are written as a second story-scope note without the FR-35 headings |

### H1 — `bmad-custom/bmad-build-auto.toml:21`

> `A `kind: setup` Story is the exception, because the dispatch copies its spec in untracked, so `git ls-files --error-unmatch {spec_file}` fails: then commit nothing under `.ai-aftifacts/`, …`

The rule keys on git state, not on the Story kind the AC names. Two ways it is wrong:

- **A setup Story whose spec is tracked takes the feature path.** The spec is in `main` when an earlier Setup PR
  carried it — the exact state PR #159 produced (`evidence/pr-159-files.txt`), and the state a re-dispatched setup
  Story starts from, because `_main_start` branches from `origin/main` and `_copy_setup_spec` keeps the existing
  file (`dispatch_story_usecase.py:417-422`). Step 3 then commits `.ai-aftifacts/`, and the new check at
  `push_own_branch_usecase.py:96-103` refuses the push with `CF202`. AC 1 fails: the notes and the flip are
  committed, and no PR opens until the Dev invents a recovery.
- **Any Story whose spec is untracked is treated as setup.** It then commits nothing and moves the plan away from
  the Review Lead into the Handover Note, which is NFR-6 backwards.

Suggested fix: test the kind, not the index — for example `git rev-parse --abbrev-ref HEAD` starting with `setup/`,
or the `kind` the `worktrees.json` entry records (`dispatch_story_usecase.py:444`) — and say "For a `kind: setup`
Story: commit nothing under `.ai-aftifacts/`; if the spec is tracked, reset its commit first". Add a test param that
pins the branch or kind test, not only the command name.

### M1 — `runtime/celestia/shared/api/impl/git_cli_api.py:161-167`

> `for path in paths:` … `if not self._has_ours(worktree, path):` … `self._call(worktree, ["rm", "--quiet", "--force", "--", path])`

`_has_ours` is false for every path that is not in the index at a conflict stage, and the code reads that as "ours
deleted it". A path that merged cleanly is therefore **deleted** from staging's tree. Probe 1 shows it:
`staging.txt exists: False`, and the commit subject still says `keep staging's Ticket Tree for staging.txt` — the
method's own docstring says "Keep HEAD's version of each named path", so the code contradicts the contract it
states. The handler passes a list from a fresh conflict read today, so it is latent; a second caller, a retry that
re-reads paths, or `rerere` turning a conflict into a clean merge turns it into data loss on `staging`.

Suggested fix: decide from the merge in hand, not from a passed list. Read the unmerged set once and act on it
(`git ls-files -u -z` → stage 2 keep, no stage 2 remove), or skip any path with no unmerged entry before `rm`.

### M2 — `bmad-custom/bmad-build-auto.toml:22`

> `4. Verify the working tree is clean, except a setup Story's untracked spec and its `in-review` flip: those stay dirty by design, so do not treat that dirty tree as `blocked`.`

A setup worktree holds **two** copied files: the Story spec and the unit spec. `_copy_setup_spec` copies
`unit.path` as well (`dispatch_story_usecase.py:408-411`), which for a quick unit is
`.ai-aftifacts/specs/<slug>/SPEC.md` (`test_dispatch_story_usecase.py:41`) and for a project unit the Epic file.
Both are untracked on a `main`-based worktree. A Dev that follows step 4 word for word sees a second dirty path
and writes `status: blocked` — the freeze this Story exists to end.

Suggested fix: name the group, not one file: "except the files the dispatch copied from `staging` (the Story spec
and the unit spec) and the spec's `in-review` flip". A test param should pin that phrase.

### M3 — `runtime/celestia/shared/api/impl/git_cli_api.py:302`

> `return tuple(self._local(path, ["ls-tree", "-r", "--name-only", ref]).splitlines())`

`git ls-tree --name-only` C-quotes non-ASCII names unless `-z` is given. Probe 2 confirms it, and `spec_paths` then
returns `()` for the Story. Two effects: `_done_on` finds `0` specs and logs "holds 0 specs in the merged tree; no
`done` is written" (`sync_staging_handler.py:466-476`), so AC 3's "writes the Setup Story's `done`" does not hold
for that Story, and `_copy_setup_spec` copies no spec for it. The report at `report-9-26.md:167` dismisses the
other callers with "`ls_tree` read committed names, not conflicts" — quoting applies to committed names too.

Suggested fix: `["ls-tree", "-r", "--name-only", "-z", ref]` with `strip=False` and a NUL split, and a real-repo
test that a Story whose spec slug holds `é` gets its `done` written.

### M4 — `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:239-240`

> `detail = f"a product file conflicts ({', '.join(paths)})"`

`_refuse_conflicts` is called with **all** conflicts in the mixed case (`:219`), so the message calls a Ticket Tree
path a product file. The test `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict`
(`:172-187`) pins no message, so nothing catches it. The Escalation the User reads then says "merge main into
staging by hand" with no word that the Ticket Tree paths must keep `staging`'s side — a hand merge that resolves
towards `main` is the drift AD-9 forbids.

Suggested fix: pass the product and Ticket Tree paths separately and build three texts: product only (today's),
Ticket Tree only (today's), mixed ("a product file conflicts (…); the Ticket Tree paths (…) stay staging's side").
Pin the mixed text in that test.

### M5 — `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:102`

> `"Drop that commit (`git reset --soft origin/main` then re-commit the product files), keep the "`

Probe 3: after `main` moves, `reset --soft origin/main` moves the branch onto `main` while the index still holds the
old branch tree, so the re-commit records the deletion of everything `main` gained since the branch point. The
setup PR then shows `newer.txt | 1 -` — the Dev reverts another Agent's merged work in the PR the User is asked to
merge. AC 2 requires "says to drop that commit", so the recipe matters.

Suggested fix: name the branch point, not the remote head:
`git reset --soft $(git merge-base origin/main HEAD)`. Add the moved-`main` case to the test.

### L1 — `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:268-272`

> `options=("I merged main into staging by hand", "Leave staging behind main"),` … `recommendation=(` … `"merge main into staging by hand, push staging, then ask "`

For the `product=False` leftover the fix taught the exception text the truth but left the Escalation unchanged: the
User is told to hand merge, with no word that the Ticket Tree paths must keep `staging`'s side. Suggested fix: pass
the refusal kind into `_ask_to_merge` too, and give the leftover its own recommendation ("keep `staging`'s version of
<paths>"), with a test on `escalations[0].recommendation`.

### L2 — `runtime/celestia/shared/api/impl/git_cli_api.py:164`

> `self._call(worktree, ["rm", "--quiet", "--force", "--", path])`

`_call` discards the exit code and stderr. When `git rm` refuses, the path stays unmerged, `left` is non-empty, and
the sync answers `CF609 … Ticket Tree paths could not be settled` with the cause only in a git process that is
already gone. Suggested fix: check the return code and raise `CF999` naming the path and git's stderr, the way
`_local` does.

### L3 — `runtime/celestia/shared/api/impl/git_cli_api.py:189`

> `raw = self._local(worktree, ["ls-files", "-u", "-z", "--", path], strip=False)`

One git process per named path, each bounded by `GIT_COMMAND_TIMEOUT`. A sync that conflicts on fifty spec files
runs fifty extra processes on the runner's critical path. Suggested fix: one `git ls-files -u -z` read, indexed by
path, which also settles M1's stage map in the same call.

### L4 — `skills/factory-dev/SKILL.md:69-70`

> `commit nothing under `.ai-aftifacts/`: copy the notes into the Story Handover Note with` … `` `celestia handover write --scope story --story-id <id> --request-id <new id> --text "<your notes>"` ``

The command is now runnable (R1-5 fixed), but the note it writes is not a Handover Note: the catalog's `text` is
"Markdown with the FR-35 headings for your Role" (`agent_command_catalog.py:158-161`), and the notes under
`## Implementation Notes` hold none. The same write is also asked twice — here, before the build, and again at
`bmad-build-auto.toml:21` — with two request ids, so the log holds two story-scope notes and `records tail -n 1`
hands the next session the end-of-Story one, not the notes AC 1 is about. Suggested fix: name one place (the hand-off
step) and require the note to open with the Role's FR-35 headings, with the notes under one of them.

## What I checked and did not

- Read the whole Story diff for context: `push_own_branch_usecase.py`, `protected_path.py`, `git_api.py`,
  `error_codes.py`, the dispatch copy, `read_build_result`, `_write_setup_done`/`_done_on`, the catalog schema.
- Verified with probes, not by reading alone: the clean-merge deletion (M1), the `ls-tree` quoting and `spec_paths`
  result (M3), the `reset --soft` diff (M5).
- Verified the fixes that hold: `-z` in `merge`/`_unmerged` (raw path, quote-free, `setup_pr_offenders` names it),
  the stage-2 delete/modify decision against a real `delete/modify` repo, the clean-completion commit and its
  subject, the two CF609 texts, `FACTORY_RESULT` untouched, the handover flags against the catalog schema.
- Not verified: the red-first claim for each test (report only), the full suite, the UAT case, `bmad-build`'s own
  hand-off on the fallback path (it holds no commit step, so the skill text is the only guard).

**Verdict: FAIL.** One high, five medium, four low. H1 and M2 are the two that decide whether a setup Story reaches
`in-review` at all.
