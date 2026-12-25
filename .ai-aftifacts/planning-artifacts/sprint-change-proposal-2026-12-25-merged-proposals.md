# Sprint change proposal: eight repairs that one product made

Date: 2026-12-25. Status: approved by the User on 2026-12-25. The document edits are applied. Scope: minor.

## 1. Issue

The Operations Director of one product repaired its Factory copy in eight Proposals, and the User merged them. The Factory source does not hold them. The next install over that product would stop with `CF615`, or remove them with `--force`.

## 2. Repairs

| Repair | Before | After |
| --- | --- | --- |
| Question about a late message | the User is asked while the Agent still works | the question waits while the owner reads its inbox, at most 2 hours |
| Read a PR | an Agent has no GitHub login, so it cannot read a PR | new command `celestia pr show` for the three lead Roles |
| Old compaction note in the prompt | one key press removed one row only, and the rest stayed | the runner removes every row, and never the words of the User |
| New setting in a release | the running version refused the config of the next one | the next tree checks its own config with its own schema |
| Start check of a new runtime | an invalid config passed the check | the check also loads the config |
| Two spec files of one Story | the runner read the first file, also a helper file | the runner reads the file with a `status:` line |
| Move of `staging` | a quoted `done` or a quick-flow spec sent a Story back; a mode change passed | both are read correctly |
| `README.md` in the holdouts folder | the runner waited for a result that never came | the file is no scenario |
| User-only files | 17 files with merge, budget and permission code were free | only the User merges a change of them |

## 3. Impact

PRD and epics: none. No Story changes.

| Artifact | Change |
| --- | --- |
| Spine AD-9 | 17 more User-only files; the start check loads the config |
| `designs/03-ingress-api/_api.json` | the new method `agent.pr.show`; the generated files follow |
| `designs/README.md`, `01-project-structure/README.md`, `modules.md` | name the new command, its use case, the wait of a question and the spec file that counts |
| `04-egress-api/github.md` | "Read PR" also reads `labels` and `body` |
| `09-story-pipeline/obligations.md` | when a question about a message waits |
| `05-claude-code-integration/compaction.md` | how the runner clears its own old note |
| `01-project-structure/shared-domain.md` | which moves of `staging` are harmless |
| `01-project-structure/configuration.md` | which schema checks the config of the next version |

## 4. Approach

Direct adjustment. The code comes from the product with the product paths changed to the Factory paths. Each repair gets tests that fail on the old code.

## 5. Handoff

Developer. Done when all tests pass and the design checks report no new problem.
