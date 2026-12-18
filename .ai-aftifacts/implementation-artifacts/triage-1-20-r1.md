# Story 1.20 round 1: leader triage

Base: `705544b1` (Story code `18ad4d9d`, merged by `803baa19`). Reports:
`review-1-20-blind-hunter-r1.md`, `review-1-20-edge-cases-hunter-r1.md`,
`review-1-20-verification-gap-finder-r1.md` (same folder).
Each non-doc fix needs a test that fails first, or a mutant that the new test kills.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| A1 | BH1, EC1 (high) | A squash-merged Agent commit keeps the Role worktree stale forever: `start_factory_usecase.py:382` tests ancestry by SHA, and the runner merges with `gh pr merge --squash` (`github_gh_api.py:334`, `ARCHITECTURE-SPINE.md:455`). AC 4 (`epics.md:854-856`) fails. | Count a worktree commit as held by `origin/staging` when `staging` already holds its work, not only its SHA. Propose the mechanism in your plan; the leader approves it. Prefer a fact the Factory itself wrote (the runner merges at `--match-head-commit <sha>`, so the merged head SHA is on record) over a content guess; a patch-id match of `git diff <merge-base> HEAD` is the fallback. Regression risk: AC 2 (`epics.md:846-848`). Neighbour test: a pushed but unmerged commit still leaves the worktree alone and opens `worktree-stale:<role>`. |
| A2 | BH2, VG2 (medium) | The AC 4 test (`test_start_factory_usecase.py:1070`) deletes a file; it never covers "after the Agent commits its work". | Add a test: the Agent commits on its worktree, the commit reaches `staging` as a squash commit, the next start resets the worktree and removes the problem. It must fail on `705544b1`. |
| A3 | BH3, EC4 (medium) | The refresh can `reset --hard` under a live shared Agent and drop an edit made between `status` and `reset` (`start_factory_usecase.py:369-385`; `_launch_shared_agents` keeps a live session, `:410-415`). | Skip the refresh for a Role whose registered session is live or whose lock is held (the same test `_launch_shared_agents` uses); leave that Role's problem state unchanged. Test with a live registered session. |
| A4 | EC2, EC3 (medium) | A left-over `index.lock` or an unregistered worktree folder makes `status` or `reset_hard` raise, and the whole start fails. The Story record says a stale worktree never fails the start. | Catch the git `FactoryError` per worktree in `_refresh_role_worktree`, open `worktree-stale:<role>` with the git error as the blocker, and continue. One test per case, on real git. |
| A5 | BH4 (medium) | A stale worktree that lacks a newly named skill refuses the whole start with `CF614` (`start_factory_usecase.py:293-300`). | Keep the `CF614` refusal: Story 9.6 is an acceptance criterion (`epics.md:2367`) and wins over the 1.20 record's sentence. Make the `CF614` message name the stale worktree and its blocker when that Role's worktree is stale, so the User knows the fix. Test it. |
| A6 | VG1 (medium) | No test proves a worktree already at `origin/staging` closes an open stale problem (mutant M4 survived). | Add the test; it must kill M4. |
| A7 | BH5 (low) | The remedy text is wrong for both blockers (`start_factory_usecase.py:391-392`). | Give each blocker its own remedy sentence (commit and push vs. discard; uncommitted vs. unmerged). |
| A8 | BH7, EC5 (low) | A recreated worktree keeps an open stale problem for one more start. | Remove the problem when the start creates the worktree. Test. |
| A9 | VG3, VG4, VG5, BH10 (low) | Test gaps: unreadable `HEAD`/`origin/staging`; missing worktree does not prove the refresh is skipped; a staged (`A`) file as dirty. | Add the three tests. |

## Not fixed, with the reason

- BH6 (low, the reset moves the Agent's branch): builder, read it and either fix it inside A1 or reject it in the plan with a reason.
- BH8, VG8 (low, `designs/04-egress-api/git.md:26` still says "only when absent"): a design-package edit. Deferred to the Epic 1 correct-course proposal at epic close (detail tier, boundary `epics.md:838-856`). Do not edit `designs/`.
- BH9 (low, no UAT run, stale tracker): the leader's plan already covers both (verifier UAT, tracker fix after the Story passes).
- VG6, VG7 (low, UAT case cites "AC 5" and lacks AC 3 and the unpushed-commit case): the verifier owns UAT cases and fixes them in its round.

## After the fixes

Gates: the four `AGENTS.md` commands, with counts. A new review round follows (product code changes in A1, A3, A4, A5), with three fresh reviewers.
