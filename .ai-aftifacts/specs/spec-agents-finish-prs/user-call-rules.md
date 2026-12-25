# When the Factory calls the User

"Call" means: assign, mention, request a review, or ask in a comment.

| PR or event | Who finishes it | Call the User? |
| --- | --- | --- |
| Gold Story PR | the approver set for `gold` (default: the Factory), runner merges | No with the default |
| Silver Story PR | the approver set for `silver` (default: the User), runner merges | Yes with the default, one question |
| Bronze Story PR | goes back to the owner Agent; never merges | No |
| Plan PR inside an approved work unit | runner merges | No |
| Plan PR for a new Epic or a new work unit | the User agrees, runner merges | Yes, one question |
| Retro PR, Wiki PR | runner merges | No |
| Proposal with no User-only path, switch on | Review Lead approves, runner merges | No |
| Design change with no change of scope, switch on | Review Lead approves, runner merges | No |
| Proposal or design change, switch off | the User merges | Yes, one question |
| Proposal that changes a User-only path | the User merges | Yes, one question |
| Change of the intent, the PRD or the holdouts | the User merges | Yes, one question |
| Setup PR | the User merges | Yes, one question |
| Release | the User merges to `main` | Yes, one report |
| The Agent's own PR is replaced or not needed | the owner Agent closes it | No |
| Review comments, red checks, merge conflicts | the owner Agent repairs them | No |
| Two Agents do not agree after 10 exchanges | the User decides | Yes, one question |
| A right, a secret, money or a product decision is missing | the User decides | Yes, one question |

Rules for a call:

- One open question per PR. A new state edits the question; it adds no second one.
- The assignment starts with the question and ends with the answer.
- The label `Manual` marks only a PR that waits for the User.
