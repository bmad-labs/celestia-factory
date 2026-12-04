# Run 2026-12-05-01 — TC-9.3-01, second run

Second run of `TC-9.3-01` on `factory-lab`, after `8316d74` (a session stop keeps `story-end`; the
`window-closed` tick defers during the stop grace). Host `main` at `57dd975`. One case. No product
code, design file, case file or harness file was edited.

| Case | Verdict | Head | PR |
| --- | --- | --- | --- |
| TC-9.3-01 | **PASS** | `373203dbfdfe735a79ea6d3e8eabd703cd5e76fa` | #51 (closed at cleanup) |

The defect from run `2026-12-04-01` is gone: `session.ended` is `end_reason: story-end` with
`final_save: true`. The DM item is checked by `ref` and status, the Validator's item names the SHA,
the Validator moves to `validating` at the same SHA, and no `reviewing` move exists.

## Setup

- VM: `tart-box gui`, then the host tree synced to `/Users/admin/celestia-factory` with
  `--exclude tests/uat/run/`.
- Runtime: `runtime/celestia/` and `runtime/VERSION` copied into the product repo's
  `.factory-runtime/`, commit `5535051`, pushed to `origin/main`. `origin/main:.factory-runtime/VERSION`
  is `0.1.0`; the deployed tree is `12ed320b34cadc8422d36a8f2bcc9ce73a8c7c73`, and
  `bin/celestia` points at it.
- Fix marker: `_holds_the_tick` is at
  `runtime/celestia/modules/sessions/usecases/refresh_session_status_usecase.py:87,326`, and the
  deployed tree holds the commit's own line `The session stop's step records this end`.
- Court: reset (state worktree, `work/`, `logs/`, `spool/`, registry session files) with
  `registry/runtime.json` kept. `gate/merge` reset to `origin/staging` before the claim, so the plan
  read `todo-cli.1` as `draft`.
- Story: `todo-cli.1` in `lab-1` (Liyue), Dev Xiangling, App Validator Keqing.
- Auth: every Role and the Dev ran real turns; no `organization has disabled` line.

## Assertions

| Case assertion | Observed | Verdict |
| --- | --- | --- |
| Given: a turn ends at `in-review` while the remote branch lacks `HEAD`, so no result yet and the session runs | At 17:08:51Z the worktree spec was `in-review`, HEAD `aa0f458…`, remote Story branch `dfa436d…`, `0` results, Dev `busy` (`evidence/tc-9301-given-observation.txt`). At 17:10:09Z (`tc-9301-given.txt`) the same HEAD and `0` results with the On Complete step running. | PASS |
| Remote branch and open PR both name `HEAD` | At 17:11:17Z, after the push: `tc-9301-remote-after.txt` and `tc-9301-pr51.json` both give `373203dbfdfe…`; PR #51 `state: OPEN` | PASS |
| One `run.build-result`, `status: in-review`, `head: $HEAD` | `tc-9301-run-state.jsonl`: one record, 17:11:17.159Z, `"status":"in-review"`, `"head":"373203dbfdfe735a79ea6d3e8eabd703cd5e76fa"`, `"dirty":false` | PASS |
| One `session.ended` with `end_reason: story-end` and `final_save: true` | `tc-9301-dev-sessions.jsonl` 17:11:56.283Z: `"end_reason":"story-end"`, `"final_save":true` | PASS |
| One DM `build-result` item with that `ref`, status `in-review` | `tc-9301-dm-inbox.jsonl` 17:11:17.162Z: `"item":"build-result"`, `"ref":"01a24209-efa7-7445-bbfe-b86a18f3e146"`, `"summary":"Story todo-cli.1 build result: in-review"` | PASS |
| One Validator `build-result` item with that `ref`, the SHA in the summary | `tc-9301-validator-inbox.jsonl` 17:11:17.296Z: same `ref`, `"summary":"… in-review; validate 373203dbfdfe"` | PASS |
| The Validator's move takes the run to `validating` at the same SHA | `tc-9301-validating.txt`: 17:11:41.434Z, `"agent":"lab-1-validator"`, `"to":"validating"`, `"sha":"373203dbfdfe…"` | PASS |
| No `to: reviewing` record at that SHA | `grep -c '"to":"reviewing"'` on the run state prints `0` | PASS |

## Findings

1. **The Validator's build-result wake reached no rung.** The inbox item is present at 17:11:17.296Z,
   but the validator session `b9c33702…` has no `factory-wake` line; its first turn at 17:11:34.946Z
   starts from the Delivery Manager's cross-session message. The item stayed unacked, and the runner
   kept retrying: `tc-9301-wake-failures.txt` quotes
   `lab-1-validator: wake w-3 reached no rung` every ~6 s from 17:13:35Z. The `validating` move still
   happened at the right SHA, so the case passes; the delivery path itself is broken for the
   Validator. This is outside the corrected PASS criteria and needs its own Story.
2. **PR #51 existed before the session.** `tc-9301-pr51.json` says `createdAt 17:01:55Z`, while the
   Dev session started at 17:04:45Z, at head `dfa436d…`. The "Dev opens the Story PR" step was
   therefore not observable; the push moved the branch and the PR head to `373203d…`, and the result
   was written only after that.
3. **The case file on disk is not the corrected text.** `tests/uat/testcases/TC-9.3-01-…md` still
   asks the DM summary to name the head and still words the Given as the turn ending before the push.
   This run judged the criteria the brief gave; the verifier should land the correction.

## Resets and changes made for the run

- Product `.factory-runtime/` received the new tree; commit `5535051` on `main`.
- Court state reset. `gate/merge` reset to `origin/staging` once, because the plan read comes from
  that worktree.
- No config value was lowered and the budget meter was not moved this run (the day total started at
  5 %).
- PR #51 closed, its branch and worktree removed. The Factory home's records stay.
- Run folder named for the host date (`2026-12-05`); the court clock is UTC `2026-12-04`, which is
  what the record timestamps show.

## Cleanup

`celestia stop` finished; the `factory` tmux session was killed; PR #51 and its branch were deleted;
`tart-box stop` then `tart-box status` says `factory-lab is off`.

## Evidence index

`tc-9301-given-observation.txt`, `tc-9301-given.txt`, `tc-9301-results-before.txt`,
`tc-9301-remote-before.txt`, `tc-9301-head.txt`, `tc-9301-remote-after.txt`, `tc-9301-head-after.txt`,
`tc-9301-pr51.json`, `tc-9301-build-results.jsonl`, `tc-9301-run-state.jsonl`,
`tc-9301-dev-sessions.jsonl`, `tc-9301-dev-transcript-tail.txt`, `tc-9301-dm-inbox.jsonl`,
`tc-9301-validator-inbox.jsonl`, `tc-9301-delivery-manager-wake.txt`,
`tc-9301-lab-1-validator-wake.txt`, `tc-9301-wake-failures.txt`, `tc-9301-validating.txt`,
`tc-9301-sessions-registry.json`, `tc-9301-status-given.txt`, `tc-9301-status-now.txt`,
`tc-9301-*-pane.txt`, `tc-9301-r2-start.txt`, `tc-9301-stop.txt`, `tc-9301-pr-cleanup.txt`.
