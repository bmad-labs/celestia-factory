---
title: 'A Story that updates the design stays Gold'
type: 'feature'
created: '2026-12-29'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Each Story that updates a technical design file is Silver and waits for the User. In one product this made about 78 of 87 waiting hours, and the User approved each of these PRs.

**Approach:** A technical design file that the Story's `touches` name raises no risk flag, so the PR can be Gold. The Review Lead asks the Architect if the change still follows the intent, the PRD and the architecture. A change that goes against them is a blocking finding and goes back to the Lab. A path that the User put in `always_review` still asks the User. A design file outside `touches` is still Bronze.

</frozen-after-approval>

## Implementation Notes

- `modules/delivery/usecases/execute_request_usecase.py` gives only `always_review` to `always_review_flags`.
- `skills/factory-review-lead/SKILL.md` names the two questions to the Architect and the blocking finding.
- The change set also holds two changes that the product merged as its PRs 230 and 240. A helper's log counts as progress of a busy Agent, a running command gets 20 minutes, and an early health digest repeats only open problems.

## Verification

- Unit tests, installer tests, ruff and the design checks pass.
- No case was run on the VM.
