# Epic 1 close-out decisions

| # | Question | Answer | Source | Date |
| --- | --- | --- | --- | --- |
| 1 | Agent config for this run | `anthropic-balanced`, harness `claude-code` | user: chose "anthropic-balanced (Recommended)" | 2026-12-17 |
| 2 | Commit and merge per Story without asking | Yes, into `chore/close-epic-1`; push and merge into `main` wait for the User | user: chose "Yes, commit and merge to branch" | 2026-12-17 |
| 3 | `TC-1.19-03` and the 1.21 "Copy code" case | Run live with the User at the end | user: chose "Live with you at the end" | 2026-12-17 |
| 4 | Scope | 1.20 review and UAT, 1.19 UAT, tracker fix, 1.21 build, short retrospective; no other action items | user: chose "Yes, that scope" | 2026-12-17 |
| 5 | Order | 1.20, then 1.19, then 1.21: 1.21 builds on the 1.19 login protocol (`control.login`) | contract:`epics.md:858-877`; leader | 2026-12-17 |
| 6 | Story 1.20: does a squash-merged Agent commit count as "held by origin/staging"? | Yes. AC 4 asks for the reset after the Agent's work merges, and the runner always squash-merges; the mechanism is approved in the 1.20 fix plan. Detail tier: boundary `epics.md:846-856` | contract:`epics.md:854`; contract:`runtime/celestia/shared/api/impl/github_gh_api.py:334`; leader | 2026-12-17 |
| 7 | Story 1.20: stale worktree plus a newly named skill | Keep the `CF614` refusal (Story 9.6 AC wins over the 1.20 record's sentence); the message names the stale worktree | contract:`epics.md:2367`; leader | 2026-12-17 |
| 8 | `designs/04-egress-api/git.md:26` wording | Fix in the Epic 1 correct-course proposal at epic close, detail tier | leader | 2026-12-17 |
