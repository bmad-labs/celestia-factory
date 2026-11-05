# UAT run 2026-11-06-06 — Story 6.2, cases 02 and 03

Story 6.2 acceptance criteria 2 and 3 (`epics.md:1719-1726`, FR-14, AD-16). Both cases ran the corrected
text: TC-6.2-02 parses the answer JSON into `tc-6202-plan-pr.txt`; TC-6.2-03 guards its `grep -c` with
`|| true` and `set +e`.

- VM `factory-lab` 192.168.64.50, already running when this run started (pid 42408); headless, no desktop step.
- Guest tree: host tree synced with `rsync -a --delete` before the run.
- Guest `PROJECT_ROOT=/Users/admin/celestia-factory`; `RUN_DIR=/Users/admin/uat-6207/tc-6202|tc-6203`.
- Harness `tests/uat/harness/story-3-7/`: `start-harness.sh fresh` then `env.sh` per case, `stop-harness.sh` after.
- Each case ran verbatim in one `bash -s` from a file (`case02.sh`, `case03.sh` in this folder).
- Each case started clean: `test ! -e /tmp/cfuat-37; echo $?` printed `0` before it.
- No guest change was needed: the corrected TC-6.2-02 reads the plan line by line, so `pyyaml` is not imported.

| Case | Verdict | Checks with observed values | Evidence |
| --- | --- | --- | --- |
| TC-6.2-02 PO adds the fix Story by Plan PR | PASS (PO leg); ask leg BLOCKED | `deployed_exit=0`, `cursor_exit=0`; `order epic-6,6-2,6-3`; answer `{"status":"ok","data":{"pr":42,"base":"staging"}}` → `status ok`, `base staging`, `pr 42`; `gh` argv `pr create --head plan/epic-3 --base staging`; one `pr create` call only; body `names_issue True`, `closes_keyword False`; plan first Story `6-2`, `kind fix`, `title fix: The login page is blank (#63)`, `depends_on []`, `unit epic-6` | `evidence/tc-6202/` |
| TC-6.2-03 merged fix reports on the issue | PASS (acts); trigger leg BLOCKED | `deployed_exit=0`; `status ok`, `comment_id 3001`, `comments 1`, `says_fixed True`, `says_check True`, `marker True`, `open True`; issue 63 in `gh-state.json` has no `state` key; `gh` argv `issue comment 63 --body-file -`; repeat of the same request id → `comments 1`; `celestia issue close 63` → `exit=2`, `invalid choice: 'issue'`; `issue close` calls in the log 0 before, 0 after, `diff` exit 0 | `evidence/tc-6203/` |

## Blocked legs

- TC-6.2-02, DM `SendMessage` ask for a fix Story: BLOCKED by design. It is a Claude Code tool call and the
  harness runs no model turn. `test_delivery_manager_skill_user_issue.py` covers the ask.
- TC-6.2-03, `request-outcome` → `merged` trigger: BLOCKED by design. It needs a real Delivery Manager turn.
  The acts the trigger produces (comment, no close) ran and passed.

## Findings

1. Nothing new failed. The two defects run 2026-11-06-05 reported are fixed in the corrected cases and both
   verifies now print `1`: the JSON parse in TC-6.2-02, and the `|| true` guard plus `set +e` in TC-6.2-03.
2. `celestia pr open` renders the supplied `body` under a `**Gaps**` heading, so the Plan PR body shows
   "Fixes the problem the User filed in #63 …" under "Gaps". The check passes because `#63` is present.
   The heading may mislead a reviewer; no AC covers it here.
3. `celestia comment` answers with `url` `.../pull/63#issuecomment-3001` for an issue target, not
   `.../issues/63#issuecomment-3001`. The stand-in `gh` builds that string; no case checks it.

## Unverified

- No live Claude turn ran for either blocked leg. Only the acts were observed, not Agent behaviour.
- The VM was left running: it was running before this run and the leader owns its lifecycle.

## Cleanup

`stop-harness.sh` ran in both cases: `tmux_stopped=0`, `home_removed=0`, `test ! -e /tmp/cfuat-37` → `0`,
no `runner_app.py --home /tmp/cfuat-37` process. Nothing was changed in the guest, so nothing was restored.
