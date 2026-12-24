---
title: 'The Operations Director updates the Factory and the design by itself'
type: 'feature'
created: '2026-12-24'
status: 'done'
route: 'plan-code-review'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Every change to the Factory and to the design waits for the User. On 2026-12-24 the User merged 22 Proposals and 8 Blueprint Change PRs by hand in one product.

**Approach:** Stories 9.29 and 9.30. The runner merges a Proposal or a design-only Blueprint Change when the Operations Director asks and the Review Lead approved it. Safety, money, settings and product scope stay with the User. One issue per day, `Blueprint Changed — <date>`, lists every such merge. A Factory update that does not run returns to the last good one by itself. The switch `director_merges_proposals` is `false` by default.

</frozen-after-approval>

## Acceptance Criteria

The criteria of Stories 9.29 and 9.30 in `epics.md`.

## Implementation Notes

- The launcher is a shell script inside the launchd job. It counts the starts of a runtime tree and runs the last good tree after 3 starts without a complete loop. The runner that installs this change still writes the first new job, so the way back protects from the next update on.
- The start check is `runner_app.py --check`. A tree without that flag is older than the check and passes, so a return to it stays possible.
- Merges land at once. The 60 minutes are between two deploys, not between two merges, so the Agents restart once for all merges in between.
- `pr_merge.py` holds the verdict read and the merge at a head, which the Story, Plan, Retro and Proposal merges share. It is a User-only file, with the daily report and the start check.
- A merged PR gets a row in the daily issue only when the check run `factory/graded` is on its head. That check tells the runner's own merge from a merge by the User.
- The runner reads an open daily issue for 7 days. Without that limit, issues that nobody closes would use up the GitHub rate limit.
- The User asked in the same session: a PR that does not wait for the User is not assigned to the User, because GitHub sends a notice for every event of an assigned PR. The runner decides it. An Agent's `assignee` counts only on a draft Plan PR, which holds the split question. A design PR gets the assignment only together with the label `Manual`.
- The VM case found an older fault: a runner whose Factory home is behind a link did not know its own runtime, so it reloaded on every loop. Such a runner could also never mark its runtime good. Fixed, with a test.

- A runtime counts as good only after it read `main`. Without that rule, an update that breaks the read of `main` would look good and could never receive its repair.
- The merge reads the checks of every app, also of a CI that is not GitHub Actions. It does not read the older commit statuses of GitHub.

## Review Triage Log

- high: a loop in which the deploy failed still marked the tree good. Fixed, with tests: the mark needs one read of `main`, and after 10 loops without one the Factory goes back.
- high: a red check of another CI app did not stop the merge. Fixed, with tests.
- high: guard code outside `modules/guarding/` could merge without the User. Fixed: the hooks folder and five more files are User-only, in the code and in AD-9.
- medium: the returned runner reloaded itself on every loop while GitHub did not answer or the repair did not start. Fixed, with tests.
- medium: three normal starts of a runtime older than the launcher looked like a fault. Fixed, with a test.
- low: the health problem closed before the repair ran. Fixed, with a test.
- low: the lookup of the daily issue could find the issue of another PR number. Fixed: the key holds the number before the date.
- low: no test for a clean stop. Added. The VM case joins the launcher, the deploy, the watch and the reload.
- low, accepted: a start check that hangs holds the runner 120 seconds per loop. It needs a tree that the merge check never saw.
- low, accepted: a merge that GitHub refused and the User then made by hand can get a row in the daily issue.

## Verification

- `TC-9.29-01`, `TC-9.30-01`: PASS on the VM, run folder `tests/uat/run/2026-12-24-04/`. `attempt-1-case-fault` and `attempt-2-c929-tmp-link` in its evidence are the runs before the corrections.
- Ruff, the installer tests, the design checks and the full pytest suite pass.
- The rule for the assignee has unit tests only. No live Agent used the new skill text, and no run used the real GitHub.
