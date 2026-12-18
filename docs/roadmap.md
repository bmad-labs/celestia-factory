# Roadmap

What is built and what comes next, one milestone at a time, in this order. The requirements behind each
milestone are in the [business intent](../.ai-aftifacts/planning-artifacts/intent/ai-software-factory/intent.md#milestones).

![Roadmap: 1 MVP (released v0.1.0), 2 BMAD v7, 3 OpenCode, 4 Linux, 5 Slack and Telegram, 6 Sandbox image, 7 Web UI, 8 Dynamic workflow and gates](assets/roadmap.svg)

Open questions for Milestones 2–8 wait for the User's answer:
[business](../.ai-aftifacts/planning-artifacts/intent/ai-software-factory/confirm-po.md#4-after-mvp-milestone-questions),
[technical](../.ai-aftifacts/planning-artifacts/intent/ai-software-factory/confirm-tech.md#after-mvp-milestone-items).

## Milestone 1 — MVP

Released as v0.1.0 on npm (`celestia-factory`) and GitHub.

- Start, pause, resume, stop and status from the `celestia` CLI and a Claude Code skill.
- The court: PO, Architect, Delivery Manager, Review Lead and Operations Director, plus one Dev Agent and one
  App Validator per Lab.
- Story build loop with `bmad-build-auto`, PR grade before merge, merge to `staging`, readiness grade after
  merge.
- Help ladder, Escalations as GitHub issues, Progress Board, diaries, wikis, daily review and Proposals.
- Platform: macOS, iTerm2, tmux, launchd, macOS keychain. Agent tool: Claude Code 2.1.308. Planning:
  BMAD-METHOD 6.12.4.

Still open: the first full run. Every organ is tested, but a complete Story built by the court, from Story
file to merged PR, with real Agents on a real repository, is not yet proven. The
[live demo runbook](demo/live-demo.md) holds the steps.

Setup: [setup guide](setup-guide.md).

## Milestone 2 — BMAD v7

Build from a Blueprint and a product made with BMAD-METHOD v7 (7.2.1 today). v7 moves the planning skills
into Sofia, the PO agent, and replaces `epics.md` with initiative and epic folders and `tickets.toml`.

Open: Q29 (keep v6 beside v7), T13 (skills and ticket layout per BMAD version).

## Milestone 3 — OpenCode

Run every Agent in OpenCode instead of Claude Code, with the same guards, records and budget.

Open: Q30 (one tool for the whole factory), Q31 (start from OpenCode), T14 (Claude Code-only parts), T21
(OpenCode cost).

## Milestone 4 — Linux

Run the factory on Linux, also on a server with no desktop. A terminal attaches to the Agents' sessions in
place of the iTerm2 view.

Open: Q32 (what you watch on Linux), Q33 (which Linux), T15 (launchd, keychain, iTerm2 replacements).

## Milestone 5 — Slack and Telegram

Get questions and reports in Slack or Telegram, and answer there. GitHub stays the record.

Open: Q34 (answer in the chat, or only get notified), Q35 (more than one channel), Q36 (which messages), T18
(channel connections).

## Milestone 6 — Sandbox image

Run the whole factory inside a Linux Docker image that each release publishes. In the sandbox the Dev Agent
cannot read holdout files by any means.

Open: Q37 (one sandbox for the factory), Q38 (adding tools), Q39 (optional or required), Q47 (scope), T16
(secrets and login), T17 (image contents and release).

## Milestone 7 — Web UI

Watch and control the factory from a browser: status, cost, live Agent screens, start and stop, answers,
records, and settings that change by a PR you merge.

Open: Q40 (what the UI can do), Q41 (who can open it), T19 (delivery and access).

## Milestone 8 — Dynamic workflow and gates

Add, remove or reorder Story steps, choose which gates wait for you, and tune the cycle cap, the help-step
time and the grade rules per product. Safety rules stay fixed: no Agent merges into `main`, the Dev Agent
never sees holdouts, Protected Files change only by your merge, the daily budget stop.

Open: Q42 (what can change), Q43 (fixed rules), Q44 (change by PR), T20 (config file and check).

## Later

Decided in the architecture spine as `[POST-MVP]`, and not part of Milestones 2–8 (proposal, Q47):

- Optional merge to `main` and production deploy (PRD FR-38).
- Separate bot and gate GitHub Apps, and branch rulesets.
- Forged-wake and contact blocking, and the holdout overlap check.

Left out of Milestones 2–8 by their proposals (Q29, Q30, Q37): drop BMAD v6, one agent tool per role, one
sandbox per Lab.
