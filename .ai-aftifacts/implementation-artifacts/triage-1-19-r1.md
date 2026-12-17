# Story 1.19 round 1: leader triage

Base: `9e8f2e7b` (Story code `961b4477`, `07c2b3c5`; later change `81167617`). Reports:
`review-1-19-blind-hunter-r1.md`, `review-1-19-edge-cases-hunter-r1.md`,
`review-1-19-verification-gap-finder-r1.md` (same folder).
Each non-doc fix needs a test that fails first on `9e8f2e7b`, or a mutant that the new test kills.
Story 1.21 (`celestia login --clipboard`, decisions 10–11) builds on this code: keep `control.login` actions and error codes unchanged.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| B1 | BH1 (high) | The `CF612` message carries the authorize URL (`login_coordinator.py:95-98`). A refused launch writes it to the runner log, `requests.jsonl` and the Agent's inbox (`execute_request_usecase.py:322-324`, `:2352`; `reconcile_runs_usecase.py:123`; `set_run_state_usecase.py:213`; `start_factory_usecase.py:494-496`). AC 5 (`epics.md:833-835`) fails; its test is a false pass. | The URL reaches only an answer to a caller bound as the User (`control.start`, `control.login`, `control.auth` CLI answers). Every other path — records, logs, inbox rings, health text — gets a message with no URL that says to run `celestia login`. Test: drive a refused launch through the request path and assert no `oauth/authorize` string in any record, log or inbox line. It must fail on the base. Neighbour test: `celestia start` still names the URL to the User (AC 1). |
| B2 | BH3, EC1 (high) | No timer enforces the deadline; the child and `login.json` live until a later call (`login_coordinator.py:~166`). AC 4 (`epics.md:830-832`) fails; the unit test (`test_login_coordinator.py:203`) and `TC-1.19-04` pass only because the call itself cleans up. | Enforce the deadline from a runner timer (the existing tick in `shared/transports/timers/`): when `login_timeout_min` passes, stop the child and clear the state with no call. Test with a fake clock and no call. Also handle EC6/BH9 here if cheap: on runner start, a `login.json` from a dead runner is cleared and its child stopped. |
| B3 | BH2, EC3 (medium) | A refused code, or a child that ended, leaves a dead login as `pending`; `start` and `login` keep handing out a dead URL. Test `:156` asserts this wrong state. | When the child has ended without a login, clear the state, so the next `celestia login` or `start` begins a fresh login with a new URL. Fix the test at `:156`. Story 1.21 relies on this: after `CF612` for a code, the helper stops, and a new run must get a live login. |
| B4 | BH4 (medium) | A refused code never says what the child said. AD-25: "on failure the message names what the page said" (`ARCHITECTURE-SPINE.md:606`). | Put the child's last output line in the refusal, with any URL or code removed. Test. |
| B5 | VG1 (medium) | A no-op `RequireLoginHandler` at `runner_app.py:1047` leaves all 356 tests green (mutant M8). | Add a wiring test at the composition root that fails when the start gate does not refuse a logged-out start. It must kill M8. |
| B6 | EC2 (medium) | A URL split over two PTY reads is cut short (proved). | Read until the URL is complete (whitespace or end of line after it). Test with a split read. |
| B7 | EC4 (medium) | A slow runner answer reads as "the runner is not running" (proved). | Tell a timeout apart from a missing socket in the CLI message. Test. |
| B8 | EC5 (low) | The code line ends with LF; a raw-mode TUI submits on CR. Not measured on 2.1.308. | Send CR (`\r`): a cooked-mode PTY maps CR to LF (`ICRNL`), so CR works in both modes. Test the bytes written. The live run with the User confirms it. |
| B9 | BH6, EC11 (low) | The `login.json` deny is a `Read` rule only; a Bash `cat` of the file may pass. AC 5 says the file "is denied to every session". | Check whether the guard (`modules/guarding`, Story 9.14) refuses a Bash read of `registry/login.json`. If it does not, add the path to the guard's read denial and test it. If it does, add the test only. |
| B10 | EC7, EC8, EC9 (low) | `--cancel` fails while `factory.toml` is broken; a second `--code` after success says "No login waits"; `--cancel` with nothing pending says "The login was cancelled." | Fix the three answers so each says what is true. Tests. |

## Not fixed, with the reason

- BH5 (medium, "the User" is any process outside a registered session chain; an Agent can detach a process and pass as the User): a property of AD-2 "binding by process tree" (`ARCHITECTURE-SPINE.md:146`), not of 1.19. Changing it is an architecture-tier change. Deferred to `deferred-work.md` with blocker: AD-2 change needs the User's approval; unblock: a correct-course proposal for caller binding (the sandbox profiles are `[POST-MVP]`).
- BH10 (low, the code and URL travel in argv, visible to `ps`): `celestia login --code <code>` is the canon CLI form (`designs/README.md:155`). The 1.21 clipboard path never puts the code in argv. Deferred with blocker: a CLI contract change; unblock: a correct-course clause for reading `--code` from stdin.
- BH7 (low, PTY never read after the URL), BH8 (low, answer margin), EC10 (low, one worker thread held 20 s): builder, read each; fix inside B2/B3 when it falls out of the change, else record it as deferred with a blocker.
- VG2 (low, UAT evidence stores the real URL; run `2026-11-10-01` committed it) and VG3 (low, `TC-1.19-03` uses the demo home and machine paths): the verifier owns UAT cases and evidence; it redacts the committed run in a new commit (no history rewrite: the login expired, and the URL holds no verifier).

## After the fixes

Gates: the four `AGENTS.md` commands, with counts. A new review round follows (product code changes in B1–B7), with three fresh reviewers.
