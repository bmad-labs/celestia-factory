# Calls — git

Port: `GitApi`, implementation `GitCliApi`. Only the runner runs these commands (AD-5, AD-8); Agents run their own
`git add`, `git commit` and `git status` inside their worktree in `Bash`. Every command is an argv list (no shell),
runs with `-c core.hooksPath=/dev/null -c core.fsmonitor=false`, and has a 120 s timeout.

## Auth

Pushes and fetches use HTTPS with the installation token, passed per call and never stored in git config or argv:
the call's environment holds `GIT_CONFIG_COUNT=1`, `GIT_CONFIG_KEY_0=http.https://github.com/.extraheader`, `GIT_CONFIG_VALUE_0=AUTHORIZATION: basic <base64 x-access-token:<token>>`.
Commits made by the runner use author and committer `<app-slug>[bot]` and `<bot user id>+<app-slug>[bot]@users.noreply.github.com` (AD-14), passed per call as `-c user.name` and `-c user.email`.

Every call also runs with `-c credential.helper= -c commit.gpgsign=false` and the environment `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`, with every inherited `GIT_*` variable dropped, so the User's credential helper, signing key, identity and global config never reach a runner call. A `rebase` gets the same `-c user.name` and `-c user.email` as a commit.

## Commands

| Operation | Command (argv) | Where | Called by (use case) | Reads | Requirements |
| --- | --- | --- | --- | --- | --- |
| Fetch | `git fetch --prune origin` | work and gate clones | every loop, before a merge | exit code | AD-7 |
| Gate clone | `git clone --no-checkout <url> <gate>` | `~/.celestia/<repo>/` | `PrepareStateUseCase` | exit code | AD-4 |
| State worktree | `*.tmp` added to the gate's `info/exclude` (every start); `git worktree prune`; then `git worktree add <gate>/state factory/state`; else `-b factory/state <gate>/state origin/factory/state`; else first a parentless empty commit: `git mktree` (empty stdin), `git commit-tree <tree> -m "factory state"`, `git branch factory/state <commit>` | gate clone | `PrepareStateUseCase` | exit code | AD-4 |
| Sync staging | gate clone if absent; `git fetch --prune origin`; no `origin/main`: `CF604`; `merge/` on a detached HEAD: `git worktree add --detach <gate>/merge <base>` or `git reset --hard <base>`, `<base>` = `origin/staging`, else `origin/main` (creates `staging`); `git merge --no-edit origin/main` as the App bot; on a conflict `git diff --name-only --diff-filter=U`, `git merge --abort`; `push origin HEAD:refs/heads/staging` when `HEAD` ≠ `origin/staging`; a rejected push: fetch, reset, merge and push once more, then `CF503` | gate `merge/` | `SyncStagingCommand` handler | exit code; conflict files | AD-7, AD-19 |
| Work clone | `git clone --quiet --no-checkout <gate> <work>`, then `git remote set-url origin <url>`, when absent (objects from the local gate, which the sync just fetched); `git fetch --prune origin`; `git worktree prune` | `~/.celestia/<repo>/` | `StartFactoryUseCase` | exit code | AD-8 |
| Staging worktree | `git worktree add --detach <work>/staging origin/staging`, or, when it exists, give its files owner write, then `git reset --hard origin/staging`; then clear the write bits of every file (folders keep theirs) | work clone | `StartFactoryUseCase` | exit code | AD-8 |
| Story worktree | `git worktree add <work>/lab-<n>/story-<id> -b story/<id>-<slug> origin/staging` (or the existing branch) | work clone | `DispatchStoryUseCase` | exit code | AD-8 |
| Role worktree | `git worktree add --detach <work>/<role> origin/staging` when absent; when present and `git -C <path> status --porcelain` is empty and its `HEAD` is held by `origin/staging`, `git -C <path> reset --hard origin/staging`; otherwise it is left alone and the health problem `worktree-stale:<role>` opens; the Agent makes its own `plan/`, `blueprint/`, `proposal/` or `retro/` branch there | work clone | `StartFactoryUseCase` | exit code | AD-8 |
| Remove worktree | `git worktree remove --force <path>` after `git status --porcelain` is empty or the work is pushed | work clone | `DestroyLab` action, Story end | exit code | AD-8 |
| Touch epic context | `touch` of every committed `epic-*-context.md` after a worktree add (filesystem, not git) | worktree | `DispatchStoryUseCase` | — | AD-6, R56 |
| Worktree state | `git -C <path> status --porcelain=v2 --branch`, `git -C <path> rev-parse HEAD` | each worktree | `ReconcileRunsUseCase` (`worktrees.json`), `ReadBuildResultUseCase` | dirty flag, HEAD, branch | AD-6, AD-8 |
| Push an Agent branch | `git -C <worktree> push origin HEAD:refs/heads/<own branch>` | the caller's worktree | `PushOwnBranchUseCase` (`celestia push`) | exit code; rejected refs | AD-14 |
| Renew Blueprint hashes | `git fetch --prune origin`; `git merge-base <sha> origin/staging` must answer `<sha>`; `git show <sha>:<file>` and `origin/staging:<file>`; on `approve/` reset to `origin/staging`: replace the hashes, `git commit`, `git push origin HEAD:refs/heads/staging`; a rejected push: fetch, compare and write once more | gate `approve/` | `RefreshRefsUseCase` | `CF503` after the second rejected push | AD-19 |
| `done` commit | edit status lines, `git commit -m "<id>: done" --trailer Factory-Agent:runner`, push to the PR branch | gate `merge/` | `ExecuteRequestUseCase` (`merge`) | new HEAD | AD-6, AD-16 |
| Diff checks | `git diff --name-only <base> <head>`, `git diff -U0 --no-renames <graded> <head>` | gate `merge/` | `done_diff_only`, `staging_move_harmless`, `risk_flags` | changed paths and lines | AD-16, AD-18 |
| Wiki publish branch | copy `.factory/wiki/` to `factory_wiki_path`, merge `origin/staging` when the day's branch exists, commit on `wiki/<date>`, push | gate `merge/` | `PublishWikiCommand` handler | new HEAD | D17 |
| State commit | `git -C <gate>/state status --porcelain=v1 -z --untracked-files=all --no-renames`; strays to `archive/rejected/`, `git checkout HEAD -- <path>` for a tracked stray; `add --all`, `commit`; `push origin HEAD:refs/heads/factory/state` when `HEAD` ≠ `origin/factory/state` | gate `state/` | `CommitStateUseCase` | exit code | AD-4, AD-5 |

## Answer handling

| Answer | Meaning | The runner does |
| --- | --- | --- |
| exit 0 | Done | Continues |
| push rejected (non-fast-forward) | Someone moved the branch | `CF503`; for an Agent branch the Agent fetches and rebases; for `factory/state` the runner fetches, rebases its own commit and pushes again |
| merge conflict on Sync staging, Ticket Tree paths only | a Setup PR carried a Story or unit spec that `staging` also holds | Keeps `staging`'s side for those paths and completes the merge: `staging` owns the Ticket Tree (AD-9, AD-23). The merge commit names the paths it kept (D6 of the 2026-12-08 proposal) |
| merge conflict on Sync staging, any product path | `main` and `staging` disagree | Aborts the merge. At start: refuses with `CF609` naming the files. Later: opens an Escalation for the DM to route (Blueprint change against built code) |
| `worktree add` fails, path exists | A leftover from a crash | Reuses it when its branch matches the Story; else moves it to `work/.trash/<time>/` (never deletes work) |
| timeout | git hangs | Kills the process. Clone, fetch, push: `CF501`, the caller's retry rule applies; a failed clone removes its folder. Local command: `CF999` naming it |
| refused (`could not read Username`, `Authentication failed`, `error: 401` or `403`, `[remote rejected]`, `Repository not found`) | Token expired, branch protected, or repo not visible to the App | `CF502`; the runner renews the token once and runs the command again |
