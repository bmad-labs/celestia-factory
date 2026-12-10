# Review 9.26 — Edge Cases Hunter, round 1

Story: **9.26 A Setup PR carries product files only**. Diff `c3955cc1...6847385a`, read at `6847385a`.
Model deepseek-v4.1-flash, effort high. Fresh context. Lens: **forgotten corner cases only**.
Severity scale: high / medium / low (`bmad-code-review`).

## Environment and method

- Exported copy for every command and probe: `$TMPDIR/celestia-review-edge-9-26/`
  (`git archive 6847385a | tar -x`). The repo working tree was not used for runs; it holds another
  branch's dirty files.
- Real `git` probes ran in throwaway repos under `$TMPDIR/edge-exp/`, with the head `GitCliApi` and the
  head `setup_pr_offenders` imported from the exported copy.
- No product file edited. `tests/uat/`, the VM, and `.ai-aftifacts/planning-artifacts/` untouched.
  `factory-lab` not started.
- Tests run in the exported copy, all green:
  - `test_push_own_branch_usecase.py`, `test_protected_path.py`, `test_git_cli_api.py`,
    `test_error_codes.py`, `test_dev_skill_story_handoff.py` — `265 passed in 27.02s`.
  - `test_sync_staging_handler.py` — `81 passed in 27.14s`.
- Contracts read: `epics.md:2811-2831`, the Story spec, `plan-9-26.md`, `epic-9-decisions.md`
  (E9-1..E9-4), `designs/04-egress-api/git.md:42`, `modules.md:195`, `error-codes.md:57`, D31,
  AD-7 (`ARCHITECTURE-SPINE.md:261`), AD-23 (`:576`), `AGENTS.md` sections 3, 9, 11.

## Verdict

**FAIL.** 1 high, 6 low, 0 medium.

| # | Severity | Where | One line |
| --- | --- | --- | --- |
| F1 | high | `bmad-custom/bmad-build-auto.toml:21-22` vs `skills/factory-dev/SKILL.md:65-70` | The build hand-off commits the Story spec and demands a clean tree, so a setup Story cannot obey AC1 and end `in-review`. |
| F2 | low | `git_cli_api.py:144,170` | A quoted conflict path is read as a product path, so a Ticket-Tree-only conflict on it refuses instead of keeping `staging`'s side. |
| F3 | low | `sync_staging_handler.py:239` | `CF609` says "a product file conflicts" when the paths named can be Ticket Tree paths. |
| F4 | low | `git_cli_api.py:174-183` | `merge_keeping_ours` on a clean or already-merged ref raises `CF999` with an empty message (`git commit failed: `). |
| F5 | low | `push_own_branch_usecase.py:99-104` | A Ticket Tree path answers `CF202`, whose catalogue text says the path is "Protected for your Role and PR kind", which is not the reason. |
| F6 | low | `push_own_branch_usecase.py:102-103` | The `git reset --soft origin/main` remedy cannot be pushed once the bad commit is on `origin`; no force push exists. |
| F7 | low | `git_cli_api.py:171-173` | The `left` branch of `merge_keeping_ours`, and so the second refusal in the handler, is reached by no test and by no fake. |

---

## F1 — high — the build hand-off commits the spec that AC1 says stays uncommitted

**Where.**

- `skills/factory-dev/SKILL.md:67-70` (changed by this Story):
  ```
  result (NFR-6); that rule is for a feature or fix Story. For a `kind: setup` Story, keep
  `## Implementation Notes` and the `in-review` flip uncommitted in the worktree, and
  commit nothing under `.ai-aftifacts/`: copy the notes into the Story Handover Note with
  `celestia handover write --scope story`, because the setup PR carries product files only (AD-23).
  ```
- `skills/factory-dev/SKILL.md:71`: `Then run \`bmad-build-auto\`, or ... for the build.`
- `bmad-custom/bmad-build-auto.toml:21-22` (unchanged; installed to `_bmad/custom/` by
  `installer/install.mjs:17`):
  ```
  3. Commit only `{spec_file}`, with both Factory trailers: `git commit -m "chore: hand off story at in-review" ...`. Do not push.
  4. Verify the working tree is clean. If it is not, write `status: blocked` in `{spec_file}` frontmatter and use final status `blocked` in step 5.
  ```
- The two steps are pinned by `runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py:116`:
  `assert commit[0].startswith("3. Commit only \`{spec_file}\`, ")`.

**What is wrong.** The Story changed only the Role skill. The workflow the same skill tells the Dev to
run, one paragraph later, still makes the hand-off do the opposite:

- Follow the workflow: step 1 flips `{spec_file}` to `in-review`, step 3 **commits** it. For a setup
  Story `{spec_file}` is `spec-<id>-*.md` or `.ai-aftifacts/specs/<spec-slug>/stories/<setup-slug>.md`,
  both inside `TICKET_TREE`. Step 4 then passes (tree clean). The Dev's next command is `celestia push`,
  which this Story's new check refuses with `CF202`.
- Follow the new skill sentence: the spec stays dirty, so the workflow's step 4 writes `status: blocked`
  and the hand-off line reads `FACTORY_RESULT status=blocked`. The run never reaches `in-review`, so no
  PR is opened at all.

There is no third path in the artifacts: the flip must exist in the worktree (AD-23 reads the status
there), so the spec must be dirty at step 4, and step 4 calls a dirty tree blocked. So **AC1's
mechanism cannot hold in the normal `bmad-build-auto` path**, and every setup Story pays one refusal and
one undocumented recovery (`git reset --soft` / `git restore --staged` by hand) before it can push — or
is reported `blocked`. `AC4`'s "no User git step" is about the sync, but the frozen first setup Story of
journey 2026-12-08-02 now freezes one step earlier.

This is the same contradiction an earlier live run already recorded:
`.ai-aftifacts/implementation-artifacts/report-verify-epic-9-setup-live.md:165` quotes
`:154-155` "Every commit of a `bmad-build-auto` run carries both trailers, the hand-off commit that
moves the spec to `in-review` included", and `:196` calls it "blocker for the rerun". This Story fixed
the trailer sentence (`skills/factory-dev/SKILL.md:159` now adds "except a `kind: setup` Story's flip,
which stays uncommitted") but not the workflow step that performs the commit.

**Input that shows it.** Any `kind: setup` Story built with `bmad-build-auto`; `{spec_file}` is a Ticket
Tree path; step 3 commits it; `celestia push` on the recorded `setup/<slug>` reads that commit through
`changed_paths(worktree, "origin/main", "HEAD")` and raises `CF202`.

**Suggested fix.** Give the hand-off a setup branch, in the same Story:

- In `on_complete`, do not commit `{spec_file}` for a `kind: setup` run, and treat the spec's own
  modification as the expected dirty state in step 4 (for example, clean = `git status --porcelain`
  with `{spec_file}` excluded, or a Factory flag the skill passes).
- Keep the notes reachable through the hand-over note, which the skill already names.
- Update `test_bmad_build_auto_override.py` to pin the setup variant, not one unconditional step 3/4.
  If the leader rules this out of scope, it must become a Story that blocks the setup leg, because
  today AC1's stated behaviour is false for every setup build.

---

## F2 — low — a quoted conflict path is classified as a product path

**Where.** `runtime/celestia/shared/api/impl/git_cli_api.py:144` and `:170`:

```python
conflicts = self._local(worktree, ["diff", "--name-only", "--diff-filter=U"]).splitlines()
...
return self._local(worktree, ["diff", "--name-only", "--diff-filter=U"]).splitlines()
```

**What is wrong.** `git diff --name-only` honours `core.quotePath` (default true), and
`ISOLATED_ENVIRONMENT` (`git_cli_api.py:23-27`) leaves it at the default. A path with a byte outside
ASCII comes back as `"...s\303\251tup..."`, with the quotes and escapes. The sync then classifies that
string with `setup_pr_offenders`, which does not match `TICKET_TREE` because the string starts with
`"`, so `len(ticket) < len(conflicts)` is true and the sync **refuses a Ticket-Tree-only conflict**
instead of keeping `staging`'s side. The `CF609` message then names the escaped path.

**Input that shows it** (measured, real repo):

```
first merge conflicts: ['".ai-aftifacts/specs/spec-todo-cli/stories/s\\303\\251tup-caf\\303\\251.md"']
setup_pr_offenders(that string) -> ()
setup_pr_offenders('.ai-aftifacts/specs/spec-todo-cli/stories/sétup-café.md') -> (that path,)
```

The push side is correct: `changed_paths` passes `-z` (`git_cli_api.py:264`) and returns the path
unquoted; measured `('.ai-aftifacts/specs/.../sétup-café.md',)` and one offender. Only the merge path
quotes.

Reachability: the plan schema restricts Story ids to ASCII
(`runtime/celestia/shared/files/repositories/schemas/06-data-modeling/_common.schema.json`, `storyId`),
so no Factory-created spec can carry such a path. This is defence-in-depth, hence low. It is still a
path the code claims to handle: AC3 says "conflicts only on Ticket Tree paths".

**Suggested fix.** Use the NUL form in `_unmerged` and in `merge`, as `changed_paths` already does:
`["diff", "--name-only", "-z", "--diff-filter=U"]`, `_local(..., strip=False)`, split on `"\0"`.
Then `path in paths` compares real names.

---

## F3 — low — `CF609` says "a product file conflicts" over Ticket Tree paths

**Where.** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:237-241`:

```python
raise FactoryError(
    ErrorCode.STAGING_CONFLICT,
    f"main does not merge into staging: a product file conflicts ({', '.join(paths)}); "
    "merge main into staging by hand, push staging, and start again",
)
```

**What is wrong.** `_refuse_conflicts` is called with three different lists: the full mixed list
(`:219`), and the `left` list from `merge_keeping_ours` (`:225`), which can only hold paths that were
Ticket Tree paths (they were in `ticket`). So the sentence "a product file conflicts" can sit in front
of a `.ai-aftifacts/...` spec path, and in the mixed case the same message contradicts the new
`CF609` text it was changed to match ("a product file conflicts"). The DM reads a cause that is not the
cause, and a Ticket Tree path is named as a product file.

**Input that shows it.** The handler tests' own input: `mock_git.conflicts = [SETUP_SPEC, "README.md"]`
(`test_sync_staging_handler.py:175`) produces
`main does not merge into staging: a product file conflicts (.ai-aftifacts/implementation-artifacts/spec-4-2-…md, README.md)`.
The verifier accepted this for the mixed case; the `left` case makes it a plain false statement.

**Suggested fix.** Name the cause from the list: when `len(setup_pr_offenders(paths)) == len(paths)`,
say "a Ticket Tree file could not be kept"; otherwise keep the product wording and name only the
product paths, with the Ticket Tree paths listed separately.

---

## F4 — low — a clean `merge_keeping_ours` call fails with an empty message

**Where.** `runtime/celestia/shared/api/impl/git_cli_api.py:156-183`. The guard at `:157` only raises
when the merge is non-zero **and** nothing is unmerged; a zero-return merge (already up to date, or a
clean merge) falls through to `:174`:

```python
self._local(
    worktree,
    ["commit", "--quiet", "-m", f"Merge main into staging; keep staging's Ticket Tree for {', '.join(paths)}"],
    config=_author(author),
)
```

**What is wrong.** With nothing staged, `git commit` exits non-zero and writes "nothing to commit" to
**stdout**, so `_local` raises
`FactoryError(ErrorCode.UNKNOWN, "git commit failed: ")` — an empty reason, and the abort is not run, so
`MERGE_HEAD`/index state is left for the next `reset --hard`. The `GitApi` docstring
(`git_api.py:97-103`) says "Returns any conflict left … an empty list means the merge is done"; it does
not define the already-merged input, which is the one that now throws.

**Input that shows it** (measured): call `merge_keeping_ours(merge, "origin/main", (), AUTHOR)` on a
worktree where `origin/main` is already merged:

```
celestia.utils.factory_error.FactoryError: git commit failed:      # traceback at git_cli_api.py:174-183
```

Not reachable from today's handler, because `ticket` is non-empty and the second merge repeats the first
merge's conflicts. It is one call away for any future caller and it makes the failure silent in the log.

**Suggested fix.** Return `[]` when the merge is already up to date (`ref_sha(worktree, "MERGE_HEAD")
is None` and nothing staged), and when the commit does fail, carry `completed.stdout.strip()` into the
message.

---

## F5 — low — `CF202` says "Protected" for a path that is not Protected

**Where.** `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:99-104`:

```python
raise FactoryError(
    ErrorCode.PROTECTED_PATH,
    f"{', '.join(offenders)} is a Ticket Tree file; a setup branch carries product files only. "
```

and `runtime/celestia/utils/error_codes.py:45-49`:

```python
PROTECTED_PATH = (
    "CF202", Status.REFUSED,
    "This path is Protected for your Role and PR kind; propose the change through the right PR",
)
```

**What is wrong.** `protected_path.py:1-10` and `:56-66` state that Ticket Tree files are **not**
Protected; the AD-23 reason here is "a Setup PR carries product files only". An Agent or DM who reads
`CF202` in `celestia status`, a transcript, or a health problem gets a reason ("Protected for your Role
and PR kind … propose the change through the right PR") that is not the rule that fired, and the
recommended remedy (a PR of the right kind) is exactly what is being refused. The plan chose `CF202` to
avoid a new code; that choice makes the catalogue text wrong for this use.

**Input that shows it.** Push a setup branch that changed
`.ai-aftifacts/implementation-artifacts/spec-4-2-a.md`; the record and status show `CF202` with the
catalogue sentence above, while the thrown message says "Ticket Tree file".

**Suggested fix.** Leave the code, narrow its catalogue text so it covers both cases (for example "This
path is not allowed in this PR kind; see the message"), and add the one line to the epic-close
correct-course list next to E9-2's two rows.

---

## F6 — low — the printed remedy cannot be pushed once the branch is on `origin`

**Where.** `push_own_branch_usecase.py:102-103`:

```python
"Drop that commit (`git reset --soft origin/main` then re-commit the product files), keep the "
"spec uncommitted, and push again.",
```

**What is wrong.** For a setup branch that already exists on `origin` (a second `celestia push`, a
re-dispatch that reuses the branch, or a branch created before this Story), the reset rewrites history
and the next push is non-fast-forward. `GitApi.push` (`git_api.py:127`, `git_cli_api.py:237-238`) runs
`git push origin HEAD:refs/heads/<branch>` with no `--force`, so `_network` maps the answer to
`CF503` (`_REJECTED_PUSH` markers) and the Agent has no force push. The advised remedy therefore ends in
a second refusal with no next step. The same advice is safe while the branch is local only, which is the
common case, hence low.

**Input that shows it.** `git push` rejected:
`! [rejected] HEAD -> refs/heads/setup/x (non-fast-forward)` → `CF503`.

**Suggested fix.** Name both recoveries: "or add a commit that restores the Ticket Tree file" (a
net-zero diff passes the check and force is never needed), and keep the reset advice for a branch that
was never pushed.

---

## F7 — low — the `left` branch of `merge_keeping_ours` is never exercised

**Where.** `git_cli_api.py:170-173`:

```python
left = self._unmerged(worktree)
if left:
    self._call(worktree, ["merge", "--abort"])
    return left
```

and the fake at `runtime/celestia/modules/publishing/usecases/fakes.py:156-158`, whose
`kept_conflicts` is never set to a non-empty list by any test.

**What is wrong.** This is the only path that makes the handler open its **second** Escalation and
refuse after a keep-ours attempt; no test reaches it (the handler tests set `mock_git.conflicts`, never
`mock_git.kept_conflicts`), so the refusal is unproven, and a fault in the `git rm`/`abort` ordering
would only appear in production. It is the failure mode AD-7 exists for (keep-ours must never lose
staging's side silently), which makes silence here costly.

**Input that shows it.** Grep of the added tests: no `kept_conflicts = [` anywhere in
`test_sync_staging_handler.py`; the only new `left` assertions are `left == []`.

**Suggested fix.** Two cheap tests: a fake one (`mock_git.kept_conflicts = [SETUP_SPEC]` → one
Escalation, no push), and a real-repo one whose named path is a directory/file conflict so `git rm`
cannot resolve it, asserting the worktree is aborted back to `staging`.

---

## Hunt checklist — every named item, and its verdict

| Item | Verdict |
| --- | --- |
| `setup/` prefix, and a branch that only looks like one (`setup`, `setupfoo/x`) | Handled. `own_branch` (`shared/domain/rules/github_writes.py:130-145`) accepts only `branch == recorded_setup_branch` **and** the `setup/` prefix, so no other spelling reaches the check or the push. |
| Detached HEAD on the Dev worktree | Handled. The check and the push both read `HEAD`. |
| Shallow clone or missing `origin/main` | Missing: `CF604` (`:92-95`), tested. Shallow with no merge base: `git diff A...B` fails, `_local` raises `CF999`; the push is refused, never a pass. |
| Worktree with uncommitted changes | Handled. The check reads commits only, which is exactly what `git push` carries; an uncommitted spec cannot reach the PR. |
| Rename or delete of a Ticket Tree path (push) | Handled. `changed_paths` (`-z`, `-M`) keeps the rename source and a delete; measured unicode and space paths classified correctly. |
| `keep-ours`: delete/modify (both directions) | Handled and measured: staging-delete wins; staging-modify keeps our file against main's delete. |
| `keep-ours`: rename | Handled and measured: staging rename + main edit keeps the moved file with staging's content; rename/rename keeps staging's target and drops main's copy, which is the "staging owns the Ticket Tree" rule. |
| `keep-ours`: binary / CRLF / path with spaces | Handled. `checkout --ours` is byte-level; a path with a space matched and resolved (measured). |
| `keep-ours`: submodule | Not reachable; a Ticket Tree path is a text file. A product-path submodule conflict refuses. |
| `.ai-aftifacts` path outside `TICKET_TREE` | Push: allowed by rule and not producible by a setup Story (its spec is `spec-*.md` or `specs/**`). Sync: counts as a product conflict and refuses — consistent with `git.md:42` "any product path". No finding. |
| Conflict list empty after `--diff-filter=U` but merge incomplete | Handled as a refusal: both `merge` (`:145-148`) and `merge_keeping_ours` (`:157-160`) raise `CF999` and abort; no silent commit. Only the *clean* case is wrong (F4). |
| Merge interrupted halfway | Handled: `reset_hard` clears `MERGE_HEAD` on the next sync; measured second-merge-after-abort runs clean. |
| Second merge attempt after `git merge --abort` | Handled; measured (`merge` → abort → `merge_keeping_ours` on the same tip). |
| `staging` missing (first sync) | Handled: base is `origin/main`, the merge is up to date, no ticket list, push creates `staging`. |
| `merge/` worktree missing | Handled: `worktree_prune` + `worktree_add_detached` (`:212-214`). |
| `merge/` worktree dirty | Tracked changes cleared by `reset --hard`. **Untracked** leftovers are not cleared, so a stale untracked file at a path main adds makes the merge die with `CF999` — pre-existing, outside this diff. |
| Rejected push after the keep-ours commit | Handled: one retry after `fetch`, `reset_hard` discards the attempted merge and the `done`; measured by reading `_merge_staging` (`:194-203`). |
| `_write_setup_done` when another setup Story is merged | Unchanged by this diff. The content proof can still close a Story whose branch content coincidentally equals `main` — pre-existing (`_branch_content_merged`), not introduced here. |
| A sync that runs twice | Handled: second sync sees an up-to-date merge, `done` present, push skipped. |
| Push: branch with no commits / equal to `origin/main` | Handled: an empty diff passes and an empty branch is pushed. |
| Push: untracked spec vs committed spec | Handled: untracked passes (intended), committed refuses. |
| Push: `changed_paths` git failure | Refused with `CF999` and no push; the message is the raw git stderr. |
| `CF609` text: code, design row, handler | `error_codes.py:227-228` and `error-codes.md:57` agree and `test_error_codes` passes; the handler agrees on the product case and is wrong on the Ticket Tree case (F3). |

## Smells and pre-existing observations (not counted)

- `merge_keeping_ours` returns `list[str]` while `offenders`/`changed_paths` are tuples; the
  `GitApi.merge` shape is `list[str]`, so this is consistent with the interface, not a defect.
- F1 makes AC1 true on paper and false in a run; the UAT case `TC-9.26-01` would show it, and it is
  NOT RUN.
- Pre-existing, named not fixed: untracked leftovers in `merge/` (above); the `_branch_content_merged`
  coincidence (above); quoted-path listing in `merge` was already used by `CF609` before this Story, and
  F2 only makes it decide a new branch.
