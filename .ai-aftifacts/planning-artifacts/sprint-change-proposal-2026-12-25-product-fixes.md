# Sprint Change Proposal — take over the Factory fixes that one product made

Status: approved by the User on 2026-12-25. The document edits are applied.

## 1. Issue summary

One product changed its installed Factory 9 times on 2026-12-24. The release does not hold these fixes, so each install needs `--force` and a repair by hand. The User decided on 2026-12-25 to move the fixes into the Factory, with a setup guide note.

## 2. Changes

| Problem that the product met | New rule | Design text |
| --- | --- | --- |
| A recorded "no" of the User allowed a merge | A Decision Record says `approves`; the newest record decides | AD-16, `P_DECISION`, `agent.decision.record` |
| A Setup PR stayed open to merge while a Dev Agent repaired it | The runner comments once and makes the PR a draft until a new version passes | `modules.md`, `github.md` |
| A Story PR that the User merged by hand kept its old status, so the next Story could not start | The staging sync writes the missing `done` | `modules.md` |
| The User was asked about an Agent that had no session, or that was no longer late | Such an item opens no row, and the runner closes its own settled question | `obligations.md`, `modules.md` |
| One standing problem rang the Delivery Manager each minute, 345 times in one night | It rings again at the next 15-minute digest | `modules.md` |
| `/compact` over the inbox socket ran no command, 19 of 19 times | The runner types it at once; a problem is reported after 3 minutes and removed when the compaction ends | AD-1, `compaction.md`, `wake.md`, `tmux.md`, sequence 04, Story 2.5 AC |
| A raised daily budget did not end the stop of the same day | A raise counts at once, a lower value on the next day | `configuration.md`, `modules.md` |
| The old version of a replaced Wiki page was moved away as a stray file | The store notes the copy in the write journal | none; the design already says it |
| The Validator skill named a fetch that always fails | The skill names the runner's clone | none |

## 3. Mistakes that the review found in the product's fixes

The product runs these too, until it installs the release that holds this change.

| Mistake | Repair |
| --- | --- |
| The runner's question about a late owner settled the late row of a parked Story, so the runner could close it and ask again every 2 minutes | Its own question settles no row |
| A file that did not read could close a question that still stood | A loop that could not read the records, the plan or the health file closes nothing |
| A Setup PR could stay a draft for ever, or be called ready at the version that was sent back | The newest comment on the PR and the last move of the Story decide |
| A User's own draft could be lifted after an earlier hold | The same rule |
| One Story log that did not read stopped every sync of `main` into `staging` | That Story is skipped with a warning |
| A runner restart during a compaction could type a second `/compact` | A line is typed again only 3 minutes later |

## 4. Approach

Direct adjustment, one pull request. Scope class: minor. No Story, no requirement and no MVP scope changes. A Decision Record from before `approves` still counts as an approval.
