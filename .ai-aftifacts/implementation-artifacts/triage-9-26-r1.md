# Story 9.26 round 1: leader triage

Base: `6847385a`. Reports: `review-9-26-blind-r1.md`, `review-9-26-edge-r1.md`, `review-9-26-gap-r1.md`,
`report-9-26-verify.md`.
Each non-doc fix needs a test that fails first, or a mutant that the new test kills.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R1-1 | blind M1, edge low | `git_cli_api.py:144,186` `merge`/`_unmerged` split `git diff --name-only` without `-z`; a non-ASCII conflict path comes back C-quoted (`"…/caf\303\251-setup.md"`), misses `TICKET_TREE`, and the sync refuses `CF609` forever. Probed. | Read conflict paths with `-z` and split on NUL, in `merge` and `_unmerged`. Test (fails first): a real-repo conflict on `.ai-aftifacts/specs/spec-todo-cli/stories/café-setup.md` returns the raw path and `setup_pr_offenders` names it; plus a handler case that this conflict-only path merges and writes `done`. Regression risk: every other `git diff --name-only` caller; check them. |
| R1-2 | edge high | `bmad-custom/bmad-build-auto.toml:21-22` step 3 commits `{spec_file}` and step 4 requires a clean tree, so on a setup branch the hand-off either commits a Ticket Tree file (push answers `CF202`) or ends `blocked`. AC 1's effect cannot hold through the template the Dev actually runs. | Change the template: when `{spec_file}` is untracked (`git ls-files --error-unmatch` fails — the setup dispatch copies it in), commit nothing under `.ai-aftifacts/`, leave the notes and the `in-review` flip in the worktree, write the notes into the Story Handover Note (`celestia handover write --scope story --story-id <id> --request-id <new> --text "<notes>"`), and do not treat the dirty tree as `blocked`. Test (fails first): a text assertion over `bmad-custom/bmad-build-auto.toml` in the style of `test_dev_skill_story_handoff.py`, naming the untracked-spec rule and "do not treat" the dirty tree as blocked. |
| R1-3 | gap M1, blind low | `sync_staging_handler.py:224` `if left:` has no test; `publishing/usecases/fakes.py` never sets `kept_conflicts`, so the branch is dead in tests. | Set `kept_conflicts` in the fake; test (fails first): `left` non-empty → one Escalation naming the paths and `CF609`, no push, no `done`. |
| R1-4 | blind low | `_refuse_conflicts` hardcodes "a product file conflicts" but is called with `left`, which holds Ticket Tree paths only. | Pass the reason: product conflicts use the spec's `CF609` text; a Ticket Tree leftover names the paths and says they could not be settled, and still raises `CF609` (the code stays, the text tells the truth). Test pins both texts. |
| R1-5 | gap low | `skills/factory-dev/SKILL.md:70` says `celestia handover write --scope story`; the command requires `--request-id`, `--story-id` and `--text` (`agent_command_catalog.py:135-175`), so the Dev gets `CF101`. | Write the full runnable command in the skill text. Pin it in the skill test. |
| R1-6 | gap low | `test_dev_skill_story_handoff.py:52` does not pin `in-review`; deleting the flip from the skill keeps 18 tests green. | Assert the skill names the `in-review` flip for a setup Story. |
| R1-7 | gap low, blind low | `git_cli_api.py:170` the `merge_keeping_ours` clean-completion path is untested. | Test: a `merge --no-commit` that completes with no conflict commits and returns `[]`. |
| R1-8 | blind low | delete/modify is inferred from a failed `checkout --ours`, so any other checkout failure makes the runner `rm` staging's copy. | Decide from the unmerged stage set: `git ls-files -u -z -- <path>` with no stage 2 means staging deleted the path. Keep the `remark` → `rm` behaviour only then. Test the permission-failure case does not delete a file. |
| R1-9 | blind low | `spec-9-26-…md:146` ties the gate counts to `236256d4`, not the reviewed head. | At the end, record the gate counts against the round-2 head. |

## Not fixed, with the reason

- **blind M2** — `designs/03-ingress-api/_api.json` `agent.push.errors` omits `CF604`/`CF202`: a design source
  file. Policy needs the User's approval for a design edit; it joins the epic-close correct-course batch
  (`error-codes.md` "Used by" cells, `configuration.md`/`obligations.md` rows from 9.21, the `P_BUILD_RESULT`
  `spec_path` description). Reported, not silently dropped.
- **blind low (push checks the branch prefix, not the `kind: setup` record)**: AC 2 says "on a `setup/` branch".
  The prefix is the contract; no change.
- **blind low (the Ticket Tree rule lives in `protected_path.py`, whose docstring says Ticket Tree files are not
  Protected)**: module layout, no design violation; the rule belongs with the other path globs.
- **blind low / gap low (over-pinned tests, plan wording, CF202 for a Ticket Tree path)**: accepted as they are;
  `CF202` is the error the spec names.
- **gap M2 (AC 1 has no UAT scenario)**: AC 1's effect is proved by the new template test plus the UNIT skill
  test; the end-to-end proof is the RETRO-9-05 journey, where a setup Story must reach `done` with no `CF609`.
  Record that limit in the spec's `## Verification` instead of inventing a costly court scenario.

## After the fixes

Re-run the four gates with counts. The product-code change is larger than a small patch, so round 2 gets
three fresh reviewers (`review-*-r2`), then the verifier re-runs the gates and the mutants.
