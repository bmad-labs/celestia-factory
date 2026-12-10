# Review 9.26, round 1: verification gap

Story 9.26 "A Setup PR carries product files only". Diff `c3955cc1...6847385a`. Lens: is this covered
by tests. Reviewer `gap-reviewer-9-26`, model deepseek-v4.1-flash. Fresh context.

- **Verdict:** FAIL. 2 medium, 4 low.
- **Head read:** `6847385a` (code `236256d4`). Working tree of the repo not used for a test run.
- **Copy:** `$TMPDIR/celestia-review-gap-9-26/`, exported with `git archive 6847385a | tar -x`.
- **Cleanup:** every mutation restored; all 16 changed files match `git show 6847385a:<path>` by sha256.
  No VM started. No product file of the repo edited.

## What I ran

| Run | Copy | Result |
| --- | --- | --- |
| The six touched test files | base | `346 passed in 33.00s` |
| Two probe tests (added in the copy only, see F1 and F2) | base | `2 passed in 8.96s` |
| Mutant: `sync_staging_handler.py:224` `if left:` → `if False:` | m1 | `81 passed in 24.90s` (no test red) |
| Mutant: `git_cli_api.py:170` `left = self._unmerged(worktree)` → `left = []` | m2 | `43 passed in 6.47s` (no test red) |
| Mutant: drop `` and the `in-review` flip `` from `SKILL.md:68` | m3 | `18 passed` (no test red) |

Command, all runs:
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q <files>`.

---

## F1 (medium): the leftover-conflict refusal in the sync handler has no test

- **Changed surface:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:223-225`

  ```python
  left = self._git.merge_keeping_ours(merge, REMOTE_MAIN_BRANCH, ticket, self._app_token.identity())
  if left:
      self._refuse_conflicts(head, staging_sha, left)
  ```

- **Untested branch:** `if left:` is true. Nothing in the repo sets `FakeGit.kept_conflicts`
  (`grep -rn kept_conflicts runtime/celestia` finds only `publishing/usecases/fakes.py:57,158`; no test
  assignment). The only handler tests that reach this line use `conflicts` of Ticket Tree paths and the
  fake always returns `[]`.
- **Existing test evidence:** none. `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict`
  (`test_sync_staging_handler.py:1459`) is the real-repo case and it returns no leftover. The verifier's
  mutant (b) changed the *first* branch only (refuse on any conflict) and mutant (e) is the primitive;
  neither touches `if left:`. None of the five verifier mutants enters this branch.
- **Missing verification:** an assertion that a non-empty leftover opens exactly one Escalation, raises
  `CF609`, and pushes nothing.
- **Demonstration:** with `if left:` changed to `if False:` the whole handler file stays green
  (`81 passed`, m1). Shipping that regression means `_write_setup_done` writes the Setup Story `done` and
  the push sends `staging` while main was never merged: the exact pass AC3 forbids, reported as success.
- **Probe (passes today, not committed):** with `mock_git.conflicts = [SETUP_SPEC]` and
  `mock_git.kept_conflicts = ["README.md"]`, `execute` raises `CF609`, opens one Escalation, and calls no
  `push`. The behaviour works; nothing protects it.
- **Disposition: patch.** Add `test_should_open_one_escalation_when_merge_keeping_ours_leaves_a_conflict`
  to `test_sync_staging_handler.py`, using `FakeGit.kept_conflicts`.

## F2 (low): `merge_keeping_ours` never returns a leftover in any test

- **Changed surface:** `runtime/celestia/shared/api/impl/git_cli_api.py:170-173`

  ```python
  left = self._unmerged(worktree)
  if left:
      self._call(worktree, ["merge", "--abort"])
      return left
  ```

- **Untested branch:** the non-empty return after an abort. The three real-repo tests assert only
  `left == []` (`test_git_cli_api.py:284,300,329`). Mutant `left = []` keeps the file green
  (`43 passed`, m2).
- **Existing test evidence:** `test_should_keep_staging_side_when_the_ticket_tree_path_is_deleted_on_staging`
  and the two keep-ours tests all resolve every path, so `left` is empty. No test names a path that is not
  the conflicted one.
- **Missing verification:** `left == [<unmerged path>]` and a clean tree after the abort.
- **Demonstration:** a probe with a conflict on `docs/guide.md` and `paths=("docs/other.md",)` returns
  `["docs/guide.md"]` and leaves `git status --porcelain` empty. The probe passes today; no committed test
  would notice if the abort were dropped or an unresolved path were silently dropped from `left`.
- **Consequence:** without this test, F1's handler guard has no unit beneath it, and a change that makes
  `left` always `[]` (m2) is invisible until `git commit` fails on the unmerged index in production.
- **Disposition: patch.** Add
  `test_should_return_the_left_conflict_when_a_named_path_is_not_the_conflicted_path` to
  `test_git_cli_api.py`.

## F3 (medium): AC1 names a real effect, and only a skill-wording test covers it

- **Changed surface:** `skills/factory-dev/SKILL.md:67-70`, the setup paragraph AC1 orders.
- **Impacted site:** AC1 (`epics.md:2819-2821`): "the Dev skill keeps its Implementation Notes and its
  status flip uncommitted in the worktree, and the Story Handover Note carries the notes". The claimed
  proof is `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read`
  (`test_dev_skill_story_handoff.py:64`).
- **Existing test evidence:** that test asserts seven substrings of the section
  (`kind: setup`, the heading, `uncommitted`, `commit nothing under …`, `Story Handover Note`,
  `` `celestia handover write --scope story` ``, `carries product files only`). It never reads a worktree,
  a commit or a `handover.written` record. It is a source-text check of the instruction, not of the
  behaviour.
- **Missing verification:** any observation that (a) a setup Dev leaves `## Implementation Notes` and the
  `in-review` flip uncommitted, and (b) a `handover.written` record for that setup Story holds the notes.
  `tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md` has three scenarios (push
  refusal, sync after merge, product conflict) and none for AC1, so the UAT would not close it either. The
  spec's `## AC to test` row for AC1 presents the text test as the proof.
- **Demonstration:** an Agent that ignores the paragraph, or a paragraph that loses half its meaning,
  leaves every test green. The failure mode is the one Story 9.26 exists to remove (a setup Dev commits
  the spec, every sync refuses `CF609`).
- **Disposition: patch.** Add a `TC-9.26-01` scenario that runs one `kind: setup` Dev and asserts from
  `git status` in its worktree and from the `handover.written` record. A unit test cannot observe an
  Agent's commits. Until it runs, AC1 is unverified. (I did not edit `tests/uat/`.)

## F4 (low): the AC1 test does not pin the status flip

- **Changed surface:** `skills/factory-dev/SKILL.md:68`

  ```markdown
  `## Implementation Notes` and the `in-review` flip uncommitted in the worktree, and
  ```

- **Untested branch:** the words `in-review` in that paragraph. AC1 names "its status flip" separately
  from the notes, and the runner reads the status from the worktree.
- **Existing test evidence:** the parametrized list at `test_dev_skill_story_handoff.py:52-60` has no
  `in-review` item. The `in-review` item at `:77` is asserted against `## Commit trailers`, a different
  section. `test_dev_skill_story_pr.py:20` is the PR section.
- **Missing verification:** `"`in-review` flip"` (or `in-review`) in `section("## Before you code", …)`.
- **Demonstration:** deleting `` and the `in-review` flip `` from the skill keeps all 18 tests green
  (m3). The flip instruction can vanish with a green gate.
- **Disposition: patch.** Add one more `wording` case, `"`in-review` flip"`.

## F5 (low): the new skill command is not checked against the command schema

- **Changed surface:** `skills/factory-dev/SKILL.md:69-70`

  ```markdown
  commit nothing under `.ai-aftifacts/`: copy the notes into the Story Handover Note with
  `celestia handover write --scope story`, because the setup PR carries product files only (AD-23).
  ```

- **Impacted consumer:** the Dev Agent that runs that command. `agent_command_catalog.py:135-174` defines
  `celestia handover write` with `required: ['request_id', 'scope', 'text']` and
  `if scope == story then required: ['story_id']`. Flags map one-to-one to schema properties
  (`shared/transports/cli/agent_command.py`), with no fill-in. As written the command answers `CF101`.
  The other Role skills state the full form (`factory-delivery-manager/SKILL.md:45,189`), and the new line
  omits `--story-id`, `--request-id` and `--text`.
- **Existing test evidence:** `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read` asserts
  the substring only. No test parses a skill command against `agent_commands`/the catalog, so a skill
  command that cannot run passes.
- **Missing verification:** a check that each `celestia …` invocation a skill states for `handover write`
  carries the flags the catalog requires for its `scope`.
- **Demonstration:** an Agent that copies the phrase gets `CF101` and invents a recovery, or skips the
  handover: AC1's second half fails while all tests are green.
- **Disposition: patch.** Extend the pin to the full invocation
  (`` `celestia handover write --scope story --story-id <id> --request-id <id> --text "<notes>"` ``), and
  keep the section's shorthand context. Note the same shorthand already exists at `SKILL.md:59-60`; the
  new line is the one AC1 relies on.

## F6 (low): two tests over-pin text the design does not fix

- **`test_push_own_branch_usecase.py:372`**

  ```python
  assert raised.value.message == "origin has no `main` branch; fetch it and push again"
  ```

  No design row fixes the `CF604` message for this path (`error-codes.md` row and AD-7 name the code, not
  the text). The AC says only that a missing `origin/main` is not a pass.
- **`test_git_cli_api.py:250-254`**

  ```python
  assert [argv[-2:] for argv, _ in mock_run.calls] == [
      ["--no-commit", "origin/main"],
      ["--name-only", "--diff-filter=U"],
      ["merge", "--abort"],
  ]
  ```

  This pins the way unmerged paths are read (`git diff --name-only --diff-filter=U`). `git_api.py:98-106`
  and `git.md:42` state the outcome, not the command. An equivalent `git status --porcelain` implementation
  fails the test without breaking a contract.
- **Disposition: patch.** Assert the code and the `ref` in the message, not the whole sentence; assert the
  abort happened (`left` returned, merge not in progress), not the exact argv. Low: these tests do not
  hide a product failure, they only make a safe refactor red.

---

## Verifier mutant coverage, against the branches

| Verifier mutant | Branch covered | Branch missed |
| --- | --- | --- |
| (a) remove the setup push check | push refusal, CF202 | none on the push side |
| (b) refuse on any conflict | first handler split | the `if left:` refusal (F1) |
| (c) CF609 text | parity | none |
| (d) `setup_pr_offenders` returns `()` | rule and push | none |
| (e) `checkout --theirs` | keep-ours content, delete/modify | the leftover return (F2) |

The mutants prove the happy path and the rule; none enters the leftover-conflict path, so F1 and F2 stand
untested. The push path (CF202, CF604, product-only, story-branch gate, no record, no call) is fully
pinned by tests: each line has a test that fails if it is wrong.

## Fakes

- `FakeGit.merge_keeping_ours` (`publishing/usecases/fakes.py:156-158`) models no index and never leaves a
  conflict, which is correct only because the real behaviour is proved by the three real-repo tests in
  `test_git_cli_api.py` (kept content, `git add` after `checkout --ours`, `git rm` for delete/modify, clean
  `status --porcelain`). The builder's red pass at `report-9-26.md:76-80` and mutant (e) confirm it.
- The one real-git behaviour the fake hides is the leftover conflict, and that is F1. No other hidden
  behaviour is depended on: the handler test that proves the outcome (`:1459`) uses `RecordingGit`, a real
  `GitCliApi`.
- `RecordingPathsGit` (`test_push_own_branch_usecase.py:34`) records the range, so
  `(worktree, "origin/main", "HEAD")` is pinned. The three-dot branch-point semantics it relies on are
  already proved with a real repo in `test_git_cli_api.py:517-537`.

## Other findings

- `sync_staging_handler.py:234-240`: `_refuse_conflicts` always says "a product file conflicts
  (<paths>)". On the F1 path, `left` holds Ticket Tree paths that could not be kept, so the message names a
  cause that is false. AC3 and `git.md:42` do not fix the wording for that case, and no test reads it.
- `report-9-26-verify.md:157` says "every AC has a live test". AC1's is the skill-word test (F3), and the
  AC1 status flip is not pinned (F4).
- UAT `TC-9.26-01` is NOT RUN and covers AC2, AC3 and AC4 only; AC1 has no scenario.

## What this review verified, and what it did not

- Verified: the six touched test files pass at `6847385a`; the two probes establish that both F1 and F2
  branches are reachable and work; the three mutants stay green, so no committed test protects them.
- Not verified: the real CLI exit `3` on the push refusal and the real court run; those rest on the unrun
  UAT. I did not start the VM.
