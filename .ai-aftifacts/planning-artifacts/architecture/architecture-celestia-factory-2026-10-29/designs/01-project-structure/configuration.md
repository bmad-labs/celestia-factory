# Configuration

Every setting lives in a Protected file under `.factory-runtime/config/` on `main` (AD-22) and reaches the runner
through the locked deploy. Agents read config; only the User changes it, by merging a PR. Secrets live in the macOS
keychain, read only by the runner. The runner validates every file at `start` and at every deploy; a missing required
key refuses the start with `CF604`; a wrong value, an unknown key or a missing Profile or Term Set file with `CF608`. The running version also reads the config of the next one, before it deploys. So the schema of the tree that holds the config checks the whole file; a key that only that tree knows is then left out, and the running version checks every key it knows. Shapes and schemas: [`../06-data-modeling/`](../06-data-modeling/).

## `factory.toml` — User settings

| Key | Type | Default | Used for |
| --- | --- | --- | --- |
| `budget_usd_per_day` | number | — (required) | Daily list-price USD budget; claims stop at 90 %, steps stop at 100 % (NFR-3, AD-13). A higher value counts at once, a lower one on the next day |
| `max_labs` | integer | `5` | Upper bound of Labs at once (FR-7). v1 runs 1–2 until the first Feature passes |
| `active_term_set` | string | `teyvat` | Display names and the Lab naming prompt (FR-37) |
| `always_review` | list of globs | `[]` | Silver risk flag areas (FR-33). They wait for the User while `silver_approver` is `user` |
| `user_priorities_path` | path | — (required) | The User Priorities file every Agent reads (FR-28) |
| `user_github_login` | string | — (required) | Assignee of Escalations and Release reports (FR-17) |
| `open_iterm_on_start` | boolean | `true` | `celestia start` opens the iTerm2 view, one tab per Agent (D26) |
| `warn_on_battery` | boolean | `true` | The runner warns the User once per battery period (AD-1). `false`: no warning, and an open one closes in the next loop. The Mac is held awake in both cases |
| `factory_wiki_path` | path | `docs/wiki/` | Where the runner publishes the Factory Wiki on `staging` (D17, AD-4) |
| `main_branch` | string | `main` | The product branch that plays the role of `main` in every AD: the runtime deploy, the `staging` sync, the Blueprint, Proposal and Setup PR base, and the head watch. The installer's `--main-branch` writes it into a new `factory.toml` and into `factory-quality.yml`. `CF608` refuses a name that is not a branch name, and a name that equals, holds or sits under a Factory branch (`staging`, `factory/state`, `HEAD`, `story`, `setup`, `plan`, `retro`, `blueprint`, `proposal`, `wiki`), compared case-folded |
| `github_app_id` | integer | — (required) | The one Factory App in the MVP, acting as bot and gate (AD-14); post-MVP `bot_app_id` and `gate_app_id` |
| `github_installation_id` | integer | — (required) | NEW: installation on the product repo, needed to mint tokens |
| `board_project_number` | integer | — (required) | NEW: the Projects v2 board (FR-6); `0` means no board: no board sync and no board health problem (RD-13) |
| `board_owner` | string | `user_github_login` | Owner of the Projects v2 board: the User's login, or the org for an org-owned repo (FR-6, RD-7) |
| `app_start_command` | string | from the stack preset; `""` = not set (D28) | How the App Validator starts the app in a Lab worktree (FR-1) |
| `test_command` | string | from the stack preset; `""` = not set (D28) | The command the `factory-quality/tests` check runs. When it is not set, the check uses the root manifest: `package.json` → `npm test`, `pyproject.toml` → `uv run pytest`, `go.mod` → `go test ./...`; a repo with none fails the check as `no test command`. CI sets up only `uv` and the manifest toolchains, so a command for another toolchain installs it, for example `uvx --from platformio pio test -e native`. A `factory.toml` that is present but unreadable, or a `test_command` that is not a string, fails the check |
| `app_env_keys` | list of strings | `[]` | Keychain items the runner loads into `secrets/` for the app under test (AD-22) |
| `claude_code_version` | string | `2.1.308` | Pinned Claude Code; start refuses on drift (`CF605`) |
| `login_timeout_min` | integer | `10` | How long a pending Claude Code login waits before its child is stopped and its state cleared (FR-39, AD-25) |
| `open_browser` | boolean | `true` | `celestia login` opens the printed authorize URL in the User's browser; `false` leaves it for the User, as on a VM or container host; `celestia login --clipboard` opens the URL once through the same `start` call and never opens it again; when `open_browser` is `false` or the open fails, `--clipboard` prints `Sign in at <url>` before waiting (FR-39) |
| `[layout]` | table | today's BMAD layout, below | The product layout (AD-6, AD-9, AD-10): see the next table. A file without the table behaves as before |
| `director_merges_proposals` | boolean | `true` | `true` lets the runner merge a Proposal that touches no User-only path, after a Review Lead `approve` (AD-9, AD-16). `false` leaves every Proposal to the User. A Blueprint Change PR follows the approver keys below. The key is in `factory.toml`, so only the User changes it |
| `gold_approver` | `factory` or `user` | `factory` | Who approves the merge of a Gold PR: a Story PR or a Blueprint Change PR (FR-33, AD-16). `user`: a Story PR waits for one question to the User, and a Blueprint Change PR gets the label `Manual`. Read at the grade and at the merge |
| `silver_approver` | `factory` or `user` | `user` | The same for a Silver PR. `factory`: it merges after the Review Lead's `approve`, also when it changes an `always_review` path. A Setup PR follows no approver key |
| `bronze_approver` | `factory` or `user` | `user` | The same for a Bronze Blueprint Change PR: it changes the intent or a holdout, or the Operations Director answered `conflicts`. A PR with a failed check, or with a path AD-9 keeps for the User, never merges without the User, whatever this key says (AD-16) |
| `allow_main_merge`, `allow_production_deploy` | boolean | `false` | [POST-MVP] AD-24 switches; the MVP refuses `true` |
| `deploy_mode`, `deploy_command`, `deploy_workflow` | string | — | [POST-MVP] AD-24 |

## `factory.toml` `[layout]` — the product layout

One table names where the product keeps its BMAD artifacts and Blueprint parts. Every path is relative to the repo
root with `/`, so a part may sit outside the planning folder. The runtime reads only this table; one domain value,
`ProductLayout`, holds it, and every rule, guard, schema check, settings template and Role skill reads its paths
from it. On a new install the installer seeds `planning_artifacts`, `implementation_artifacts` and `specs`
(`<output_folder>/specs`) from the product's `_bmad/config.toml`, with `{project-root}/` removed; with no BMAD config,
or a key it cannot read, it keeps the default and prints which. An existing `factory.toml` is never rewritten.

| Key | Type | Default | Used for |
| --- | --- | --- | --- |
| `planning_artifacts` | path | `.ai-aftifacts/planning-artifacts` | The BMAD planning folder: `epics.md`, the change proposals, the base of the default part globs |
| `implementation_artifacts` | path | `.ai-aftifacts/implementation-artifacts` | Project-flow Story specs, `sprint-status.yaml`, epic context, retrospectives, `factory-plan.yaml` |
| `specs` | path | `.ai-aftifacts/specs` | Quick-flow spec folders |
| `holdouts` | path | `""` = `<planning_artifacts>/holdouts` | The Holdout Scenarios folder: the deny rule, the tripwire and the runner refusal (AD-10) |
| `[layout.blueprint]` `intent`, `prd`, `architecture`, `design`, `spec` | list of globs | `[]` = `<planning>/intent/**`, `<planning>/prds/**`, `<planning>/architecture/**`, `<planning>/design/**` plus `<planning>/architecture/**/designs/**`, `<planning>/**/<files.spec>` | The Blueprint parts the start check and the readiness grade look for; intent, PRD, architecture and design are required, spec is optional. The Protected Blueprint globs (AD-9) are the intent, PRD, architecture and design globs plus `<holdouts>/**` |
| `[layout.files]` `epics`, `sprint_status`, `stories`, `stories_folder`, `spec`, `retrospective`, `story_spec_prefix`, `epic_context`, `epic_retro`, `change_proposal`, `factory_plan` | file name | `epics.md`, `sprint-status.yaml`, `stories.yaml`, `stories`, `SPEC.md`, `RETROSPECTIVE.md`, `spec-`, `epic-*-context.md`, `epic-*-retro-*.md`, `sprint-change-proposal-*.md`, `factory-plan.yaml` | BMAD and Factory file names; one path segment each. In `epic_context` and `epic_retro` the first `*` is the Epic number |

Changing a folder, `holdouts` included, moves no file. Move the files in the same PR that changes `[layout]`:
a file left in the old folder loses its guards, and a holdout left there is readable by every Agent.

The `CELESTIA_FILE_<KEY>` session variables carry the `[layout.files]` names, one per key, for example
`CELESTIA_FILE_EPICS` and `CELESTIA_FILE_FACTORY_PLAN`.

`CF608` refuses the table at config load and names the key: an absolute path, a `..` part, a path inside `.git/`,
`.factory-runtime/`, `.claude/` or `_bmad/`, a holdouts folder that is the repo root, an empty glob, an unknown key,
a file name with a `/`, or an `epic_context` or `epic_retro` without a `*`. It also refuses `.` for
`planning_artifacts`, `implementation_artifacts` or `specs`; a `*`, `?` or `[` in a folder or in a literal file name
(every name but `epic_context`, `epic_retro` and `change_proposal`); a part glob whose first segment is a wildcard;
`implementation_artifacts` and `specs` that are the same folder or hold one another; a holdouts folder inside
either of them or matched by a part glob; and `implementation_artifacts` or `specs` matched by a part glob. `celestia start [blueprint path]`: a path
replaces `planning_artifacts` as the base of the default part globs for that start's check (start check and readiness
grade) only, while the Holdout Scenarios part keeps the `[layout]` holdouts folder; part lists set in `[layout.blueprint]` still win, and the guards and Protected globs keep `[layout]`.

**Re-install check (D28).** Each install writes `.factory-runtime/MANIFEST.json`: `{version, files: {path: sha256}}`,
one entry per file it wrote outside `config/`. The next install compares the product with it before it writes. A file
whose content is neither the recorded one nor the one of the new release is a change of the product, and so is a file
added to or deleted from a folder the install replaces. The installer then lists the files, copies nothing and exits 3
with `CF615`. `--force` installs anyway. An install without a manifest (0.7.0 or older) refuses one time when any file
differs from the new release.

**Stack presets (D28).** The installer asks for the product's stack: `node`, `python`, `go` or `other`. The preset sets
the stack settings: `app_start_command`, `test_command` and the `quality.toml` check commands. `test_command` is the
command the Quality Contract runs as its `tests` check, so a repo whose entry point is not the stack default names it
here. `other` leaves them `""` (not set). A
not-set stack setting never refuses the start; the PO Agent plans a setup Story that sets it by a PR to `main`. A
required key that is `""` counts as empty, whatever its type, and refuses the start with `CF604`.

## `profiles/<role>.toml` — Agent Profiles

One file per Role (spine Default Agent Profiles). Restart limits start from `research/platform.md` R29 (judgment, to be
tuned with SM-6 data). Active-compaction keys (D23) are shares of `autocompact_window`, which stays Claude Code's own
threshold: the runner compacts at `active_compact_at`, a busy session is told to checkpoint at `late_checkpoint_at`,
and an idle session with at least `active_compact_idle_min_tokens` tokens and new activity since its last compaction
is compacted after `active_compact_idle_min` minutes (D27), before Claude Code's idle
compaction at about 54. Starting values are judgment `[ASSUMPTION]`, to be tuned with SM-6 data.

| Key | Type | PO, Architect, Operations Director | Review Lead | Delivery Manager | Dev Agent | App Validator |
| --- | --- | --- | --- | --- | --- | --- |
| `model` | string | Opus 5.6 | Opus 5.6 | Sonnet 5.6 | Sonnet 5.6 | Sonnet 5.6 |
| `effort` | string | `high` | `high` | `medium` | `high` | `medium` |
| `autocompact_window` | integer | `1000000` | `1000000` | `500000` | `500000` | `1000000` |
| `max_compactions` | integer | `2` | `3` | `3` | `3` | `2` |
| `active_compact_at` | number | `0.70` | `0.70` | `0.75` | `0.80` | `0.75` |
| `active_compact_idle_min` | integer | `40` | `40` | `40` | `40` | `40` |
| `active_compact_idle_min_tokens` | integer | `100000` | `100000` | `100000` | `100000` | `100000` |
| `late_checkpoint_at` | number | `0.90` | `0.90` | `0.90` | `0.90` | `0.90` |
| `checkpoint_wait_min` | integer | `10` | `10` | `10` | `10` | `10` |
| `max_age_hours` | integer | `168` | absent (Epic restart only) | absent (Epic restart only) | `72` | `72` |
| `max_rss_mb` | integer | `6144` | `6144` | `6144` | `6144` | `6144` |

Helper subagents: Haiku 5.5, effort `low`, `autoCompactWindow: 100000` in their agent definition (the Haiku price step
at 100K, R44). The Review Lead's model differs from the Dev Agent's (T8). Config load refuses the two Profiles when
their `model` values are equal (`CF608`, and the message names both files and the key).

## `term-sets/<name>.toml` — Term Sets

| Key | Type | Used for |
| --- | --- | --- |
| `names.<role or term>` | string | Display name per fixed Role and term (Factory, Lab, Factory Wiki, User) |
| `lab_naming_prompt` | string | Prompt the DM uses to generate Lab and member names (PRD §3.1) |

Ships: `teyvat.toml`, `enterprise.toml`.

## `quality.toml` — Quality Contract

| Key | Type | Used for |
| --- | --- | --- |
| `checks.<name>.command` | string | Lint, types, coverage on changed lines, duplication, architecture rules (AD-18). From the stack preset; `""` = not set (D28) |
| `checks.<name>.rule` | string | How the command's answer is read: `zero` (exit 0), `min` or `max` (a number at or above/below `threshold`), or `no-new` (no number worse than the base). The measured value is the last number on stdout |
| `checks.<name>.threshold` | number or string | Pass line for `min`, `max` and `no-new`; only the User loosens it |

## Fixed timings and limits (spine rules, in `shared/domain/constants/`)

| Name | Value | Why this value |
| --- | --- | --- |
| Help step time limit | 5 min per step | FR-34, C28 |
| Escalation default deadline | 24 h | FR-17 |
| Disagreement cap | 10 exchanges | FR-10 |
| Review Cycle cap | 5 | FR-11 |
| Lab loop cap | 3, then one replan, then rescue | FR-8 `[ASSUMPTION]` in the PRD |
| Health digest | every 15 min | FR-27, C32 |
| Readiness settle window | 30 min (`READINESS_SETTLE_WINDOW`) | D2: a slow CI run or Holdout sweep must not be graded as a drop; after the window the grade uses what exists and names what was unsettled |
| Runtime deploy interval | 60 min (`RUNTIME_DEPLOY_INTERVAL`) | AD-9: each deploy restarts every Agent, and one product merged 22 Proposals in one day; the interval gives one restart for all merges in between |
| Runtime starts before the return | 3 (`RUNTIME_START_LIMIT`) | AD-1: launchd starts an ended runner again after about 10 s, so three starts tell a broken tree from one bad moment within a minute |
| Loops before a runtime must have read `main` | 10 (`RUNTIME_PROOF_LOOPS`) | AD-1: a runtime that cannot read `main` cannot receive its repair. The deploy itself needs GitHub, so ten loops without one read is rarely the network |
| Start check timeout | 120 s (`START_CHECK_TIMEOUT`) | AD-9: the check takes a few seconds; the first run of a changed dependency downloads it |
| Parked Stories per Lab | 2 | AD-20 |
| Lab port range | `4000 + 100·n` | AD-20 |
| Sleep gap | 60 s | AD-12 |
| Shutdown grace | 10 s SIGTERM → SIGKILL | AD-1 |
| Busy without progress | 5 min (`busy_no_progress_min`); 20 min while a child command runs (`COMMAND_LIMIT_MIN`) | A `busy` Agent is one health problem naming the Agent, its oldest inbox item and its oldest child command when neither its transcript nor a helper's has a new line for this long, and an unacked item or a child command has waited or run this long too. A full check of a Story runs silently for up to 19 minutes, so a command gets the longer limit. Nothing is killed. The 5 minutes match FR-34's ladder |
| Build PR wait | 15 min (`build_pr_wait_min`) | After a Dev spec reaches `in-review`, the runner waits this long for the remote branch to hold `HEAD` and an open Story PR to have it; then the result is `blocked` with the reason `no PR at <head>` |
| Review wait | 10 min (`review_wait_min`) | A Story PR whose head passed validation with no `reviewing` move for this long is one health problem naming the Story (R10, R12); the runner already sent the `review-request` item, so this catches a lost one |
| Build result wait | 10 min (`build_result_wait_min`) | A Story whose Dev pushed a head with no build result for this long is one health problem naming the Story (R21, R12) |
| Dispatch refusal loops | 3 loops (`dispatch_refusal_loops`) | A dispatch refused this many runner loops in a row is one health problem naming the Story and the refusal (R11, R12); about 3 min at the 60 s loop |
| Item outcome wait | 10 min (`item_outcome_wait_min`) | An acked inbox item with no outcome from its recipient for this long is an overdue obligation (AD-26, `09-story-pipeline/obligations.md`) |
| Review verdict wait | 30 min (`review_verdict_wait_min`) | A Story in `reviewing` with no verdict for this long is overdue for the Review Lead; a review with a fresh reviewer subagent takes 2 to 5 min in the 2026-12-06 run |
| Grade wait | 10 min (`grade_wait_min`) | A Story in `grading` with no next move for this long is overdue for the Delivery Manager |
| Parked wait | 30 min (`parked_wait_min`) | A Story parked with no open Escalation for this long is overdue for the Delivery Manager |
| Re-ring cap | 2 rings (`rering_cap`) | Rings of an overdue obligation's owner before it becomes one `obligation-overdue` health problem |
| Escalate after | 30 min (`escalate_after_min`) | After an obligation's deadline, how long before the runner opens one Escalation to the User |
| Claim wait | 10 min (`claim_wait_min`) | A Story `claimed` with no `building` move and no runner `parked` move for this long is overdue for the Delivery Manager (`09-story-pipeline/obligations.md`) |
| Plan wait | 15 min (`plan_wait_min`) | A repo with no `factory-plan.yaml` at `staging`'s head and no push to a `plan/` branch since the start is overdue for the PO |
| Deaf wake | 10 min (`deaf_wake_min`) | An `idle` session whose wake stays unproven this long is one `deaf-session` health problem naming the session and its last proven wake |
| Blocked session restart | 10 min (`blocked_session_restart_min`) | A session in `blocked-session` or `deaf-session` this long is restarted by the runner, inside AD-1's restart limits and the `hold` flag |
| Stuck session restart cap | 2 restarts (`session_restart_cap`) | Runner restarts of one stuck session per Factory start; the next stuck state opens the owner's Escalation |
| Metric reading stale | 5 min (`metric_reading_stale_min`) | AD-13: a meter reading older than this is ignored for the plan windows only |
| `send-keys` quiet time | 5 min of no client key activity | AD-12 |
| Status-line refresh | 30 s | AD-13: updates during long subagent runs and idle time |
| App token renewal | 55 min | AD-14: tokens live 1 h |
| git command timeout | 120 s | `04-egress-api/git.md`; a hung call counts as `CF501` |
| `claude --version` timeout | 10 s | `[ASSUMPTION]`: the first run after an install can wait for the macOS Gatekeeper scan; a timeout gives `CF605` |
| `claude agents --json` timeout | 2 s | R28: it answers in about 0.19 s; a launch refuses when it fails |
| `claude auth status --json` timeout | 10 s | `[ASSUMPTION]`: it reads the local credential store, which can wait for the macOS keychain |
| Launch crash window | 10 s (`LAUNCH_CRASH_WINDOW`) | AD-1 `[ASSUMPTION]`: a `claude` that ends this soon after its launch failed to start; one retry, then a health problem |
| `claude agents` failures before a health problem | 2 in a row (`AGENTS_FAILURES_BEFORE_PROBLEM`) | AD-1: one missed call changes nothing; two in a row is a lasting problem |
| Login env capture timeout | 10 s | `[ASSUMPTION]`: profile scripts of an interactive login shell |
| tmux command timeout | 10 s | `[ASSUMPTION]`: tmux answers in milliseconds; this only guards against a hung server |
| iTerm2 view session wait | 10 s, re-checked every 0.25 s | `04-egress-api/macos-host.md`: `celestia open` can come before the runner made the session; tmux answers in milliseconds |
| `osascript` timeout | 60 s | `[ASSUMPTION]`: the first call waits for the User to answer the macOS automation prompt |
| iTerm2 window probe timeout | per process: the first probe up to 60 s, later calls 2 s (`ITERM_PROBE_TIMEOUT`) | `[ASSUMPTION]`: `System Events` answers in milliseconds once the macOS Automation grant exists; the grant is a one-time setup step for each calling app, so the first probe in each `celestia` process may wait up to 60 s for the prompt, later calls in that process end at 2 s, a dismissed prompt is a 60 s wait followed by the manual grant, and an unanswered probe opens the view |
| `celestia start` answer wait | 14 min 52 s (6 × git command timeout + login env + 6 × `claude agents` + 15 × tmux) | `control.start` runs at most six network git calls before it answers (gate clone, gate fetch, `staging` push, one fetch and push again after a rejected push, work fetch), each ended by the 120 s git timeout; local git commands take seconds. Then it launches the five shared Agents: the login env once (10 s), its own `claude agents` call, and per Agent one `claude agents` call (2 s) and at most three tmux calls (10 s each). Other commands keep the 30 s answer wait |
| GitHub call timeout | 30 s | `04-egress-api/github.md`; `gh` commands and the token mint |
| Transcript keep | 30 days (`cleanupPeriodDays`) | AD-1 |
| Cost history keep | 31 days (`COST_HISTORY_DAYS`) | AD-13, FR-23: a Story that merges up to a month after its first move still splits each active day's shared-Agent cost |
| Runner tick | 5 s | D16 `[ASSUMPTION]`: `claude agents --json` takes about 0.19 s (R28); 5 s keeps a wake under the 5-min help clock with room |
| Runner loop | 60 s | D16 `[ASSUMPTION]`: clocks run in minutes; one `factory/state` commit and push per minute at most |
| Final save timeout | 180 s | D16 `[ASSUMPTION]`: a diary, memory and Wiki Proposal save is a few tool calls |
| Inbox re-wake | an unacked item older than one tick, session `idle` | D16: recovery for a lost wake |
| GitHub watch | every loop (60 s) | D21: the User hears back within about a minute; about 1 + Escalations + 2 × Silver PRs calls a minute, far under 5,000 an hour |
| Record lock wait | 1 s, then `CF301` | D16 `[ASSUMPTION]`: an append holds the file lock for milliseconds; 1 s keeps a write inside the runner's 2 s answer to a hook |
| Wake proof window | 10 s (`WAKE_PROOF_WINDOW`) | AD-12: after this the next `tick` sends the next rung; nothing polls inside it |
| Messaging socket connect | 1 s (`MESSAGING_SOCKET_TIMEOUT`) | AD-12: the inbox socket is local; a slower connect means the session is gone |
| Hook answer wait | 2 s (`HOOK_ANSWER_TIMEOUT`) | A hook answers Claude Code within its 5 s (10 s for `SessionStart`), so its runner call waits 2 s and then decides from local data (D13) |

`claude-agents` is the health problem key of the session watch: two `claude agents --json` failures in a row, or a
session the runner stopped resuming inside its crash window. It holds both causes at once: it stays open while a
session is stopped, and closes on the first tick with neither cause.

## Environment variables set in every Agent session

Set by the runner's launch function, the same on start and resume (AD-1). The runner writes them to `registry/env/<session-id>.env` (mode `0600`); `factory-exec` reads and deletes that file, so no value shows in `ps`. Of the window's own environment it keeps only the terminal names (`TERM`, `TERM_PROGRAM`, `TERM_PROGRAM_VERSION`, `COLORTERM`, `TMUX`, `TMUX_PANE`), so `SSH_AUTH_SOCK` does not reach a session.

| Variable | Type | Value | Used for |
| --- | --- | --- | --- |
| `CLAUDE_CONFIG_DIR` | path | `~/.celestia/<repo>/claude/` | One shared Factory config, so `SendMessage` finds every Agent (AD-1) |
| `CLAUDE_CODE_RETRY_WATCHDOG` | string | `1` | Wait out plan limits instead of failing (AD-13) |
| `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` | string | `0` | Keep cross-session messaging separate from agent teams (AD-3) |
| `DISABLE_UPDATES`, `DISABLE_AUTOUPDATER` | string | `1` | Pinned version (AD-22); also in `--settings` `env` |
| `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY` | string | `1` | No "How is Claude doing this session?" survey: its text on the prompt line keeps the keys wake rung shut (AD-12, N2); also in `--settings` `env` |
| `FACTORY_AGENT_ID`, `FACTORY_ROLE` | string | fixed id, Role | Display and logs only; nothing trusts them (AD-2) |
| `FACTORY_HOME` | path | `~/.celestia/<repo>/` | Where hooks and the `celestia` CLI find the runner socket and the spool |
| `PATH` prefix | path | `~/.celestia/<repo>/bin` | Holds the `celestia` shim, written at each start (`exec <absolute uv> run --no-project <runtime>/celestia/apps/cli_app.py "$@"`), and the `gh` read wrapper (D12), ahead of the User's tools |
| `GH_TOKEN` | secret | read from `secrets/app-token` by a `gh` wrapper at call time | Agent reads of GitHub with `gh` (D12) |
| `GH_CONFIG_DIR` | path | `~/.celestia/<repo>/gh/` | Factory `gh` calls never use the User's own `gh` login (D22); also set for Agents' `gh` |
| `PATH` and the known names of the login env | string | captured once with `$SHELL -lic env`; only `LOGIN_NAMES` and `LC_*` of `session_environment.py`, and no name that looks like a secret | The User's CLI tools (AD-15). A setting that a tool needs is added to `LOGIN_NAMES` |
| `CELESTIA_PLANNING_ARTIFACTS`, `CELESTIA_IMPLEMENTATION_ARTIFACTS`, `CELESTIA_SPECS`, `CELESTIA_HOLDOUTS` | path | the `[layout]` folders, `CELESTIA_HOLDOUTS` resolved | Role skills name these variables instead of literal paths |
| `CELESTIA_BLUEPRINT_INTENT`, `_PRD`, `_ARCHITECTURE`, `_DESIGN`, `_SPEC` | JSON array | the part's repo-relative globs, defaults applied | Where each Blueprint part sits |
| `CELESTIA_FILE_<KEY>` | file name | one per `[layout.files]` key: `CELESTIA_FILE_EPICS`, `_SPRINT_STATUS`, `_STORIES`, `_STORIES_FOLDER`, `_SPEC`, `_RETROSPECTIVE`, `_STORY_SPEC_PREFIX`, `_EPIC_CONTEXT`, `_EPIC_RETRO`, `_CHANGE_PROPOSAL`, `_FACTORY_PLAN` | Role skills name these variables instead of literal BMAD file names |

Claude Code sets `CLAUDE_CODE_MESSAGING_SOCKET` and `CLAUDE_CODE_MESSAGING_TOKEN` in every session it starts. The
`SessionStart` report saves both in the registry entry, and a wake sends the token as the socket's `auth` line
before the doorbell: 2.1.308 drops a message that arrives without it.

A hook reads `user_priorities_path`, `factory_wiki_path` and `[layout]` from `factory.toml` with `tomllib`, without
the schema load: a broken `quality.toml`, Profile or Term Set must not deny every write. A `factory.toml` it cannot
read, or a `[layout]` it cannot build, refuses the call (`CF608`).

## Pinned in every `--settings` file

| Setting | Value | Used for |
| --- | --- | --- |
| `disableAllHooks` | `false` | A project setting cannot silence Factory hooks (AD-9) |
| `permissions.defaultMode` | the Role's mode (never `bypassPermissions`) | AD-15 |
| `permissions.deny` | `Read(//<home>/work/*/<holdouts>/**)` and `Read(//<home>/work/*/*/<holdouts>/**)` for every Role but the App Validator; the templates hold `{{holdouts}}`, the `[layout]` holdouts folder | AD-10 |
| `permissions.allow` | `Bash`, `Edit`, `Write`, `Read`, `Grep`, `Glob`, `WebSearch`, `WebFetch`; `Read(//<home>/.celestia/<repo>/work/lab-*/**)` for shared Agents | AD-8, AD-15 |
| `crossSessionInbound` | `accept` | AD-3, AD-12 |
| `cleanupPeriodDays` | `30` | AD-1 |
| `statusLine` | `~/.celestia/<repo>/bin/celestia-statusline` (runs `apps/statusline_app.py`), `refreshInterval: 30` | AD-13 |
| `hooks` | the 9 events of [`../05-claude-code-integration/hooks.md`](../05-claude-code-integration/hooks.md) | AD-9, AD-10, AD-12 |
| marker | `env.FACTORY_SETTINGS_MARKER` = launch nonce | The `SessionStart` check that ends sessions started without Factory settings (AD-1) |
| `env.ANTHROPIC_BASE_URL`, `apiKeyHelper` | the User's `env` block or `apiKeyHelper` in `~/.claude/settings.json`, when it names one | A User who points Claude Code at another endpoint, such as a local proxy, keeps it in that file. The Agents inherit the base URL, and `apiKeyHelper` (`bin/claude-key`) prints the key from the same file at request time, so no secret is copied (AD-15) |

A key in the User's `env` wins: the Factory writes its own `bin/claude-key` script, which prints that key.
When the User names only an `apiKeyHelper`, that command is carried into every rendered settings file
unchanged, so Claude Code runs the User's own helper. The Factory never reads or copies the key either way.

The Profile's `model` is the Agent's model unless the User's `env` names an alias for its family
(`ANTHROPIC_DEFAULT_OPUS_MODEL`, `…SONNET…`, `…HAIKU…`): the launch maps by family name, so `claude-opus-5-5`
becomes the User's `copilot-opus-5.5` on a proxy. A missing or broken User file inherits nothing, and the Agents
keep the config folder's own login.

## Secrets (keychain, runner only)

| Item | Type | Used for |
| --- | --- | --- |
| Factory App private key | secret | Minting installation tokens; kept in runner memory only (AD-22) |
| Progress Board PAT | secret | Only if R68 shows the App cannot write the board (AD-14) |
| App env values named in `app_env_keys` | secret | The app under test only |
