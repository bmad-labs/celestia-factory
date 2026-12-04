# Current situation — Epic 9 (build leader)

Updated: 2026-12-04, at Epic 9 activation.

## State

| Item | Value |
| --- | --- |
| Branch | `feat/9-11-user-words` at `7d641b1`; `main` at `57dd975` |
| Dirty tree | two submodule pointers under `tests/uat/run/2026-11-10-01/` (`product`, `product19`); pre-existing, untouched |
| Epic | Epic 9 "The court runs without a babysitter" — `epics.md:2211`, fourteen Stories (`9.1`…`9.14`) |
| Contract | `.ai-aftifacts/specs/spec-factory-reliability/` — `SPEC.md`, `issue-map.md`, `reliability-decisions.md`, `stories.yaml` |
| Agent config | `.leader.json`, preset `deepseek-balanced`, harness `opencode` (Phase split) |
| Autonomy | **Granted 2026-12-04**: auto commit and merge a verified Story branch without a per-commit prompt. A push of the Factory repo, a history rewrite, and a scope change still need the User's word |
| UAT level | **UAT per Story** on `factory-lab`, after the four gates. One folder per run under `tests/uat/run/<date>-<nn>/` |
| Docs | Contract stays in the reliability spec folder; Story records at `spec-9-<x>-<slug>.md`; cases at `tests/uat/testcases/TC-9.<x>-<nn>-<slug>.md` |
| Next | Story 9.11 in review on `feat/9-11-user-words`, then 9.12, 9.4, 9.13, 9.1, 9.5, 9.14, 9.6-9.9, 9.10 |
| Design clauses | 1-16 applied in `sprint-change-proposal-2026-12-04-epic-9-contracts.md`; the merged `main` carries 1-8, the 9.11 branch carries 11-16 |
| Stories done | 9.2 (`e06c17f`) and 9.3 (`af6366e`): 9.3's UAT is live PASS `2026-12-05-01` after a FAIL `2026-12-04-01`; the `story-end` fix is `8316d74` |
| Epic plan | `epic-9-context.md` approved; order stands |

## Build order — approved

`9.2`, `9.3`, `9.11`, `9.12`, `9.4`, `9.13`, `9.1`, `9.5`, `9.14`, `9.6`, `9.7`, `9.8`, `9.9`, `9.10`.
Source: `sprint-change-proposal-2026-12-04-journey-findings.md` §3; `9.10` placed after `9.9` by the leader.

## Decisions already settled — do not reopen

- A shutdown notice is scoped to its session and its start time (RD-4).
- A first-seen old meter reading counts $0 today (RD-3); liveness keys are `busy_no_progress_min=5`,
  `build_pr_wait_min=15`, `metric_reading_stale_min=5` (RD-1).
- An ended session keeps its pane with one end line; a destroyed Lab closes its panes (RD-5).
- A stuck draft is cleared by `celestia hold <agent> --clear-draft` (RD-2).
- The split question goes in a draft Plan PR assigned to the User (RD-6).
- The board owner is a `board_owner` setting (RD-7); a planned dependency is listed in
  `factory-plan.yaml` (RD-8); one Lab per work unit (RD-9).
- `D16` is out of scope: the positional blueprint path stays.
- The design package already carries the Epic 9 contract changes from `003bdec`: `inbox.item.session_id`
  and `.text`, `lab.created` pronouns, `term-set.schema.json` pronouns, `factory-plan.schema.json`
  dependencies, `status-line.md`, `tmux.md`, `hooks.md`, `agent-commands.md`, `configuration.md`,
  `error-codes.md` (`CF208`), and AD-1/AD-3/AD-6/AD-7/AD-14. A Story that needs another design change
  stops and goes through `bmad-correct-course`.

## Environment

- Host: macOS, repo at `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory`.
- Node on the host is v24.16.0; the installer gate still runs.
- Test VM `factory-lab` is off. `tart-box status`: relay on `127.0.0.1:8011`, guest bridge off,
  `tart list` says `stopped`. Start headless with `tart-box start`, with a window by `tart-box gui`,
  stop with `tart-box stop`.
- `cua-vm` tools are enabled for this session; a call while the VM is off answers
  `guest is not reachable`. Desktop facts need `tart-box gui`.
- Guest Claude auth is **unverified this session**. Run `2026-11-30-01` worked on the restored
  subscription; an SSH `claude auth status` answers `loggedIn: false` by design. Verify with a court
  before the first live case, and report an auth fault as `NOT RUN`, never as a Story result.
- Runtime deploys copy `celestia/` and `VERSION` only, with `--exclude __pycache__ --exclude '*.pyc'`;
  never copy `runtime/config/`.
- `tests/uat/run/` exists only in the guest. Copy a run folder to the host before any host→guest
  sync with `--delete`, and exclude `tests/uat/run/` from that sync.
- Never leave the VM or a runner running when a report ends.

## Gates

```sh
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

## Carried risks from Epic 8

- A triage row names the defect, the source line and the test that must fail — never the edit.
- Every fix dispatched outside a Story round keeps that Story's lens set.
- A UAT case reads the surface it names; the product's own report is not the observation.
- Twenty-two action items from RETRO-4/7/8 stay open; two are Epic 9 adjacent: the `install-check`
  auth depth (`spec-8-5`, closed by Story 9.6's scope only partly) and `ExecuteRequestUseCase` size
  (`spec-5-7`/RETRO-8-10), which Stories 9.3, 9.4 and 9.5 touch.

## Shared resources and owners

| Resource | Owner |
| --- | --- |
| The repo working tree | the leader; one builder at a time |
| `factory-lab` VM | the leader; one UAT runner at a time |
| `tests/uat/run/<date>-<nn>/` | the run that creates it; never reused |
| `.ai-aftifacts/implementation-artifacts/` | the role that names its file in its brief |
