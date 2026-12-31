# Epic 11 plan: Stories 11.3, 11.4 and 11.5

Read at commit `15f2b0cc`. No test ran, except the design check `check_settings.py` (0 problems). The VM did not start.

Short names in this report:

- `PT <path>` = `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest <path>` from the worktree root.
- `NT` = `node --test "installer/**/test_*.mjs"`.
- `R` = `runtime/celestia`. `skill tests` = `R/shared/files/repositories/test_*skill*.py`.
- `plan` = `sprint-change-proposal-2026-12-30-pr-grades-and-blueprint-review.md`. `designs` = the design package.
- "Stand-in" = a UAT on the VM with the real `celestia` CLI and runner, and a fake `gh`. "Real Agent" = a UAT on the VM with real Claude Code turns.
- The command of a VM case: `tart-box start`, sync the tree (`AGENTS.md` section 15), then the commands of the case file, then `tart-box stop`.

## 1. Order

**The order 11.3, 11.4, 11.5 is right.**

- 11.5 needs 11.3. Its rule "a change that only the User may merge has its own PR" uses the short list of 11.3. Both change the Operations Director skill and the merge of a Proposal.
- 11.4 needs no code of 11.3 or 11.5.

**11.4 cannot run beside 11.3 with no shared files.** The shared files are:

| File | 11.3 | 11.4 |
| --- | --- | --- |
| `skills/factory-operations-director/SKILL.md` | who merges a Proposal | research text |
| `skills/factory-review-lead/SKILL.md` | send back a weaker rule, if the text changes | `requires-skills`, research text |
| `docs/setup-guide.md` | the key and the upgrade part | research, if the guide names it |
| `tests/uat/test-plan.md` | new and changed cases | new cases |
| `sprint-status.yaml` | status line | status line |

The parts of these files differ, so a merge is easy. But the VM and its scratch home are one shared resource. The gain is small, because both Stories are light. Build them one after the other.

**Do one part of 11.4 early:** the test of the web tools on Claude Code 2.1.308. It needs no product code. If it fails, the User must decide (`plan:240`). Run it while 11.3 is built.

## 2. Story 11.3: Factory PRs merge without the User

**Size: light.** The merge path exists. The Story shortens one list, changes one default, and corrects texts and VM cases.

### State today

| # | Criterion | Today | Missing |
| --- | --- | --- | --- |
| 1 | Factory code, a skill, a Profile or `_bmad/custom/` merges after the approval and the start check | A skill and `_bmad/custom/` pass already when the switch is on: `protected_path.py:54`. The start check runs: `merge_proposal_usecase.py:114` | The list keeps about 50 code paths and all of `config/**`, so also Profiles and term sets, for the User: `protected_path.py:58-125`, `".factory-runtime/config/**"` at `:62` |
| 2 | A User-only path gets `Manual` and `CF202` with the path | Works: `watch_github_usecase.py:890`, `merge_proposal_usecase.py:104` | Name `config/factory.toml` and `config/quality.toml` in the list |
| 3 | The Review Lead sends back a weaker approval, permission or budget rule | The text exists: `skills/factory-review-lead/SKILL.md:168` "It weakens a rule that protects the User: an approval, an Agent permission, a guard, a budget limit or a check." A prose test holds it: `test_review_lead_skill_verdict.py:91` | Say that the runner no longer stops Factory code. The skill says today "the runner stops only the files it knows" |
| 4 | A new install has `true`; an installed product keeps its value | `false` in `runtime/config/factory.toml:20` and `R/shared/domain/entities/config.py:82`. The installer keeps an existing `factory.toml` (`installer/install.mjs`, "written only when absent") | The two defaults. A product with no such key: open question Q1 |

### Design contract files

| File | Change | Covered by the plan? |
| --- | --- | --- |
| `06-data-modeling/factory-config.schema.json:91` and its runtime copy | "default false" → "default true" | Yes. `plan:59` "its default becomes `true`"; `plan:113` names `factory-config.schema.json` |
| `06-data-modeling/factory-config.example.toml:22` | the same words | Yes. `plan:245` "the example files … change in the Story that builds them" |
| `configuration.md:33`, `shared-domain.md:60`, `github.md` label part, AD-9, AD-16, AD-22 | none: they hold the new rule already | — |

### Proof

| # | Lowest level | Command |
| --- | --- | --- |
| 1 | Unit | `PT R/shared/domain/rules/test_protected_path.py R/modules/delivery/usecases/test_merge_proposal_usecase.py R/modules/observing/usecases/test_watch_github_usecase.py` |
| 2 | Unit | the same command |
| 3 | Unit for the text; **real Agent** for the judgment | `PT R/shared/files/repositories/test_review_lead_skill_verdict.py`. A unit test cannot prove that the Review Lead sees a weaker rule |
| 4 | Unit and installer | `PT runtime/config/test_default_config.py R/shared/config/test_load_config.py` and `NT` |
| 1, 2 | Stand-in, once | `TC-9.30-01` after its change |

Three VM cases break and must change in this Story:

- `TC-9.30-01`: PR 73 changes `protected_path.py` and expects `Manual`. That file is free after 11.3. Use `config/quality.toml`.
- `TC-pq-03`: PR 63 expects `Manual` because the switch is off by default.
- `TC-11.1-01`: it checks that the config says `director_merges_proposals = false`.
- `tests/uat/harness/story-3-7/setup.py:78` can only set the switch to `true`. It must also set `false`.

## 3. Story 11.4: every Agent can research

**Size: light**, when the web test on 2.1.308 passes. If it fails, the Story stops for the User.

### State today

| # | Criterion | Today | Missing |
| --- | --- | --- | --- |
| 1 | `WebSearch` and `WebFetch` run for all seven Roles, also in a subagent | No `allow` list has them: `runtime/settings/*.json:14`. The hook answers `CF201` for a tool outside the list: `answer_permission_request_usecase.py:32` | Two entries in 7 files. Proof that a subagent gets them |
| 2 | A Lab Agent researches a small question itself | No text. `skills/factory-dev/SKILL.md:131` and `skills/factory-validator/SKILL.md:140` go from "look it up" to a Help Request | A text in both skills |
| 3 | Bigger research: Help Request, subagent of the Delivery Manager, answer with sources | The Help Request works. `skills/factory-delivery-manager/SKILL.md:624` allows `--reply wait` | A text in three skills |
| 4 | The App Validator puts no Holdout Scenario text into a search or a web address | `skills/factory-validator/SKILL.md:43` names a message, a Channel, a Wiki, a Diary and a PR. It names no search | One sentence |
| 5 | The install check names a missing `bmad-deep-recon` | Works through the Operations Director: `skills/factory-operations-director/SKILL.md:4`, `R/shared/transports/cli/install_check.py:112` | The skill name in the other six Roles, so each Role worktree is checked too |

One more thing is missing and no criterion names it. `bmad-deep-recon` writes to `{planning_artifacts}/research` (`customize.toml:33`). The Factory guard lets a Lab Agent write there. The file would then enter the Story PR. The plan forbids that (`plan:82` "The research files go to the scratch folder of the session, not into a PR"). The skill text must give the scratchpad as the output folder.

### Design contract files

| File | Change | Covered by the plan? |
| --- | --- | --- |
| `05-claude-code-integration/settings/dev.settings.json:9` | two entries in `allow` | The behavior yes: `plan:80` "All seven Roles get `WebSearch` and `WebFetch`". **The file is not named** in `plan:113` or `plan:245` |
| `01-project-structure/configuration.md:236` | the row `permissions.allow` | Yes. `plan:113` names `configuration.md` |
| `01-project-structure/README.md:90` | only if the Story ships a `bmad-custom/bmad-deep-recon.toml` | **Not covered.** Avoid it: use skill text |

### Proof

| # | Lowest level | Command |
| --- | --- | --- |
| 1 | Unit for the list; **real Agent** for the tools and the subagent | `PT R/shared/domain/rules/test_render_settings.py R/modules/guarding/usecases/test_answer_permission_request_usecase.py`; `uv run --with jsonschema python tools/check_settings.py` from `designs/`. Then a new VM case |
| 2 | Unit for the text; **real Agent** for the choice | `PT R/shared/files/repositories -k skill` |
| 3 | Unit for the text; **real Agent** for the round trip | the same |
| 4 | Unit | the same |
| 5 | Unit; stand-in by `TC-9.6-01` | `PT R/shared/domain/rules/test_skill_check.py R/shared/transports/cli/test_install_check.py` |

**What can stop the VM proof:** the guest signs in with a key of a LiteLLM proxy (`AGENTS.md` section 15). No document says that this route serves `WebSearch`. If it does not, criterion 1 is BLOCKED there, and that is not a fault of the Story. Record which of the two refused: the permission, or the model route.

## 4. Story 11.5: work of the same kind shares one PR

**Size: full plan.** Nine criteria, five parts of code, contracts and four skills. Build it in this order, one commit each: (a) Wiki, (b) one open PR, (c) list of changes, (d) `refresh-refs`, (e) skills and VM cases.

### State today

| # | Criterion | Today | Missing |
| --- | --- | --- | --- |
| 1 | One Wiki publish per local day; a merged Retro PR opens none | Each change publishes: `publish_wiki_usecase.py:38` compares the content only. A Retro PR publishes: `execute_request_usecase.py:1057`, `:1084` | The day of the last merge in `registry/wiki-publish.json`; remove the two calls and `:1600` |
| 2 | A second Factory change is one more commit on the open Proposal PR | "Keep one Proposal to one small change": `skills/factory-operations-director/SKILL.md:398`. Nothing in the code stops the shared PR | Skill text. Where the evidence of the second change goes: open question Q3 |
| 3 | A User-only change, or an urgent repair, has its own PR | The skill says it for the User-only change (`### Merge a safe change`) | The urgent repair |
| 4 | `pr open` refuses a second Plan PR of a unit with `CF101` | `open_pr_usecase.py:118` looks for the same branch only | The check, and a rule that finds the unit of a PR. `_affected_units` (`:192`) sees new or moved units only, not a change of a Story |
| 5 | The same for a Blueprint Change PR of the same Role and grade | No check | The check. `pr_owner` (`github_writes.py:199`) gives the Role, `blueprint_grade` the grade |
| 6 | One row per change; the User can undo one row | One row per PR: `change_issue.py:119` drops a second row of a PR. `merge-proposal` takes one `change` and one `reason`: `merge_proposal_usecase.py:79` | The list `changes`; the text of the undo with a row; the replay of an old record (`reconcile_runs_usecase.py:44`). A PR the User merged: open question Q2 |
| 7 | `celestia request refresh-refs` writes the hashes on `staging` in one commit | Not built. The action is in no list: `BUILT_ACTIONS` `execute_request_usecase.py:195` | The command. The parts exist: `section_hash`, the line edit of `approved_by.py:14`, the push of `sync_staging_handler.py:208` |
| 8 | A Story the PO did not confirm keeps its hash and stays `stale-blueprint` | The grade works: `pr_grade.py:30`, `execute_request_usecase.py:895` | The command changes only the named Stories |
| 9 | One setup Story holds all known setup work of a unit | The skill says the opposite: `skills/factory-po/SKILL.md:314` "Plan one `kind: setup` Story for each failed check". Its test pins it: `test_po_skill_setup_stories.py:31` | The skill text and its test |

### Design contract files

| File | Change | Covered by the plan? |
| --- | --- | --- |
| `03-ingress-api/_api.json`, `agent.request` | action `refresh-refs`, the Story ids, the caller `po`, `changes` in place of `change` and `reason` | Yes. `plan:102` "asks the runner with `celestia request refresh-refs`"; `plan:103` "Each change keeps its own row"; `plan:245` names the file. AD-16 fixes `changes` |
| `_api.json`, `agent.pr.open` | the `CF101` text | Yes. `plan:223` "`celestia pr open` refuses a second one `CF101` and names the open PR" |
| `02-factory-records/_catalog.json`, `P_REQUEST_SUBMITTED.schema.json` | the same fields in the record | Yes. `plan:245` "the schemas, `_api.json`, `_catalog.json`" |
| `06-data-modeling/_common.schema.json:208` `RequestAction` | `refresh-refs` | Yes, as one of "the schemas" (`plan:245`) |
| `06-data-modeling/change-issues.*` | none, or a note: the rows of one PR can repeat its number | Yes. `plan:113` names it |
| `01-project-structure/modules.md:178` | remove "`PublishWikiCommand` `{reason: retro}`" | Yes. `plan:92` "A merged Retro PR starts none"; `plan:113` names the file |
| `04-egress-api/github.md` | the caller `OpenPrUseCase` of the list of open PRs | Yes. `plan:113` names it |
| `04-egress-api/git.md` | a row for the commit of the hashes on `staging` | **Not covered.** `git.md` is in no list of the plan. AD-19 holds the rule itself |
| `error-codes.md` | none expected: `CF101` is general | — |

### Proof

| # | Lowest level | Command |
| --- | --- | --- |
| 1 | Unit, with two local days | `PT R/modules/publishing R/modules/delivery/usecases/test_execute_request_usecase.py -k wiki`. Stand-in: a second change on one day opens no PR (`TC-7.7-01`). A day change cannot run on the VM without a clock change |
| 2, 3 | Unit for the text; **real Agent** for the choice | `PT R/shared/files/repositories/test_operations_director_skill_proposals.py` |
| 4, 5 | Unit; then stand-in | `PT R/modules/github_writes/usecases/test_open_pr_usecase.py` |
| 6 | Unit; then stand-in | `PT R/modules/delivery/usecases/test_merge_proposal_usecase.py R/modules/delivery/usecases/test_report_changes_usecase.py R/modules/delivery/usecases/test_reconcile_runs_usecase.py`. The undo itself needs a **real Agent** |
| 7, 8 | Unit; then stand-in, because the scratch origin is a real git repo | `PT R/modules/delivery/usecases R/shared/domain/rules/test_blueprint_drift.py` |
| 9 | Unit for the text; **real Agent** for the plan | `PT R/shared/files/repositories/test_po_skill_setup_stories.py` |

After each contract change, from `designs/`: `python3 tools/render_records.py`, `python3 tools/render_api.py`, then `check_records_negative.py`, `check_api.py`, `check_data.py` and `check_gh.py` as `tools/README.md` names them.

No e2e test covers a merge today: `tests/e2e/test_factory_lifecycle.py` holds the start, the pause and the stop. The unit tests and the stand-in cases cover these Stories. A new e2e test is not needed.

## 5. Criteria that need a real Agent on the VM

- 11.3: criterion 3, the Review Lead sends back a weaker rule.
- 11.4: criteria 1, 2 and 3.
- 11.5: criteria 2, 3 and 9, and the undo of one row in criterion 6.

If the guest cannot run a real turn, write the case and mark it BLOCKED with the missing part, as `AGENTS.md` section 9 says. The text tests stay the only proof then. Say so in the Story spec.

## 6. Postponed items (`deferred-work.md`)

| Item | Story | State |
| --- | --- | --- |
| "The runner's loop publishes the Wiki before it commits the state, so one unmergeable Wiki PR stops every `state:` commit" (`spec-8-1`) | 11.5 | **Unlocked.** Its own text says "Unblocks: the next Story that touches `publishing`". Small: `publishing_controller.py:30-32` |
| "`ExecuteRequestUseCase` grew to 1,654 lines … split it" (`epic-5-retro`) | 11.5 | Stays blocked: it needs a refactor Story of its own. The class has 2644 lines now. 11.5 must not make it bigger: use a class for `refresh-refs` |
| "Add `bronze_approver` to the harmless Factory switches" (`spec-11-1`) | 11.3 touches the same setting | Stays blocked. AD-16 and `shared-domain.md:68` list the switches, and the plan does not hold this change. It needs a yes of the User |
| "A Role worktree whose commit reached `main` through a User-merged PR … stays on `worktree-stale:<role>`" (`spec-1-20`) | 11.3 | Stays blocked: it needs a new record. It gets rarer, because the runner merges more of these PRs |
| "A relaunch leaves a Role worktree on its named branch after that branch was squash-merged" (`spec-installer-guards-local-changes`) | 11.5 | Not unlocked. It matters more now: a new commit on a merged day branch would open a PR with old changes. The skill must say: after a merge, start a new branch |
| "The PO's ordinary row still grants the Blueprint globs on `plan/*`" (`spec-3-7`) | none | Stays blocked: it needs a design pass on the hook |

## 7. Risks

### Security

1. **Web text as an instruction (11.4).** An Agent with web access also holds `Bash`, `Write` and `Edit` with no question. A bad page can try to give it orders. Only skill text stops that. Put the rule in all seven skills, and keep the research in a subagent for the five shared Roles. `bmad-deep-recon` gives its own subagents the brief only.
2. **Holdout Scenario text in a search (11.4).** The App Validator reads the holdouts and gets a web tool. No guard looks at the text: the `PreToolUse` matcher (`runtime/settings/validator.json`) has no web tool. The plan accepts this (`plan`, section 7). Do not add a guard without a yes of the User.
3. **A Factory PR that weakens an approval (11.3).** After 11.3, two Agents can change the merge code itself, for example `protected_path.py` or `merge_proposal_usecase.py`. The start check proves only that the runtime starts. The Review Lead text is the one barrier before the merge. This is an accepted limit of the plan. It makes criterion 3 the most important one of 11.3: test it with a real Agent and a change that hides the weaker rule in a harmless summary.
4. **The short list also changes Blueprint Change PRs.** `user_only_path` uses one list for both kinds. With `bronze_approver = "factory"`, a `blueprint/` PR with a file of Factory code can merge: the grade is Bronze and the path is free. AD-9 allows it ("For every other path its grade … decide"). The start check still runs. Hold it in a test.

### An installed product

1. `Manual` stays on Proposals that are open at the upgrade. The runner never removes the label. The upgrade guide must say it.
2. A product with no `director_merges_proposals` key changes its behavior: Q1.
3. A new runtime can run before the Agents read the new skill text. An old Operations Director then sends `change` and `reason`, and gets `CF101`. The message must name `changes`.
4. A `request.submitted` record of the old release can wait for its replay at the upgrade. The replay must turn `change` and `reason` into a list with one entry, or the merge is lost.
5. `registry/wiki-publish.json` of the old release has no day. Read that as "not published today". One extra Wiki PR on the day of the upgrade is possible.
6. Agents get the web tools only after their session starts again, because the settings file is written at the launch.

### Behavior

1. A commit of `refresh-refs` moves `staging` in `factory-plan.yaml`. Each open Plan PR and Retro PR is then stale (`CF402`), because AD-16 keeps the narrow rule for them. The PO must rebase its open Plan PR after each refresh. The skill must say it: refresh first, then push the Plan PR.
2. A grade is final for one SHA (`execute_request_usecase.py:502`). When a Story PR got Bronze `stale-blueprint` and the PO confirms it later, the same SHA stays Bronze. The Lab must push a new commit. The order "confirm, then grade" avoids it. 11.5 makes the confirm faster, so this shows more often.
3. A shared PR collects changes. Each new commit needs a new verdict, and for a Blueprint change a new review.
4. An open Gold Blueprint PR can become Silver by a later commit. `pr open` does not see that, because the PR exists already. Two Silver PRs are then open. Accept it, and let the skill say: keep one grade in one PR.

### Documents that conflict

| Conflict | Which wins | Who corrects it |
| --- | --- | --- |
| `modules.md:178` sends a Wiki publish after a Retro PR; `modules.md:227`, `:233` and AD-4 say none | AD-4 | 11.5 |
| `factory-config.example.toml:22` and the schema say "default false"; `configuration.md:33` and AD-22 say `true` | AD-22 | 11.3 |
| `epics.md:161` still says that the Wiki publishes after each merged Retro PR | Epic 11, `epics.md:3044-3045` | the leader, with the User |
| AD-16 lists eight harmless switches; the code and `shared-domain.md:68` list nine (`warn_on_battery`) | the spine wins by rule, but the ninth is a later User change | the User: a small text change in AD-16, together with `bronze_approver` |
| `configuration.md:236` lists `Bash`, `Edit`, `Write`; the templates also hold `Read`, `Grep`, `Glob` | the code | 11.4, in the same row |
| `README.md:64` says that the User approves the improvement PRs | FR-25 | 11.3 |

## 8. Open questions

### Q1. What is `director_merges_proposals` in a product that has no such key?

- **Evidence:** criterion 4 of 11.3 says "An installed product keeps its own value". The key came with release 0.9.0. A product installed before that has no key and runs on the code default, `false` (`R/shared/domain/entities/config.py:82`). FR-25, AD-9 and AD-22 say "default `true`". The criterion does not say if "no key" is a value.
- **Options:**
  1. No key means `true`. The upgrade guide says it, and says how to keep the old behavior: set `false`.
  2. No key means `false`. Only the template of a new install says `true`.
- **Recommendation:** option 1. It is what the PRD and the spine say.
- **Kind:** option 1 is a detail. Option 2 changes FR-25, AD-9, AD-22 and `configuration.md`.

### Q2. How many rows does a Blueprint Change PR with several changes get when the User merged it?

- **Evidence:** criterion 6 of 11.5 says one row per change. When the Factory merges, the rows come from the request. When the User merges, no request exists. The watch writes one row from the Blueprint review (`change_issue.py:139`). The review holds one `before`, one `after` and one `why`.
- **Options:**
  1. One row for the PR, from its review. The review text names all changes.
  2. `celestia blueprint review` takes a list of changes too.
- **Recommendation:** option 1. The User read and merged that PR, so the row is only a reminder.
- **Kind:** option 1 narrows criterion 6, so the leader should confirm it. Option 2 changes the record and the command of 11.2, which the plan does not hold.

### Q3. Where does the evidence of the second Factory change of a day go?

- **Evidence:** FR-25 wants the evidence and the metric of each change. The runner checks the body at `pr open` (`open_pr_usecase.py:264`). A later commit goes into an open PR, and no command edits the body of a PR.
- **Options:**
  1. One `celestia comment` on the PR per added change, with the same sections. It is a rule of the skill; the runner does not check it.
  2. `pr open` on the same branch adds the text to the body. This needs a new GitHub call.
- **Recommendation:** option 1. It needs no new contract, and the Review Lead can send back a change with no evidence.
- **Kind:** option 1 is a detail. Option 2 changes `github.md` and `_api.json`.

## 9. Details the builder decides

- The name of the field with the Story ids in `refresh-refs`. `story_ids` fits `story_id`.
- `refresh-refs` with a Story that is not in the plan, or whose section is gone: refuse and write nothing. A gone section needs a Plan PR.
- A Wiki publish that was cut yesterday and merges today counts for today.
- The grade of the open Blueprint PR in criterion 5 of 11.5 includes its review. So a Gold change does not go into a PR that is Bronze by a conflict.

## 10. Brief check

- Correct: the commit, the branch, the line numbers of the Stories, the last postponed item, the decisions file.
- Not exact: "similar" Stories. 11.2 is a good pattern for 11.5 only. For 11.3 the config part of 11.1 is the pattern. For 11.4 there is none in this Epic; `TC-9.6-01` and the settings tests are nearer.
- To know before any push: section 2.5 of the change plan holds the name of the User's other product. The file is committed on this branch. The current rule "no push" covers it.
