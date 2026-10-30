---
title: 'Story 1.5: GitHub App token and the factory/state branch'
type: 'feature'
created: '2026-10-31'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'a285126e9094ccdd379c42b0556d918dc8839f2e'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/git.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The runner has no GitHub identity and no home for `.factory/`. Without an App token and the `factory/state` branch, nothing the Factory writes is backed up, and any write would need the User's account.

**Approach:** Add the `publishing` use cases `RenewAppTokenUseCase`, `PrepareStateUseCase` and `CommitStateUseCase` over new domain interfaces (`AppTokenApi`, `KeychainApi`, `GitApi`, `WriteJournal`, `RejectedChangeRepository`), with real implementations that tests run only against fakes, `tmp_path` and a local git repo.

## Boundaries & Constraints

**Always:** The App key is read from keychain item `celestia.<repo>.app-key`, account `github_app_id`, and kept in memory only. Token file `secrets/app-token` mode `0600`, temp file + rename. Every git call is an argv list with `-c core.hooksPath=/dev/null -c core.fsmonitor=false`, 120 s timeout, token per call in `http.https://github.com/.extraheader`, never in git config. Commits carry no `Co-authored-by`. D18: domain stays stdlib only.

**Decisions (agent, autonomous run 2026-10-31):**
- `AppTokenApi` (`current()`, `renew()`, `identity()`) in `shared/domain/apis/`; `GitHubAppTokenApi` holds key, token and mint time. `current()` mints when no token or token age ≥ 55 min (wall clock: GitHub expiry is wall time). Reason: one owner of the token for both use cases without a use case calling another (D18 rule 2).
- RS256 by pure-Python RSA (PKCS#1 v1.5, SHA-256) in `shared/api/impl/app_jwt.py`; PEM PKCS#1 or PKCS#8; claims `iat = now − 60 s`, `exp = now + 9 min`, `iss = app id`. Reason: stdlib only (AC).
- Commit author: `GET /app` with the JWT gives `slug`; `GET /users/<slug>[bot]` gives the bot user id; name `<slug>[bot]`, email `<id>+<slug>[bot]@users.noreply.github.com`; fetched once per process. Reason: no config key holds the slug. Proposal amends D22.
- `KeychainApi.read` returns None for a missing item (`security` exit 44); the token API raises `CF604` "keychain item celestia.<repo>.app-key is missing". Hex output of `security -w` (multi-line secret) is decoded.
- Write journal: file `~/.celestia/<repo>/registry/write-journal.txt`, one `.factory/`-relative path per line, appended with `fsync` before the store writes; cleared after a commit. Both 1.4 stores take the journal. Reason: an in-memory journal dies with a crash and would reject the runner's own records.
- Rule `runner_wrote(path, journal)`: true for `.factory/<j>`, `.factory/<j>.tmp`, `.factory/archive/<j minus suffix>/**`. Line-level class rules (append-only) are not checked. Reason: the AC names the journal only.
- Stray change: existing file moved to `.factory/archive/rejected/<stamp>/<worktree path>`; a tracked path is then restored with `git checkout HEAD -- <path>` (also a deletion); one `warning` log line each.
- `factory/state` starts as a parentless branch: empty-tree root commit via `git mktree` + `git commit-tree`. Reason: holds only `.factory/`; works on any git (`worktree add --orphan` needs 2.42; no git minimum in tools).
- Gate = `git clone --no-checkout <url> gate/`; `state/` = worktree of `factory/state` (local branch, else from `origin/factory/state`, else new root commit).
- git env: `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`, `-c credential.helper= -c commit.gpgsign=false`. Reason: no User credential or signing key reaches a Factory call (AD-14).
- git errors: non-fast-forward → `CF503`; auth refused (`could not read Username`, `Authentication failed`, `error: 401`/`403`) → `CF502`, renew once and retry; timeout or other network failure → `CF501`; local failure → `CF999`. Rebase conflict → `rebase --abort`, `CF503`.
- Push when `HEAD` ≠ `refs/remotes/origin/factory/state`, so an earlier failed push is retried next loop.
- Single-thread contract of 1.4 holds: `CommitStateUseCase` runs on the thread that owns the stores.
- Use cases raise `FactoryError`, return `PublishResponse`. No controller, module file or timers: Story 1.6 wires `loop`, `token` and runner start.
- Constants `GIT_COMMAND_TIMEOUT` 120 s, `GITHUB_CALL_TIMEOUT` 30 s. `GitHubRepo(owner, name)` value object: `slug` `<owner>-<name>`, `url`.

**Never:** `gh` calls; the post-MVP bot/gate split; real keychain, HTTPS, `git push` or `~/.celestia/` in tests; edit design files (proposal instead).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Mint | key in fake keychain | JWT verifies with the public key; one POST to `/app/installations/<id>/access_tokens`; token file `0600`; no file holds the key | N/A |
| Renew at 55 min | token 55 min old | `current()` mints again; keychain read once in all | N/A |
| Key missing | keychain None | nothing minted | `CF604` naming `celestia.<repo>.app-key` |
| HTTPS fail | 401 / timeout | no token file | `CF502` / `CF501` |
| No gate | empty home | clone `--no-checkout`, root commit, worktree `gate/state` on `factory/state` | N/A |
| Remote branch | `origin/factory/state` exists | worktree from it, no new root | N/A |
| Commit | journaled appends | one commit by `<slug>[bot]`, push, journal empty | N/A |
| Stray | unjournaled new, modified and deleted file | new and modified moved to `archive/rejected/<stamp>/`; modified and deleted restored; commit holds only the archive copies and runner writes | N/A |
| Push rejected | first push non-fast-forward | fetch, rebase, push again | second reject or conflict: `CF503` |
| Token refused | push fails auth | one `renew()`, push again | `CF502` after the retry |
| Nothing new | clean, `HEAD` = remote | no commit, no push | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/utils/factory_error.py`, `utils/error_codes.py` -- `FactoryError`; `CF501`–`CF503`, `CF604`, `CF999` exist
- `runtime/celestia/shared/files/repositories/{jsonl_record,json_snapshot}_repository.py` -- add `journal` constructor param; `note()` before each write; update their tests' constructors
- `runtime/celestia/shared/files/repositories/factory_files.py` -- `ARCHIVE_STAMP_FORMAT`, `fsync_directory`, `write_all` to reuse
- `runtime/celestia/shared/domain/constants/timings.py` + `test_timings.py` -- `APP_TOKEN_RENEWAL_INTERVAL` exists; add 2 timeouts
- `runtime/celestia/shared/domain/entities/config.py` -- `FactorySettings.github_app_id`, `github_installation_id`
- `runtime/celestia/shared/domain/test_domain_imports.py` -- must stay green

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/types/{github_repo,app_identity,file_change}.py` -- value objects
- [x] `runtime/celestia/shared/domain/apis/{app_token_api,keychain_api,git_api}.py` -- Protocols
- [x] `runtime/celestia/shared/domain/repositories/{write_journal,rejected_change_repository}.py` -- Protocols
- [x] `runtime/celestia/shared/domain/rules/runner_wrote.py` -- coverage rule, table tests
- [x] `runtime/celestia/shared/domain/constants/timings.py` -- 2 timeouts
- [x] `runtime/celestia/shared/api/impl/{app_jwt,github_app_token_api,macos_keychain_api,git_cli_api}.py` -- implementations; fake `urlopen`/`run` injected; git also tested on a local repo in `tmp_path` (no push)
- [x] `runtime/celestia/shared/files/repositories/{file_write_journal,rejected_change_file_repository}.py` + store changes
- [x] `runtime/celestia/modules/publishing/` -- 3 use cases, `PublishResponse`, `usecases/__init__.py` with `USE_CASES`
- [x] `test_*.py` beside each file -- one test per matrix row
- [x] `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-state-branch-contract.md` -- proposal

**Acceptance Criteria:**
- Given each matrix row, when its test runs, then calls, files and git state match the row.
- Given every git argv the fake records, then each holds the hook and fsmonitor flags, and no argv runs `git config`.

## Implementation Notes

- `with_token(app_token, call)` in `modules/publishing/usecases/with_token.py` holds the renew-once rule for clone, fetch and push; it is not a use case and is not in `USE_CASES`. `STATE_BRANCH` and `REMOTE_STATE_BRANCH` live in `shared/domain/constants/branches.py`.
- `CommitStateUseCase` runs `status` a second time after the strays are handled: a restored deletion can leave nothing to commit, and `git commit` would fail. The journal is cleared whenever there were changes, also when no commit was needed.
- A journaled path that was deleted counts as a runner write (rollover crash window); only unjournaled deletions are restored.
- `git status` code `A?` (staged add) counts as untracked: there is no `HEAD` version to restore.
- The test RSA key is kept as its two primes in `shared/api/impl/conftest.py`; the PEM is built at test time, so no PEM key sits in the repo. `test_app_jwt.py` compares against a JWT signed by `openssl dgst -sha256 -sign` with the same key (PKCS#1 and PKCS#8).
- `MacosKeychainApi` decodes `security -w` hex output only when the decoded text holds a non-printable character (PEM newlines), so a hex-looking plain secret stays as is. Not checked against the real keychain (forbidden in this run): the User should check it once with the real App key item.
- Real git runs in `test_git_cli_api.py` against a local bare repo in `tmp_path` for clone, root branch, worktree, status, restore and commit; push and fetch are tested with a fake `run` only.
- Tests prove they can fail: removing the journal `note`, the `credential.helper=` flag, the stray `restore`, or the 55-minute check each turns a test red.
- After review: the token travels in `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_0`/`GIT_CONFIG_VALUE_0` of the call's environment, not argv; every inherited `GIT_*` variable is dropped. `rebase` takes the bot author. `[remote rejected]` and `Repository not found` give `CF502`; a local command timeout gives `CF999`. A failed clone removes its folder. `PrepareStateUseCase` runs `git worktree prune` and adds `*.tmp` to `info/exclude`. A bad key gives `CF608`; a 2xx answer without a valid field gives `CF502`; 429 or a 403 rate limit gives `CF501`. The App identity is cached in `registry/app-identity.json` and used when GitHub does not answer. Keychain failures other than a missing item give `CF604` with the reason. `runner_wrote` accepts `archive/rejected/**` and checks the archive suffix. Test fakes live in `fakes.py`.
- Smells accepted: Duplicated Code, `FakeWriteJournal` in `test_jsonl_record_repository.py`, `test_json_snapshot_repository.py` and `modules/publishing/usecases/conftest.py` (small test fakes, each local to its tests). Long Parameter List, `GitHubAppTokenApi.__init__` takes 7 arguments (built once in the composition root). Primitive Obsession, `PublishResponse.action` is a string (3 values; no enum in the design).

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|--------|---------|---------|----------|-------|
| 1 | blind | Rebase runs with no bot identity; isolated config makes git fail or guess the User | high | `rebase` passes no author config; AD-14 | patch |
| 2 | blind, edge-case | `GIT_*` variables from the runner environment reach Factory git calls | high | `os.environ` passed through | patch |
| 3 | blind, edge-case | Installation token in argv, visible in `ps` | high | `-c http...extraheader` | patch |
| 4 | blind, edge-case | `[remote rejected]` and "Repository not found" reported as CF501; local timeouts reported as CF501 | medium | Marker list and timeout mapping | patch |
| 5 | edge-case | Clone killed by timeout leaves a partial gate | medium | `is_repository` true on next start | patch |
| 6 | blind, edge-case | Deleted `gate/state/` stays registered; `worktree add` fails every start | medium | No `worktree prune` | patch |
| 7 | blind | `.tmp` crash leftovers committed by `add --all` | medium | `runner_wrote` accepts `.tmp` | patch |
| 8 | blind, edge-case | Malformed key, malformed answer, rate limit give raw errors or the wrong code | medium | Unwrapped parse and `KeyError` | patch |
| 9 | blind | Local commit needs GitHub for the identity after a restart | medium | `identity()` called before `commit_all` | patch |
| 10 | blind | Token write lacks folder fsync; existing `secrets/` mode not tightened | low | Direct calls | patch |
| 11 | edge-case | Locked keychain gives CF999; hex decode can mangle a printable secret | low | Direct mapping and guard | patch |
| 12 | edge-case | Kept strays rejected again after a failed commit (nested archives); stray vanishing mid-loop aborts it; "kept as None" log | medium | `runner_wrote` ignores `archive/rejected/` | patch |
| 13 | edge-case | Archive-folder match by stem only | low | Direct suffix check | patch |
| 14 | blind | One-process journal not documented | low | Docstring | patch |
| 15 | blind | `state` worktree name in two places | low | Direct constant | patch |
| 16 | blind | Fakes imported from `conftest.py` | low | Pytest advice; direct move | patch |
| 17 | verification-gap | Untested: first push of a new root branch, journal-before-write order, staged-add status | medium | Pre-verified mutations stay green | patch |
| 18 | verification-gap | Hex printable branch never reached | low | Grouped with 11 | patch |
| 19 | edge-case | Permanent rebase conflict gives CF503 every loop with no stop | medium | Needs an Escalation (Epic 2) | defer |
| 20 | blind | A stray file over 100 MB blocks `factory/state` | low | Needs a 100 MB file in `.factory/` | rejected |
| 21 | blind | Design edits not in the reviewed diff | false | Applied under the User's auto-apply rule, committed separately | rejected |
| 22 | edge-case | `AD` status (staged add, worktree delete) | low | Needs a staged stray that is then deleted | rejected |
| 23 | verification-gap | `O_CREAT` before `note` leaves an empty unjournaled log after a crash | low | File holds no records | rejected |

## Verification

**Commands:**
- the 4 commands of `AGENTS.md` §9 -- expected: all pass
