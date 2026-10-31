# UAT run 2026-11-01-06 — Story 1.17 locked runtime deploy and Profile restart limits

Host: this Mac, 2026-11-01 (local `04:08`–`04:19`, UTC `2026-10-31T21:08`–`21:19`).
Scratch base `/tmp/cfuat-17`, removed after the run:
`runtime/` (a scratch copy of the repository's `runtime/` with the installer's `node` config),
`origin.git` (a local bare repo holding `main` with `.factory-runtime/` and an empty `factory/state`),
`home/gate` (the gate clone with its `state` worktree), `home` (the Factory home the real runner served),
`tools/claude/2.1.308/claude` (a stand-in that answers `version` and `agents --json`).
No GitHub, no keychain, no product repo, no real Claude Code turn.

## Stand-ins and what stays real

- One outside call is replaced: the scratch copy's `AppTokenOnFirstUse` answers `local-token`, because the
  scratch origin is a local bare repo and no App key is on this Mac. Every git call, the deploy, the copy,
  the modes, the digest, `registry/runtime.json`, the shims, the tick and the hook are the real ones.
- The stand-in `claude` answers `agents --json` for the pids the registry names, so the tick keeps the
  statuses the cases set. It is a double for the CLI binary, not for the Factory.
- The User's Factory ran on `tmux -L celestia` all through the run. No case created, changed or killed a
  window or a session of it.

## Verdicts

| Case | Verdict | What the evidence shows |
| --- | --- | --- |
| TC-1.17-01 | PASS | Main's `.factory-runtime` at `474cb8ea…` deployed to `runtime/474cb8ea…/` at 04:10:59: 590 files, 0 writable files, 0 writable folders, folder mode `dr-xr-xr-x`, `diff -r` against `git archive` identical, `registry/runtime.json` naming the SHA and its digest, and all four shims naming it. One commit later `111e3e78…` deployed at 04:13:01 with `VERSION 0.1.1-uat`, the shims moved to it, and the first tree stayed. |
| TC-1.17-02 | PASS | `factory.toml` in the deploy was made writable and got `tampered = true`; the 04:12 loop copied `474cb8ea…` from `main` again (second `deployed runtime 474cb8ea…` line), the file came back at its 18 committed lines with mode `-r--r--r--`, and no health problem opened. |
| TC-1.17-03 | PASS | `main` gained a runtime whose `budget_usd_per_day` is empty (`c9369875…`); three loops refused it `CF604` naming the key, `registry/runtime.json` still named `111e3e78…`, `runtime/c9369875…` was never created, and health problem `runtime` read "main's runtime c9369875 did not deploy in 3 loops: CF604 factory.toml: required settings are empty: budget_usd_per_day. The Agents keep the runtime they run." `celestia status` printed `Budget used today: 0 %. 2 health problems.` |
| TC-1.17-04 | PASS | `po` launched with `max_compactions = 2` and the file on disk said 9; at 2 compactions the tick wrote one restart step: `mode restart`, `('po', 'signal-restart')`, `relaunch {role: po, session_id: 6f1c2d3e-…}`. `architect`, launched with 9 and at 2 compactions, got no step. `po`'s inbox holds the `notice` item pointing at `runtime/111e3e78…`. |
| TC-1.17-05 | PASS | The deployed `celestia-hook pre-compact` ran as a child of the session's pid with `trigger: auto`, exited 0 with no output, and the `po` entry went to `compactions 1, compactions_unplanned 1`; a second report brought it to 2, the limit TC-1.17-04 acted on. |
| TC-1.17-06 | BLOCKED | The shutdown half is real: with no final save the runner killed the session after 180 s plus the 10 s grace and wrote `session.ended` with `end_reason: signal-restart`, `final_save: false`, then removed the entry. The relaunch was refused three times (`Another live session is named Nahida`, the User's Factory on the private tmux server holds that name), which opened health problem `restart` and dropped the step. The relaunch on the deployed runtime needs a Mac with no Factory running. |

## Evidence

- `evidence/tc-1701-deploy.txt`, `tc-1701-deploys.log` — both deploys, the read-only modes, the identical
  copy, the record, the shims.
- `evidence/tc-1702-redeploy.txt` — the edit, the second deploy of the same SHA, the restored file.
- `evidence/tc-1703-bad-runtime.txt`, `tc-1703-failed-loops.log` — the three refusals, the unchanged record,
  the health problem.
- `evidence/tc-1704-profile.txt` — the Profile on disk, the two stored Profiles, the restart record, the
  inbox notice.
- `evidence/tc-1705-precompact.txt` — the hook command, its input and exit, the counts.
- `evidence/tc-1706-shutdown-order.txt` — the `session.ended` record, the `restart` problem, the three
  refusals.
- `evidence/runner-tc1701-tc1702.log` — the first two runner processes' logs.

## Notes

- The deploy reads the tree SHA of `.factory-runtime/`, not the commit: the second commit changed
  `.factory-runtime/VERSION`, so the tree changed too; a commit touching any other folder would deploy
  nothing.
- A failed deploy opens health problem `runtime` after three loops and `celestia status` prints its count.
  The Story's acceptance criterion says "records a guard alert": `P_ALERT` cannot carry a runner-side alert
  (closed `rule` enum, and `agent_id`/`session_id` are required), so the alert is the health problem. The
  gap is recorded in the Story spec and `deferred-work.md`.
- The restart record makes `control.status` read `stopping` while a session restarts, which is true and keeps
  the session refresh away from it. A restart record is deleted once its last step relaunched.
- No `caffeinate` child was left: `control.start` was never called in this run, and the runners were stopped
  with SIGTERM.
