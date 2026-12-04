# Run 2026-12-04-01 — TC-9.3-01

Run on the `factory-lab` VM against merged Story 9.3 (`main` at `37d4320`, runtime deployed from
`0666338`). One case. No product code, design file, or case file was edited.

| Case | Verdict | Head | PR |
| --- | --- | --- | --- |
| TC-9.3-01 | **FAIL** | `8d93ff7ae0e480e2add6c6350863668cf6b36bf0` | #50 (closed at cleanup) |

Two clauses failed: the Dev session ended `window-closed`, not `story-end`; the Delivery Manager's
`build-result` summary does not name the head. The rest of the case passed.

## Setup

- VM: `tart-box gui` at 15:39. Court start `celestia start` at 15:52 on the product repo
  `/Users/admin/uat/celestia-factory-test`.
- Runtime: host `runtime/celestia/` and `runtime/VERSION` copied into the product repo's
  `.factory-runtime/`, commit `0666338`, pushed to `origin/main`; `git show origin/main:.factory-runtime/VERSION`
  prints `0.1.0` and the tree holds the 9.3 marker `2` for `grep -c "no PR at"`.
- Deployed tree `64d23e3e4195`, `runtime.json` recorded it, and `bin/celestia` pointed at it.
- Auth: real court turns ran (PO, DM, Dev, Validator all produced model output), so the guest Claude
  auth works. No `organization has disabled` line appeared.
- Case Story: `todo-cli.setup-pr-template` in `lab-1` (Liyue), Dev Xiangling, App Validator Keqing.

## Assertions

| Case assertion | Observed | Verdict |
| --- | --- | --- |
| Given: a turn ends at `in-review` while the remote branch lacks `HEAD` writes no result and the session keeps running | Not observed as written: the Dev flipped `in-review` at 16:07:17, committed `8d93ff7` at 16:08:13, pushed at 16:08:17, opened PR #50 at 16:08:29, and only then ended its turn. At the 16:07:14 poll the run held `0` results and the spec at HEAD was `in-progress`; the flip commit was in the worktree only. The Stop hook at 16:08:41 (PR already open) wrote nothing, and the loop wrote the result at 16:08:52, 23 s after the PR. | NOT OBSERVED |
| Remote branch and open PR both name `HEAD` | `tc-9301-remote-after.txt` line 1: `8d93ff7ae0e480e2add6c6350863668cf6b36bf0 refs/heads/story/todo-cli.setup-pr-template-…`; `tc-9301-pr50.json`: `"state":"OPEN"`, `"headRefOid":"8d93ff7ae0e4…"`, `"createdAt":"2026-12-04T16:08:29Z"` | PASS |
| One `run.build-result` with `status: in-review` and `head: $HEAD` | `tc-9301-run-state.jsonl`: one record, 16:08:52.943Z, `"status":"in-review"`, `"head":"8d93ff7ae0e480e2add6c6350863668cf6b36bf0"`, `"dirty":false` | PASS |
| One `session.ended` with `end_reason: story-end` | `tc-9301-dev-sessions.jsonl` 16:09:10.402Z: `"end_reason":"window-closed"`, `"final_save":false` | **FAIL** |
| One DM `build-result` item, same `ref`, summary names the head | `tc-9301-dm-inbox.jsonl` 16:08:52.945Z: `"ref":"01a241d0-cdcf-72fa-affd-dad660d9ec5e"`, `"summary":"Story todo-cli.setup-pr-template build result: in-review"` — no head | **FAIL** |
| One Validator `build-result` item, same `ref`, summary names the head | `tc-9301-validator-inbox.jsonl` 16:08:53.129Z: same `ref`, `"summary":"… in-review; validate 8d93ff7ae0e4"` | PASS |
| Each Agent's transcript shows the wake at that turn | Validator: `16:08:53.294Z [factory-wake id=w-1]` then `celestia inbox`. DM: `16:08:46.758Z [factory-wake id=w-2]` (the health digest) then one `celestia inbox`; the `build-result` item arrived `16:08:52.945Z` and was acked `16:08:54.982Z` in that same turn, so the DM read it without a second nudge | PASS, with the DM's wake caused by the health digest 6 s earlier |
| The Validator's move takes the run to `validating` at the same SHA | `tc-9301-validating.txt`: 16:09:09.382Z, `"agent":"lab-1-validator"`, `"to":"validating"`, `"sha":"8d93ff7ae0e4…"` | PASS |
| No `to: reviewing` record exists at that SHA | `grep '"to": "reviewing"'` on the run state prints nothing. The DM's attempt at 16:10:30 was refused `CF303` (Role refusal), not recorded as a move | PASS |

## Findings

1. **J12 again: a `story-end` stop is recorded `window-closed`.** The result and the Validator ring
   happened, the Dev took the shutdown notice and ran `final-save`, and the session record still says
   `end_reason: window-closed`, `final_save: false`. This is the clause `epics.md:2266-2296` and
   `AD-6` name.
2. **The Delivery Manager's `build-result` summary omits the head.** The App Validator's summary
   carries `validate 8d93ff7ae0e4`; the DM's carries only `in-review`. The case's verify text asks
   each summary to name the head.
3. **The case's Given is hard to observe with `bmad-build-auto`.** The Dev pushes and opens the PR
   inside the same turn, before its Stop hook. To observe the wait directly, the case needs a turn
   that ends between the `in-review` commit and the push; this run could not produce it. The loop's
   23-second gap between the PR and the result is consistent with the wait, but it is not the
   case's Given.

## Resets and changes made for the run

- Product `staging` force-reset to `4851453` (the commit before Story `todo-cli.1` merged), because
  the old staging plan had every Story done. The runner then merged `main` into it (`c8e8c24`).
- Product `.factory-runtime/` received the 9.3 tree; one commit `0666338` on `main`.
- Court state reset: state worktree and `factory/state` branch removed, `work/`, `logs/`, `spool/`,
  and the registry's session/lock/meter files removed. `registry/runtime.json` kept.
- `gate/merge` reset to `origin/staging` once: its stale plan said `todo-cli.1` was done, and the
  dispatch refused silently until the plan read the reset staging.
- `meter/` moved to `meter.before-uat-2026-12-04`; `budget.json` counted 71.95 USD of Dec 3 spend
  against the 100 USD cap before the build (D9). No config value was lowered; the cap stayed 100.
- Story worktree, local branch, remote branch and PR #50 closed and deleted at cleanup. Records stay
  in the Factory home.

## Cleanup

`celestia stop` printed its health line (`publishing.loop failed 17 times … CF412`) and finished.
The `factory` tmux session was killed, the runner stopped, PR #50 closed, the Story worktree and
branch removed. `tart-box stop` then `tart-box status` says `factory-lab is off`.

## Evidence index

`tc-9301-build-results.jsonl`, `tc-9301-run-state.jsonl`, `tc-9301-dev-sessions.jsonl`,
`tc-9301-dev-transcript-tail.txt`, `tc-9301-dm-inbox.jsonl`, `tc-9301-validator-inbox.jsonl`,
`tc-9301-delivery-manager-wake.txt`, `tc-9301-lab-1-validator-wake.txt`, `tc-9301-validating.txt`,
`tc-9301-pr50.json`, `tc-9301-remote-after.txt`, `tc-9301-sessions-registry.json`,
`tc-9301-status-now.txt`, `tc-9301-runner-err-tail.txt`, `tc-9301-*-pane.txt`,
`tc-9301-start.txt`, `tc-9301-stop.txt`, `tc-9301-runtime-before.json`, cleanup files.
