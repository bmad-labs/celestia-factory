# UAT report — Story 9.3, TC-9.3-01

Dates: 2026-12-04 and 2026-12-05. Host: `factory-lab` VM, real court, real Claude Code 2.1.308.
Case: `tests/uat/testcases/TC-9.3-01-a-build-reaches-the-validator-with-no-nudge.md`.

| Run | Folder | Verdict | Head |
| --- | --- | --- | --- |
| First, after 9.3 merged | `tests/uat/run/2026-12-04-01/` | FAIL | `8d93ff7…` |
| Second, after `8316d74` | `tests/uat/run/2026-12-05-01/` | PASS | `373203d…` |

## First run (2026-12-04-01) — FAIL

The build reached the App Validator with no manual nudge, the result named the PR head,
and the Validator moved the run to `validating` at that SHA. Two clauses failed:

1. The Dev session ended `end_reason: window-closed`, not `story-end`
   (`evidence/tc-9301-dev-sessions.jsonl`, 16:09:10.402Z, also `final_save: false`). This is J12.
2. The Delivery Manager's `build-result` item does not name the head. Its summary is
   `Story todo-cli.setup-pr-template build result: in-review`; the App Validator's is
   `… in-review; validate 8d93ff7ae0e4` (`evidence/tc-9301-dm-inbox.jsonl`,
   `evidence/tc-9301-validator-inbox.jsonl`, both `ref 01a241d0-cdcf-72fa-affd-dad660d9ec5e`).

The case's Given ("turn ends at `in-review` while the remote branch lacks `HEAD`") did not occur:
the Dev committed `in-review`, pushed, and opened the PR in one turn. Poll at 16:07:14 held `0`
results while the spec at HEAD was `in-progress`; the result was written 23 s after PR #50 opened
(PR `createdAt 16:08:29Z`, result `16:08:52.943Z`). The wait is consistent with 9.3 but is not
directly observed.

## Observed records

| What | Path |
| --- | --- |
| One result, `in-review`, head `8d93ff7…` | `evidence/tc-9301-build-results.jsonl` |
| PR #50 open at `8d93ff7…`, base branch Story branch | `evidence/tc-9301-pr50.json` |
| Remote branch at the same head | `evidence/tc-9301-remote-after.txt:1` |
| Dev `session.started` 16:06:08.905Z, `session.ended` 16:09:10.402Z | `evidence/tc-9301-dev-sessions.jsonl` |
| DM `build-result` 16:08:52.945Z, Validator `build-result` 16:08:53.129Z | `evidence/tc-9301-*-inbox.jsonl` |
| Validator move `building → validating`, sha `8d93ff7…` 16:09:09.382Z | `evidence/tc-9301-validating.txt` |
| DM wake 16:08:46.758Z (health digest) then build-result item acked 16:08:54.982Z; Validator wake 16:08:53.294Z | `evidence/tc-9301-*-wake.txt` |
| Dev turn: `in-review` flip 16:07:17, commit 16:08:13, push 16:08:17, PR 16:08:25 | `evidence/tc-9301-dev-transcript-tail.txt` |
| No `to: reviewing` record; DM's attempt refused `CF303` | `evidence/tc-9301-dev-transcript-tail.txt` (DM), run state |
| Auth works: all five Roles and the Dev produced real turns | transcripts above |

## Environment and resets

- VM started with `tart-box gui`; court started at 15:52 on `/Users/admin/uat/celestia-factory-test`.
- 9.3 runtime deployed as `0666338` on product `origin/main`; `origin/main:.factory-runtime/VERSION`
  is `0.1.0` and `runtime.json` records tree `64d23e3e4195`.
- Product `staging` force-reset to `4851453`; the runner then merged `main` into it (`c8e8c24`).
- Court state reset (state worktree, `work/`, `logs/`, `spool/`, registry session files); kept
  `registry/runtime.json`.
- `gate/merge` reset to `origin/staging`: a stale plan said `todo-cli.1` was done and the dispatch
  refused silently. `todo-cli.setup-pr-template` then dispatched.
- `meter/` moved to `meter.before-uat-2026-12-04`; `budget.json` had counted 71.95 USD of Dec 3
  spend (D9). No config value was lowered.
- Cleanup: PR #50 closed, its branch and worktree removed, court stopped, `tart-box status` says
  `factory-lab is off`. Records left in the Factory home.

## Elapsed

About 45 minutes from VM start to VM stop; the court ran from 15:52, the build from 16:06 to 16:09.

## Follow-up for the case owner

The Given needs a Dev turn that ends between the `in-review` commit and the push. With
`bmad-build-auto` the push happens inside the same turn, so the case as written cannot observe that
state. Decide whether the case should accept the loop's post-PR result as the evidence, or name a
way to end the turn early.

## Second run (2026-12-05-01) — PASS

Host `main` at `57dd975`, carrying `8316d74` (a session stop keeps `story-end`; the `window-closed`
tick defers during the stop grace). Runtime deployed as `5535051` on product `origin/main`, tree
`12ed320b34cadc8422d36a8f2bcc9ce73a8c7c73`; `bin/celestia` points at it. Story `todo-cli.1` in
`lab-1`, Dev Xiangling, App Validator Keqing.

| Check | Observed |
| --- | --- |
| Given: `in-review` at HEAD, remote lacks HEAD, no result, session live | 17:08:51Z: worktree spec `in-review`, HEAD `aa0f458…`, remote `dfa436d…`, `0` results, Dev `busy` (`evidence/tc-9301-given-observation.txt`) |
| Remote branch and open PR name HEAD | `373203d…` in `tc-9301-remote-after.txt` and `tc-9301-pr51.json` (`state: OPEN`) |
| One result, `in-review`, that head | `tc-9301-run-state.jsonl`, 17:11:17.159Z, `dirty: false` |
| One `session.ended`, `story-end`, final save | `tc-9301-dev-sessions.jsonl`, 17:11:56.283Z: `"end_reason":"story-end"`, `"final_save":true` |
| DM item: same `ref`, status `in-review` | `tc-9301-dm-inbox.jsonl`, `ref 01a24209-efa7-7445-bbfe-b86a18f3e146` |
| Validator item: same `ref`, SHA in the summary | `tc-9301-validator-inbox.jsonl`, `… validate 373203dbfdfe` |
| `validating` move at the same SHA | `tc-9301-validating.txt`, 17:11:41.434Z, `sha 373203d…` |
| No `reviewing` before CI and validation | `grep -c '"to":"reviewing"'` prints `0` |

Findings:

1. The Validator's build-result wake reached no rung. Its session has no `factory-wake` line; it acted
   on the Delivery Manager's cross-session message at 17:11:34.946Z. The item stayed unacked and the
   runner retried every ~6 s (`lab-1-validator: wake w-3 reached no rung`,
   `tc-9301-wake-failures.txt`). The case passes because the corrected criteria do not test the wake;
   the delivery path needs its own Story.
2. PR #51 existed at `dfa436d…` from 17:01:55Z, before the session started at 17:04:45Z. The "Dev
   opens the Story PR" step was not observable; the push moved branch and PR head to `373203d…`.
3. The case file on disk still holds the old text (DM summary names the head; Given worded as the
   turn ending before the push). This run judged the brief's corrected criteria; the correction is
   not in the repo.

Resets: court state reset, `registry/runtime.json` kept, `gate/merge` reset to `origin/staging`, no
config lowered, meter not moved. PR #51 closed with its branch and worktree. `tart-box status` says
`factory-lab is off`. Elapsed about 20 minutes.

