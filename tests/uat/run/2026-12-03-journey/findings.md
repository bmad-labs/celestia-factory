# Findings — user journey run 2026-12-03

## J1 — The board owner is always the User's account (Medium, design gap)

- **Seen:** Escalation #33 (Operations Director, 14:48). The runner reads the board at
  `user_github_login` (`thuantan2060`) and number 1; the repo and the App installation belong to the org
  `bmad-labs`. An org App token likely cannot reach a user-owned board, and no setting names an org owner.
- **Evidence:** `evidence/2.3-escalation-33.txt`; `start` health line `(user.projectV2)`.
- **Gap:** AD-14 and `docs/setup-github-app.md` step 6 assume a personal-account repo. An org repo has no
  path to a working board.

## J2 — The gh tripwire blocks `gh run list` (Low)

- **Seen:** DM `guard.alert` `gh-write` at 14:46:41 for
  `git fetch …; gh run list --branch staging --limit 3`, while it looked into the `staging-failing
  factory-quality` health problem.
- **Cause:** `shared/domain/rules/gh_write_command.py:8` `READ_SUBCOMMANDS` has no `run` group, so every
  `gh run …` reads as a write. `is_gh_write("gh run list --limit 3")` returns `True`.
- **Effect:** the DM cannot read CI runs, the first thing it needs to explain a failing `staging`.

## J3 — A heredoc with an apostrophe is refused as a GitHub write (High)

- **Seen:** Operations Director, 14:48:55, writing its daily report with
  `python3 -I -c '…' <<'MD' | celestia wiki write`. Refused: `CF204 Write to GitHub through celestia
  commands, not gh`. The command holds no `gh` call.
- **Cause:** `gh_write_command.py:42-46` splits the whole command, heredoc body included, with `shlex`.
  Prose such as `The User's board` leaves an unclosed quote, `shlex` raises `No closing quotation`, and
  `is_gh_write` returns `True` by design (fail closed, `:37`).
- **Reproduced:** `is_gh_write("celestia wiki write <<'MD'\nThe User's board is missing.\nMD")` is
  `True`. The same text inside a JSON string is `False`.
- **Effect:** any Markdown heredoc with an apostrophe (Wiki pages, reports, notes) is refused with a code
  that names the wrong cause. The Agent drew a wrong lesson into its Agent Memory ("refuses any Bash
  command whose text holds the GitHub CLI's two-letter name as a word").

## J4 — A write outside the worktree is reported as a Protected path (Low)

- **Seen:** Operations Director, 14:48:42, `Write` to its Claude Code scratchpad
  `/private/tmp/claude-501/…/scratchpad/report-2026-12-03.md`. Refused: `CF202 This path is Protected for
  your Role and PR kind`.
- **Cause:** `protected_path.py:129-131` refuses any path outside the session worktree (AD-8, correct),
  but the answer names a Protected path, which the scratchpad is not.
- **Effect:** the Agent cannot tell "outside your worktree" from "Protected"; it lost two turns.

## J5 — A User reply reaches the Agent without the User's words (High)

- **Seen:** the User answered Escalation #33 on GitHub at 14:50. The Operations Director got the inbox
  item, searched the records, tried `curl` on the private repo, and gave up: *"The comment text isn't in
  any record."*
- **Evidence:** `agents/operations-director/inbox.jsonl`, `item: user-reply`,
  `ref: https://github.com/bmad-labs/celestia-factory-test/issues/33#issuecomment-7382091585`,
  `summary: The User replied on Escalation issue 33. Read the comment, then record the decision.` No
  field holds the comment.
- **Cause:** D12 keeps GitHub out of Agent reach and says the runner delivers what an Agent needs as an
  `inbox.item`; `inbox.item` (`02-factory-records/inbox.item.md:27-30`) has no field for the User's text,
  and `watch_github_usecase.py` writes only the link.
- **Effect:** no Agent can act on a User answer given on GitHub, the only channel the intent allows
  (C12). Same gap for `user-review` and `user-issue`.

## J6 — An Agent asks the User in its own pane and waits there (High)

- **Seen:** the Operations Director, unable to read the reply (J5), called `AskUserQuestion` at 14:50:41.
  `claude agents --json` showed `Asmoday waiting` at 14:55. Nothing on GitHub, no health problem.
- **Cause:** the Factory `--settings` do not deny `AskUserQuestion`, and no Role skill forbids it. AD-12
  marks a `waiting` session `blocked`, but nothing tells the User.
- **Workaround:** the operator chose option 3 (C) in the pane at 14:57.

## J7 — After a first install, the runner runs from the User's checkout (Medium)

- **Seen:** launchd job `dev.celestia.bmad-labs-celestia-factory-test.runner` runs
  `/Users/admin/uat/celestia-factory-test/.factory-runtime/celestia/apps/runner_app.py`; the CLI shim runs
  `…/runtime/cd27b1a…/celestia/apps/cli_app.py`.
- **Cause:** the installer writes the shim against the checkout (`installer/install.mjs:26`); the first
  `celestia start` therefore runs from the checkout, and `cli_app.py:18` `RUNTIME =
  Path(__file__).resolve().parents[2]` puts that path in the launchd job (`runner_commands.py:70`).
  `start` then rewrites the shim, but the job keeps the checkout path.
- **Effect:** AD-8 and AD-9 say the runner never uses the User's checkout and runs from the locked
  deploy. A `git checkout` or a pull in the User's checkout changes the running runner's code.

## J8 — The PO asks the split question only in its own pane (High)

- **Seen:** 14:50:34 the PO wrote its split question in its session and stopped: *"I haven't opened the
  Plan PR yet. The first Plan PR needs your answer to the question below."* No issue, no PR, no
  notification. The court idled until the operator read the pane at 14:57.
- **Cause:** `skills/factory-po/SKILL.md:73` "ask the User one question in your own pane".
- **Conflict:** intent C12 (GitHub is the only place where the User and the Factory meet), UJ-1 and UJ-2
  (the User hears from the Factory through GitHub only), FR-5 (the read-back goes with the split). A User
  who is away never learns the court waits.
- **Note:** the pane rule came from an earlier skill change; the fix needs the User's decision.

## Confirmed again — V1 on a heredoc inside a command substitution

- Zhongli, 14:50: `celestia pr open … --body "$(cat <<'EOF' … EOF)"` waited on its stdin socket for 5 min
  27 s (pid 27412, fd 0 `unix`). The common Claude Code idiom for a long body triggers V1. Story 9.2
  covers it: the call has flags.

## Confirmed again — V1 on retry

- Zhongli retried the same `celestia pr open … --body "$(cat <<'EOF' …)"` at 14:56 and hung again (pid
  29024, 2 min 12 s). The Agent cannot learn the cause: the call prints nothing. After the operator named
  the JSON heredoc form in its pane at 14:59, PR #36 opened at once.

## J9 — The DM skill and the spine disagree on Labs per work unit (Low)

- **Seen:** 14:58:58 and 14:59:00 the DM opened `lab-1` and `lab-2`, both for `spec-todo-cli`.
- **Conflict:** `skills/factory-delivery-manager/SKILL.md:105` "Run one or two Labs until the User has
  tested the first Feature"; spine AD-1 "One Lab per work unit". FR-7 allows one or two Labs in v1 but
  does not say per unit. The spine wins until corrected.

## J10 — Claims fail for about 40 s after a Plan merge, and `sync-staging` is not built (Low)

- **Seen:** DM, 14:59:32: claims of `todo-cli.1` and `todo-cli.setup-readme` answered `CF411` "not a
  Story in factory-plan.yaml" while `work/staging` was still at `e359b53`; `celestia request
  sync-staging` answered `CF611` "not built yet". The same claims passed at 15:00:22.
- **Gap:** AD-7 and the canon API list name `sync-staging` as a DM request; the runner refuses it.

## J11 — A Dev turn end is judged as a build end, and the build is killed (Blocker)

- **Seen:** both Dev Agents, 15:00:25 boot; `run.build-result blocked "status stayed draft: no flip to
  in-review"` at 15:01:21 and 15:01:23; both sessions stopped at 15:04:25 (`no final save within 180 s
  before story-end`) while still building.
- **Mechanism (Lab 1 transcript, session `37f540fc`):** 15:01:18 `bmad-build-auto` starts its
  implementation subagent; Claude Code 2.1.308 runs it in the background (*"The tool started it in the
  background, although the workflow asks for a synchronous call"*); 15:01:21 the turn ends and the `Stop`
  hook fires; the runner reads the spec at `in-progress` and writes `blocked`
  (`read_build_result_usecase.py:104-106` stops the session on any written result). The Dev went on:
  verification passed 15:02:29, review started 15:02:30, killed 15:04:25.
- **Rule at fault:** AD-6 "A flip to `in-review` that did not happen is a `blocked` result", read at every
  `Stop`. With background subagents a turn end is not a run end.
- **Effect:** every build that uses a background subagent dies after 3 minutes and costs one Lab loop.
- **Spec impact:** CAP-3 must say the runner writes a result only when the spec says `in-review` (with its
  PR at `HEAD`) or `blocked`; a spec at `draft`, `ready-for-dev` or `in-progress` at a turn end writes
  nothing and leaves the session running.

## J12 — A `story-end` stop is recorded as `window-closed` (Low)

- **Seen:** runner log 15:04:25 `before story-end; the session is stopped`; `sessions.jsonl` for
  `lab-1-dev` and `lab-2-dev` at 15:04:30 says `end_reason: window-closed`.
- **Effect:** the daily review and AD-1 restart rules read the wrong reason.

## J13 — A setup PR to `main` carries the whole `staging` state (High)

- **Seen:** Setup PR #37 for `todo-cli.setup-readme` (one file, `README.md`) targets `main` with 5 commits
  and 15 files: `factory-plan.yaml`, the spec folder and every Story spec, and the published Wiki
  (`docs/wiki/**`). Evidence: `evidence/uj2-setup-pr-37-files.txt`.
- **Cause:** V5. Dispatch cuts every Story branch from `staging` (`dispatch_story_usecase.py:223`), and
  `pr open` with `kind: setup` targets `main`, so the diff holds every commit `staging` has over `main`.
- **Effect:** the User must merge the Ticket Tree and the Wiki into `main` to get one README, against
  AD-6 (Ticket Tree on `staging`) and AD-4 (the Wiki reaches `main` with a Release). A User comment on a
  setup PR reaches no Agent: D21 watches Escalations, Plan PRs, Silver PRs and User issues only.
- **Run decision:** the operator merged #37 at 15:13; its content equals `staging`, so the run is not
  harmed.

## J14 — Merging a setup PR breaks the `main` → `staging` sync, silently (Blocker)

- **Seen:** runner log 15:10:58: `main does not merge into staging: both changed
  .ai-aftifacts/specs/spec-todo-cli/stories/setup-readme-add-readme.md; merge main into staging by hand,
  push staging, and start again`. No health problem, no Escalation, no inbox item: the line exists only
  in `logs/runner.err.log`.
- **Cause:** the setup PR (J13) carried the Story spec to `main` at `status: 'in-review'`; `staging` added
  the same file at `status: 'draft'`. Both sides added it (`add/add`), so the sync conflicts. AD-7 moves
  the `main_sha` cursor on sight and retries only on the DM's `celestia request sync-staging`, which the
  runner refuses with `CF611` (J10). The Setup Story's `done` (AD-6, AD-7) is never written.
- **Effect:** after the first setup merge, no later `main` change (Blueprint Change PR, Proposal, setup PR)
  reaches `staging`, and the Story stays not done. The User is never told.
- **Spec impact:** Story 9.4 as approved (branch from `main`) does not fix this: a setup branch cut from
  `main` still adds the spec file to `main`. The setup PR must not carry the Ticket Tree file, or the sync
  must resolve a Ticket Tree status line to `staging` plus `done`, and a refused sync must reach the User.
- **Workaround:** 15:11 the operator merged `main` into `staging` by hand, resolved the spec to `status:
  'done'`, and pushed `staging` (`0063c6f`).

## J15 — No Role asks the Review Lead to review an in-Epic Plan PR (High)

- **Seen:** refresh Plan PR #38 opened 15:13. PO 15:14: *"It merges once the Review Lead approves it …
  I'm waiting for the Review Lead's verdict."* DM 15:13:59: *"I'm waiting on the Review Lead's approve
  verdict … I'm not nudging Neuvillette, to avoid a duplicate review request."* The Review Lead had no
  message since boot (14:45); no `dm-*review-lead*` channel exists. The court sat idle.
- **Cause:** skill contract gap. `factory-po/SKILL.md:361-363` asks the DM for the merge *after* the
  verdict; `factory-delivery-manager/SKILL.md:366` asks the Review Lead only for Retro PRs and Story PRs;
  `factory-review-lead/SKILL.md:91` is woken only for a Story PR. The runner path exists
  (`execute_request_usecase.py:850`).
- **Workaround:** 15:17 the operator told the DM in its pane to ask the Review Lead.

## J16 — A Story no Holdout Scenario covers can never pass the review gate (Blocker)

- **Seen:** `todo-cli.1` (package, store, entry point) passed every acceptance criterion at `b24b17a`;
  the Validator and the DM agreed to record no holdout result, since all four scenarios test CLI commands
  that later Stories build. DM 15:35:28 parked it: *"Cannot clear review as a package-only Story: gate
  needs a passing Scenario per Story and SHA."* Stories 2-4 depend on it, so the Feature stopped.
- **Cause:** `review_packet.py:43-45` refuses `CF304` when no `holdout.result` exists at the SHA. The
  contract lets that record carry an acceptance criterion instead of a scenario
  (`03-ingress-api/rpc/agent.holdout.result.md:23`, `02-factory-records/holdout.result.md:29`), but
  `factory-validator/SKILL.md:94-95` teaches only scenario records, and the refusal text ("no Holdout
  Scenario ran") never mentions criteria.
- **Workaround:** 15:37 the operator told the App Validator in its pane to record each proven criterion
  with the `criterion` field.

## Note — a setup PR cut from `main` is clean

- Setup PR #41 (`todo-cli.setup-pr-template`): the Lab 2 Dev cut its branch from `origin/main` by hand;
  the PR holds 1 commit and 1 file (`.github/pull_request_template.md`), no Ticket Tree file. This is the
  shape Story 9.4 needs: branch from `main` and carry only the product files, so J13 and J14 cannot occur.
  Merged by the User at 15:37. Open: whether the runner writes the Story's `done` on the next sync.

## J17 — The runner refuses a criterion result, against its own contract (Blocker)

- **Seen:** App Validator (lab-1), 15:37: four `celestia holdout result` calls for `todo-cli.1` at
  `b24b17a` with `criterion` and no `scenario_id`; each answered
  `{"status":"invalid","code":"CF101","message":"scenario_id: a result names its scenario_id"}`.
- **Cause:** `modules/story/models/requests/holdout_result_request.py:23` declares `scenario_id: str` as
  required and reads no `criterion`, while `P_HOLDOUT_RESULT.schema.json:27-30`,
  `03-ingress-api/rpc/agent.holdout.result.md:23` and the CLI `--help` allow exactly one of the two.
- **Effect:** with J16, a Story that no Holdout Scenario covers can never reach review. The J16 workaround
  failed.
- **What the court did:** the PO opened Plan PR #42 (15:37) to fold `todo-cli.2`-`.4` into `todo-cli.1`,
  so the holdouts apply to one Story that builds the whole PRD, and asked the Review Lead for the review
  (J15 did not repeat). The plan loses its small Stories to get around a runner defect.

## J18 — An exclude pathspec counts as a holdout read and marks the session for good (Medium)

- **Seen:** PO, 15:38:14, `git diff --stat ec76255 origin/main -- . ':!.ai-aftifacts/planning-artifacts/holdouts'`
  refused `CF203 Holdout Scenarios are hidden from your Role`; `guard.alert rule: holdout-read`. The
  pathspec excludes the folder; nothing was read.
- **Effect:** the registry now holds `holdout_read: true` for the PO session. By AD-10 the resume path
  refuses such a session for every Role but the App Validator, so a later restart loses the PO's whole
  context because of a false alert. The PO also stored the over-broad lesson "Never name the holdouts
  folder on a command line".
- **Fix direction:** the tripwire tells an exclude pathspec (`:!`, `:(exclude)`) from a read before it
  marks the session.

## Confirmed again — V1, third Agent

- PO, 15:43: `python3 - … <<'EOF' … EOF` then `celestia push --branch plan/todo-cli-one-story` in one
  command; the push waited on its stdin socket 2 min 48 s (pid 57848). Killed by the operator. Lab 2's Dev
  had stored the lesson at 15:38; the PO had not, since lessons are per Agent.

## Confirmed again — V1, hits four and five; V4 again

- 15:58-16:01: Dev `celestia pr open` (pid 67797) and PO `celestia handover write` (pid 67951), stdin fd 0 a
  `unix` socket for both, caught by `court_watch.sh` as `STUCK`. Killed by the operator; both Agents were
  told the JSON heredoc form. V1 hit five calls on four Agents in this run.
- `todo-cli.1` (the whole PRD after Plan PR #42) passed every acceptance criterion and every Holdout
  Scenario at `d247a1e` (15:56), but the build session ended before its PR (V4, J11); the DM parked and
  re-claimed the Story at 15:58 only to start a Dev session that opens the PR.

## V1 trigger refined — any `<` in the command, not only a heredoc

- **Seen:** PO, 15:59:10 and 16:02:11, `celestia handover write --request-id … --text "… (fix Story titled
  'fix: <title> (#n)')."`: no heredoc, not in the background, stdin fd 0 a `unix` socket; stuck 2 min 48 s
  (pid 69303), killed.
- **Proven on the host Claude Code:** `echo "a fix: <title> here"` gets a `unix` socket on fd 0;
  `echo "a fix: title here"` gets `/dev/null`. Claude Code skips its `< /dev/null` whenever the command
  text holds `<`, even inside quotes.
- **Effect:** the Role skills are full of `<id>`, `<slug>` and `<title>` placeholders that Agents copy into
  their texts, so V1 strikes far beyond heredocs. Story 9.2 covers it: a call with flags never reads stdin.
- **Corrected:** `SPEC.md` CAP-2, `agent-commands.md` Input row, and the `STUCK` row of the UAT guide.

## J19 — After a PR-only Dev session, nothing tells the DM the PR exists (High)

- **Seen:** `court_watch.sh` reported `SILENT for 180s` at 16:09, every Agent idle. The Dev opened PR #40
  at `d247a1e` at 16:02 and ran `final-save`; the DM said at 16:03:58 *"I'll give the Dev a few more
  minutes, and then I'll recheck"*; `todo-cli.1` stayed at `claimed`.
- **Cause, three parts:**
  1. the head `d247a1e` already had a build-result (15:56:34), so the runner wrote none, rang nobody and
     did not end the Dev session;
  2. the Dev sent no message: `contacts.json` has `may_message` lists for the five shared Roles only, no
     list for any Lab Agent, and the DM's list does not name `lab-1-dev` (AD-3: the DM must add them with
     `celestia contacts set`);
  3. the DM promised a recheck in minutes, but Agents keep no timers (AD-12) and nothing woke it.
- **Spec impact:** CAP-3 as corrected (no result until the PR holds `HEAD`, then wake the DM and the App
  Validator) closes part 1. Parts 2 and 3 need a Lab-contacts rule at `lab-create` and a skill rule:
  never promise a timed recheck; wait on an inbox item.
- **Workaround:** 16:10 the operator told the DM in its pane that PR #40 is open and validated.

## J20 — A Dev session that ran `final-save` stays alive and blocks the re-dispatch (High)

- **Seen:** `SILENT for 180s` at 16:14. The DM, 16:11:15: *"Noelle's session ended after her final-save
  … the reconcile pass should re-dispatch a `claimed` run that has no live Dev"*. Noelle (pid 67319) was
  still alive and idle; `todo-cli.1` stayed at `claimed`.
- **Cause:** `final-save` records the save; it ends no session unless a stop is in progress. The runner
  stops a Dev session on a written build-result (`read_build_result_usecase.py:104-106`), and none was
  written for the same head (J19). `ReconcileRunsUseCase` re-dispatches only a `claimed` run with no live
  Dev session, so it does nothing while the idle session lives.
- **Also seen:** the App Validator's move `claimed → validating` refused `CF302`; the PR-only Dev session
  never made its boot move `claimed → building`.
- **Workaround:** 16:15 the operator told Noelle in her pane to read the DM's new Story note and act on it.

- **Second hit, 16:15-16:18:** after Noelle moved `claimed → building`, the runner again wrote no result
  for the same head; `SILENT` at 16:18. The operator told the App Validator to move the run at 16:19.

## J22 — No Agent can read why a CI check failed (High)

- **Seen:** 16:19 the Review Lead's `reviewing` move refused `CF304` with `factory-quality: failure,
  factory-quality/coverage-changed-lines: failure`. The App Validator's local run at the same head was
  clean (35 tests, diff-cover 100 % against 80). DM, 16:19:59: *"I cannot read CI logs from my Role (no
  gh, no record file for checks). Can you read the failing job's output …?"* The DM held the Story rather
  than spend one of its three Lab loops blind; the Operations Director rebuilt the check locally.
- **Cause:** the refusal and the health digest carry only check names and conclusions. Agents have no
  GitHub access by design (D12), and the tripwire also blocks `gh run` (J2), so the failing step's output
  reaches no Agent.
- **Fix direction:** the runner puts the failing check's summary and the last lines of its output into the
  `CF304` refusal and into an inbox item for the DM.

## J21 — A Quality Contract value can come from a stderr warning (Blocker)

- **Seen:** PR #40 failed `factory-quality/coverage-changed-lines` in CI at 100 % coverage (16:19). The
  Operations Director replayed the check the way CI runs it and got `success, 51668 >= 80`: the value is
  the tail of `uv`'s warning `VIRTUAL_ENV=…/environments-v2/quality-app-dd3835419aa51668 does not match the
  project environment`, not coverage.
- **Cause, verified in the Factory source:** `runtime/celestia/apps/quality_app.py:223`
  `return completed.returncode, f"{completed.stdout}\n{completed.stderr}"`, and
  `quality_contract.py:239-242` `last_number` takes the last number of that whole text. `quality.toml`
  promises the value is "the last number on stdout".
- **Effect:** every `min`, `max` or `no-new` check can pass or fail on a hash. Here it failed in CI and
  passed locally. No Story PR could reach review; NFR-5's gate is not deterministic.
- **My earlier guess was wrong:** the missing `--compare-branch` in the python preset
  (`installer/presets/python/quality.toml:13`) did not cause this failure. It stays a smaller open point.
- **What the court did (UJ-4):** the Operations Director opened Proposal PR #43 to `main` with the one-line
  fix (stderr first, stdout last), evidence, metric (SM-4) and past cases; the User merged it at 16:25.
  The same fix is needed in the Factory source.

## Confirmed again — V1 blocks a runtime-update restart

- 16:24-16:27: Operations Director, `celestia memory add <<'JSON' … JSON` then `celestia memory list` with
  no input; the list waited on its stdin socket 2 min 52 s (pid 80382). Meanwhile the runner deployed
  runtime `dd23d25` (16:25:31) and restarted the other shared Agents at their safe points; Asmoday stayed
  `busy` on the stuck call and could not reach its safe point. Killed by the operator. Count in this run:
  7 stuck calls on 5 Agents.
- 16:27-16:30: App Validator `run set --to validating` stuck 2 min 48 s (pid 83786). Count: 8 calls on 6 Agents.

## J23 — Every added dependency is flagged "unplanned", so the PR turns Silver (High)

- **Seen:** PR #40 graded Silver at `ed61eff` (16:33), flags `unplanned-dependency at pyproject.toml;
  unplanned-dependency at uv.lock`. The tools it adds (`ruff`, `mypy`, `pytest`, `pytest-cov`,
  `diff-cover`, `import-linter`) are the ones Blueprint Change PR #36 planned in `design.md`, Toolchain.
- **Cause:** `shared/domain/rules/risk_flags.py:84-102` `dependency_flags` raises `UNPLANNED_DEPENDENCY`
  for every name the head manifest has and the base lacks; it never reads the Blueprint.
- **Conflict:** FR-33: "Not risk flags (still Gold): … adding a dependency the Blueprint plans."
- **Effect:** every Story that adds a package waits for the User; SM-4 (hands-off merges) falls.

## J24 — The Silver Escalation quotes no code and recommends nothing (Medium)

- **Seen:** issue #44 (`evidence/uj2-escalation-44.txt`): the flags name two files, no code is quoted, the
  recommendation is *"Read every flag; approve only when its risk is acceptable"*, and the header reads
  `[runner · Delivery Manager]`.
- **Conflict:** FR-33 (the grade, the risk flags, and the code each flag is about, quoted inline), FR-20
  (never a file alone), FR-17 (a recommendation).

## Confirmed again — J5 on the Silver approval

- 16:34:46 the runner turned the User's comment on Escalation #44 into a `user-reply` item for the DM,
  with the link only. DM 16:35:06: *"I can't read what the User wrote … Please paste it here."* It then
  waited in its pane (J8 pattern); `SILENT for 300s` at 16:40. The DM refused to guess the User's words,
  which is right for a Decision Record. The operator pasted the answer into the DM pane at 16:41.

## J25 — A quick-flow Retro PR can never merge (High)

- **Seen:** Retro PR #45 (`spec-todo-cli`, adds only `RETROSPECTIVE.md`) approved by the Review Lead at
  `e57d3f2` (16:49); the merge request was refused `CF412` naming `sprint-status.yaml`.
- **Cause, verified in the Factory source:** `shared/domain/rules/retro_pr_only.py:46-47`
  `if DM_SPRINT_STATUS not in tree: return DM_SPRINT_STATUS` refuses whenever the file is absent from
  the head. A quick-flow unit never has `sprint-status.yaml` (AD-6), so the check meant to stop a
  deletion stops every quick-flow retro.
- **Effect:** a quick-flow work unit cannot close; the FR-35 restart of the DM and the Review Lead at the
  unit boundary never runs.
- **What the court did (UJ-4):** the Operations Director opened Proposal PR #48 with the fix (refuse only
  when the PR changes the file and the head lacks it); the User merged it at 16:52. The same fix is needed
  in the Factory source.

## J26 — A merged runner fix never reaches the running runner (High)

- **Seen:** Proposal PR #48 merged 16:52; the runner deployed runtime `5d0b470` at 16:52:29 with the fixed
  `retro_pr_only.py:47`. The DM's next merge request for Retro PR #45 (16:56:16) was still refused `CF412`.
  The runner process had started at 14:45:25 and ran from the User's checkout, whose copy still held the
  old line 46 (J7).
- **Cause:** AD-9 deploys `.factory-runtime/` after a `main` merge and AD-1 restarts Agent sessions on the
  new SHA; nothing restarts the runner process itself, so runner code from a Proposal (FR-25) never runs
  until the User starts the Factory again.
- **Workaround that worked:** 17:00 the operator re-ran `celestia start`; the job was reloaded from the
  deployed runtime (`runtime/5d0b470…/runner_app.py`), the runner restarted at 17:00:10, and the five live
  shared Agents were kept. This also ended J7 for the run.
- **Noise seen in that `start` answer:** three Role worktrees "not reset to origin/staging" because they
  hold their own commits, and `lab-1-dev messaged "a46481fc91d6fb311", but no Agent has that display
  name`.

## Confirmed again — V1 on an active-compaction checkpoint

- 16:56-16:59: DM `celestia handover write --scope checkpoint …` (pid 1687) waited on its stdin 2 min 56 s;
  a checkpoint is the step AD-1 waits for before it compacts. Killed by the operator. Count: 9 calls on 6
  Agents.
