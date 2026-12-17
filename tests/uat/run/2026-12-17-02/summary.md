# UAT run 2026-12-17-02: TC-1.20-01

Story 1.20, code `51aba0f6`, deployed runtime `5fc765b9`. VM `factory-lab`, headless (`tart-box start`). Factory home: demo home `~/.celestia/bmad-labs-celestia-factory-test` (leader decision B). Product repo `bmad-labs/celestia-factory-test`.

## Result

| Case | Result | Evidence |
| --- | --- | --- |
| TC-1.20-01 Setup | PASS | `evidence/tc-12001-ps-setup.txt`, `evidence/tc-12001-runtime-setup.json` |
| TC-1.20-01 Part A (AC 1, AC 3) | PASS, 5 of 5 | `evidence/tc-12001-heads-a.txt`, `tc-12001-staging-a.txt`, `tc-12001-health-a.json` |
| TC-1.20-01 Part B (AC 2) | PASS, 5 of 5 | `evidence/tc-12001-heads-b.txt`, `tc-12001-health-b.json` |
| TC-1.20-01 Part C (AC 4, squash merge) | PASS, 5 of 5 | `evidence/tc-12001-heads-c.txt`, `tc-12001-pr.json`, `tc-12001-seeded-record.json`, `tc-12001-health-c.json` |

Verifier re-checks, read from the evidence and the guest:

- Part A: `work/po` and the re-created `work/review-lead` at `3b231345` = `origin/staging`; before, `work/po` was `aa8b43bc`. No `worktree-stale` key.
- Part B: `work/po` kept `3b231345` and `uat-dirty.txt`; `work/architect` kept `6547e3f7`. `health.json` holds `worktree-stale:po` ("1 uncommitted change", path, discard remedy) and `worktree-stale:architect` ("a commit that origin/staging lacks (6547e3f)", path, push or checkout remedy).
- Part C: PR #223 merged by squash, merge commit `391a7fcd`. `git merge-base --is-ancestor 6547e3f755df origin/staging` fails (`squashed`). Both worktrees at `391a7fcd`; `work/architect/uat-12001-architect.md` present; no `worktree-stale` key.
- The first Part C try (`evidence/attempt-c1-*`) pushed nothing (zsh `:r` bug, below), so no merge and no record existed: `worktree-stale:architect` stayed open. That is the negative of the squash rule on the real runner.

## Stand-in

Part C seeds the `request.done` record (`merge:223:6547e3f…`) by hand, in the shape `execute_request_usecase.py` writes through `merge_key`. This run does not observe the runner writing that record. The GitHub squash merge itself is real.

## Attempts

| Attempt | Runner session | What failed | Cause | Change |
| --- | --- | --- | --- | --- |
| 1 | runner 1 | Setup push to `main` rejected (non-fast-forward) | case: the demo checkout's `main` lagged GitHub | Setup fetches with the App token and runs `reset --keep origin/main`; pushes end with `|| exit 1` |
| 2 | runner 1, reused | Precondition "runner job loaded" printed 0 | case: `celestia stop` boots the job out by design (`runner_commands.py:86`) | precondition checks the plist |
| 3 | runner 2, fresh | Setup `And`: the runner still ran `807655c6` after one start | case: the first start loads the recorded tree, `control.start` deploys, the next start reloads (`runner_commands.py:137`) | Setup starts twice; deploy commit only when the tree differs |
| 4 | runner 3, fresh | first Part C try: `push origin "$ARCH_SHA:refs/…"` lost `:r` under zsh | case: zsh history modifier | runner used `"${ARCH_SHA}:refs/…"` and re-ran Part C from its Given; the case file now has the braces |

Attempt 2 reused the attempt-1 runner session. Attempts 1 to 3 are kept in `attempt-1/`, `attempt-2/`, `attempt-3/`. No attempt showed a product defect.

## Timings (attempt 4)

Each `celestia start` took 18 to 20 s. Each stop took 192 to 196 s (Agents save before the end). Seven starts in attempt 4, counting the invalid first Part C try.

## Agent actions in the scratch repo

Attempt 4 snapshots (`evidence/tc-12001-repo-*.txt`): only `refs/heads/factory/state` moved in Setup, A and B. Part C adds PR #223 (the case's own). Attempt 3's start showed open issues #220, #221 and #222 ("X has N overdue row(s) … How should the Factory go on?"), opened by the Factory for demo backlog items, not by this case. Open PRs #215 and #216 existed before the run.

## State changed

- `main`: `1d748d12` (before attempt 3) → `b59d6a55` (runtime deploy, attempt 3) → `83ba593f` (the two marker commits and the sync).
- `staging`: `0d59bae0` (before attempt 1) → `aa8b43bc` (attempt 3 sync) → `3b231345` → `c579f5d…` → `391a7fcd` (squash merge of PR #223).
- Branch `uat/1-20-squash`: deleted (GitHub answers 404).
- Demo home: deployed runtime `807655c6` → `5fc765b9`; the launchd plist now names `5fc765b9`. `work/po` was on branch `plan/todo-cli-toolchain-first` at `2416f0f`; the branch is kept, the worktree is detached at `391a7fcd`. `work/architect` and `work/review-lead` at `391a7fcd`; `work/review-lead` was removed and re-created.
- The demo checkout `~/uat/celestia-factory-test` `main` is at `b59d6a55`, behind `origin/main`.
- End: Factory stopped; no tmux server on `-L celestia`; launchd job re-bootstrapped (`state = running`) as found at boot; VM off (`tart-box: factory-lab is off`).
