# Guest credentials for UAT runs

Facts for a UAT runner inside `factory-lab`. Nothing here is a secret value; the secrets live only in
the guest.

| Need | Where |
| --- | --- |
| Manager token for the testing repo | guest login shell `GH_TOKEN` (interactive shell only; a non-interactive SSH session has no `gh` login) |
| GitHub App key for the testing repo | guest keychain item `celestia.bmad-labs-celestia-factory-test.app-key`, account = the App ID (the value the code reads at `runtime/celestia/shared/api/impl/github_app_token_api.py:104`) |
| Testing repo | `bmad-labs/celestia-factory-test` (private) |
| Factory keychain item | never used by a UAT; the Factory repo is not a test bed |

## Rules

- A case that needs a real GitHub PR uses only `bmad-labs/celestia-factory-test`. Never open, comment
  on, or merge anything in `bmad-labs/celestia-factory`.
- Read the token from the login shell; do not print it, copy it to the host, or write it to evidence.
- The product repo on the guest stays at `/Users/admin/uat/celestia-factory-test`; a case may push a
  branch there only when it names that repo and cleans it up.
- Delete any branch or PR a case created before the VM stops.
