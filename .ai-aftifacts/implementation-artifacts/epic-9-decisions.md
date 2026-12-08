# Epic 9 decisions

| # | Question | Answer | Source | Date |
| --- | --- | --- | --- | --- |
| E9-1 | Does Story 9.26 edit `designs/01-project-structure/error-codes.md:57`? | Yes, the `CF609` row, with `error_codes.py`, in one commit. The parity test forces it and the handover names it in the Story scope. | user: this session's handover, build order item 1 ("includes the CF609 text + error-codes.md parity") | 2026-12-08 |
| E9-2 | Does Story 9.26 edit `modules.md:342` and `shared-domain.md:134`? | No. Report both; the epic-close correct-course proposal carries them as two one-line corrections. | contract:`AGENTS.md` Policy (no design edit during the build without a correct-course approval) | 2026-12-08 |
| E9-3 | Which `CF609` wording? | The spec's text verbatim: "a product file conflicts; the message names the files; merge by hand, push `staging`, and start again". | contract:`spec-9-26-…md` AC 3 / Implementation Notes | 2026-12-08 |
| E9-4 | May the leader commit each verified Story and merge it into `feat/epic-9-reliability` without asking? | Yes. No push, no `main`; the scratch-repo reset needs the User each time. | user: recorded answer to the Activate question | 2026-12-08 |
| E9-5 | Does the `CF202` setup-push refusal print a git command? | No. It names every offender path and says to drop that commit without rewriting history, with the files staying on disk and uncommitted. Four printed recipes failed in at least one shape (`reset --soft`, `rebase --onto`, `rm --cached` only, per-status restore against a moved `origin/main`); AC 2 (`epics.md:2823-2824`) asks only for the file name and "drop that commit". | contract:`epics.md:2823-2824` + four review rounds `review-9-26-*-r3.md`, `review-9-26-blind-final.md`, `review-9-26-blind-status.md` | 2026-12-08 |
