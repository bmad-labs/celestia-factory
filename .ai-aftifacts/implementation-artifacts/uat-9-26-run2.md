# UAT TC-9.26-01, attempt 2 — NOT RUN

Case: `tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md`.
Run folder: `tests/uat/run/2026-12-09-01/` (host copy: the main checkout's
`tests/uat/run/2026-12-09-01/`).
Source tree: worktree `celestia-merge-9-26`, branch `feat/epic-9-reliability`, head `df05a1ca`.
VM: `factory-lab` (guest `192.168.64.50`).
Date of run: 2026-12-08 17:33–17:41 UTC (2026-12-09 00:33–00:41 +07).

## Result per scenario

| Scenario | Result |
| --- | --- |
| 1. Setup branch with its Story spec is refused at push | NOT RUN |
| 1 step 2. Dev drops the spec commit and pushes again | NOT RUN |
| 2. Merged Setup PR with its spec still syncs | NOT RUN |
| 3. Product-file conflict asks once | NOT RUN |

No scenario started. The court refused every claim, so no Setup Story reached a Dev, and
`$SETUP1`/`$SETUP2` never existed. The refusal is the Factory's plan guard, measured before any
claim. The phase gate in the run order says: record the meter and the budget, stop, report NOT RUN.

## Observed evidence

Court start and court state, read in the GUI session after the fixture reset:

```
Running. 5 working.
Budget used today: 19 %. Guard on: claims stopped. No health problem.
No question for you.
```

`evidence/01-status.txt`, `evidence/01-auth.txt` (`Claude Code is logged in (claude.ai).`).

`evidence/02-budget.json` at `2026-12-08T17:34:34Z`:

```json
{"guard": "claims-stopped", "guard_reason": "plan",
 "spent_usd": 19.3896, "budget_usd": 100.0,
 "seven_day": {"used_pct": 91.0, "resets_at": "2026-12-09T11:00:00Z"}}
```

`evidence/03-meter.json` (`c0d9aa5e-0884-4ec8-a73c-00f84dc25229.json`, written
`2026-12-08T17:34:53Z`) holds the same `seven_day.used_pct: 91.0` and `resets_at: 1796814000`
(`2026-12-09T11:00:00Z`). The reading is current, not stale: `METER_READING_MAX_AGE` is five
minutes.

`evidence/04-guard.txt`:

```
Tue Dec  8 17:35:21 UTC 2026
guard=claims-stopped reason=plan seven_day=91.0 resets_at=2026-12-09T11:00:00Z
```

The rule is `claim_refusal` in `shared/domain/rules/budget_guard.py:29`: `_window_share(budget.seven_day)
>= CLAIM_STOP_SHARE` (`0.90`) returns `CF409`. 91 % is over 90 %.

`evidence/06-escalation-171.json`: at `2026-12-08T17:34:42.431Z` the delivery manager opened issue
171, "The Factory hit today's budget guard. Raise the daily budget, or wait until tomorrow?". This is
the court's own reaction to the guard, not a case observation.

`evidence/05-stop.txt` ends `Stopped. No Agent runs.`; `evidence/07-status-after-stop.txt` is
`Stopped. No Agent runs.`

## Why this is not the User's budget lift

The User lifted the daily-budget block: `factory.toml` holds `budget_usd_per_day = 100.0` and
`spent_usd` is `19.3896` (19 %). That guard is off. The guard that is on is the seven-day Claude plan
window at 91 %, `guard_reason: plan`. No repository value changes it; only the plan's own reset at
`2026-12-09T11:00Z` clears it. The reset is about 17.4 hours after this measurement.

## Harness deviations and notes

1. The case code block defaults `RUN_DIR` to `2026-12-08-04` (`TC-…:66`) while the run order fixes
   `2026-12-09-01`. `RUN_DIR` was exported, so the correct folder was used. The default is stale; the
   case was not edited.
2. `rsync --delete` reported `tests/uat/story-3-7: not empty, cannot delete` (guest-only
   `__pycache__`). Pre-existing, outside this case, untouched.
3. The guest clock reads `2026-12-08T17:35Z`; the User's date is 2026-12-09 in +07. Both name the same
   instant, and the plan reset in `budget.json` is absolute (`2026-12-09T11:00:00Z`).
4. `celestia stop` took 189 s: three Agents were still saving until the 180 s final-save timeout, then
   ended. That is the documented behaviour, not a defect.

## Cleanup

- Court stopped: `celestia stop` -> `Stopped. No Agent runs.`
- `/tmp/gh-cred.sh` and `/tmp/celestia-factory-0.1.0.tgz` deleted in the guest.
- No `main`/`staging` reset, no branch delete, no issue close: the scenarios that write them never ran.
  Issue 171 stays open; the next fixture reset closes open issues.
- Run folder copied to the host before `tart-box stop`.
- VM stopped: `tart-box status` -> `factory-lab is off`.
