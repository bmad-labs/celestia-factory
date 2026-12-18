# TC-1.21-04 live shape notes (properties only; no code value recorded)

Date: 2026-12-18. Host: User's Mac. Product tree: `chore/close-epic-1` @ `ccf4bed7` (1.21 product `309eb44a`).

## DQ-L1 — real Claude Code 2.1.308 code shape

Observed from the live clipboard by a property-only script while the copied code was still present; the
value was never printed, saved or copied to evidence.

- Length band: 65–512 characters (`login_code_shape` 1–512 rule accepts it).
- Whitespace: none.
- Non-ASCII: none (`ord <= 127` for every character).
- Character classes present: uppercase letters, lowercase letters, digits, underscore (`Pc`) and other
  punctuation (`Po`).
- Dashes: none.

## DQ-L2 — real Claude Code 2.1.308 child behaviour on a wrong code

Observed with a fresh scratch home under a fake `HOME` (so the macOS keychain credential was not read),
real pinned Claude Code 2.1.308, `open_browser = false`:

- `celestia login --json` started a pending login child (`state: pending`).
- `celestia login --code wrong-code-21 --json` exited `3`, code `CF612`, message:
  `Claude Code did not accept the code; check the code the page showed and run again` (the live
  `CODE_REFUSED` path, not `CODE_REFUSED_ENDED`).
- The real `claude auth login` child **stayed running** after the wrong code (pid still present).
- `registry/login.json` **stayed** pending.

This confirms the design's G9/DQ-L2 open item: Claude Code 2.1.308 does not end its login child on a
wrong code; the user can retry while the child runs.

## Browser sign-in flows observed

Claude Code 2.1.308 sign-in can take two paths: (1) the page shows a code the User copies; (2) the
browser sends the code to Claude Code itself and shows no code. `celestia login --clipboard` handles
both: it watches the clipboard for a new code-shaped value and polls `control.login status` every 5 s,
stopping with `Claude Code is logged in.` when the child completes login on its own. The live run
exited 0 with the two expected stdout sentences.

## Live harness fact

A live successful login with the real Claude Code 2.1.308 saved a credential that is visible from a
fresh `CLAUDE_CONFIG_DIR` under the real `HOME` (macOS keychain item is not isolated by
`CLAUDE_CONFIG_DIR`); under a fake `HOME` with an empty keychain folder `auth status` answered
`loggedIn: false`. The live case's initial `loggedIn: false` precondition passed before the sign-in.
