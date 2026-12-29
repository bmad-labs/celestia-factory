# Set up Celestia Factory on a new repository

This guide takes one product repository from nothing to a running Factory. Do the steps in order. Each step
ends with a check. Do not go to the next step until the check passes.

The Factory runs on macOS only in this version. It works on a repository on `github.com`.

| Step | What you do | Time |
| --- | --- | --- |
| [1](#1-install-the-tools) | Install the tools | 10 min |
| [2](#2-prepare-the-product-repository) | Prepare the product repository | 5 min |
| [3](#3-install-bmad-method-v6) | Install BMAD-METHOD v6 | 2 min |
| [4](#4-add-the-blueprint) | Add the Blueprint | your planning time |
| [5](#5-install-the-pinned-claude-code) | Install the pinned Claude Code | 3 min |
| [6](#6-install-the-factory) | Install the Factory | 2 min |
| [7](#7-create-the-github-app) | Create the GitHub App | 10 min |
| [8](#8-fill-the-settings) | Fill the settings | 5 min |
| [9](#9-check-and-push) | Check and push | 2 min |
| [10](#10-set-up-iterm2) | Set up iTerm2 | 1 min |
| [11](#11-sign-in-claude-code) | Sign in Claude Code | 2 min |
| [12](#12-start-the-factory) | Start the Factory | 3 min |

## What you need

- A Mac with [Homebrew](https://brew.sh/).
- A Claude subscription. The Agents run on it.
- A GitHub account with admin rights on the product repository, or on the organisation that owns it.

## 1. Install the tools

```sh
brew install uv tmux git gh node
brew install --cask iterm2
gh auth login
```

| Tool | Minimum version | Used for |
| --- | --- | --- |
| `uv` | 0.11 | runs the runner, the `celestia` CLI and the hooks |
| `tmux` | 3.6b | keeps the Agent sessions alive |
| `git` | any | the product repository |
| `gh` | 2.103 | your own GitHub calls in this guide |
| Node.js | 26 | the installer and the pinned Claude Code install |
| iTerm2 | 3.6.10 | the window you watch the Factory in |

Python 3.14 needs no separate install: `uv` downloads it on first use.

**Check:**

```sh
uv --version && tmux -V && gh --version | head -1 && node --version
```

Each version is at or above the minimum in the table.

## 2. Prepare the product repository

The Factory needs a GitHub repository with a `main` branch on `origin`. The `origin` remote must be a
`github.com` URL. An SSH host alias also works when `~/.ssh/config` gives it `HostName github.com` or
`HostName ssh.github.com`, for example `git@work.github.com:acme/shop.git`.

New repository:

```sh
mkdir -p ~/Projects/my-product && cd ~/Projects/my-product
git init -b main
git commit --allow-empty -m "chore: start the repository"
gh repo create my-product --private --source=. --push
```

Existing repository: `cd` into it and make sure `main` is pushed.

Set three variables for the rest of this guide. `SLUG` is `<owner>-<name>` of the GitHub remote, not the
folder name. `MAIN` is the branch your releases go to. Keep `main`, or set the branch you give
`--main-branch` in step 6, for example `export MAIN=idea/x`:

```sh
export PRODUCT="$PWD"
export SLUG=$(gh repo view --json owner,name --jq '.owner.login + "-" + .name')
export MAIN=main
echo "$SLUG $MAIN"
```

**Check:** `git ls-remote origin "$MAIN"` prints one line.

## 3. Install BMAD-METHOD v6

The Factory uses BMAD-METHOD v6, pinned at 6.12.4. The Agents call BMAD skills such as `bmad-spec`,
`bmad-build` and `bmad-retrospective`. All of them come with the BMAD core and the `bmm` module.

Install BMAD before the Factory. The Factory then adds its overrides in `_bmad/custom/`.

```sh
cd "$PRODUCT"
npx bmad-method@6.12.4 install --directory . --modules bmm --tools claude-code --yes
```

**Check:** `ls .claude/skills | grep -c '^bmad-'` prints a number above 0, and `_bmad/` exists.

## 4. Add the Blueprint

The Blueprint is the planning folder the Factory builds from. By default it is
`.ai-aftifacts/planning-artifacts/` (spell the folder name exactly like this). The installer in step 6 reads your
BMAD config, `_bmad/config.toml`, and writes your own folders into the `[layout]` table of `factory.toml`, so a
product whose BMAD output folder is, for example, `.ai-artifacts/` keeps it. The Blueprint needs four parts:

| Folder | Part | Required |
| --- | --- | --- |
| `intent/` | business intent | yes |
| `prds/` | PRD | yes |
| `architecture/` | architecture | yes |
| `design/`, or `architecture/**/designs/` | technical design | yes |
| any `SPEC.md` | spec | no: a missing spec gives one warning |
| `holdouts/` | Holdout Scenarios: checks the Dev Agent never sees | no |

`celestia start` refuses when a required part is missing, and names the part.

A part can sit outside the planning folder. Name its globs in `[layout.blueprint]` of `factory.toml`, relative to
the repo root, for example `design = ["docs/designs/**"]`. The Protected Files hook then guards that folder too.

You can write the Blueprint with BMAD skills in Claude Code: `bmad-prd`, `bmad-architecture`, `bmad-spec`.
To try the Factory first, copy the small demo Blueprint from the Factory repository:
[`docs/demo/blueprint/`](demo/blueprint/).

Also write a User Priorities file. It is a short Markdown list of what matters most to you, for example
`docs/priorities.md`. The PO Agent reads it before it plans.

```sh
mkdir -p docs && printf '# Priorities\n\n1. Ship the smallest working version first.\n' > docs/priorities.md
```

**Check:** `ls <planning folder>` shows `intent`, `prds`, `architecture`, and `design` or a `designs/` folder
under `architecture/`, or `[layout.blueprint]` names where each part sits.

## 5. Install the pinned Claude Code

The Factory uses its own Claude Code, version 2.1.308, apart from your own `claude`. An upgrade of your
`claude` therefore cannot break a running Story.

`celestia start` installs it. But the installer in step 6 checks for it first, and it refuses on a Mac that
does not have it yet (`CF607`). Install it once by hand:

```sh
P="$HOME/.celestia/tools/claude/2.1.308"
npm install -g --prefix "$P" @anthropic-ai/claude-code@2.1.308
ln "$(readlink -f "$P/bin/claude")" "$P/claude"
```

The download is about 273 MB. The `ln` line makes `$P/claude` a real file. The Factory refuses a symlink.

**Check:** `"$P/claude" --version` prints `2.1.308 (Claude Code)`.

## 6. Install the Factory

Pick the stack preset of your product: `node`, `python`, `go` or `other`. It sets the quality checks and how
the App Validator starts your app.

```sh
cd "$PRODUCT"
npx celestia-factory@latest install --stack python --main-branch "$MAIN"
```

`--main-branch` names the branch your releases go to; it is `main` when you leave it out. The Factory then
uses that branch everywhere this guide says `main`, and it never reads or writes the branch called `main`.
The installer writes the name into `factory.toml` and into the quality workflow.

The installer runs the tool check first. It copies nothing when a tool is missing or too old, and it prints
the `brew install` line to fix it.

| It writes | What it is |
| --- | --- |
| `.factory-runtime/` | the runtime; `config/` holds your settings |
| `.claude/skills/factory*` | the Factory skill and one skill per Role |
| `.claude/settings.json` | a `SessionStart` hook that guards Factory sessions; your other keys stay |
| `_bmad/custom/` | the Factory's BMAD overrides |
| `.github/workflows/factory-quality.yml` | the quality check on every PR and on `staging` |
| `~/.celestia/<owner>-<name>/bin/celestia` | the `celestia` command for this repository |

Put the command on your `PATH` for this shell:

```sh
export PATH="$HOME/.celestia/$SLUG/bin:$PATH"
```

**Check:** the output says `Installed Celestia Factory <version>`, and `celestia install-check --tools-only`
ends with `All 5 tools pass.`

## 7. Create the GitHub App

The Factory writes to GitHub as one GitHub App: branches, PRs, reviews, Escalation issues, the
`factory/graded` check, and the merge to `staging`.

Follow [GitHub App setup](setup-github-app.md), sections 1 to 4:

1. Create the App with Contents, Pull requests, Issues, Checks and Projects set to read and write.
2. Install it on the product repository only.
3. Note the App ID and the installation ID: `gh api repos/<owner>/<repo>/installation --jq .id`.
4. Put the private key in the keychain, under service `celestia.$SLUG.app-key` and account = App ID.

**Check**, without printing the key:

```sh
security find-generic-password -s "celestia.$SLUG.app-key" >/dev/null && echo "key present"
```

## 8. Fill the settings

Edit `.factory-runtime/config/factory.toml`. Fill every required key:

```toml
budget_usd_per_day = "25"                    # daily budget, list-price USD
user_priorities_path = "docs/priorities.md"  # the file from step 4
user_github_login = "<your-login>"           # gets Escalations and reports
github_app_id = 1234567                      # step 7
github_installation_id = 89012345            # step 7
board_project_number = 0                     # 0 = no Progress Board; or the number in the board URL
```

Optional keys:

| Key | Default | Set it when |
| --- | --- | --- |
| `max_labs` | `5` | you want fewer Stories built at the same time |
| `always_review` | `[]` | some paths must wait for you, for example `["src/auth/**"]`. They make the PR Silver, so they wait while `silver_approver` is `"user"` |
| `app_start_command` | from the preset | the preset command does not start your app |
| `test_command` | from the preset | your tests do not run with the preset command, or the repo root has no `package.json`, `pyproject.toml` or `go.mod` |
| `app_env_keys` | `[]` | your app needs secrets from the keychain while it is tested |
| `open_browser` | `true` | the Mac has no browser, for example a VM |
| `warn_on_battery` | `true` | your Mac often runs on battery and you want no warning about it: set `false` |
| `director_merges_proposals` | `false` | the Operations Director may merge safe changes to the Factory and to the design without you. The Review Lead checks each one, and one issue per day lists them: `Blueprint Changed — <date>`. Merge rules, permissions, workflows, the budget, settings and the product scope still wait for you with the label `Manual`. After you set it to `true`, remove that label from an open PR you want to hand over |
| `gold_approver` | `"factory"` | you want to approve each Gold PR (no risk found) before it merges: set `"user"` |
| `silver_approver` | `"user"` | you do not want to approve Silver PRs (a risk to look at): set `"factory"`. The Review Lead's approval is then enough, also for a new package, a changed test and your `always_review` paths |
| `main_branch` | `main` | your releases go to another branch; set it with `--main-branch` in step 6, so the quality workflow names it too |
| `[layout]` | from `_bmad/config.toml`, else `.ai-aftifacts/...` | your BMAD folders, holdouts folder or Blueprint parts sit elsewhere. Keys: `planning_artifacts`, `implementation_artifacts`, `specs`, `holdouts`, `[layout.blueprint]` part globs, `[layout.files]` file names. Every path is relative to the repo root; a bad one refuses with `CF608` and names the key. Keep the top-level keys above this table |

Leave `claude_code_version = "2.1.308"` as it is. A start on another version refuses (`CF605`).

For a Progress Board, see [GitHub App setup, section 6](setup-github-app.md#6-the-progress-board).

**Check:** no required key is `""`. `celestia start` names an empty key with `CF604`.

## 9. Check and push

```sh
cd "$PRODUCT"
celestia install-check
```

This full check reads the tools and every skill the Role skills name. It ends with
`All 5 tools and <n> skills pass.`

Then commit everything and push it to `$MAIN`:

```sh
git add -A
git commit -m "chore: install BMAD-METHOD and Celestia Factory"
git push origin "$MAIN"
```

This push is required. The Agents never read your working tree:

- The runner deploys `.factory-runtime/` from `origin/$MAIN`.
- The Agents read the skills and the Blueprint from `origin/staging`. `celestia start` creates `staging` from
  `$MAIN` and keeps it up to date.

A file that is only on your Mac does not reach the Agents.

**Check:** `git status` is clean and `git log "origin/$MAIN" -1` shows your commit.

## 10. Set up iTerm2

The Factory view is one iTerm2 window with two tabs, `Factory` and `Labs`. Set this once:

- **Settings → General → tmux**: set "When attaching, restore windows as" to "Tabs in the attaching window".
  If you skip this, each tab opens as its own window.
- If a Chat / Diff / Code Review bar fills every pane: **iTerm2 → Uninstall Claude Code Integration**.

Open iTerm2 once before the first start. The Factory opens its view through AppleScript, and that fails when
iTerm2 has never run.

## 11. Sign in Claude Code

```sh
celestia auth
```

If it prints `Claude Code is logged in (claude.ai).`, go to step 12. The pinned Claude Code shares the macOS
keychain with your own `claude`, so an earlier login often counts.

Otherwise, the login needs the runner, and `celestia start` brings the runner up:

```sh
cd "$PRODUCT" && celestia start   # refuses with CF612 and a sign-in URL
celestia login --clipboard
```

`celestia login --clipboard` opens the sign-in URL. Sign in. If the page shows a code, copy it: the command
reads it from the clipboard and sends it once. If you prefer to type it: `celestia login --code <code>`.

Never put the code in a file or a chat.

**Check:** `celestia auth` prints `Claude Code is logged in (claude.ai).`

## 12. Start the Factory

```sh
cd "$PRODUCT"
celestia start
```

Without a path, the start checks the Blueprint parts that `[layout]` in `factory.toml` names. To check another
folder for this one start, name it: `celestia start "$PRODUCT/<folder>"`. That folder then replaces the planning
folder in the default part globs; the guards keep `[layout]`.

Expected, in this shape:

```
Started on /Users/you/Projects/my-product. Agents running: Nahida,
Zhongli, Domain Keeper, Neuvillette, Asmoday. No health problem. Opened the Factory view in iTerm2
(Factory and Labs tabs).
```

The first start takes longer: it creates `staging` and the work clones under `~/.celestia/$SLUG/`.

**Check:**

```sh
celestia status
```

```
Running. 5 working.
Budget used today: 0 %. No health problem.
No question for you.
```

The PO Agent now reads the Blueprint, posts what it understood, and splits the work into Epics and Stories.
It asks you to approve the plan. The question shows in its pane and in `celestia status`. Answer it in the
pane.

## Day-to-day commands

| Command | What it does |
| --- | --- |
| `celestia status` | what runs, what it costs, what needs you; `--json` for a machine |
| `celestia open` | open the iTerm2 view again |
| `celestia pause` | finish the current step, start no new Story |
| `celestia resume` | carry on from the last recorded state |
| `celestia hold <agent>` | stop wake lines in one Agent's pane while you type there; `--off` to release |
| `celestia stop` | each Agent saves its work, then the Factory stops; this can take 3 minutes |

By default Gold PRs merge to `staging` by themselves, and Silver PRs wait for you. `gold_approver` and
`silver_approver` in `factory.toml` change this. The Factory never merges to `main`: you
move a tested release from `staging` to `main`.

## Upgrade the Factory

```sh
cd "$PRODUCT"
celestia stop
npx celestia-factory@latest install &&
  git add -A && git commit -m "chore: upgrade Celestia Factory" && git push origin "$MAIN"
celestia start
```

The installer replaces the Factory folders. It keeps every file in `.factory-runtime/config/`, so your
settings stay.

When you changed a Factory file yourself, the installer stops with `CF615`, lists the files and copies nothing.
Commit your work first. Then install with `--force`, read `git diff`, and put back each change that the new
release does not hold. Releases up to 0.7.0 kept no list of their files. An upgrade from one of them stops one
time, and it can only say how many files differ from the new release.

You can also push the new release while the Factory runs. Then do not add a new setting to `factory.toml` in the
same push. The running version checks the new files first, and it refuses a setting that it does not know. Push
the release alone, wait until these two commands print the same value, then push the setting:

```sh
cat ~/.celestia/<owner>-<name>/registry/runtime-good
git fetch origin && git rev-parse "origin/$MAIN:.factory-runtime"
```

This can take more than an hour, because each Agent finishes its step before it restarts.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `CF615` on `npx celestia-factory install` | you changed Factory files, or the installed release is 0.7.0 or older | "Upgrade the Factory" above |
| the health problem `CF608 factory.toml: ... was unexpected` after an upgrade | the running version does not know the new setting | remove the setting, push, then follow "Upgrade the Factory" above |
| `CF607` on `npx celestia-factory install`, `claude ... missing` | the pinned Claude Code is not installed yet | step 5 |
| `CF607` naming another tool | a tool is missing or too old | run the `Install:` line it prints |
| `celestia: the origin remote is not github.com/<owner>/<name>` | no GitHub `origin`, or an SSH alias whose `HostName` is not `github.com` or `ssh.github.com` | step 2; check `ssh -G <alias> \| grep '^hostname '` |
| `CF604` naming a key | a required setting is empty | step 8, then push |
| `CF604 ... keychain item celestia.<slug>.app-key is missing` | wrong keychain service or account | step 7; the slug comes from the remote |
| `CF605` | `claude_code_version` is not the installed version | keep `2.1.308`, or install the version you pinned |
| `CF612` and a URL on `start` | Claude Code is signed out | step 11 |
| `CF614` on `start` | a skill is missing on `origin/staging` | commit and push `.claude/skills`, then start again |
| `start` says the Blueprint has no intent, PRD, ... | a required Blueprint part is missing on `origin/staging` | step 4, then push |
| `CF502 ... HTTP 404` | the App is not installed on the repository | install it (step 7) |
| `uv is missing; run brew install uv` | the shell has no Homebrew on `PATH` | use a login shell, or `export PATH="/opt/homebrew/bin:$PATH"` |
| `Open the Factory view with: … (-2740)` | iTerm2 never ran | open iTerm2 once, then `celestia open` |
| Two iTerm2 windows instead of two tabs | the tmux setting | step 10 |

For more GitHub App faults, see [GitHub App setup, troubleshooting](setup-github-app.md#troubleshooting).
