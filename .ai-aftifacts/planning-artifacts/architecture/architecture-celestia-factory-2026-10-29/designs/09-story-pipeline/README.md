# 09 — Story pipeline

[`pipeline.svg`](pipeline.svg): the life of one Story from claim to merge, on one page, with every exit (hand SVG,
generated). It follows the canon's run-state table and the sequences in [`../07-sequences/`](../07-sequences/).

| Lane | Steps | Detail |
| --- | --- | --- |
| 1 · Build | Claim → Dispatch → Build → Build result → Validate | [`01-claim-and-build`](../07-sequences/01-claim-and-build.puml), [`02-validate-and-review`](../07-sequences/02-validate-and-review.puml) |
| 2 · Review and merge (right to left) | Review → Grade → User review (when that grade waits for the User) → Merge → Merged | [`02-validate-and-review`](../07-sequences/02-validate-and-review.puml), [`03-grade-and-merge`](../07-sequences/03-grade-and-merge.puml) |

By default a Gold PR skips "User review" and goes from Grade straight to Merge. `gold_approver` and `silver_approver`
set which grades wait for the User. A PR with a failed check never merges.

The Release report waits for the unit's feature and fix Stories only. The runner rings the DM when every one
of them is `done` on `staging`, even while a setup Story of that unit is still open, and the notice names each
open setup Story and its PR. A unit that holds only setup Stories is not ready. The retro notice keeps its own
trigger: the unit's last Story in plan order (FR-13, RD-11).

Each dashed box under a step is an exit. Every exit ends somewhere visible: back to Claim (a Lab loop or a Review
Cycle, counted), a re-dispatch by the runner, a parked Story waiting for the User, or a fix Story first in the order.
After 3 failed Lab loops (one replan) or 5 Review Cycles, the DM raises a rescue Escalation (FR-8, FR-11).

Every step's owner and deadline are in [`obligations.md`](obligations.md): the runner rings a late owner again, then
raises a health problem, then opens an Escalation, so no step ends silently (AD-26).

## Colour code

| Fill and stroke | Meaning |
| --- | --- |
| Indigo border, light indigo fill | An Agent session does the step |
| Blue border, light blue fill | The runner does the step |
| Dashed amber border, amber fill | A wait for the User |
| Dashed light border, grey fill | An exit branch |
| Blue elbow on the right | The hand-off between lanes |

## Change the diagram

```sh
python3 tools/render_pipeline.py 09-story-pipeline/pipeline.svg
xmllint --noout 09-story-pipeline/pipeline.svg
```
