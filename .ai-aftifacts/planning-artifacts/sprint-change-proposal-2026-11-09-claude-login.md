---
title: 'Claude Code login protocol for start and for a separate environment'
status: proposed
created: '2026-11-09'
tier: 'PRD + architecture'
owner_stories: ['1.19']
---

# Sprint Change Proposal — Claude Code login protocol

## 1. Issue summary

`celestia start` launches sessions without checking whether Claude Code is authenticated in the
Factory's config folder. When it is not, the runner starts tmux windows whose `claude` process fails on
its first turn. The failure appears deep in a session, with a provider error, not at start.

The User now signs in with a Claude subscription instead of a proxy key. The guest VM has no Claude
login (`claude auth status` → `"loggedIn": false`), and its browser is not visible from the host.

Evidence, 2026-11-09, `factory-lab`:

- `claude auth status` → `{"loggedIn": false, "authMethod": "none", "configDirectory": "/Users/admin/.claude"}`
- `claude auth login` prints
  `Opening browser to sign in… If the browser didn't open, visit: https://claude.com/cai/oauth/authorize?…`
  and then `Paste code here if prompted >`
- the redirect target is `https://platform.claude.com/oauth/code/callback`, not a localhost port.

The last line matters: a **URL plus a pasted code** crosses a VM or container boundary with no port
forwarding. The protocol can therefore be one flow for the same machine and for a separate one.

## 2. Impact analysis

- **PRD.** New FR-39, "Claude Code login is a step of start". One glossary term, "Login Session". One
  NFR-2 sentence: the Factory never stores or logs the login URL, the code or the token; Claude Code
  owns the credential in its keychain.
- **Epics.** One new Story, **1.19**, under Epic 1 (start and control). No existing Story or AC changes.
  The Story is small and blocked by nothing.
- **Architecture.** New **AD-25**: detect, relay, wait, verify. `celestia start` refuses with `CF612`
  `LOGIN_REQUIRED` and names the URL and the next command; the runner owns the login process; the state
  lives in `registry/login.json`; no Agent may call the two new methods.
- **Design package.** `control.auth` (read) and `control.login` (start, paste code, cancel) in
  `_api.json`; `CF612` in `error-codes.md`; an `auth` row set in `modules.md`; `login_state` in
  `shared-domain.md`; `login_timeout_min` in `configuration.md`; the `registry/` file list.
- **Code.** A Claude auth adapter (`claude auth status --json`, and a PTY-run `claude auth login` whose
  first URL line is parsed), a login coordinator that keeps the process and feeds the code, the two
  socket methods, `celestia login` and `celestia auth`, and the start gate. No token handling: the
  Factory only moves text.
- **Environment.** Works the same on one machine and across a boundary. Same machine: `celestia login`
  also runs `open <url>`. Separate machine: `celestia login` prints the URL; the User opens it on the
  host; the User pastes the code into `celestia login --code <code>` in the Factory environment. The
  host wrapper for a VM (`tart-box ssh`) or a container (`docker exec`) runs that command.
- **Security.** The URL holds `state` and `code_challenge`; it goes to the caller on the socket and to
  `registry/login.json`, which is deny-read to sessions. It never enters `.factory/`, a log line,
  evidence or a record. The code is single-use and is not echoed.

## 3. Recommended approach

**Direct adjustment.** Add Story 1.19 and AD-25, then build the flow as one small Story.

Why this shape:

- `claude auth login` already offers the paste-code path, so no tunnel, no proxy and no host-side
  browser service is needed. One URL out, one code in.
- Detection is cheap and deterministic (`claude auth status --json`, no tokens spent), so it belongs at
  `start` and again before each launch, not in a hook.
- The runner already owns process spawn, the registry and the socket; a login process is another
  supervised process, not a new subsystem.
- No credential ever enters a Factory file, which keeps NFR-2 and AD-10 intact.

Effort: about one day. Risk: low to medium, in three places — PTY output parsing of the URL line, the
login process timing out with the URL already shown, and a second `start` while a login is pending.

## 4. Detailed change proposals

### 4.1 PRD — new FR-39

Section: §4.1 Start and control the Factory, after FR-2.

```
#### FR-39: Claude Code login is a step of start

The Factory can check whether Claude Code is logged in, and it can run the login itself.
- `celestia start` checks `claude auth status` before it launches any session. When Claude Code is not
  logged in, it starts no session, answers `CF612`, and names the URL and the next command.
- The runner runs `claude auth login` in the Factory config folder and keeps the process alive. It reads
  the authorize URL from the process output and answers it to the caller; it never copies the URL, the
  code or the token into a record, a log line or a file under `.factory/`.
- The User opens the URL and signs in. The User pastes the code the page shows back through
  `celestia login --code <code>`; the runner writes it to the waiting process and checks
  `claude auth status` again. Only then does `start` continue.
- The same flow serves one machine and a separate environment. On one machine the URL opens in the
  User's browser; on a VM or container the User opens it on the host and pastes the code through the
  wrapper that reaches the Factory. No port is forwarded.
- A login that is not finished within the timeout is cancelled, its process is stopped and its state is
  cleared. A second `start` while a login is pending names the pending URL and changes nothing.
```

Glossary: **Login Session** — one pending `claude auth login` run: its URL, its start time and its
deadline.

NFR-2, one sentence: "The login URL, the login code and every token are secrets: the Factory answers
them to the User's own caller, writes them only to `registry/login.json`, and never logs them."

### 4.2 Epics — new Story 1.19

Section: Epic 1, after Story 1.18.

```
### Story 1.19: Log in to Claude Code before the Factory starts

As the User,
I want the Factory to tell me when Claude Code is not logged in, and to hand me the login link,
So that start fails with one clear step instead of a dead session, on my Mac or in a VM.

**Acceptance Criteria:**

**Given** `celestia start` and Claude Code is not logged in
**Then** no session is launched, the answer is `CF612`, and the message names the authorize URL and
`celestia login --code <code>`

**Given** a pending login
**Then** `celestia login` prints the URL and `celestia login --code <code>` feeds the code to the waiting
process, checks `claude auth status`, and clears the pending state when it answers logged in

**Given** a VM or container
**Then** the URL travels to the host and the code travels back through `celestia login --code`; no port
is forwarded and no token crosses the boundary

**Given** a login that is not finished within the timeout, or `celestia login --cancel`
**Then** the process is stopped, the state is cleared, and `start` still answers `CF612`

**Given** any Factory record, log or `.factory/` file
**Then** it holds no URL, code or token, and `registry/login.json` is denied to every session
```

### 4.3 Architecture — AD-25

```
### AD-25 — Login is detected, relayed and verified by the runner [ADOPTED]

- **Binds:** FR-1, FR-39, NFR-2, NFR-4
- **Prevents:** a start that dies in a session; a browser that cannot be reached from a VM or container;
  a token in a Factory record; two logins at once; a login left running after the User gives up.
- **Rule:**
  - Detection: `claude auth status --json` in the Factory config folder, at `start` and before every
    launch. `loggedIn: false` refuses with `CF612` and names the URL when one exists.
  - The runner starts `claude auth login` as a supervised child with that config folder and a PTY. It
    parses the first `https://claude.com/cai/oauth/authorize…` line from the output, writes
    `registry/login.json` (`url`, `started_at`, `deadline`, `state: pending`) and answers the caller.
  - The User's shell calls `control.login` (`start`, `code`, `status`, `cancel`). Only the User's own
    process tree may call it: no Agent, no Role. The code is written to the child's stdin and never
    echoed.
  - Verification: `claude auth status --json` again. On success the state clears and `start` continues;
    on failure the message names what the page said.
  - Timeout `login_timeout_min` (default 10): the child is stopped and the state is cleared. `start`
    while a login is pending answers the same `CF612` with the pending URL and starts nothing.
  - The credential stays Claude Code's: the Factory never reads or copies it.
```

### 4.4 Design package

| File | Change |
| --- | --- |
| `03-ingress-api/_api.json` | `control.auth` (read `{logged_in, method}`) and `control.login` (`{action: start\|code\|status\|cancel, code?}` → `{state, url?}`), callers: the User only |
| `01-project-structure/modules.md` | new `auth` row set: `AuthController` → `LoginCoordinator`; writes `registry/login.json`; spawned child |
| `01-project-structure/shared-domain.md` | rule `login_state` (pending, expired, verified) and the `LoginSession` entity |
| `01-project-structure/error-codes.md` | new `CF612 LOGIN_REQUIRED` |
| `01-project-structure/configuration.md` | `login_timeout_min = 10` |
| `01-project-structure/README.md` | `registry/login.json` in the file list |
| `01-project-structure/README.md` | CLI: `celestia auth`, `celestia login [--code] [--cancel]` |

### 4.5 Code and tests

- New adapter `shared/api/impl/claude_auth_api.py`: `status()` → `(logged_in, method)`; `start_login()` →
  `(process, url)`; `submit_code(process, code)`; `stop(process)`.
- New `modules/auth/usecases/login_coordinator.py`: state machine, deadline, one pending login, no URL
  in logs, `registry/login.json` snapshot with `runner` as writer (AD-11).
- `control.auth` and `control.login` in `auth_controller.py`, registered in `runner_app.py`; the User
  binding comes from `bind_caller` (an Agent caller is refused `CF201`).
- `celestia start` gate: `CF612` before any tmux window; `celestia login` prints the URL and runs
  `open <url>` only when the factory is local (a config flag `open_browser = true|false`).
- Tests: rule table for the state machine; coordinator tests with a fake adapter (URL parsed, code fed,
  timeout stops the child, second start changes nothing); socket tests (User allowed, Agent refused);
  start tests (`CF612`, no launch call); CLI tests (`--code`, `--cancel`); a log test that no URL, code
  or token appears in any record or log line.
- UAT: `TC-1.19-01` start refuses with `CF612` and no session; `TC-1.19-02` login with a code verifies
  and start proceeds; `TC-1.19-03` guest flow: URL read in the guest, opened on the host, code pasted
  back, `auth status` true, no port forwarded; `TC-1.19-04` timeout and `--cancel` clear the state.

## 5. Implementation handoff

**Scope: Moderate.** PRD, epics, architecture and design change, plus about one Story of code. Approval
of this proposal is needed before any edit; then the PO adds Story 1.19 to Epic 1 and the Story is
built with the normal loop.

**Success criteria**

1. `celestia start` with no login answers `CF612`, prints the URL, and starts no tmux window.
2. `celestia login --code <code>` turns `auth status` into `loggedIn: true` and the same `start`
   continues.
3. On `factory-lab`, the URL is read from the guest and opened on the host; the code is pasted back; no
   port is forwarded.
4. `grep -rn "https://claude.com/cai/oauth" .factory/` and every log find nothing.
5. `celestia login --cancel` and the timeout leave no child process and no pending state.

## 6. Not in this proposal

- Storing a refresh token or a long-lived token in the Factory: Claude Code owns the credential.
- A host-side browser service or a tunnel: the paste-code flow removes the need.
- The post-MVP VM or Linux container install (AD-15). This Story makes the flow work across a boundary;
  it does not build the boundary.
- Multiple users or accounts: one User, one login.
