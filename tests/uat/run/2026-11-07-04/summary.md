# UAT run 2026-11-07-04 — Story 6.3, second run for the three cases blocked in 2026-11-07-03

Branch `feat/6-3-retrospective`, uncommitted. VM `factory-lab` (macOS 15.7.7), headless boot
(`tart-box start`); no desktop step, so `cua-vm` was not enabled. Guest paths are
`/Users/admin/celestia-factory/...`; every `$RUN_DIR` below is a folder of this run. The host tree was
synced with the `AGENTS.md` §15 `rsync` command before the first case.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-6.3-02 | PASS | 9/9 verify lines match. `tc-6302-merge.json` answers `PR 51 squash-merged to staging at 583cf4781450`; `tc-6302-dm-inbox.jsonl` holds one `notice`, `request_id` `runner:retro:epic-5:5-7:merged`, `summary` `The last Story of epic-5 is merged; run \`bmad-retrospective -H 5\`, with no previous retrospective.`, `ref` `.ai-aftifacts/planning-artifacts/epics.md`; the replay answers `PR 51 was already merged` and the notice count stays 1. |
| TC-6.3-03 | PASS | 10/10 verify lines match. `tc-6303-merge.json` prints `ok PR 51 squash-merged to staging with the epic-6 retrospective reviewed by the Review Lead`; the stand-in `gh` state holds `state` `MERGED`, one merge with `--match-head-commit 9ffda00a928e`, one `factory/graded` check run titled `epic-6 retrospective`; `staging` carries the retro file; `decisions.jsonl` absent; the code-carrying Retro PR answers `CF412` naming `src/fix.py` and merges 0. |
| TC-6.3-04 | PASS | 11/11 verify lines match. `install_exit=0`; `_bmad/custom/bmad-retrospective.toml` lands with sha256 `5eb02036…7202` on both sides; the resolved `workflow` block holds 1 fact with the Story-id rule and the `` `6-3: … (#412)` `` subject shape; the Retro PR behind the moved `staging` answers `CF402`, the refusal carries `re-run \`bmad-retrospective\` on the new \`staging\``, merges 0. |

Both 2026-11-07-03 blockers are gone with the case edits alone: the plan folder exists
(`case02.sh` writes after `mkdir -p`), and the Retro seed now carries `sprint-status.yaml`.

## Evidence

Every folder is under `tests/uat/run/2026-11-07-04/`.

| Path | Holds |
| --- | --- |
| `tc-6302/evidence/` | `tc-6302-dm-inbox.jsonl` (1 `notice` + 2 `request-outcome`), `tc-6302-dm-bell.txt` (3 wakes), `tc-6302-merge.json`, `tc-6302-replay.json`, `tc-6302-facts.txt`, `tc-6302-replay-facts.txt`, `tc-6302-gh-state.json`, `tc-6302-grades.jsonl` (`grade.pr`, `gold`), `tc-6302-requests.jsonl`, harness and restart output, `runner.log` |
| `tc-6303/evidence/` | `tc-6303-merge.json`, `tc-6303-facts.txt` (`merges 1`, `check factory/graded merge:51:…`), `tc-6303-gh-state.json` (PR `MERGED`, merge argv, check run), `tc-6303-verdict-51.json` (`approve`), `tc-6303-reviews-tree.txt`, `tc-6303-dm-inbox.jsonl` (absent — no item expected), `tc-6303-bad.json` (`CF412`), `tc-6303-bad-facts.txt` (`names True`, `merges 0`), `tc-6303-requests.jsonl` |
| `tc-6304/evidence/` | `tc-6304-install.txt` (`install_exit=0`), `tc-6304-installed-override.toml`, `tc-6304-sha256.txt` (equal), `tc-6304-workflow.json`, `tc-6304-facts.txt` (`facts 1`, `story-id True`, `subject True`), `tc-6304-merge.json` (`CF402`), `tc-6304-conflict.txt` (`rerun True`, `merges 0`), `tc-6304-gh-state.json`, `tc-6304-verdict-51.json` |
| `case0N.sh`, `case0N.log` | each case's fenced blocks and verify commands in file order under `set -x`, with `verify_exit`; `case02-first-attempt.log` is the case run before the raw-artifact capture was added (same 9/9 result) |

## Defects

None new. Two notes, neither asserted by these cases:

1. TC-6.3-02's title says the merge "rings the DM once", but the bell holds 3 wakes (`tc-6302-dm-bell.txt`),
   one per inbox item: the retro `notice` plus the two `request-outcome` items. Every assertion in the case
   counts notices only, so the case passes.
2. The 2026-11-07-03 finding stands, message text only: with no `sprint-status.yaml` added by the PR, the
   `CF412` message names `sprint-status.yaml` as if the PR changed it. No case in this run exercises it.

## Guest state

Restored: the guest run folder removed, `/tmp/cfuat-37` absent, no `runner_app.py --home /tmp/cfuat-37`,
no `tmux -L celestia` server, no `scratch-6302|6303|6303b|6304` or `product-6304` folder. The guest's own
scratch-product runner (`--home ~/.celestia/bmad-labs-celestia-factory-test`) was running before this run
and was left alone. `tart-box stop` run; `tart-box status` reads `tart-box: factory-lab is off`, `tart list`
`stopped`.
