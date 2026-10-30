# GitHub research — R9, R23, R40, R49, R55

Date: 2026-10-30. Type: technical research, run headless. Research only. No GitHub writes were made.

How to read this file:
- **Verified** = a docs.github.com page said it. URL given.
- **Community / unverified** = a forum or third-party source, or my own inference. Marked clearly.
- Every item below ends with a "Test first" list. Run it on a scratch repo before the spine binds the design. Docs are silent on several rule interactions.

Three identities used here: **User**, **Bot** (GitHub App), **Gate** (second GitHub App, runner only).

---

## Top findings (read these first)

1. **Rulesets cannot say "only X may merge".** They have no merge-actor rule. You only get: bypass list, source-pinned status checks, approvals, and "restrict updates". Every design below is built from those parts.
2. **Best R23 answer: do not use GitHub approvals for the `done` commit. Use a Gate-pinned check run on the exact SHA.** Any push after that has a new SHA and no check, so it cannot merge.
3. **A personal repo on Free cannot enforce rulesets if it is private.** Public: yes. Private: needs Pro. Org-owned private: needs Team.
4. **Merge queue and auto-merge ignore App bypass.** Only the plain merge API honors it (community report). The Gate must call the merge API directly. Do not use merge queue.
5. **Problem for the spine: a GitHub App token cannot write a user-owned Projects v2 board** (community and third-party sources; no official page found). On a personal account the Bot cannot move cards. Org-owned repos fix this. See R49.
6. **Deploy secrets: Environments protection rules are ignored on private repos on Free.** Pro/Team: works. See R55.

---

## R9 — How each identity shows, and how to show the Agent Role

### Question
How do User, Bot and Gate show on commits, PR comments and issues? How do we show the Agent Role (for example "Review Lead")?

### Findings
- Action by an App installation token is "server-to-server". The App acts as itself, limited by its own permissions. [About creating GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/about-creating-github-apps/about-creating-github-apps)
- On GitHub, an App shows as `<app-slug>[bot]`. The docs page I fetched did not say this in words. Community sources show it (for example `renovate[bot]`). **Unverified in docs.**
- Commit author for git pushes is whatever `user.name` and `user.email` say. For the `[bot]` avatar and link, use the bot user's noreply email: `<bot-user-id>+<slug>[bot]@users.noreply.github.com`. The id is the **bot user id** from `GET /users/<slug>[bot]`, not the App id. Source: third-party how-to, [jvt.me](https://jvt.me/posts/2023/04/20/github-app-email-address) and [create-github-app-token PR #287](https://github.com/actions/create-github-app-token/pull/287). **Community, not official.**
- **Signatures.** GitHub marks a commit Verified when it has a bot signature it can check. This only works "if the request is verified and authenticated as the GitHub App or bot" and the request has no custom author, committer or signature. That means API-made commits (Commits API, Contents API). [About commit signature verification](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification)
- Commits pushed with plain `git push` show "No verification status" unless signed locally. Same page.
- "Require signed commits" blocks unsigned commits on the branch. [Available rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- `Co-authored-by: Name <email>` credits a person only when the email is linked to a GitHub account. [Creating a commit with multiple authors](https://docs.github.com/en/pull-requests/committing-changes-to-your-project/creating-and-editing-commits/creating-a-commit-with-multiple-authors)
- GitHub has no field for "Role". Nothing in the docs gives a native place for it.
- Check runs belong to the App that made them. Commit statuses show a `creator` that the docs describe only as a user. [Commit statuses REST](https://docs.github.com/en/rest/commits/statuses)

### Verdict
Answered, with two unverified points (the `[bot]` display, signature of push commits).

- Do **not** use `Co-authored-by` for Agents. Fake emails give no avatar. A real linked email would credit a real person. Wrong either way.
- The spine already has the right shape: trailers `Factory-Agent` and `Factory-Role` on commits, and `**[<display name> · <Role>]**` prefix on comments. Keep both.
- One App per Role would show the Role in the App name. It costs 7+ Apps and 7+ keys. Not worth it for v1.
- If the User wants the Role visible in the commit list, put it in the commit **subject** is too noisy. Use the trailer. The comment prefix covers the PR page.

### Recommended spine change
- **AD-14**: add a line: "Bot commits use author `<bot-slug>[bot]` with the bot user's noreply email. Commits made through the REST/GraphQL API are signed by GitHub and show Verified. Commits pushed with `git push` show no badge. Do not enable 'Require signed commits' unless every Bot and Gate commit goes through the API."
- **Conventions → Commits**: keep trailers. Add: "No `Co-authored-by` for Agents."
- Decision for the architect: does the Bot push with `git` (no badge, simple) or with API (Verified, more code)? Recommend `git` for Bot, API for the Gate `done` commit.

### Test first
- Push one commit with `git` as the Bot. Look at the badge and avatar.
- Make one commit with the Contents API as the Gate. Look for Verified.

---

## R23 — One status-only commit after approval, any other change forces re-review

### Question
Can a branch ruleset allow exactly one status-only commit after approval, and force re-review for every other change?

### Findings
- **Dismiss stale approvals**: any new push, "Update branch", or merge-base change dismisses approvals. No path exception exists. [Available rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- **Require approval of the most recent reviewable push**: needs an approver who is not the last pusher. It does not dismiss. Same page.
- **Bypass list**: users, roles, teams, GitHub Apps, Dependabot. Two modes: always, or "for pull requests only". [Creating rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository)
- **Push rulesets / restrict file paths**: only for private or internal repos. They block pushes that touch listed paths. They apply to the whole fork network. You cannot say "only these paths may change". Up to 200 patterns. Same pages. They cannot allow one status-only commit.
- **Merge queue**: no plan info in the official page I fetched. Third-party and a 2023 changelog say org-only. [Changelog 2023-07-12](https://github.blog/changelog/2023-07-12-pull-request-merge-queue-is-now-generally-available/). Not useful here anyway (see top finding 4).
- **Required status check pinned to an App**: you can require a status from a specific App. If any other integration sets it, merge is not allowed. The App needs `statuses:write` and must have recently submitted a check run. [Available rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)

### Verdict
Answered. **Rulesets alone cannot do it. A source-pinned check run can.** The spine does not use GitHub approvals anyway: the Review Lead's approval is a verdict file (AD-14). So the check is the right tool.

### Closest working design
1. `staging` ruleset requires one status check, `factory/graded`, **source = Gate App**.
2. Gate posts it as a **check run** (Checks API, `checks: write`), not a commit status. Check runs are tied to the App.
3. Gate posts `success` only after the runner verified: grade is Gold (or Silver + Decision Record) at SHA `S`, **and** the head SHA equals `S` or equals `S` plus one commit whose diff touches only status lines.
4. The runner checks "status-only" itself: parse the diff, accept only the allowed status keys in the story spec and `sprint-status.yaml`.
5. Gate pushes the `done` commit, then posts `factory/graded` on the **new** SHA, then merges.
6. Any other push (Bot or anyone) makes a new SHA with no Gate check. It cannot merge. That is "force re-review".
7. Keep "Require branches to be up to date" **off** (loose). Strict would break on other Stories' `done` commits. AD-16 already handles `stale-base`.
8. Add: block force pushes, restrict deletions, require pull request (0 approvals is allowed; set the count to 0 so the rule only forces PR flow).

Residual gap: the Bot holds contents + pull-request write, so it could call the merge API in the short moment after Gate posts the check. The Bot token is held only by brokers, and no broker tool merges. Accept this. Gate can also post the check and merge in the same second.

### Recommended spine change
- **AD-16 step 2–3**: replace "merges with the head equal to that commit" with: "The runner posts the check run `factory/graded` on the new head SHA only after it checks the diff from the graded SHA is status-only. Merge follows at once."
- **AD-7**: `staging` rule = pull request required, required check `factory/graded` pinned to Gate, no force push, no deletion.
- Add to AD-16: "No GitHub approval is used. The Gate check is the only merge gate."

### Test first
- Does a check run from the Gate satisfy a source-pinned required check, and does a check run from the Bot fail to?
- After a new push, is the old check run gone from the new SHA? (Expected yes. Checks attach to a SHA.)

---

## R40 — Rulesets on a personal repo, Free or Pro; two Apps

### Question
Which parts work on a personal repo? What needs an org? Setup steps.

### Findings
- Plans: "Rulesets are available in public repositories with GitHub Free and GitHub Free for organizations, and in public and private repositories with GitHub Pro, GitHub Team, and GitHub Enterprise Cloud." [About rulesets (GHES 3.16 copy)](https://docs.github.com/en/enterprise-server@3.16/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets). I did not find this sentence on the current cloud page. The plan page lists "Protected branches" and "Required pull request reviewers" for private repos only under Pro and Team. [GitHub's plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans). Treat as correct. **Confirm on the scratch repo.**
- Org-wide rulesets: Team and Enterprise only. [Creating rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository)
- "Required reviewers (teams)" rule: "not available on user-owned repositories." [Available rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- Bypass actors can be GitHub Apps. Max 75 rulesets per repo. Same pages.
- Bypass: only the plain merge API honors it. Auto-merge and merge queue do not. This is a community test, unanswered by GitHub staff: [community #203926](https://github.com/orgs/community/discussions/203926). **Community.**
- No rule restricts who may merge. Merge rights come from: write access, bypass, pinned checks, approvals.
- Two Apps are normal. Each App has its own id, key and installation. Each installs on the repo. A personal account can own Apps.

### Verdict
Partly answered. The design works on a **personal repo with Pro (private) or public repo on Free**. Personal Free + private = no enforcement. Do not ship that case.

| Need | Personal, Pro | Personal, Free | Org-owned (Team) |
| --- | --- | --- | --- |
| Rulesets on private repo | yes | **no** | yes |
| Rulesets on public repo | yes | yes | yes |
| Bypass actor = App | yes | public only | yes |
| Check pinned to an App | yes | public only | yes |
| Environment protection on private repo | yes | **no** | yes (Team) |
| Merge queue | no (org-only, unverified) | no | Enterprise Cloud for private; org public |
| App can write Projects v2 | **no** (see R49) | no | yes |
| Required reviewers by team | no | no | yes |
| Org-wide rulesets | no | no | yes |

### Recommended ruleset set
- `main`: pull request required, **1 approval**, approver is not the last pusher, required check `release-guard` (see R55), block force push, no deletion. Bypass: Gate App, **pull requests only**.
- `staging`: pull request required (0 approvals), required check `factory/graded` pinned to Gate, block force push, no deletion. No bypass for the Bot.
- `factory/state`: restrict updates, restrict deletions, block force push. Bypass: Gate, always (it pushes directly). Not for the Bot.
- `story/*`: no ruleset, or restrict deletions. Bot and Gate push.
- `plan/*`, `blueprint/*`, `proposal/*`: same.
- Who holds the keys: User owns both Apps. Only the User has repo admin. The Bot and Gate hold write, not admin.

### Recommended spine change
- **AD-7**: add a "Plan prerequisite" line: "Rulesets need a public repo, or Pro (personal) or Team (org) for a private repo. The installer refuses to start on a private repo without Pro or Team." Make the installer test it by reading `GET /repos/{o}/{r}/rulesets` (read-only) and failing if empty.
- **AD-7 rulesets list**: use the set above.
- **AD-14**: say "the Gate bypasses `main` for pull requests only and never pushes `main` directly."

### User setup steps (personal account, Pro)
1. Upgrade to Pro, or make the repo public. Check: repo Settings → Rules.
2. Create App `celestia-bot` (Settings → Developer settings → GitHub Apps → New). Webhook off. Permissions: see R49. Install on this repo only. Generate a private key. Save the key into the keychain at once. Delete the downloaded `.pem`.
3. Create App `celestia-gate` the same way, with the Gate permissions from R49.
4. Create the rulesets from the list above (Settings → Rules → Rulesets → New branch ruleset).
5. Add the Gate to bypass lists as written. Do **not** add the Bot to any bypass list.
6. Set "Require status checks" source to the Gate App after the Gate has posted its first check run. The App must have posted one recently to appear in the list.
7. Run the scratch-repo tests before the first real run.

---

## R49 — App token refresh, minimal permissions, where the key lives

### Question
Refresh pattern for a long-running broker and runner. Minimal permissions for Bot and Gate. Where to keep the key on a Mac so sandboxed Agents cannot read it.

### Findings: tokens
- Installation token expires after 1 hour. [Generating an installation access token](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app)
- Request: `POST /app/installations/{installation_id}/access_tokens` with `Authorization: Bearer <JWT>`. Optional body: `repositories` or `repository_ids` (up to 500) and `permissions` (a subset). A scoped token can only narrow, never widen. Same page.
- JWT: RS256. `iat` 60 seconds in the past. `exp` at most 10 minutes ahead. `iss` = client id (recommended) or app id. Keep the clock right with NTP. [Generating a JWT](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app)
- Keys: up to 25 per App. They never expire. Use several keys to rotate without downtime. Docs advise a key vault and a sign-only key. Do not hard-code. [Managing private keys](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps)

### Refresh pattern (recommended)
- One **token service** inside the runner. It is the only code that touches the private key.
- It keeps one cached token per (App, scope). It renews **5 minutes before expiry** (at about 55 minutes), and also on any `401` response (retry once).
- It signs a fresh JWT for each renewal. JWT lifetime: 9 minutes max is fine. Do not cache JWTs.
- Brokers do not hold the key. A broker asks the runner for a Bot token. The runner returns a token scoped to this repo and the Bot's permission set. The broker caches it and asks again at 55 minutes.
- The Gate token never leaves the runner process.
- Sandboxed `Bash` gets a **read-only** token: ask for `permissions: {contents: read, pull_requests: read, issues: read, metadata: read}`. The runner mints it and puts it in env. It expires in 1 hour, so rotate at each session restart or inject by a helper (the broker can print a fresh one on demand).
- Never log tokens. Never write a token to a file under a path Agents can read.
- Rate: tokens are cheap. No special limits found. (Not checked: App token mint rate limit.)

### Findings: permissions
Endpoint-to-permission map from [Permissions required for GitHub Apps](https://docs.github.com/en/rest/overview/permissions-required-for-github-apps?apiVersion=2022-11-28):

| Action | Permission |
| --- | --- |
| Create PR, create review | Pull requests: write |
| Create comment, create issue | Issues: write (PR comments also covered by Pull requests: write) |
| Create/update refs, push, merge PR | Contents: write |
| Create commit status | Commit statuses: write |
| Create check run | Checks: write |
| Dispatch workflow | Actions: write |
| Create deployment | Deployments: write |
| Projects v2 (org) | Organization permission "Projects" |

Metadata: read is always granted.

### Minimal permission sets (recommended)
**Bot** (broker only):
- Contents: write (push `story/*`, `plan/*`, `blueprint/*`, `proposal/*`)
- Pull requests: write
- Issues: write
- Metadata: read
- **No** Actions, Administration, Workflows, Deployments, Checks, Statuses.

**Gate** (runner only):
- Contents: write (merge, `done` commit, `factory/state` push)
- Pull requests: write (merge `staging`→`main` and Story PRs)
- Checks: write (the `factory/graded` and `release-guard` check runs)
- Actions: write (only if `deploy_workflow` is used, for `workflow_dispatch`)
- Metadata: read
- **No** Issues write, **no** Administration.

Notes:
- The Workflows permission is listed as an extra permission on the Contents and git-ref endpoints. [Permissions page](https://docs.github.com/en/rest/overview/permissions-required-for-github-apps?apiVersion=2022-11-28). So without Workflows, the Bot should not be able to change `.github/workflows/**` through the API. Whether a plain `git push` is also refused is **not in the docs I fetched. Test it.** This matters: it keeps Agents from writing a workflow that reads secrets.
- **Projects v2 gap.** The Bot cannot write a user-owned Projects v2 board with an App token. Sources: [GitHub Agentic Workflows docs](https://github.github.com/gh-aw/reference/auth-projects/), a [Japanese write-up citing GitHub support](https://zenn.dev/da1chi/articles/fdf271a44ba6b1), and [community #46681](https://github.com/orgs/community/discussions/46681). The Projects App permission is an organization permission. **Community / secondary; no official statement found.** Options: (a) org-owned repo and org Project; (b) a classic PAT with scope `project` held by the runner only, as a fourth identity; (c) drop the board on personal accounts and use issue labels. Recommend (a) if possible, else (c). A PAT would act as the User on GitHub and breaks AD-14.

### Findings: key storage and the sandbox
- The Claude Code sandbox default is **read access to the whole machine**, except denied paths. "This default still allows reading credential files, so protect credentials you don't want commands to read." [Sandboxing](https://code.claude.com/docs/en/sandboxing)
- There is **no built-in deny list**. You list the paths. `credentials.files` with mode `deny` blocks a file fully on macOS. Same page.
- macOS Seatbelt blocks network except to the sandbox proxy. The page lists `network.allowMachLookup` but does not say whether Keychain Mach services are reachable. **The docs do not cover Keychain.** This is R37.
- Apple Events are blocked by default. Same page.

### Verdict
Mostly answered. Key-storage safety is **open until R37 is tested**.

### Recommended key design
1. Store each private key as a keychain generic-password item in the User's login keychain (`security add-generic-password -s celestia-gate-key -a <repo> -w`). Not as a file.
2. Only the runner reads it, at start. It keeps the key in process memory. It never writes it under `~/.celestia/<repo>/secrets/`. Change AD-22: that folder holds only the short-lived Bot token, if at all.
3. The runner, brokers and Agents all run as the same macOS user. So the keychain is **not** a wall by itself. The wall is: (a) the sandbox blocks the Agent's `Bash` from the keychain and `security` tool (test it, R37), and (b) brokers do not hold the key (the runner mints tokens for them).
4. Add `denyRead` for `~/Library/Keychains` and for any `.pem` path, in every sandbox profile. Add `credentials.files` deny for the same.
5. If the R37 test shows `security find-generic-password` works inside the sandbox: move the key behind a **runner-only unix socket** token service and keep the key in a separate macOS user (already in Deferred). Or ask the keychain item to prompt on access (ACL), which stops unattended use.
6. Rotate: create key 2, deploy, delete key 1. Do it at least every 90 days. Docs set no expiry.

### Recommended spine change
- **AD-14**: "Brokers do not hold the App key. They ask the runner's token service for a scoped Bot token and renew it at 55 minutes or on 401."
- **AD-22**: replace "the bot write token — only brokers get it" with "the App private keys stay in the keychain, loaded only by the runner. Brokers get short-lived Bot tokens from the runner." Add the two permission sets above.
- **AD-15**: add `denyRead` on `~/Library/Keychains/` and `credentials` deny for any key file.
- **AD-14 / AD-11 Progress Board**: note the Projects v2 gap for personal accounts and pick (a), (b) or (c). **This is a decision for the architect and User.**

### Test first
- Inside a sandboxed `Bash` session, run `security find-generic-password -s test -w`. Does it work?
- Does a `git push` that changes `.github/workflows/x.yml` fail for a token without Workflows permission?
- Does the Bot installation token reach a user-owned Projects v2 board? (Expected no.)

---

## R55 — Gate merges only `staging`→`main`, only when the User allows; deploy credentials

### Question
Can a ruleset on `main` let only the Gate merge only `staging`→`main` PRs, and only when the User turns it on? Where do deploy secrets live so Agents never see them?

### Findings
- No ruleset rule restricts a merge by PR head branch or by actor. Same as R40.
- A bypass actor can skip the whole ruleset for any PR, not just one kind. No per-PR bypass exists in the docs.
- Required check source can be pinned to an App; others cannot satisfy it. [Available rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- Environments:
  - Free: environments only for public repos. If a repo goes private, protection rules and environment secrets are **ignored**. Pro and Team: private repos work, some features limited. [Managing environments](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-deployments/managing-environments-for-deployment)
  - Required reviewers: up to 6, one approval is enough. "Prevent self-review" is optional.
  - Deployment branches and tags can be limited, for example to `main` only.
  - "Secrets are available only to workflow jobs that reference the environment", and only after its rules pass. Same page.
  - Admins can bypass, unless "Allow administrators to bypass" is turned off.
- Custom deployment protection rules (an App approves a deploy) are public preview. The App must receive a webhook, which a Mac behind NAT does not have. [Custom protection rules](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-deployments/creating-custom-deployment-protection-rules). The plans page lists deployment protection rules for private repos only under Enterprise. [Plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans). Not a fit.

### Verdict
Partly answered. GitHub cannot enforce "only staging→main, only the Gate" alone. The closest working design uses a required check plus runner code.

### Closest working design — `main`
Layer 1 (who can merge):
- Require PR with 1 approval from someone other than the last pusher. The Bot cannot satisfy this for its own PRs. So Bot PRs to `main` wait for the User. (Whether an App review counts as an approval is not in the docs: **test**. If it counts, restrict by making the Bot never review.)
- Gate = bypass actor, **pull requests only**. It can merge without the approval. Gate code only ever merges `head=staging, base=main`. The Gate token never reaches an Agent.

Layer 2 (only when the User turns it on):
- Add a Protected workflow `.github/workflows/release-guard.yml`, trigger `pull_request` to `main`.
- Job `release-guard` has `if: github.head_ref == 'staging' && github.event.pull_request.head.repo.full_name == github.repository`. For other PRs the job is skipped. A skipped job counts as passed for required checks (Actions behavior; **unverified, test**).
- For `staging` PRs, the job reads `allow_main_merge` from `factory.toml` on **the base branch (`main`)**, not from the PR head. It fails unless the value is `true`.
- Make `release-guard` a required check on `main`. Source pinned to GitHub Actions.
- Only the User can change `factory.toml` on `main`. So only the User can turn it on. This puts the switch in GitHub, not only in the runner.
- Without the switch, a `staging`→`main` PR stays blocked. Even the Gate's bypass works only because it is in the bypass list. So the Gate also needs the runner check from AD-24. Both layers are needed: Layer 2 stops the User's own accidental merge; the runner stops the Gate.
  - Note: Gate bypass skips required checks too. So Layer 2 does not stop the Gate. Only the runner does. State this plainly in AD-24.
  - Stronger alternative: **no bypass for Gate**. Gate merges only when `release-guard` is green and the approval is met by a **User** approval comment turned into a real review. This costs a second User click. Not recommended for v1.

Residual risks:
- A compromised Gate token can merge any PR to `main`. Mitigation: token never leaves the runner; scoped 1-hour tokens.
- The `release-guard` check can be edited by anyone who can change `.github/workflows/**` on `main`. That is User-only by ruleset and the Protected glob.

### Deploy credentials
Recommended: **GitHub Environment `production`** with:
1. Deployment branches: **`main` only**.
2. Secrets stored as **environment secrets** (not repo secrets).
3. Required reviewers: none for the automatic path (the Decision Record is the approval, AD-24). Add the User as required reviewer if the User wants a second click. "Prevent self-review" on.
4. "Allow administrators to bypass": off.
5. A Protected workflow `deploy.yml` with `on: workflow_dispatch`, `environment: production`, `ref: main`.
6. The Gate runs `POST /repos/{o}/{r}/actions/workflows/deploy.yml/dispatches` with `ref: main`. Gate needs Actions: write. The Bot has no Actions permission.

Why Agents never see the secrets:
- Secrets go only to jobs that use the environment, only from `main`. Agents cannot push `main`. Agents cannot change the workflow on `main`. A workflow on any other branch cannot use the environment.
- The Bot has no Actions or Workflows permission, so it cannot dispatch or (per the permissions page) edit workflow files through the API. Pushes with git: test.
- Secrets are masked in logs, but a job on `main` is trusted code. So only the User merges code to `main`. That already holds (AD-7).

If the repo is **private on Free**: environment protection and secrets are ignored. Use the other option below.

Other option (no GitHub secrets): `deploy_command` runs locally, outside every sandbox, with credentials in the macOS keychain read only by the runner. Same keychain caveat as R49. Good fit for a Mac-only Factory. Recommended default when Environments are not available.

### Recommended spine change
- **AD-24**: state both layers. Add: "`main` has a required check `release-guard` that fails a `staging`→`main` PR unless `allow_main_merge` is `true` in `factory.toml` on `main`. The Gate bypasses `main` for pull requests only; the runner checks are the control for the Gate."
- **AD-24 deploy**: "`deploy_workflow` runs in Environment `production`, limited to branch `main`. The Gate dispatches it. Secrets are environment secrets. Or `deploy_command` runs locally with keychain credentials."
- **AD-22**: add `deploy_mode` = `workflow` or `local`. Installer refuses `workflow` on private Free repos.
- **AD-7**: `main` ruleset line to match the above.

### User setup steps
1. Merge the Protected workflows `release-guard.yml` and `deploy.yml` to `main` yourself.
2. Settings → Environments → New environment `production`. Set deployment branches to `main`. Add secrets. Turn off admin bypass. Add yourself as reviewer only if you want it.
3. Create the `main` ruleset as in R40. Add `release-guard` as a required check.
4. Leave `allow_main_merge: false` and `allow_production_deploy: false`. Flip only by a merged PR.

### Test first
- A skipped required job: does it satisfy the check?
- Does Gate (bypass, PR-only mode) merge a `staging`→`main` PR through the REST merge endpoint while `release-guard` is red? (Expected yes.)
- Does a workflow on `proposal/x` fail to start with environment `production`?

---

## Org-owned repo: what changes

- Rulesets on private repos: Team plan, not Pro.
- Org-wide rulesets and "required reviewers (teams)" become possible. Not needed for v1.
- App can write org Projects v2: the Progress Board works with a Bot token.
- Merge queue: still not recommended (ignores bypass).
- Environments on private repos: Team. Custom deployment protection rules on private: Enterprise per the plans page.
- Apps are owned by the org. Org owners control installs. The User must be an owner to create the rulesets.
- Classic branch protection has "Restrict who can push" with apps. Not fetched and not verified. Skip.

## Open items after this run
- Keychain reach from the sandbox (R37).
- Plain `git push` of a workflow file without Workflows permission.
- Skipped job satisfies a required check.
- App review counts as an approval or not.
- Official page for Projects v2 and Apps on user accounts.
- Whether the current cloud docs repeat the Free/Pro ruleset sentence (I saw it on the GHES 3.16 copy).
