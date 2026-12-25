# UAT run 2026-12-25-02 — review comments and approvers, first try

**Cases**: TC-rc-01 FAIL (test data), TC-ap-01 FAIL (test data).
**Environment**: the VM `factory-lab`, booted headless; the harness `tests/uat/harness/story-3-7/` with its stand-in GitHub and the
real runner. No real GitHub and no Claude Code turn. The VM is off again and the scratch home is removed.

| Case | Observed | Cause |
| --- | --- | --- |
| TC-rc-01 | every check passed but the last: the merge answered `CF101` | the seeded PR held no Story spec |
| TC-ap-01 | every check passed but one: the notice was not found | the case read a wrong inbox path |

Both cases are corrected. See runs `2026-12-25-03` and `2026-12-25-04`.
