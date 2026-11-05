# UAT run 2026-11-06-05 — Story 6.2

Story 6.2 acceptance criteria 1–3 (`epics.md:1713-1726`, FR-14, D21, AD-16).

- VM: `factory-lab` 192.168.64.50, booted headless with `tart-box start`; no desktop step was needed.
- Guest tree: host tree synced with `rsync -a --delete` before the run.
- Guest `PROJECT_ROOT=/Users/admin/celestia-factory`; per-case `RUN_DIR=/Users/admin/uat-6206/tc-6201|tc-6202|tc-6203`.
- Harness: `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` then `env.sh` per case, `stop-harness.sh` at the end.
- Every case block ran verbatim through one `bash -s` from a file (`case01.sh`, `case02.sh`, `case03.sh` in this folder).
- Each case started from a clean scratch home: `test ! -e /tmp/cfuat-37; echo $?` printed `0`.
- Guest change made for the run: `pyyaml 6.0.3` installed into `/opt/homebrew/bin/python3` because
  `tc-6202` reads the plan with `import yaml`. Removed after the run.

| Case | Verdict | Checks with observed values | Evidence |
| --- | --- | --- | --- |
| TC-6.2-01 one `user-issue` item, cursor moves, Factory issue ignored | PASS | `deployed_exit=0` → 1; inbox before → 0 items; `user-issue 1`; `id runner:user-issue:63`; `to delivery-manager`; `ref https://github.com/acme/uat37/issues/63`; summary names the title and body; `issue:64` → 0 hits; `cursor 2026-11-05T21:53:41Z` equals issue `createdAt`; `gh` argv holds `"--author", "octocat"`; second loop after 70 s → 1 item | `evidence/tc-6201/` (`state/inbox.jsonl`, `state/github-watch.json`, `state/gh-state.json`, `gh-calls.jsonl`, `tc-6201-items.txt`, `tc-6201-count-again.txt`) |
| TC-6.2-02 PO adds one `fix` Story by Plan PR | FAIL — case defect; behaviour PASS | `deployed_exit=0` → 1; order `epic-6,6-2,6-3`; answer JSON `{"status": "ok", "base": "staging", "pr": 42}`; `gh` argv `pr create --head plan/epic-3 --base staging`; body `names_issue True`, `closes_keyword False`; plan first `6-2`, `kind fix`, `title fix: The login page is blank (#63)`, `depends_on []`, `unit epic-6`. Three checks return 0: `grep -c '^status ok$'`, `'^base staging$'`, `'^pr [0-9]\+$'` on `tc-6202-plan-pr.json` | `evidence/tc-6202/` (`state/gh-state.json`, `state/factory-plan.yaml`, `tc-6202-create-call.jsonl`, `tc-6202-body.txt`, `tc-6202-story.txt`, `tc-6202-plan-pr.json`) |
| TC-6.2-03 merged fix reports on the issue, no close | PASS | `status ok`, `comment_id 3001`, `comments 1`, `says_fixed True`, `says_check True`, `marker True`, `open True`; `gh` argv `issue comment 63 --body-file -`; repeat of the same request id → `comments 1`; `celestia issue close 63` → `exit=2`, `invalid choice: 'issue'`; `issue close` calls in log before 0, after 0, `diff` empty | `evidence/tc-6203/` (`state/gh-state.json`, `gh-calls.jsonl`, `tc-6203-report.txt`, `tc-6203-comment-call.jsonl`, `tc-6203-count-again.txt`, `tc-6203-close*.txt`, `tc-6203-close.json`) |

## Blocked legs

- TC-6.2-02, DM `SendMessage` ask for a fix Story: BLOCKED. It is a Claude Code tool call and the harness
  runs no model turn. The PO leg ran; `test_delivery_manager_skill_user_issue.py` covers the ask.
- TC-6.2-03, `request-outcome` → `merged` trigger: BLOCKED. It needs a real Delivery Manager turn. The acts
  the trigger produces (comment, no close) ran and passed.

## Findings

1. `TC-6.2-02` check 118 is wrong as written. `celestia` writes the answer as one-line JSON:
   `{"status": "ok", "code": "CF000", "message": "Done", "data": {"pr": 42, ...}}` in
   `tc-6202-plan-pr.json`. The three verifies grep that file for `^status ok$`, `^base staging$` and
   `^pr N$`, which cannot match a JSON document, so they print `0` while the values are correct. The
   printed helper lines show `status ok`, `base staging`, `pr 42`. Fix: parse the JSON with `python3`,
   as `tc-6202-body.txt` and `tc-6202-story.txt` already do.
2. `TC-6.2-03` third block is not `set -e` safe. Its own `set -e` stays on when
   `grep -c '"issue", "close"' ... > after.txt` finds 0 calls, so grep exits 1 and the block stops
   after writing `after.txt` but before `cat`. Block exit 1; every verify line still passes. No effect
   on the result; an interactive shell does not exit here.
3. The case needs `pyyaml` for the plan read; the guest Python does not ship it.

## Unverified

- No live Claude turn ran for either blocked leg, so no Agent behaviour was observed, only the acts.
- The run folded every block into one shell; `TC-6.2-03` block 3 ran in a subshell for the reason in
  finding 2.
