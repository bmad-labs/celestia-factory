# Sprint Change Proposal — App token and `factory/state` contract

- Date: 2026-10-31
- Status: Applied by the lead agent, 2026-10-31 (User authorized auto-apply when not against intent)
- Trigger: Story 1.5 planning (`.ai-aftifacts/implementation-artifacts/spec-1-5-github-app-token-and-the-factory-state-branch.md`)
- Mode: Batch
- Scope: Minor

## 1. Issue Summary

Story 1.5 needs contracts that the design package does not hold:

- **Commit author.** `git.md` says commits use author `<app-slug>[bot]` and the bot user's noreply email. No setting holds the slug or the bot user id. D22 allows only one direct HTTPS call (the token mint).
- **Write journal.** AD-5 says the runner checks each diff against "its own write journal". The design does not say where the journal lives. An in-memory journal dies with a runner crash; the next commit would then reject the runner's own records.
- **Gate setup.** No use case prepares the gate clone and `state/` at runner start. No document says how `factory/state` starts.
- **Interfaces.** `shared-domain.md` lists no token interface, no journal, and a `GitApi` without clone, fetch, rebase or restore.
- **git isolation.** `git.md` does not stop the User's global or system git config (credential helper, signing key) from reaching a runner call.

## 2. Impact Analysis

- **Epic 1:** Story 1.5 builds the contracts below. Story 1.6 wires `PrepareStateUseCase` at runner start, `CommitStateUseCase` on timer `loop`, `RenewAppTokenUseCase` on timer `token`.
- **Design:** `01-project-structure/shared-domain.md`, `modules.md`, `README.md` (layout), `configuration.md`; `04-egress-api/github.md`, `git.md`; `designs/README.md` D22.
- **PRD and spine:** no change. AD-5 and AD-14 stay as written; this fills in how.
- **Business intent:** no change. The Factory still acts only as its App and keeps all state on GitHub.
- **Code:** built in Story 1.5 as if this proposal were applied.

## 3. Recommended Approach

Direct Adjustment. Add the missing rows. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `designs/README.md` — D22

OLD: `Only the token mint is a direct HTTPS call, because `gh` cannot sign the App JWT`
NEW: `Only the token mint and the App identity lookup (`GET /app`, `GET /users/<slug>[bot]`, once per runner process, for the commit author) are direct HTTPS calls, because `gh` cannot sign the App JWT`

### 4.2 `04-egress-api/github.md` — Common rules, row `Token`

OLD: `| Token | the only call outside `gh`: `POST https://api.github.com/app/installations/{id}/access_tokens` with an RS256 JWT (9 min) signed by the App key from the keychain (`RenewAppTokenUseCase`, Python standard library). `gh` cannot sign a JWT. Renewed at 55 min and once on an auth failure |`
NEW: `| Token | the only calls outside `gh`: `POST https://api.github.com/app/installations/{id}/access_tokens` with an RS256 JWT (9 min, `iat` 60 s back) signed by the App key from the keychain (`AppTokenApi`, Python standard library); once per runner process `GET /app` (JWT) for `slug` and `GET /users/<slug>[bot]` for the bot user id, the commit author. `gh` cannot sign a JWT. Renewed at 55 min and once on an auth failure. Timeout 30 s |`

### 4.3 `04-egress-api/git.md` — Auth section

OLD: `Commits made by the runner use author `<app-slug>[bot]` and the bot user's noreply email (AD-14).`
NEW:
```
Commits made by the runner use author and committer `<app-slug>[bot]` and `<bot user id>+<app-slug>[bot]@users.noreply.github.com` (AD-14), passed per call as `-c user.name` and `-c user.email`.

Every call also runs with `-c credential.helper= -c commit.gpgsign=false` and the environment `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`, so the User's credential helper, signing key and global config never reach a runner call.
```

### 4.4 `04-egress-api/git.md` — Commands, after row `Fetch`

NEW rows:
```
| Gate clone | `git clone --no-checkout <url> <gate>` | `~/.celestia/<repo>/` | `PrepareStateUseCase` | exit code | AD-4 |
| State worktree | `git worktree add <gate>/state factory/state`; else `-b factory/state <gate>/state origin/factory/state`; else first a parentless empty commit: `git mktree` (empty stdin), `git commit-tree <tree> -m "factory state"`, `git branch factory/state <commit>` | gate clone | `PrepareStateUseCase` | exit code | AD-4 |
```

### 4.5 `04-egress-api/git.md` — Commands, row `State commit`

OLD: `| State commit | `git -C <gate>/state add -A && commit && push origin factory/state` | gate `state/` | `CommitStateUseCase` | exit code | AD-4, AD-5 |`
NEW: `| State commit | `git -C <gate>/state status --porcelain=v1 -z --untracked-files=all --no-renames`; strays to `archive/rejected/`, `git checkout HEAD -- <path>` for a tracked stray; `add --all`, `commit`; `push origin HEAD:refs/heads/factory/state` when `HEAD` ≠ `origin/factory/state` | gate `state/` | `CommitStateUseCase` | exit code | AD-4, AD-5 |`

### 4.6 `04-egress-api/git.md` — Answer handling, new row after `timeout`

NEW: `| auth refused (`could not read Username`, `Authentication failed`, `error: 401` or `403`) | Token expired or refused | `CF502`; the runner renews the token once and runs the command again |`

### 4.7 `01-project-structure/modules.md` — `publishing` use cases, new row after `RenewAppTokenUseCase`

NEW: `| `PrepareStateUseCase` | runner start | Clones the repo to `gate/` when absent; checks out `factory/state` in `gate/state/` (local branch, else from `origin`, else a new parentless branch) | `PublishResponse` |`

### 4.8 `01-project-structure/shared-domain.md`

Value objects, new rows:
```
| `GitHubRepo` | `<owner>/<name>`; `slug` = `<owner>-<name>` (`<repo>`), `url` |
| `AppIdentity` | App `slug` and bot user id; commit author name and noreply email |
| `FileChange` | One changed worktree path: `tracked`, `deleted` |
```

Pure rules, new row:
```
| `runner_wrote` | changed state-worktree path, write journal → bool (`.factory/<p>`, `.factory/<p>.tmp`, `.factory/archive/<p minus suffix>/**` for a journaled `<p>`) | AD-5 |
```

Repository interfaces, new rows:
```
| `WriteJournal` | `FileWriteJournal` (`registry/write-journal.txt`) | `note(path)` before each store write, `paths()`, `clear()` after a commit. `JsonlRecordRepository` and `JsonSnapshotRepository` take it |
| `RejectedChangeRepository` | `RejectedChangeFileRepository` | `keep(path, now) -> str`: moves a stray file to `.factory/archive/rejected/<time>/<path>` |
```

API interfaces: OLD `| `KeychainApi` | `MacosKeychainApi` | `read(service, account) -> secret` |`
NEW: `| `KeychainApi` | `MacosKeychainApi` | `read(service, account) -> secret | None` (None: item missing) |`

API interfaces: OLD `| `GitApi` | `GitCliApi` | `worktree_add(path, ref)`, `worktree_remove(path)`, `commit(path, message, trailers)`, `push(path, ref)`, `status(path)`, `head(path)`, `diff(base, head)` |`
NEW: `| `GitApi` | `GitCliApi` | `is_repository(path)`, `clone(url, path, token)`, `fetch(path, token)`, `ref_sha(path, ref)`, `create_root_branch(path, branch, message, author)`, `worktree_add(path, worktree, branch, start)`, `worktree_remove(path)`, `status(path) -> list[FileChange]`, `restore(path, file)`, `commit_all(path, message, author)`, `commit(path, message, trailers)`, `push(path, branch, token)`, `rebase(path, onto)`, `head(path)`, `diff(base, head)` |`

API interfaces, new row:
```
| `AppTokenApi` | `GitHubAppTokenApi` (keychain + one HTTPS mint) | `current()` (renews at 55 min), `renew()` (writes `secrets/app-token`, mode `0600`), `identity() -> AppIdentity`. Missing keychain item: `CF604` naming it |
```

### 4.9 `01-project-structure/README.md` — layout

OLD: `├── registry/                       # runner only: sessions.json, locks/, doorbell/, runner.sock`
NEW: `├── registry/                       # runner only: sessions.json, locks/, doorbell/, runner.sock, write-journal.txt`

### 4.10 `01-project-structure/configuration.md` — fixed timings, new rows after `App token renewal`

```
| git command timeout | 120 s | `04-egress-api/git.md`; a hung call counts as `CF501` |
| GitHub call timeout | 30 s | `04-egress-api/github.md`; `gh` commands and the token mint |
```

## 5. Implementation Handoff

- **Scope:** Minor. The User or lead applies the edits above. No code change follows: Story 1.5 code already matches.
- **Success:** the design documents name every interface, file and call that Story 1.5 code uses.

## 6. Addendum after review

The code review of Story 1.5 changed the token passing, error mapping, gate setup and identity handling. These edits bring the design in line. Applied with the same permission as sections 4.1–4.10.

### 6.1 `04-egress-api/git.md` — Auth section, token line

OLD:
```
Pushes and fetches use HTTPS with the installation token, passed per call and never stored in git config:
`git -c http.https://github.com/.extraheader="AUTHORIZATION: basic <base64 x-access-token:<token>>" push …`.
```
NEW:
```
Pushes and fetches use HTTPS with the installation token, passed per call and never stored in git config or argv:
the call's environment holds `GIT_CONFIG_COUNT=1`, `GIT_CONFIG_KEY_0=http.https://github.com/.extraheader`, `GIT_CONFIG_VALUE_0=AUTHORIZATION: basic <base64 x-access-token:<token>>`.
```

### 6.2 `04-egress-api/git.md` — Auth section, isolation line

OLD:
```
Every call also runs with `-c credential.helper= -c commit.gpgsign=false` and the environment `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`, so the User's credential helper, signing key and global config never reach a runner call.
```
NEW:
```
Every call also runs with `-c credential.helper= -c commit.gpgsign=false` and the environment `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`, with every inherited `GIT_*` variable dropped, so the User's credential helper, signing key, identity and global config never reach a runner call. A `rebase` gets the same `-c user.name` and `-c user.email` as a commit.
```

### 6.3 `04-egress-api/git.md` — Commands, row `State worktree`

OLD:
```
| State worktree | `git worktree add <gate>/state factory/state`;
```
NEW:
```
| State worktree | `*.tmp` added to the gate's `info/exclude` (every start); `git worktree prune`; then `git worktree add <gate>/state factory/state`;
```

### 6.4 `04-egress-api/git.md` — Answer handling, rows `timeout` and `auth refused`

OLD:
```
| timeout | git hangs (network) | Kills the process; the caller's retry rule applies |
| auth refused (`could not read Username`, `Authentication failed`, `error: 401` or `403`) | Token expired or refused | `CF502`; the runner renews the token once and runs the command again |
```
NEW:
```
| timeout | git hangs | Kills the process. Clone, fetch, push: `CF501`, the caller's retry rule applies; a failed clone removes its folder. Local command: `CF999` naming it |
| refused (`could not read Username`, `Authentication failed`, `error: 401` or `403`, `[remote rejected]`, `Repository not found`) | Token expired, branch protected, or repo not visible to the App | `CF502`; the runner renews the token once and runs the command again |
```

### 6.5 `04-egress-api/github.md` — Common rules, row `Token`

OLD:
```
| Token | the only calls outside `gh`: `POST https://api.github.com/app/installations/{id}/access_tokens` with an RS256 JWT (9 min, `iat` 60 s back) signed by the App key from the keychain (`AppTokenApi`, Python standard library); once per runner process `GET /app` (JWT) for `slug` and `GET /users/<slug>[bot]` for the bot user id, the commit author. `gh` cannot sign a JWT. Renewed at 55 min and once on an auth failure. Timeout 30 s |
```
NEW:
```
| Token | the only calls outside `gh`: `POST https://api.github.com/app/installations/{id}/access_tokens` with an RS256 JWT (9 min, `iat` 60 s back) signed by the App key from the keychain (`AppTokenApi`, Python standard library); once per runner process `GET /app` (JWT) for `slug` and `GET /users/<slug>[bot]` for the bot user id, the commit author. `gh` cannot sign a JWT. Renewed at 55 min and once on an auth failure. Timeout 30 s. A key that is not an unencrypted RSA PEM: `CF608` naming the keychain item. A success answer without a valid `token`, `slug` or `id`: `CF502`. HTTP 429, or 403 with `retry-after` or "rate limit": `CF501`. The identity is cached in `registry/app-identity.json` and used when GitHub does not answer |
```

### 6.6 `04-egress-api/macos-host.md` — Keychain, last line

OLD:
```
A missing item refuses the start with `CF604` naming it.
```
NEW:
```
A missing item refuses the start with `CF604` naming it; so does an item that cannot be read (locked keychain, no user to answer its prompt), with the reason. A `-w` answer in hex is decoded only when it holds `-----BEGIN`.
```

### 6.7 `01-project-structure/modules.md` — `publishing` use cases, row `PrepareStateUseCase`

OLD:
```
Clones the repo to `gate/` when absent; checks out
```
NEW:
```
Clones the repo to `gate/` when absent; excludes `*.tmp`; prunes stale worktrees; checks out
```

### 6.8 `01-project-structure/shared-domain.md` — API interfaces, row `GitApi`

OLD:
```
`worktree_add(path, worktree, branch, start)`, `worktree_remove(path)`
```
NEW:
```
`worktree_prune(path)`, `exclude(path, pattern)`, `worktree_add(path, worktree, branch, start)`, `worktree_remove(path)`
```

### 6.9 `01-project-structure/shared-domain.md` — API interfaces, row `GitApi` (rebase)

OLD:
```
`rebase(path, onto)`
```
NEW:
```
`rebase(path, onto, author)`
```

### 6.10 `01-project-structure/shared-domain.md` — API interfaces, row `AppTokenApi`

OLD:
```
`identity() -> AppIdentity`. Missing keychain item: `CF604` naming it |
```
NEW:
```
`identity() -> AppIdentity` (cached in `registry/app-identity.json`, used when GitHub does not answer). Missing or unreadable keychain item: `CF604` naming it; key not an unencrypted RSA PEM: `CF608` |
```

### 6.11 `01-project-structure/shared-domain.md` — Pure rules, row `runner_wrote`

OLD:
```
`.factory/archive/<p minus suffix>/**` for a journaled `<p>`) | AD-5 |
```
NEW:
```
`.factory/archive/<p minus suffix>/<time><suffix of p>` for a journaled `<p>`; and `.factory/archive/rejected/**`) | AD-5 |
```

### 6.12 `01-project-structure/README.md` — Layout, `registry/`

OLD:
```
runner.sock, write-journal.txt
```
NEW:
```
runner.sock, write-journal.txt, app-identity.json
```

Architecture `.memlog.md`: one decision line for this addendum.
