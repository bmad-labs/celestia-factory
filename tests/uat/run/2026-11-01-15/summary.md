# UAT run 2026-11-01-15 — Story 2.11 Agents write to GitHub through the runner

**Cases**: TC-2.11-01 .. TC-2.11-09 (TC-2.11-08 BLOCKED).
**Environment**: a scratch home `/tmp/cfuat-211/home` (removed at teardown), served by the real
`runner_app.py` from a scratch copy of the checkout's `runtime/` at `/tmp/cfuat-211/runtime`. The copy's
`config/` holds a filled `factory.toml` (`user_github_login = "octocat"`, the App ids) and the python preset's
`quality.toml`; its `AppTokenOnFirstUse` answers a stand-in token (`uat-token-N`) and identity, so no keychain
and no network are touched. `$RUN_DIR/bin/gh` is `fake-gh.py`, a small stateful GitHub stand-in that logs every
call (argv, stdin, `GH_TOKEN`, `GH_CONFIG_DIR`, time) and answers what the case asked; git is the real
`GitCliApi` against a local bare `origin` at `/tmp/cfuat-211/origin.git`. Each case's shell registers itself in
the registry with `write-session.py`, so the runner binds the caller by its process tree (AD-2).
**Not used**: GitHub, the App key and keychain, the product repo, the User's tmux server and iTerm2, any launchd
job, any Claude Code turn.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.11-01 `celestia push` pushes the own branch from the own worktree; another branch is `CF206` | PASS | `evidence/tc-21101-push.json`, `evidence/tc-21101-origin-sha.txt`, `evidence/tc-21101-head-sha.txt`, `evidence/tc-21101-other-branch.json`, `evidence/tc-21101-other-branch-exit.txt`, `evidence/tc-21101-missing-branch.json`, `evidence/runner.log` |
| TC-2.11-02 `pr open` through `gh` with the App token and the base of its kind | PASS | `evidence/tc-21102-plan-pr.json`, `evidence/tc-21102-plan-calls.jsonl`, `evidence/tc-21102-plan-pr-again.json`, `evidence/tc-21102-creates-before.txt`, `evidence/tc-21102-creates-after.txt`, `evidence/tc-21102-blueprint-pr.json`, `evidence/tc-21102-wrong-kind.json`, `evidence/tc-21102-wrong-branch.json` |
| TC-2.11-03 `comment`, a review-thread reply, and a retry that posts nothing | PASS | `evidence/tc-21103-comment.json`, `evidence/tc-21103-comment-call.jsonl`, `evidence/tc-21103-comment-again.json`, `evidence/tc-21103-comments-before.txt`, `evidence/tc-21103-comments-after.txt`, `evidence/tc-21103-reply.json`, `evidence/tc-21103-reply-call.jsonl`, `evidence/tc-21103-reply-on-issue.json` |
| TC-2.11-04 `issue open` with the label, the User as assignee, and the key lookup | PASS | `evidence/tc-21104-issue.json`, `evidence/tc-21104-issue-call.jsonl`, `evidence/tc-21104-issue-again.json`, `evidence/tc-21104-issues-before.txt`, `evidence/tc-21104-issues-after.txt`, `evidence/tc-21104-lookup.jsonl`, `evidence/tc-21104-dev-assign.json` |
| TC-2.11-05 `401`, rate limit, other `403`, timeout | PASS | `evidence/tc-21105-401.json`, `evidence/tc-21105-401-calls.jsonl`, `evidence/tc-21105-rate-limit.json`, `evidence/tc-21105-rate-limit-calls.jsonl`, `evidence/tc-21105-403.json`, `evidence/tc-21105-403-exit.txt`, `evidence/tc-21105-timeout.json` |
| TC-2.11-06 writes one per second, under each Agent's own name | PASS | `evidence/tc-21106-dm.json`, `evidence/tc-21106-architect.json`, `evidence/tc-21106-calls.jsonl`, `evidence/tc-21106-gap.txt` |
| TC-2.11-07 the Role skills carry both trailers and no `Co-authored-by` | PASS | `evidence/tc-21107-skills.txt`, `evidence/tc-21107-render.txt` |
| TC-2.11-08 the three labels exist after `celestia start` | BLOCKED | needs a full `celestia start`: the User's GitHub App, keychain, product repo, launchd and tmux |
| TC-2.11-09 a rejected push is `CF503` | PASS | `evidence/tc-21109-push.json`, `evidence/tc-21109-push-exit.txt`, `evidence/tc-21109-origin-before.txt`, `evidence/tc-21109-origin-after.txt`, `evidence/tc-21109-worktree-subject.txt` |

## Notes

- The stand-in `gh` is `fake-gh.py`; `$RUN_DIR/bin/gh` runs it, and the runner's `PATH` starts there. Its log,
  `evidence/gh-calls.jsonl`, holds every call of the run in order; the case files hold their own extracts.
- The timeout case reads the runner's answer with `rpc.py`, because the CLI gives up at 30 s
  (`RUNNER_ANSWER_TIMEOUT`) and the `gh` timeout is the same 30 s (`GITHUB_CALL_TIMEOUT`); a real Agent that
  retried would see `CF601` from the CLI, then `CF501` from the runner on a call made after the first ended.
- The runner's `publishing.loop` and `control.deploy-runtime` entries run every 60 s and fail here (no network
  repo, no `claude` binary for the tick); the log shows those warnings, and they changed no object a case
  asserts. The cases finish in about four minutes.
- `setup.py`, `write-session.py`, `fail.py`, `gap.py`, `rpc.py` and `run-case.py` stay in this folder so the run
  can be repeated: `python3 setup.py`, start the runner with the `env.sh` variables, then
  `python3 run-case.py ../../testcases/TC-2.11-0N-*.md` for each case in order.
