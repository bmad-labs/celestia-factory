# Epic 11 status

Goal: the User sets how much they approve, Factory improvements merge without them, every Agent can research, and fewer PRs open.
Done: 11.1 — `522312f8`; 11.2 — `15f2b0cc`; 11.3 — `70b74955`; 11.4 — `af2cbfb9`; 11.5 — `19ae2f00`, verified in `report-11-5-verify.md` (sprint status `review`)
In progress: nothing. The actions of the epic retrospective are done on `fix/epic-11-close`; 11.1 and 11.2 have an independent verification (`report-11-1-2-verify.md`, PASS)
Remaining: none
Branches, local only: `feat/epic-11` holds 11.1 to 11.5
Blockers: none
Open decisions: none
Open for the user to confirm: rows 5 and 12 of `epic-11-decisions.md`
Agents alive: none
Next: the User opens and merges the PR of `feat/epic-11-public`; then the Stories and the Epic go to `done`

## Contract with the User

- The User chose on 2026-12-30: `anthropic-balanced` for this session, and "A": build 11.3, 11.4 and 11.5 in order, commit and merge each checked Story into the local branch `feat/epic-11` without a question each time.
- The User approved on 2026-12-31: the push of the new branch `feat/epic-11-public` only, and the epic retrospective after it. Not approved: a push of any other branch, a merge, any change of `main`. The User opens the PR. Approved later that day: the actions of the retrospective, their commit, and one more push to the same branch.
- A change of scope, or of the intent, PRD, architecture or a design contract that the approved proposal does not hold, needs the User.
- `.leader.json` stays as it is (`deepseek-balanced`, for OpenCode).

## Environment

Skill version: `bmad-leader` at `d6403cfa`
Host: macOS on power, sleep is off, 10 cores, 32 GB; User time zone +07
Shell and tools: zsh, BSD tools; `uv`; Node 24 (the installer tests pass on it); run every command in the worktree, never `cd` to the main checkout; never a bare `git stash`
Test commands: `AGENTS.md` section 9 "Commands". The full Python run takes about 6 minutes in parallel parts
Design checks: `check_api.py`, `check_data.py`, `check_records_negative.py`, `check_gh.py` in `designs/tools/`, run from `designs/`
Credentials: none needed. Never read `.env`, never print a token, never use the User's keychain
Privacy: the repo is public. Write no name of the User's other product, no email address and no home path into a file or a commit message
Shared resources: the VM `factory-lab` and its `/tmp/cfuat-37` — the verifier of the Story only; one user at a time; the worktree — builder only
