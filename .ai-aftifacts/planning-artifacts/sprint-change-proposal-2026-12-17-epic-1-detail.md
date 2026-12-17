# Sprint Change Proposal — Epic 1 close-out, detail tier

Status: approved by the leader (detail tier needs no User approval). Applied as each row says.

| Id | File:line | OLD → NEW | Tier and boundary | Owner Story | Applied |
| --- | --- | --- | --- | --- | --- |
| X1 | `designs/01-project-structure/error-codes.md:27` | NEW row after `CF210`: `\| refused \| CF211 \| \`LOGIN_FILE_DENIED\` \| The Claude Code login file belongs to the User; no session may read it \| \`PreToolUse\` hook (AD-25) \|` | detail — an additive error code that changes no existing contract. Boundary: `ARCHITECTURE-SPINE.md` AD-25 Prevents "a token in a Factory record" and `epics.md` Story 1.19 AC 5 "`registry/login.json` is denied to every session". The guard alert reuses the existing rule `protected-path` (`runtime/celestia/shared/domain/constants/alerts.py:3`), so `P_ALERT.rule` does not change. | 1.19 (triage B9) | 2026-12-17; `tools/render_api.py` rendered 49 methods; `check_api.py` methods 49, negative cases 291, problems 0 |
| X2 | `designs/01-project-structure/modules.md` (`auth` module) | NEW timer entry row for the login deadline sweep, named as the 1.19 round 2 build names it | detail — an internal timer entry. Boundary: AD-25 "Timeout `login_timeout_min` (default 10): the child is stopped and the state is cleared" (`ARCHITECTURE-SPINE.md`, AD-25 Rule) | 1.19 (triage B2) | after the 1.19 build reports the entry name |
