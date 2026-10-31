# Set up the Factory GitHub App

Celestia Factory writes to GitHub as one GitHub App. The MVP uses that App for every Factory write:
Agent branches and pull requests, reviews and comments, Escalation issues, the `factory/graded` check run,
the merge to `staging`, and the Progress Board. The split into a bot App and a gate App is post-MVP.

The App key is a secret. The runner keeps it in the macOS keychain and reads it into memory only. The
`celestia` CLI never sees it.

## What you need

- Admin rights on the product repository (or on the organisation that owns it).
- The `gh` CLI, signed in as yourself. It is only used by you, to find the installation id.
- The Factory installed in the product repo (`npx celestia-factory install`), so
  `.factory-runtime/config/factory.toml` exists.

## 1. Create the App

1. Open <https://github.com/settings/apps> for a personal account, or the organisation's
   **Settings → Developer settings → GitHub Apps**.
2. Select **New GitHub App**.
3. Fill these fields:
   - **GitHub App name**: a name you will recognise, for example `celestia-shop`.
   - **Homepage URL**: the product repository URL.
   - **Webhook**: clear **Active**. The Factory polls GitHub every loop and uses no webhook.
4. Set the repository permissions:

| Permission | Access | Why the Factory needs it |
| --- | --- | --- |
| Contents | Read and write | Push Agent branches and `factory/state`; read the repo |
| Pull requests | Read and write | Open PRs, post reviews and comments, merge to `staging` |
| Issues | Read and write | Open and close Escalation issues, post comments |
| Checks | Read and write | Post the `factory/graded` check run and read CI results |
| Metadata | Read only | Mandatory for every App; grants nothing extra |
| Projects | Read and write | Write the Progress Board (see step 6 if the board is yours) |

Leave every other permission at **No access**. The MVP needs no Actions, Workflows, Administration or
Webhook permission.

5. Select **Create GitHub App**.

## 2. Install the App on the product repo

1. In the App settings, select **Install App**.
2. Choose the account that owns the repository.
3. Select **Only select repositories**, pick the product repo, and select **Install**.

The App must be installed on that repository. A token minted for another repository answers `CF502`.

## 3. Find the two ids

- **App ID**: the number at the top of the App's settings page.
- **Installation ID**:

```bash
gh api repos/<owner>/<repo>/installation --jq .id
```

If the command answers `404`, the App is not installed on that repository.

## 4. Put the private key in the keychain

1. In the App settings, under **Private keys**, select **Generate a private key**. The browser downloads a
   `.pem` file.
2. Add it to the keychain. The service and account are fixed by the runner:

```bash
# service: celestia.<owner>-<name> of the GitHub remote (the repo slug, not the folder name)
# account: the App ID
security add-generic-password -U \
  -a "<APP_ID>" \
  -s "celestia.<owner>-<name>.app-key" \
  -w "$(cat ~/Downloads/<app-name>.<date>.private-key.pem)"
```

3. Check that the runner will read it:

```bash
security find-generic-password -a "<APP_ID>" -s "celestia.<owner>-<name>.app-key" -w | head -1
```

The answer starts with `-----BEGIN RSA PRIVATE KEY-----`. A hexadecimal line is also correct: the runner
decodes it.

4. Remove the downloaded file: `rm -P ~/Downloads/<app-name>.<date>.private-key.pem`.

The runner refuses a key that is not an unencrypted RSA PEM (`CF608`, naming the keychain item). Never
commit the key, paste it into an issue, or write it into `factory.toml`.

## 5. Fill the settings

Edit `.factory-runtime/config/factory.toml` in the product repo:

```toml
budget_usd_per_day = "25"                       # required
user_priorities_path = "docs/priorities.md"     # required; a file in the product repo
user_github_login = "<your-login>"              # required; assignee of Escalations and reports
github_app_id = 1234567                         # required; step 3
github_installation_id = 89012345               # required; step 3
board_project_number = 3                        # required; step 6
claude_code_version = "2.1.308"                 # pinned; a start on another version refuses (CF605)
```

The installer fills these keys with empty values and writes the file once. A re-install keeps your values.
An empty required key refuses the start with `CF604` and names the key.

## 6. The Progress Board

The runner keeps one Projects v2 board in step with Story state. Its number is the number in the board URL:
`https://github.com/users/<login>/projects/<number>`.

A GitHub App installation token cannot always write a board owned by a personal account (R68). If board
writes answer `403`:

1. Create a fine-grained personal access token with **Projects: Read and write** for your account.
2. Keep it in the keychain. Board sync ships in Epic 2; that Story pins the keychain item name and reads it
   there.

Board edits made with that token show as you. Board edits made with the App show as `<app-slug>[bot]`.

## 7. Verify

```bash
cd <product repo>
export PATH="$HOME/.celestia/<owner>-<name>/bin:$PATH"   # the install writes `celestia` here
celestia install-check                 # gh >= 2.103 and the other tools
celestia start <blueprint path>
celestia status
```

Then check what the runner wrote:

```bash
ls -l ~/.celestia/<owner>-<name>/secrets/app-token        # mode 0600, the installation token
cat ~/.celestia/<owner>-<name>/registry/app-identity.json # {"slug": "...", "bot_user_id": ...}
```

The token is renewed every 55 minutes. The identity file lets a runner restarted while GitHub is down still
make local commits.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `CF604 ... keychain item celestia.<slug>.app-key is missing` | Service or account does not match | Re-add the key with the exact service `celestia.<owner>-<name>` and account = App ID |
| `CF608 ... does not hold an unencrypted RSA private key` | An encrypted key, or the wrong item | Generate a new private key and add it again |
| `CF502 ... HTTP 401` | Wrong App ID or installation ID | Re-read both ids (step 3) |
| `CF502 ... HTTP 404` on the token mint | App not installed on the repo | Install it on that repository (step 2) |
| `CF502 ... HTTP 403` on a board write | The App cannot write a user-owned board | Use the board token (step 6) |
| `CF501` | GitHub rate limit or a server fault | Wait; the runner retries on its token timer |
| `CF604` naming a key | A required setting is empty | Fill it in `factory.toml` |
| `CF605` | `claude_code_version` is not the installed version | Install the pinned version, or change the pin after a smoke test |

## What the MVP does not need

- A webhook. The runner polls.
- Repository rulesets or branch protection that grants the App a bypass. Both are post-MVP.
- A second App for merges. One App does bot and gate work in the MVP.
- GitHub Actions credentials for deploy. Deploy is post-MVP.
