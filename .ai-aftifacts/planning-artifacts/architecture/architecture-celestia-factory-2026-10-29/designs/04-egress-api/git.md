# Calls — git

Port: `GitApi`, implementation `GitCliApi`. Only the runner runs these commands (AD-5, AD-8); Agents run their own
`git add`, `git commit` and `git status` inside their worktree in `Bash`. Every command is an argv list (no shell),
runs with `-c core.hooksPath=/dev/null -c core.fsmonitor=false`, and has a 120 s timeout.

## Auth

Pushes and fetches use HTTPS with the installation token, passed per call and never stored in git config:
`git -c http.https://github.com/.extraheader="AUTHORIZATION: basic <base64 x-access-token:<token>>" push …`.
Commits made by the runner use author `<app-slug>[bot]` and the bot user's noreply email (AD-14).

## Commands

| Operation | Command (argv) | Where | Called by (use case) | Reads | Requirements |
| --- | --- | --- | --- | --- | --- |
| Fetch | `git fetch --prune origin` | work and gate clones | every loop, before a merge | exit code | AD-7 |
| Sync staging | `git merge --no-edit origin/main` on `staging`, then push | gate `merge/` | `SyncStagingCommand` handler | exit code; conflict files | AD-7, AD-19 |
| Story worktree | `git worktree add <work>/lab-<n>/story-<id> -b story/<id>-<slug> origin/staging` (or the existing branch) | work clone | `DispatchStoryUseCase` | exit code | AD-8 |
| Role worktree | `git worktree add <work>/<role> <branch>` | work clone | `StartFactoryUseCase` | exit code | AD-8 |
| Remove worktree | `git worktree remove --force <path>` after `git status --porcelain` is empty or the work is pushed | work clone | `DestroyLab` action, Story end | exit code | AD-8 |
| Touch epic context | `touch` of every committed `epic-*-context.md` after a worktree add (filesystem, not git) | worktree | `DispatchStoryUseCase` | — | AD-6, R56 |
| Worktree state | `git -C <path> status --porcelain=v2 --branch`, `git -C <path> rev-parse HEAD` | each worktree | `ReconcileRunsUseCase` (`worktrees.json`), `ReadBuildResultUseCase` | dirty flag, HEAD, branch | AD-6, AD-8 |
| Push an Agent branch | `git -C <worktree> push origin HEAD:refs/heads/<own branch>` | the caller's worktree | `PushOwnBranchUseCase` (`celestia push`) | exit code; rejected refs | AD-14 |
| `done` commit | edit status lines, `git commit -m "<id>: done" --trailer Factory-Agent:runner`, push to the PR branch | gate `merge/` | `ExecuteRequestUseCase` (`merge`) | new HEAD | AD-6, AD-16 |
| Diff checks | `git diff --name-only <base> <head>`, `git diff -U0 <graded> <head>` | gate `merge/` | `done_diff_only`, `staging_move_harmless`, `risk_flags` | changed paths and lines | AD-16, AD-18 |
| Wiki publish branch | copy `.factory/wiki/` to `factory_wiki_path`, commit on `wiki/<date>`, push | gate `merge/` | `PublishWikiCommand` handler | new HEAD | D17 |
| State commit | `git -C <gate>/state add -A && commit && push origin factory/state` | gate `state/` | `CommitStateUseCase` | exit code | AD-4, AD-5 |

## Answer handling

| Answer | Meaning | The runner does |
| --- | --- | --- |
| exit 0 | Done | Continues |
| push rejected (non-fast-forward) | Someone moved the branch | `CF503`; for an Agent branch the Agent fetches and rebases; for `factory/state` the runner fetches, rebases its own commit and pushes again |
| merge conflict on Sync staging | `main` and `staging` disagree | Aborts the merge; opens an Escalation for the DM to route (Blueprint change against built code) |
| `worktree add` fails, path exists | A leftover from a crash | Reuses it when its branch matches the Story; else moves it to `work/.trash/<time>/` (never deletes work) |
| timeout | git hangs (network) | Kills the process; the caller's retry rule applies |
