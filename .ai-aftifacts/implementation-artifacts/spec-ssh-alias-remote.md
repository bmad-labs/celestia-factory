---
title: 'Accept an origin remote that uses an SSH host alias of github.com'
type: 'bugfix'
created: '2026-12-18'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A User with two GitHub accounts uses an SSH host alias in `~/.ssh/config` (`Host work.github.com`, `HostName github.com`), so `origin` reads `git@work.github.com:acme/shop.git`. `celestia` refuses it ("its origin remote must be a github.com repo") and the installer writes no CLI shim, although the remote is a github.com repo.

**Approach:** Where the `origin` URL is read (`GitCliApi.remote_url`, installer `originUrl`), resolve an SSH remote's host with `ssh -G <host>`; when its `hostname` is `github.com`, return the URL with the host written as `github.com`. `GitHubRepo.from_remote_url` and `repoSlug` stay unchanged and keep refusing every non-GitHub remote.

</frozen-after-approval>

## Implementation Notes

- Only scp-like (`user@host:path`) and `ssh://user@host/path` remotes are resolved; an HTTPS remote or a host already `github.com` needs no `ssh` call.
- A failed or timed-out `ssh -G` keeps the URL as read, so the old refusal stays the answer.
- `ssh -G` reads the config only; it does not connect.
- `HostName ssh.github.com` (GitHub's port-443 endpoint) counts as github.com too.
- `ssh -G` gets its own 10 s timeout (`SSH_CONFIG_TIMEOUT`, installer `SSH_CONFIG_TIMEOUT_MS`): a `Match exec` line in `~/.ssh/config` runs a command, and every CLI call reads `origin`.
- Files: `runtime/celestia/shared/api/impl/git_cli_api.py`, `shared/domain/apis/git_api.py`, `shared/domain/constants/timings.py`, `installer/install.mjs`, their tests, `docs/setup-guide.md`.

## Review Triage Log

- Installer test ran the real `ssh` — medium, patched: `sshHostName(host, run)` takes a fake; null and error paths tested.
- `HostName ssh.github.com` refused — medium, patched: both sides accept it.
- Remote with no `user@` part — low, rejected: `GitHubRepo` and `repoSlug` accept only `git@`, so supporting it widens both parsers for a rare setup.
- 120 s timeout on `ssh -G`, sides differ — medium, patched: one 10 s value on both sides.
- Design package lacks the `ssh -G` call — medium, deferred (correct-course).
- `remote_url` returns a rewritten URL; docstring over 110 chars — low, patched: docstring split and states the rewrite. Rename rejected: both callers only parse or None-check it.
- Guide grep matches `canonicalizehostname` — low, patched: `grep '^hostname '`.
- Spec has no ACs or UAT — oneshot route has no AC section by design; UAT deferred with reason.
- Deferred entry names a private repo — medium, patched: placeholder names. `source_spec: none` is the split format the workflow prescribes — false.
- Parser copied in Python and JS — low, rejected: the installer is Node and the runtime Python, the same as the existing `REMOTE_URL` pair; JS now tests the same fail cases.
