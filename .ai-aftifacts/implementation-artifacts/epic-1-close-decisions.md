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
| 9 | Story 1.20 round 2 plan | Approved: A1 uses the runner's own `request.done` `merge:<pr>:<sha>` record; condition: cover User-merged Blueprint Change and Proposal PRs with a recorded fact, else a named deferral (no new outside call or record kind) | contract:`execute_request_usecase.py:919`; contract:`ARCHITECTURE-SPINE.md:260`; leader | 2026-12-17 |
| 10 | Story 1.21 design (G1–G12) | Option 2, `celestia login --clipboard`, started by the User or the User's own assistant session; a script watches the clipboard and sends the code; the code never appears in any output, log or record, so no Agent learns it | user: "The Agent using script to observe for the code … Agent never read and know the code"; follow-up chose "You or your own assistant" | 2026-12-17 |
| 11 | 1.21: a rejected code | The helper stops and says to run `celestia login --clipboard` again | user: chose "Stop and say: run it again" | 2026-12-17 |
| 12 | Detail fixes D1–D4 and E9 in the 1.21 proposal | Approved | leader; boundaries cited in `sprint-change-proposal-2026-12-17-epic-1-login-helper.md` section 6 | 2026-12-17 |
| 13 | Story 1.19 BH5: an Agent can detach a process and bind as the User | Deferred: AD-2 caller binding is architecture tier; needs a correct-course proposal and the User | contract:`ARCHITECTURE-SPINE.md:146`; leader | 2026-12-17 |
| 14 | Committed real authorize URLs in `tests/uat/run/2026-11-10-01/evidence/` | Redact in a new commit; no history rewrite (the login expired; the URL holds no verifier) | leader | 2026-12-17 |
| 15 | 1.19 B9: block a Bash read of `registry/login.json` | Yes: new code `CF211 LOGIN_FILE_DENIED` (detail, X1), alert rule `protected-path` reused; the leader applied the design row | contract:`epics.md:833-835`; `sprint-change-proposal-2026-12-17-epic-1-detail.md` X1; leader | 2026-12-17 |
| 16 | 1.19 B2: new timer entry for the login deadline | Approved; its `modules.md` row is detail X2, applied after the build names it | contract:AD-25 Rule "Timeout"; leader | 2026-12-17 |
| 17 | 1.19: EC6 orphan child after a runner restart | Deferred: needs the child pid in `login.json` (stored record contract, design-contract tier) | leader | 2026-12-17 |
| 18 | TC-1.20-01 home on the VM | Demo home `~/.celestia/bmad-labs-celestia-factory-test` (scratch state; the next journey fixture resets it); `celestia stop` after each start; the squash step's `request.done` record is hand-seeded and marked as a stand-in | leader; a second home shares the one `factory/state` branch (`branches.py` `STATE_BRANCH`) | 2026-12-17 |
| 19 | Agent config changed to | `deepseek-balanced`, vendor `deepseek`, harness `opencode` | user: "Change preset to deepseek balance" | 2026-12-17 |
| 20 | Review BH1: `--clipboard` hides authorize URL when `open_browser=false` or open fails | Print `Sign in at <url>` before waiting when not opened; update helper design row | user: chose "Print URL when not opened (Recommended)" | 2026-12-17 |
| 21 | Review BH3: unreadable first clipboard read loses baseline | Distinguish `""` empty from `None` unreadable; retry baseline until readable before opening URL; update design row | user: chose "Distinguish empty vs unreadable (Recommended)" | 2026-12-17 |
