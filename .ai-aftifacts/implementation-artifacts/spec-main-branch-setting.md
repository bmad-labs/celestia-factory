---
title: 'A product setting names the branch that plays the role of main'
type: 'feature'
created: '2026-12-18'
status: 'done'
baseline_commit: '747f345eb9977a29d3a25d1f26bb6ec4b8300d3d'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The Factory hardcodes `main`: it deploys `.factory-runtime/` from `origin/main`, cuts and syncs `staging` from `main`, bases Blueprint, Proposal and Setup PRs on `main`, and watches the `main` head. A product whose working line is another branch (for example `idea/x`, with `main` left behind and owned by other people) cannot run the Factory without moving `main`.

**Approach:** A `factory.toml` key `main_branch` (default `"main"`) names that branch. Every place that now means "the product's main" uses the configured name; the branch literally called `main` is then never read or written.

## Boundaries & Constraints

**Always:** Default `"main"` keeps every existing product unchanged. `staging`, `factory/state` and every Factory branch prefix keep their names. The User still moves releases from `staging` to the configured branch by hand; no agent merges into it (NFR-4.1).

**Decision (design docs):** This PR carries a short correct-course note, adds `main_branch` to `designs/01-project-structure/configuration.md`, and adds one spine line: `main` in every AD means the `main_branch` setting.

**Never:** No per-PR or per-Story base choice. No rename of `staging`. No change to the `[POST-MVP]` `allow_main_merge` switch.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error Handling |
|---|---|---|---|
| Default | key absent | behaves as today on `main` | — |
| Other branch | `main_branch = "idea/x"` | deploy, sync, PR bases, Setup branch point and watch use `idea/x` / `origin/idea/x` | — |
| Bad name | `"staging"`, `"factory/state"`, `"plan/a"`, `""`, `"-x"`, `"a..b"` | config load refuses | `CF604`-family config error naming the key |
| Branch absent on origin | `idea/x` not pushed | deploy refuses with the name `origin/idea/x` | existing CF604 text, with the configured name |

</frozen-after-approval>

## Code Map

- `shared/domain/constants/branches.py` -- `MAIN_BRANCH`, `REMOTE_MAIN_BRANCH`: replace their use with a value object; keep `"main"` only as the default.
- `shared/domain/types/` -- new `MainBranch(name)` with `.remote` (`origin/<name>`) and a name check.
- `shared/domain/entities/config.py:58` `FactorySettings` + `shared/config/schemas/factory-config.schema.json` + `runtime/config/factory.toml` -- new key.
- `shared/domain/rules/github_writes.py:25,109` -- `PR_BASES`/`pr_base(kind)`: `blueprint|proposal|setup` take the configured name.
- Users of the constants: `control/usecases/deploy_runtime_usecase.py:65,147`, `delivery/commands/handlers/sync_staging_handler.py:187-441`, `delivery/usecases/execute_request_usecase.py:430,766`, `delivery/usecases/dispatch_story_usecase.py:393`, `delivery/usecases/announce_setup_ready_usecase.py:27`, `story/usecases/set_run_state_usecase.py:542`, `github_writes/usecases/push_own_branch_usecase.py:94-98`, `github_writes/usecases/open_pr_usecase.py:90`.
- `shared/api/impl/github_gh_api.py:264` `main_sha` -- `commits/main` becomes `commits/<name>` (URL-quoted).
- `apps/runner_app.py`, `apps/cli_app.py` -- composition roots: read `config.factory.main_branch` once, pass `MainBranch` by constructor.
- `workflows/factory-quality.yml:7,39` -- `main` in `pull_request.branches` and `merge-base origin/main`.
- `installer/install.mjs` -- write the workflow with the configured name.
- `skills/factory*/SKILL.md` -- prose says `main`; one glossary line in `skills/factory/SKILL.md` says `main` means the `main_branch` setting.
- Do not change: `staging`/state branch names, test helper `git_test_repos.py` default `main`.

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/types/main_branch.py` + test -- value object and name rule (table test).
- [x] config entity, schema, loader, default `factory.toml` + tests -- key, default, refusal.
- [x] `github_writes.py` + test -- `pr_base(kind, main_branch)`.
- [x] each use case/handler above + its tests -- take `MainBranch` by constructor; replace constants; messages name the configured branch.
- [x] `github_gh_api.py` + test -- head read of the configured branch.
- [x] `runner_app.py`, `cli_app.py` -- wire it.
- [x] `workflows/factory-quality.yml`, `installer/install.mjs` + test -- placeholder `__MAIN_BRANCH__` replaced at install from `--main-branch`, else the `main_branch` in an existing `factory.toml`, else `main`; the flag also writes the key into a new `factory.toml`.
- [x] `skills/factory/SKILL.md`, `docs/setup-guide.md` -- glossary line; guide step 6/8 shows `--main-branch`.

**Acceptance Criteria:**
- Given `main_branch = "idea/x"` and a scratch origin with `main` and `idea/x`, when the deploy and the first staging sync run, then `.factory-runtime/` comes from `origin/idea/x`, `staging` starts at `idea/x`, and `main`'s SHA is unchanged.
- Given no `main_branch` key, when the full suite runs, then every existing test passes unchanged except for added constructor arguments.
- Given `npx celestia-factory install --main-branch idea/x`, then `.github/workflows/factory-quality.yml` names `idea/x` and `factory.toml` holds `main_branch = "idea/x"`.

## Implementation Notes

## Review Triage Log

Pass 1 (Blind Hunter, Edge Case Hunter, Verification Gap):

- Bare Factory prefix or `<factory-branch>/x` accepted (git directory/file ref conflict) — medium, patch.
- Case variants of Factory branches accepted on case-insensitive macOS refs — medium, patch.
- Role skills do not load the `main` definition line in `skills/factory/SKILL.md` — medium, patch: line in each Role skill.
- Agent-facing `_api.json` text and docstrings say the literal `origin/main` — low, patch.
- Merge guard `test_main_untouched.py` bypassed by local aliases of `_main_branch` in guarded files — medium, patch: aliases removed.
- Installer `readMainBranch` misses a TOML literal string — medium, patch.
- `--main-branch` differing from an existing `factory.toml` exits 0 with workflow and runtime split — medium, patch: refuse with exit 2.
- Bad `main_branch` in `factory.toml` reported as `CF101` by the installer, `CF608` by the runtime — low, patch: `CF608`.
- Installer refusal table covers 6 of ~31 names — medium, patch: one name per rule branch. Shared fixture and schema pattern — low, deferred.
- Switching `main_branch` on a running product unhandled (cursor, open Setup PR) — medium, deferred: out of the first-setup path.
- Setup guide copy-paste commands still push to `main` — medium, patch.
- `shared-domain.md` lacks `MainBranch` and `main_sha(branch)` — low, patch. `designs/README.md` D-entry — low, rejected: the spine line and `configuration.md` row carry the rule.
- UAT case not written in the build — medium, patch: case written, marked BLOCKED until the VM run.
- No `epics.md` Story — false: this is a freeform spec, not an epic Story. Spec untracked — false: it is committed with the change.
- Cross-module integration test sits in `test_deploy_runtime_usecase.py` — low, rejected: moving it to `tests/e2e/` adds churn and no coverage.
- Workflow test does not assert the placeholder is gone everywhere — low, patch.
- No test of config-to-runner wiring — medium, patch: `build_runner` test over `main_branch = "idea/x"`.
- No setup-done test on the configured branch — medium, patch.
- No installer test for a bad value in an existing `factory.toml` — medium, patch.
- `commits/idea%2Fx` head read proven only by argv — false: a live `gh api repos/cli/cli/commits/<slashed%2Fbranch>` returns the same SHA as the raw path.
- Commit subject `Merge main into staging` names `main` — low, rejected: needs a `GitCliApi.merge` signature change for a cosmetic subject.
- Unreadable `factory.toml` throws in the installer — low, rejected: rare, and the stack trace still stops the install before any copy.
- Open Setup PR when `main_branch` changes — medium, deferred with the switch item above.
- `runner_commands.py:144` and watch log say `main` — low, patch.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` and `ruff check` -- pass
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- pass
- `node --test "installer/**/test_*.mjs"` -- pass

**Manual checks:**
- UAT on the VM is the real proof: a scratch repo with `main_branch` set, `celestia start`, then check `staging` and `main` SHAs. Planned after merge, with the first real product setup.
