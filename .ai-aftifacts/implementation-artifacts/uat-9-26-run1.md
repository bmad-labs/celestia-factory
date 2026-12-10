# UAT 9.26 run 1 — TC-9.26-01: A Setup PR carries product files only

**Result**: NOT RUN. The court started, but the Factory's plan guard is on (`claims-stopped`, reason `plan`):
the Claude seven-day window read **90.0 %** at `2026-12-08T17:15:28Z` and resets `2026-12-09T11:00Z`. The Factory
refuses every new work claim at that share (`CLAIM_STOP_SHARE = 0.90`,
`runtime/celestia/shared/domain/constants/limits.py:4`), so no Lab could claim a Setup Story and no scenario
could start.

- Case: `tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md`
- Host commit under test: `d57c3452` (`docs(9-26): record the singular refusal text`), synced into the guest.
- Run folder: `tests/uat/run/2026-12-08-04/`
- Court: `factory-lab`, scratch repo `bmad-labs/celestia-factory-test`; started 17:13Z, stopped 17:20Z.

## Preconditions

| Check | Result |
| --- | --- |
| VM up, run folder correct | yes (`tart-box status`, `$RUN_DIR`) |
| Deployed runtime holds `merge_keeping_ours` (1), `_has_ours` (2), `setup_pr_offenders` (2), "without rewriting history" (1), "stay on disk and uncommitted" (1), Dev skill `kind: setup` (6) | pass — `evidence/07-precheck.txt` |
| Court from the journey reset, running | pass: 5 sessions at start, `Running. 5 working.` — `evidence/04-sessions.json`, `log-reset.txt` |
| Court can claim new work | **fail**: `Guard on: claims stopped` — `evidence/01-status-auth.txt`, `evidence/02-budget.json` |
| Plan PR merged, two Setup Stories at `ready-for-dev` | never reached |

Quoted, `evidence/02-budget.json`:

```json
"guard": "claims-stopped",
"guard_reason": "plan",
"seven_day": { "used_pct": 90.0, "resets_at": "2026-12-09T11:00:00Z" }
```

Quoted, `evidence/01-status-auth.txt`:

```
Running. 1 working, 4 idle.
Budget used today: 16 %. Guard on: claims stopped. No health problem.
1 question for you.
```

The court raised Escalation issue #168 asking the User to "Raise the budget / plan limit ... or wait" and
defaults to waiting. That is a User decision about the real Claude plan, outside this case's approved writes;
it was not answered.

## Scenarios

| Scenario | Result | Why |
| --- | --- | --- |
| 1 — setup branch that commits its Story spec is refused at push | NOT RUN | No Dev claimed `$SETUP1`; the court's claim guard is on. |
| 1 step 2 — Dev drops the spec and pushes again | NOT RUN | Depends on scenario 1. |
| 2 — merged Setup PR that carried its spec still syncs | NOT RUN | No `$SETUP2` Setup PR could be built or assigned. |
| 3 — product-file conflict still asks once | NOT RUN | The case sequences it after 1 and 2; the court was stopped once the guard was established. |

No pane was typed into, no product code and no test case were edited.

## Harness deviation

1. The instructed `/tmp/gh-cred.sh` printed only `password=`; `git fetch` then failed
   `fatal: could not read Username for 'https://github.com'` and the first `fixture/setup.sh` run aborted
   before it changed the tree. The helper was rewritten to print `username=x-access-token` and the password,
   and the fixture ran to `== journey setup done ==`. The second run is `log-reset.txt`.
2. No `$SETUP1`/`$SETUP2`, branch or scenario evidence exists, so cleanup skipped the `main`/`staging`
   restore-from-`s3-*-before` step; the fixture left remote `main` = `staging` = `2cedc394` (the reset's own
   commit, `evidence/06-remote-shas.txt`). No `uat-9-26` branch was created.

## State left

- Court stopped: `Stopped. No Agent runs.` (`evidence/08-stop.txt`).
- Auth before stop: `Claude Code is logged in (claude.ai).` (`evidence/01-status-auth.txt`).
- `/tmp/gh-cred.sh` and `/tmp/celestia-factory-0.1.0.tgz` deleted in the guest.
- `tests/uat/run/2026-12-08-04/` copied to the host before shutdown.
- `tart-box status`: `tart-box: factory-lab is off`.

## Evidence

`log-reset.txt`, `log-watch1.txt`, and `evidence/`: status and auth, budget.json, latest meter reading,
sessions, Escalation #168 body, remote SHAs, precondition greps, stop output.
