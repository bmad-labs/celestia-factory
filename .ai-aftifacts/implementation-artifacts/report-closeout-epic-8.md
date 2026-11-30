# Epic 8 close-out report

Date: 2026-11-30. Branch: `main`. Head before the work: `26236a2`. Commit: `f7c2da0`.

Scope: the record-only close of Epic 8. No product code, no design package, no planning artifact changed.
`AGENTS.md` stays uncommitted, as the leader left it.

## Task 1 — `sprint-status.yaml` reconciled

File: `.ai-aftifacts/implementation-artifacts/sprint-status.yaml`.

| Line | Before | After |
| --- | --- | --- |
| `32` | `last_updated: 11-10-2026 18:58` | `last_updated: 11-30-2026 15:18` |
| `135` | `epic-8: in-progress` | `epic-8: done  # every Story merged at 26236a2` |
| `136` | `8-1-…: backlog` | `8-1-…: done  # 5084dac` |
| `137` | `8-2-…: backlog` | `8-2-…: done  # f7dafd3` |
| `138` | `8-3-…: backlog` | `8-3-…: done  # 6b6cbd4` |
| `139` | `8-4-…: backlog` | `8-4-…: done  # 8d73e9f` |
| `140` | `8-5-…: backlog` | `8-5-…: done  # 2a1eac7` |
| `141` | `8-6-…: backlog` | `8-6-…: done  # 808116f` |
| `142` | `epic-8-retrospective: optional` | `epic-8-retrospective: done  # epic-8-retro-2026-11-30.md` |

Each SHA is the commit that landed that Story's record on `main` (`8d73e9f` 8.4, `5084dac` 8.1,
`f7dafd3` 8.2, `6b6cbd4` 8.3, `2a1eac7` 8.5, `808116f` 8.6). The commit sits in a YAML comment, so the
value stays exactly `done`. No other Epic's row changed.

Checks:

- `sprint_plan.py validate` answers `{"valid": true, "problems": [], "legacy_mapped": []}`.
- `sprint_status.py detect-epic --epic 8` answers `"story_count": 6`, `"pending_stories": []`,
  `"retro_status": "done"`. The machine gate that rejected the Epic now passes.

## Task 2 — deferred items registered

File: `.ai-aftifacts/implementation-artifacts/deferred-work.md`. Seven entries appended, lines `485-505`:

| Line | Source spec | Item |
| --- | --- | --- |
| `485` | `spec-8-2` | `P_DECISION` `split` requires no `pr`/`sha` |
| `488` | `spec-8-4` | `TC-8.4-02` needs a hung runner tick |
| `491` | `spec-8-4` | the `stop` e2e case fails under host load |
| `494` | `spec-8-5` | `install-check` judges the pin by `--version` only |
| `497` | `spec-8-5` | a second `start` during an install |
| `500` | `spec-8-6` | iTerm2 preferences from a custom folder |
| `503` | `spec-8-6` | no structural guard against `subprocess` in `shared/transports/` |

Each entry names its blocker and its unblock condition. `grep -c "spec-8-" deferred-work.md` is 7; before
the change it was 0.

Not registered, with the reason:

- The DM-skill row in `spec-8-2:338` and `spec-8-3:310` is closed: see task 3.
- The three missing run folders (`spec-8-2:340`, RETRO-8-08) need the guest disk. That is a User decision,
  not a deferred item.
- `spec-8-5`'s `CF999` bullet is stale: `apps/cli_app.py:341-345` now names `celestia start`, and the
  `auth` wait it also names still stands as a separate, unregistered item.
- `spec-8-6`'s installer-text bullet and `spec-8-5`'s 10 s `auth` wait are open but not named by the retro
  or this brief. They stay in their spec `## Deferred` sections.

## Task 3 — RETRO-8-02: no change needed

The sentence is already correct and already pinned. Story 8.3 fixed it.

- `skills/factory-delivery-manager/SKILL.md:326` — `CF101`: the `sha` you sent is not the current head.
- `:329` — `CF401`: the PR is at the head you named and no record covers that `pr`, `sha` and `work_unit`.
- `:337` — `CF402`: `staging` moved past the branch point.
- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1848-1855` — `_check_pr` raises
  `INPUT_INVALID` (`CF101`) when `state.head_sha != sha`.
- `:1857-1868` — `_approval` raises `GRADE_BLOCKS_MERGE` (`CF401`) when no record approves the unit.
- `:1880-1889` — `_check_harmless` raises `STALE_BASE` (`CF402`) when `staging` moved.
- `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_plan.py:75-92` pins all three
  sentences and fails when the old `CF402`-for-moved-head text returns (line `88`: `"or the head moved"`).

The Gold PR section at `SKILL.md:242` keeps `CF402` for a moved head. That one is right: the Story path
answers `STALE_BASE` for a head that moved after the `done` commit (`execute_request_usecase.py:1055-1060`,
`_merge_story_refused` at `:1451-1456`). It is a different path from the Plan PR, and the test guards only
the Plan PR section.

## Gates

No test or skill text changed, so the four gates were not rerun. Last measured on `main` at `26236a2`, in
`.ai-aftifacts/implementation-artifacts/epic-8-retro-2026-11-30.md`:

| Gate | Result |
| --- | --- |
| `ruff format --check` | 1136 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5,985 passed, exit 0 |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

One `pytest` run at that head answered `1 failed, 5,984 passed`; the failure is the load-dependent `stop`
e2e case now registered at `deferred-work.md:491`. It passed alone and on the rerun
(`report-verify-po-step6-r3.md:25`).

## Commit

`f7c2da0 docs(epic-8): reconcile the sprint record and register the deferred items` — two files:
`sprint-status.yaml` and `deferred-work.md`. `AGENTS.md` was not staged.

## Left open

- The seven registered deferrals, each with its blocker and unblock condition.
- The condition gaps RETRO-8-07 names, the three absent run folders (RETRO-8-08), and the other RETRO-8
  action items. This close writes none of them.
- `sprint-status.yaml` carries no Epic 8 `action_items:` rows; the retro proposed ten and applied none.
- This report is not committed.
