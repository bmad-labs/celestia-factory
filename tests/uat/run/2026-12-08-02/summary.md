# Run 2026-12-08-02 — journey re-run to validate Stories 9.15–9.20 — summary

Host `factory-lab` (Tart, headless), Claude Code 2.1.308, scratch repo `bmad-labs/celestia-factory-test`.
Source `feat/epic-9-reliability` at `2599cc19`, packed and installed in the guest. Reset with
`fixture/setup.sh` (the 2026-12-08-01 reset, User-approved). Court start 03:09:03; stop 05:19:10.
Journey map: `../2026-12-03-journey/journey-map.md`.

**Verdict: FAIL against RETRO-9-05.** UJ-1 passed. UJ-2 froze at the first setup Story (N1) and never
recovered: no feature Story was claimed, so UJ-3 could not start. The 2026-12-08-01 PASS does not hold up:
its court was left running (P1), and two of its open defects (J6, the runner's "restart the session"
Escalations) came back here as blockers (N3, N5).

## Repo checks at `2599cc19` (host)

| Check | Result |
| --- | --- |
| `ruff format --check` | pass |
| `ruff check` | pass |
| `pytest` | 7161 passed (604 s) |
| `node --test installer/**/test_*.mjs` | 37 passed |

A read-only audit of the six Stories against `epics.md`, the specs and the design found every AC built, no
static routing (AD-26 holds), and the gaps in `findings.md` (J2 claimed-row deadlock open, `acceptEdits`
prompts on `.claude/`, `pr open`/`comment`/`issue open` outcomes not read by the ledger, claimed-row count lost
on restart).

## Journey

| Step | Result | Time | Notes |
| --- | --- | --- | --- |
| Reset and start | PASS | 03:09 | 0 issues, 0 PRs, `main` = `staging` = `071a1763`; one start warning |
| 1.x Plan PR | PASS with N6, N7 | 03:27:43 | Two Blueprint Change PRs first (#156, #157); plan started only after a sweep re-ring (03:24:50) |
| 1.x User `yes` + merge | PASS | 03:30:27 → 03:33:10 | User approved #158 and merged #156, #157; Plan merged 2 min 43 s later |
| 2.1 Lab and claim | PASS | 03:33:39 | Lab 1; first claim `todo-cli.setup-gitignore` |
| 2.4 Setup PR | PASS then FAIL | 03:39:54, 03:43:16 | Runner handed #159 to the User (9.15 AC 3); after the merge the sync fails for good (N1) |
| 2.3 Escalations | FAIL | 03:43-04:47 | #160 asks for a hand merge; #161, #162 recommend a restart no Role can do (N5) |
| 2.2 Story loop | FAIL | 03:34 onward | No feature Story claimed; DM deaf (N2), OD blocked by a pane prompt (N3) |
| 3.x Release | NOT RUN | | Pipeline frozen |
| 4.x Proposal | NOT RUN | | Daily review ran at 03:10 |

## Environment fault (not a Factory result)

03:41-04:35 the Factory's Claude login expired (`authentication_failed`). The User signed in again with
`celestia login` and `celestia login --code`. The Factory did not report it as a health problem (N4).

## User actions

1. 03:30:27 answered Plan PR #158 "yes"; merged Blueprint PRs #157 and #156.
2. 03:43:16 merged Setup PR #159.
3. 03:44 answered #160 in words, refusing a hand merge.
4. 04:34-04:35 signed in (`celestia login`), approved by the User in this session.
5. 04:47:25 answered #161 and #162 with the recommended "Restart the owner session".

No pane typing, no kill, no hand git work, no second `start`.

## Findings (detail in `findings.md`)

| Id | Severity | Finding |
| --- | --- | --- |
| N1 | High | Dev skill commits Implementation Notes into the Story spec on a setup branch; `main` → `staging` sync `CF609` forever |
| N2 | High | After one failed turn the doorbell never reaches the DM again; 734 "reached no rung" |
| N3 | High | J6 again: `acceptEdits` prompt on `.claude/skills/…/SKILL.md` blocks the OD |
| N4 | Medium | A lost Claude login is no health problem; `celestia status` says "Running. 6 idle" |
| N5 | Medium | Runner Escalations recommend "Restart the owner's session"; no Role can, answers go unread |
| N6 | Low | PO ends `next: none` while naming its next step; plan waits for an unrelated ring |
| N7 | Low | Architect's Blueprint Change PR not assigned to the User |
| P1 | Medium | 2026-12-08-01 court never stopped; summary misses open PR #142 |
| P2 | Low | Specs and `sprint-status.yaml` do not show 9.15–9.20 closed |
| P3 | Medium | Plan start depends on a lucky trigger in both 2026-12-08 runs |

## Cleanup

- `celestia stop` 05:16:06-05:19:10: "Stopped. No Agent runs." DM and OD were force-ended after 192 s (they
  could not save). No tmux server and no launchd job left.
- Guest credential helper, watch copy and evidence temp folder removed. Evidence scanned: no token or key.
- Scratch repo left as is: issues #160-#162 open, branches from this run; the next reset clears them.
- `tart-box stop`; `tart-box status` says `factory-lab is off`.

## Evidence

`log.md`, `findings.md`, `evidence-setup.txt`, `evidence/` (GitHub state, Plan PR, PR #159 files,
Escalation #160, auth failure, OD pane, User actions), `evidence/final/` (records, six transcripts, six pane
captures, runner warnings, session list).
