---
title: 'One category label on each pull request of the Factory'
type: 'feature'
created: '2026-12-28'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The User cannot see what a pull request is for. Only a graded Story PR carries a label (`gold`, `silver`, `bronze`), and most PRs carry none.

**Approach:** Each PR that the Factory opens carries one category label, chosen from the start of its head branch: `proposal/` → `Factory Enhancement`, `plan/` → `Plan`, `wiki/` → `Memory Update`, `story/` and `setup/` → `Implement`, `blueprint/` → `Design`, `retro/` → `Retrospective`. The runner sets it when it opens the PR, because a Wiki PR merges within seconds. The GitHub watch adds a missing one to an open Factory PR. A label that fails never blocks an open or a merge. The grade labels and `Manual` stay as they are.

</frozen-after-approval>

## Implementation Notes

The change set holds these parts. The User approved each one.

| Part | What it does | Main place |
| --- | --- | --- |
| Category label | As in the intent above. One refused label ends the round of the watch. | `shared/domain/rules/github_writes.py` |
| Approval question | The `approve` verdict of a Story PR carries `explanation`. The question shows it as a sentence, a picture and a table. The code stands in a closed block. | `shared/domain/rules/silver_review.py` |
| Restore read | `celestia records tail` counts as the read of the restore checkpoint, as `records show` does. | `modules/reading/usecases/restore_read.py` |
| Quiet health problems, late question records | The change the product merged as its PR 199. | `shared/domain/rules/health_digest.py`, `modules/observing/usecases/watch_github_usecase.py` |
| No false "late" alarm after an answer | The change the product merged as its PR 215. | `shared/domain/rules/obligations.py`, `modules/clocks/usecases/sweep_obligations_usecase.py` |
| Agents read documents themselves | A Dev Agent reads its own plan entry. No Agent asks another one for something a file says. | `bmad-custom/bmad-build-auto.toml`, `skills/` |
| Help one step at a time | The Lab mate is asked first. `cannot-help` moves the request up at once. | `modules/help/usecases/reply_help_usecase.py` |

## Review Triage Log

One blind review, 17 findings.

- Repaired: a second label rule in the skills, the unescaped headline, the id and mention check that an open code fence
  could pass, reasons that named "this file" with no file, a major upgrade with no package name, package names that
  GitHub could read as a mention, the label of a cut Wiki publish, the label retry without an end, two categories on one PR,
  stale test cases.
- Accepted: a slow label call delays the answer of `celestia pr open`; the call has a request id, so a retry is safe.
- Accepted: `gh label create --force` sets the colour of a label the product has already, as the grade labels do.
- Accepted: a second Blueprint drift with the same text rings after the reminder time; the merged product change says so.
- Open for the User: FR-20 of the PRD and C20 of the intent say that the User reads code; AD-9 does not name
  `apps/factory_exec.py`; `obligations.md` does not name the new clock of a parked Story.

## Verification

- Unit tests, installer tests, ruff and the design checks pass.
- `TC-hq-01`: NOT RUN. `TC-pq-02` and `TC-pq-03` must run again, because a PR can now hold a category label too.

