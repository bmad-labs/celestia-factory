# Shared Domain (`celestia/shared/domain/`)

The Enterprise Business Rules layer of the team guide (§1.4, §1.7). Plain Python 3.14, standard library only: no HTTP
client, no subprocess, no file I/O. Every business module imports it; it imports none of them.

## Entities (`entities/`)

Shapes, files and examples: [`../06-data-modeling/`](../06-data-modeling/). Record kinds and writers: canon Record
catalog. An entity holds its own state rules as methods; it never loads or saves itself.

| Entity | Stored in | Rules it holds (who may change what) |
| --- | --- | --- |
| `Record` | every `.factory/` log | Envelope (D6) + kind fields. Immutable once appended |
| `Story` | `factory-plan.yaml` entry + story spec | Plan fields by the PO Agent only; `status` is BMAD's, read from the story spec frontmatter and never from `factory-plan.yaml` (`sprint-status.yaml` is its mirror in the project flow), written by the Dev Agent up to `in-review` / `blocked` and by the runner for `done` (AD-11) |
| `Run` | `runs/<story-id>/` | State = last `run.state-changed`. `move(to, actor_role)` is the only way to change it: refuses a move not in the canon table (`CF302`) or a writer that does not own the target state (`CF303`). `cycles()` → Lab loops and Review Cycles |
| `Session` | `<agent-dir>/sessions.jsonl` + registry | One live process per session id (AD-1); `needs_restart(profile, rss, compactions, age)` |
| `Lab` | `labs.jsonl` | Opened and closed by the runner on the DM's request; at most 2 parked Stories (AD-20) |
| `HelpRequest` | `help/requests.jsonl` | Status from its records. `reply(kind, minutes)`, `move_up(reason)` → the closed step and the next open one, `step_expired(now_awake)` |
| `Escalation` | `escalations.jsonl` | Status from its records. `on_pr`: the question is a comment on its PR (`issue` = `pr`). `answer(decision_id)`, `use_default(now_awake)` (refuses unless `default_safe` and past `deadline`), `close()` |
| `Verdict` | `reviews/<pr>/<sha>.json` | Written once per PR SHA by the Review Lead |
| `Grade` | `runs/<story-id>/grades.jsonl`, `grades/readiness.jsonl` | Computed by the runner only, from results keyed by SHA |
| `Config` | `factory.toml`, `profiles/`, `term-sets/`, `quality.toml` | Read-only; validated at boot by `shared/config/` |
| `EpicRestartAsk` | `registry/epic-restart.json` | One waiting Epic restart: `work_unit`, `story_id` (the unit's last Story; absent while the plan has not read), `requested_at`, `attempts`. Runner only |
| `LoginSession` | `registry/login.json` | One pending `claude auth login` of the Factory config folder: `url`, `started_at`, `deadline`, `state` (`pending`, `expired`, `verified`). Runner only; `expired(now)` decides the deadline. A refused code clears the state when the login child has ended, not stays `pending` |

## Value objects (`types/`)

| Type | Holds |
| --- | --- |
| `AgentId` | A fixed id (AD-2); `role()`, `lab()` |
| `StoryId` | A Factory Story id (AD-6); `flow()` |
| `ChangeExplanation` | What a PR changes and why, for a reader of no source code: `headline`, `before`, `after`, `changes`, `watch_out` (FR-20) |
| `Sha`, `RequestId`, `OutsideActionKey` | Git SHA; idempotency key of a write; `<kind>:<story-or-pr>:<sha-or-seq>` (AD-16) |
| `Money` | List-price USD with its basis (`list`) |
| `AwakeDuration` | Elapsed time with logged sleep intervals removed (AD-12) |
| `GitHubRepo` | `<owner>/<name>`; `slug` = `<owner>-<name>` (`<repo>`), `url` |
| `ProductLayout` | `factory.toml` `[layout]`: the planning, implementation and specs folders, the holdouts folder, one repo-relative glob list per Blueprint part (intent, PRD, architecture, design, spec) and the BMAD file names (`LayoutFiles`), with today's layout as the defaults (`DEFAULT_LAYOUT`). Derives the holdouts folder, `blueprint_parts(base)`, the Protected Blueprint globs, the Ticket Tree and Plan PR paths, the plan index, `sprint-status.yaml` and the `CELESTIA_*` session variables. `from_document` refuses a wrong value naming the key (`CF608` at config load). The one owner of the product layout; passed by constructor, like `MainBranch` |
| `MainBranch` | The branch `factory.toml` `main_branch` names (default `main`), which plays the role of `main` in every AD; `remote` = `origin/<name>`, `remote_ref` = `refs/remotes/origin/<name>`. Refuses a name that is no branch name, or one that equals, holds or sits under a Factory branch (`staging`, `factory/state`, `HEAD`, `story`, `setup`, `plan`, `retro`, `blueprint`, `proposal`, `wiki`), compared case-folded |
| `AppIdentity` | App `slug` and bot user id; commit author name and noreply email |
| `FileChange` | One changed worktree path: `tracked`, `deleted` |
| `FactoryHome` | `~/.celestia/<repo>/` and every runner path under it: `socket`, `runner_lock`, `sessions_file`, `health_file`, `write_journal`, `logs`, `gate`, `state_worktree`, `wiki_worktree`, `factory_root` (= `gate/state/.factory`); `socket_path_fits` (at most 103 bytes) |
| `Caller` | Fixed id, Role and session id of a runner call; none of them for the User |
| `HealthProblem` | `key` (its source, e.g. `timer:publishing.loop`, `config`), `message`, `since` |

## Pure rules (`rules/`)

Decisions that more than one module needs. Input in, answer out; no I/O.

| Rule | Input → output | Requirements |
| --- | --- | --- |
| `pr_grade` | CI results, App Validator results, verdict, risk flags, the Story's drifted Blueprint sections and the Blueprint review at one SHA → `gold`, `silver` or `bronze` + reasons; any drifted section is Bronze (`stale-blueprint`), and so is a review that answers `conflicts` (`blueprint-conflict`). `user_approves`: whether a grade waits for the User | FR-33, AD-16 |
| `blueprint_grade` | changed paths of a Blueprint Change PR, `ProductLayout`, the Blueprint review at the head SHA → `gold`, `silver` or `bronze` + the paths or the conflict that set it. The lowest match counts; a file that is both architecture and technical design is technical design; a file of no part is Bronze | FR-33, AD-16, D34 |
| `risk_flags` | diff, `always_review` globs, the findings of the verdict that are marked `breaking`, Quality Contract diff, and the Story's planned packages (`factory-plan.yaml` `stories[].dependencies`) → list of flags; an added package inside that list raises nothing, and one outside it raises `unplanned-dependency` (RD-8); any other settled finding raises nothing | FR-33, AD-18, RD-8 |
| `readiness_grade` | repo file checks, CI on `staging`, holdout results on the `staging` SHA → `bronze`, `silver` or `gold` | FR-32 |
| `review_findings` | the review threads and the PR comments, with the state GitHub holds → each finding of the Review Lead, settled or not, with who wrote last; the text of `CF415` | FR-10, AD-16 |
| `silver_review` | a Silver PR's reviews and comments, and the `github-watch.json` cursor → the new User reviews and comments, each with the PR number and the time; the `explanation` of the verdict, the risk flags and the changed lines → the text of the approval question, with the code in a closed block | FR-20, FR-33, D21 |
| `can_claim` | Story, plan, running Stories, budget, plan limits, `paused`, the units with a pending Epic restart → `yes` or the refusing code | FR-7, AD-13, AD-20 |
| `touches_overlap` | two `touches` glob lists → bool | AD-20. `touches` holds at least one glob: a docs-only Story names the document it writes, never an empty list |
| `protected_path` | Role, PR kind, path, `ProductLayout` → `allow` or `deny` (AD-9, AD-23 write matrix; `factory_wiki_path` denied to every Agent); the Blueprint globs and Ticket Tree come from the layout, compared case-folded; `story_pr_offenders` also takes the Story's `touches`, which name the design files a Story PR may change | NFR-2, D17 |
| `protected_path.user_only_path` | PR branch, changed paths → for `proposal/`, the first path only the User may merge, or None (AD-9): the User-only list and every path outside the Proposal row; compared case-folded. For `blueprint/`, the first path of the User-only list; its grade decides for the rest | AD-9, AD-16 |
| `blueprint_review` | PR, SHA → the path of the review; the review → its words with the diagram, for the PR comment and the daily issue; the Mermaid source → the reason it is refused (a code fence, an unknown kind) | FR-26, D34 |
| `change_issue` | the rows of one day → title, body and key of the issue `Blueprint Changed — <date>`, one row per change and the diagram of each Blueprint change; the open issues of `change-issues.json` | D32, D34 |
| `open_pr_limit` | the plan, the changed paths and `epics.md` of a Plan branch → the work units it changes; the paths and the review of two Blueprint Change PRs → their grade when both have it; the open PRs → the shared ones that wait, for the daily review | FR-5, FR-26, D34 |
| `holdout_path` | path or `Bash` command text, the layout's holdouts folder → bool | AD-10 |
| `gh_write_command` | `Bash` command text → bool (`gh` write subcommands, `gh api` with a write method, or with a field or a body and no method) | D12 |
| `kill_by_name` | `Bash` command text → bool (`pkill` or `killall` as a command of the line; `kill <pid>` passes) | AD-9 |
| `whole_disk_search` | `Bash` command text, the home folder and the start folder → bool (a recursive search of `/`, the home folder, `~/Library`, photos or other apps' data) | AD-9 |
| `done_diff_only` | diff from the graded or approved SHA to the new head, and the PR kind → bool (Story PR: only the allowed status lines, AD-6; Plan PR: only the `approved_by:` line of the requested work unit) | AD-6, AD-16 |
| `staging_move_offender` / `staging_move_harmless` | diff of `staging` since the graded base, `factory_wiki_path` and whether the PR is a Story PR → the first path that is not harmless, or none; the bool face answers whether there is none, so not `stale-base`; the `CF402` text names that path. A move that changed only the Factory's own folders (`.factory-runtime/`, `.claude/`, `_bmad/custom/`) is not `stale-base` for any PR; `.factory-runtime/config/` is the exception, because it holds the commands of the Quality Contract; a `*.toml` file directly in its `profiles/` or `term-sets/` folder is not part of the exception. In its `factory.toml`, a change of only these Factory switches is harmless too: `active_term_set`, `bronze_approver`, `budget_usd_per_day`, `claude_code_version`, `director_merges_proposals`, `login_timeout_min`, `max_labs`, `open_browser`, `open_iterm_on_start`, `warn_on_battery`. Every other setting counts. A Story PR also accepts the plan file (`factory-plan.yaml`), a Story spec of either flow, the quick unit's `stories.yaml` and `SPEC.md`, or a retro file, whatever its lines, at its exact repo-relative path. A Plan, Epic or Retro PR keeps the narrower rule: only `done` status lines (a spec of either flow, the value quoted or not, or the sprint file) or only `factory_wiki_path`. A status file whose block also holds a change the lines do not show (rename, mode, new, deleted or binary file) is not harmless | AD-16, D17, RD-12 |
| `wiki_publish_only` | PR diff → bool (every path under `factory_wiki_path`) | AD-4, D17 |
| `plan_pr_only` | changed paths of a PR diff, and the project's `planning_artifacts` and `implementation_artifacts` roots → `ok`, or the first path that is not a Plan path (AD-23 Plan row: `<planning_artifacts>/epics.md`, `.ai-aftifacts/specs/**`, `<implementation_artifacts>/sprint-status.yaml`, `<implementation_artifacts>/epic-*-context.md`, `<implementation_artifacts>/factory-plan.yaml`) | AD-23; caller `ExecuteRequestUseCase` merge, Plan branch |
| `retro_pr_only` | changed paths of a PR diff, and every path of its head tree → `ok`; else the first path that is not a Retro output; else, when no changed retrospective document stays in the head tree, that document, the first path, or `NO_RETRO_DOCUMENT`; else `sprint-status.yaml` when the head tree lacks it | AD-23 Retro row; caller `ExecuteRequestUseCase` merge, Retro branch |
| `blueprint_refs` | plan text, a Story id and old → new hashes → the text with those hashes replaced inside that Story's entry; two texts → whether they differ in hashes alone | AD-19 |
| `blueprint_drift` | `blueprint_refs` + current section hashes → one `Drift` per affected Story: its id, its changed `<doc>#<anchor>` sections, and their content digest (the hash rule is below) | AD-19 |
| `epic_restart` | plan, run states, records → `EPIC_RESTART_ROLES` (Delivery Manager, Review Lead); `unit_last_story`; `unit_still_running` and `review_in_flight` (the blocker text, or None); `epic_restart_key` (`runner:notice:epic-restart:<unit>:<last story>:<role>`); `epic_restart_notice` (the notice line); `epic_handover_written` and `epic_session_ended` (bool, from the records since the notice) | FR-35, AD-1 |
| `lab_name_free` | generated names + `labs.jsonl` history → bool | FR-37 |
| `runner_wrote` | changed state-worktree path, write journal → bool (`.factory/<p>`, `.factory/<p>.tmp`, `.factory/archive/<p minus suffix>/<time><suffix of p>` for a journaled `<p>`; and `.factory/archive/rejected/**`) | AD-5 |
| `bind_caller` | peer pid chain, registered sessions → nearest session's `Caller`, the User, or none for an empty chain | AD-2 |
| `message_recipient` | a `SendMessage` `to` value and the registered sessions → the recipient's `agent_id`, or none. The value is tried in order as a display name, an `agent_id`, a `session_id`, then a unique prefix of an `agent_id` or a `session_id`; none keeps the existing `dm-recipient` health problem and rings the sender once with "the message was not delivered; resend by display name". The id of a Claude Code subagent (`a` and 16 hex) leaves no problem and no notice: the message went to the sender's own helper. A display name stays the documented form | AD-3, J1 |
| `blueprint_parts` | repo-relative file paths and the `ProductLayout` parts → required parts missing (`CF604`), optional parts missing (one warning). A part is present when one path matches one of its globs; the defaults are intent `<planning>/intent/**`; PRD `<planning>/prds/**`; architecture `<planning>/architecture/**`; technical design `<planning>/design/**` or `<planning>/architecture/**/designs/**`; spec `<planning>/**/SPEC.md` (optional); Holdout Scenarios `<holdouts>/**` (optional; a scenario is `<story-id>-<scenario>.md` for a Story and `staging-<scenario>.md` for `staging`, and any other file such as `README.md` is not one). `listing_roots` names the folders to list: each glob's literal prefix, once | FR-1, AD-9 |
| `login_state` | `auth status` answer, the pending login and now → `verified`, `pending`, `expired`, or `none` when no login waits | FR-39, AD-25 |
| `login_code_shape` | clipboard text → `true` when, after trimming, it is one token of 1 to 512 characters with no whitespace and no control character. Deliberately loose: `claude auth status` is the real check, and a rejected code ends the helper. `[ASSUMPTION]` the real code format is measured in the User's live run and the rule is tightened then (DQ-L1) | FR-39, AD-25 |

### Blueprint section hash

`blueprint_drift` compares the `sha256` a Story's `blueprint_refs` entry recorded with the section's hash today (AD-19):

- `anchor` is the heading's GitHub slug (`fr-12-login`): lower case, punctuation dropped, spaces turned to `-`. Up
  to three leading spaces, a closing `#` run and the surrounding spaces are not part of the heading text.
- The section starts at the heading line, that line included, and ends before the next heading of the same or a
  higher level, so a nested `###` stays inside a `##` section.
- Only ATX headings (`#` to `######`) delimit a section. A setext title, underlined with `=` or `-`, is body text,
  not a section.
- A heading inside a fenced code block (```` ``` ```` or `~~~`, closed by the same character at least as long) is
  text, not a heading.
- Whitespace is normalized before hashing: trailing spaces dropped per line, runs of blank lines collapsed to one,
  LF endings, no leading or trailing blank line.
- `sha256` is over the UTF-8 bytes of that text: 64 lowercase hex characters. A repeated anchor is unreachable; a
  Blueprint does not repeat a heading.

### Readiness checks

`readiness_grade` receives one yes/no answer per id. The grade is the highest tier whose checks all pass; `failed_checks` lists the ids that answer no. The App Validator proves the start on its first run; the `app-start` check only proves that a command is set.

| Check id | Tier | Passes when |
| --- | --- | --- |
| `readme` | Bronze | `README.md` exists at the repo root |
| `gitignore` | Bronze | `.gitignore` exists at the repo root |
| `blueprint` | Bronze | Every required Blueprint part is present (`blueprint_parts`) |
| `ci-workflow` | Silver | At least one workflow file exists under `.github/workflows/` |
| `pr-template` | Silver | `.github/pull_request_template.md` exists, or a file exists under `.github/PULL_REQUEST_TEMPLATE/` |
| `app-start` | Silver | `app_start_command` is not `""` (D28) |
| `ci-green` | Gold | Every required CI check passed on the graded `staging` SHA |
| `holdouts-on-staging` | Gold | Every Holdout Scenario passed on the graded `staging` SHA |

## Repository interfaces (`repositories/`)

Implemented in `shared/files/repositories/`; wired by the process app (guide §1.6).

| Interface | Implementation | Main methods (signatures only) |
| --- | --- | --- |
| `RecordRepository` | `JsonlRecordRepository` | `append(path, record) -> Record` (the first record on a same-field repeat), `tail(path, n)`, `search(path, query)`, `show(path, record_id)`, `find_by_request_id(path, request_id)`. A refusal raises `FactoryError` (`utils/`) with `CF101`, `CF104` or `CF301` |
| `SnapshotRepository` | `JsonSnapshotRepository` | `read(name)`, `replace(name, doc)` (old version to `archive/`) |
| `RegistryRepository` | `JsonRegistryRepository` | `sessions()`, `save(session)` (the `factory-exec` lock probe is `SessionLockApi`) |
| `ClaudeConfigRepository` | `FileClaudeConfigRepository` | `trust(folders)` (one write), `link_user_skills()`, `has_transcript(folder, session_id)` |
| `SessionEnvRepository` | `FileSessionEnvRepository` | `write(session_id, env) -> path` (`registry/env/<session-id>.env`, `0600`) |
| `CliShimRepository` | `FileCliShimRepository` | `install()` (`bin/celestia`, `0755`, runs the CLI app with the absolute `uv`) |
| `SettingsRepository` | `FileSettingsRepository` | `template(role)`, `write(agent_id, settings) -> path` |
| `HealthProblemRepository` | `JsonHealthProblemRepository` (`registry/health.json`) | `problems()`, `add(key, message, now)` (keeps `since` of an open key), `remove(key)`. A timer entry that fails 3 runs in a row opens `timer:<entry>`; any good run closes it, also one left by an earlier runner, and runner start closes `timer:*` problems of entries it does not run. Invalid config at runner start opens `config`; valid config closes it. A corrupt file is logged and rewritten empty. A write error is logged and never stops a timer |
| `PlanRepository` | `YamlPlanRepository` | `stories()`, `story(story_id)`, `work_units()` — reads `factory-plan.yaml` and BMAD files, never writes them |
| `TranscriptRepository` | `ClaudeTranscriptRepository` | `slice(session_id, windows) -> entries` (AD-5); `last_written(session_id)` is the last line of the session or of a helper |
| `WriteJournal` | `FileWriteJournal` (`registry/write-journal.txt`) | `note(path)` before each store write, `paths()`, `clear()` after a commit. `JsonlRecordRepository` and `JsonSnapshotRepository` take it |
| `RejectedChangeRepository` | `RejectedChangeFileRepository` | `keep(path, now) -> str`: moves a stray file to `.factory/archive/rejected/<time>/<path>` |
| `BlueprintRepository` | `FileBlueprintRepository` | `files(blueprint) -> list[str] \| None`: every file below the folder, relative with `/`; None when it is not a folder. Names only; skips hidden entries and `node_modules/` below the folder, while the folder itself may be hidden (`.ai-aftifacts/...`); never writes. The start and readiness checks list each `listing_roots` folder of the layout and join the root back on |
| `ConfigRepository` | `TomlConfigRepository` (`shared/config/`) | `load() -> Config`: reads every config file again; `CF604` empty required setting, `CF608` any other problem |
| `WikiRepository` | `WikiFileRepository` | `page_names(folder) -> tuple[str, ...]`, `page_text(folder, name) -> str \| None` (None when the page is not there), `folders() -> tuple[str, ...]` (`wiki`, then every `labs/<lab-id>/wiki`, sorted), `replace_page(folder, page, text) -> str`, `append_line(folder, name, line)`, `write_file(path, text)`. A page is a name inside the folder; a refusal raises `CF101` |
| `WikiLintDayRepository` | `JsonWikiLintDayRepository` (`registry/wiki-lint.json`) | `day() -> str \| None` (the local day the Wikis were last linted), `save(day)`. A file that does not parse answers None, so the next `loop` lints again |
| `EpicRestartRepository` | `JsonEpicRestartRepository` (`registry/epic-restart.json`) | `read() -> tuple[EpicRestartAsk, ...]`, `save(asks)`. Runner only, never committed |

## API interfaces (`apis/`)

External services. Implemented in `shared/api/impl/`; wired by the process app.

| Interface | Implementation | Main methods (signatures only) |
| --- | --- | --- |
| `GitHubApi` | `GitHubGhApi` (`gh` subprocess; token mint by one HTTPS call) | `find_pr(branch)`, `merged_pulls(branch)`, `open_pr(...)`, `read_pr(n)`, `open_pulls()`, `merge_pr(pr, sha, subject)`, `ready_pr(n)`, `draft_pr(n)`, `find_comment(n, key, review_thread)`, `comment(n, body, in_reply_to)`, `review_threads(n)`, `resolve_thread(node_id)`, `hide_comment(node_id)`, `edit_comment(comment_id, body)`, `assign(n, login)`, `set_grade_label(n, grade)`, `add_manual_label(n)`, `issue_comments(n)`, `pull_comments(n)`, `pull_reviews(n)` (each returns the comment or review `body`), `pull_inline_comments(pr)`, `pull_comment_bodies(n)`, `review_comments(n, review_id)`, `find_review(n, sha, body)`, `create_review(n, review)`, `check_runs(sha)`, `repo_check_runs(sha)`, `other_check_runs(sha)`, `pull_for_commit(sha)`, `post_check_run(name, sha, external_id, title, summary)`, `find_issue(key)`, `open_issue(...)`, `close_issue(n)`, `issue_state(n)`, `issue_author(n)`, `main_sha(main_branch)` (`commits/<name>`, URL-quoted), `bot_login()`, `board_read(...)`, `board_create_field(...)`, `board_add_item(...)`, `board_set(...)`, `board_set_single_select(...)` |
| `GitApi` | `GitCliApi` | `is_repository(path)`, `remote_url(path) -> str \| None`, `clone(url, path, token)`, `clone_local(source, path, url)`, `fetch(path, token)`, `ref_sha(path, ref)`, `create_root_branch(path, branch, message, author)`, `worktree_prune(path)`, `exclude(path, pattern)`, `worktree_add(path, worktree, branch, start)`, `worktree_add_detached(path, worktree, ref)`, `reset_hard(path, ref)`, `merge(path, ref, author) -> list[str]` (conflicting paths after an abort; empty when merged), `merge_keeping_ours(path, ref, paths, author) -> list[str]` (keeps `HEAD`'s side of each named path; the paths still conflicting after an abort; empty when merged), `worktree_remove(path)`, `worktree_ignored(path)`, `status(path) -> list[FileChange]`, `restore(path, file)`, `commit_all(path, message, author, trailers)`, `push(path, branch, token)`, `rebase(path, onto, author)`, `head(path)`, `diff(base, head, paths=None)` |
| `AppTokenApi` | `GitHubAppTokenApi` (keychain + one HTTPS mint) | `current()` (renews at 55 min), `renew()` (writes `secrets/app-token`, mode `0600`), `identity() -> AppIdentity` (cached in `registry/app-identity.json`, used when GitHub does not answer). Missing or unreadable keychain item: `CF604` naming it; key not an unencrypted RSA PEM: `CF608` |
| `ClaudeCliApi` | `ClaudeCliProcessApi` | `launch_argv(pin, launch: SessionLaunch) -> list[str]`, `agents(pin) -> list[AgentStatus]` (`CF999` when it fails), `binary(pin) -> str` (`~/.celestia/tools/claude/<pin>/claude`), `version(pin) -> str \| None` (first word of `--version`; None when missing, failed or past 10 s) |
| `TmuxApi` | `TmuxCliApi` | `has_session() -> bool` (False also when tmux does not run), `ensure_session()`, `new_window(name, cwd, argv) -> TmuxWindow` (window id, pane pid), `kill_window(window)`, `send_keys(window, line)`, `pane_state(window) -> PaneState`, `windows() -> list[TmuxWindowState]` (window id, pane pid, pane dead; `[]` when the session does not run) |
| `MessagingApi` | `UnixSocketMessagingApi` | `send_line(socket_path, line, token=None)` (AD-12 step 1): one connection, the `auth` line first when the session reported a token |
| `DoorbellApi` | `DoorbellFileApi` | `ring(agent_id, line)` (AD-12 step 2) |
| `KeychainApi` | `MacosKeychainApi` | `read(service, account) -> secret \| None` (None: item missing) |
| `PowerApi` | `MacosPowerApi` | `hold_awake(pid)`, `on_battery() -> bool` |
| `ItermApi` | `MacosItermApi` | `open_window(command) -> str \| None` (None: the window opened; else the reason in plain words; raises `CF613` when iTerm2 refuses, does not answer in time, or `osascript` is missing) — `celestia start` and `celestia open` only (D26); `window_open() -> bool \| None` — true when an iTerm2 window exists, false when none does, None when the probe cannot answer; probed through `System Events` on the running process, first with the 60 s `osascript` bound for the grant and later with 2 s, so an open never launches iTerm2 or stalls |
| `RunnerApi` | `RunnerRpcApi` | `is_running() -> bool`, `call(method, params) -> response object` (`CF601` when the runner does not answer) — JSON-RPC to the runner socket; used by the hook app and the `celestia` CLI only |
| `SpoolApi` | `SpoolFileApi` | `append(report)` (`spool/hooks.jsonl`, one line under a lock), `drain() -> list[report]` (the complete lines; a line still being written stays) (D13) |
| `ProcessTreeApi` | `MacosProcessTreeApi` | `ancestors(pid) -> list[pid]` (`ps -A -o pid=,ppid=`) — caller binding (AD-2). The JSON-RPC transport reads the peer pid itself (`LOCAL_PEERPID`) |
| `LaunchdApi` | `MacosLaunchdApi` | `write_plist(job) -> path`, `restart(label, plist)` (bootout, wait up to 5 s until `launchctl print` no longer finds the job, then bootstrap in `gui/<uid>`; `CF601` on a failed or hung `launchctl`) — `celestia start` only; `is_loaded(label) -> bool` — true unless `launchctl print` exits 113 ("Could not find service"); any other failure is unknown and keeps `CF601`, so a wedged Factory never reports itself stopped; `reload_after_exit(label, plist)` — one detached child waits for the runner process to exit, then boots the job out and back in with the plist that names the deployed runtime, so a restart survives its caller (AD-1); the runner writes nothing after the call, and the `loop` performs it at its end, after the state commit |
| `FilePermissionsApi` | `PosixFilePermissionsApi` | `set_read_only(folder, read_only)`: clears the write bits of every file below the folder, or gives the owner write back; folders keep theirs; symbolic links skipped — the read-only `staging/` worktree (AD-8) |
| `ClockApi` | `SystemClockApi` | `now()`, `monotonic()`, `awake_since(t) -> AwakeDuration` (skips `runner.sleep` intervals) |
| `LoginEnvApi` | `LoginShellEnvApi` | `environment() -> dict` (`$SHELL -lic`, captured once; runner env on failure) |
| `ClaudeAuthApi` | `ClaudeAuthProcessApi` | `status(pin) -> AuthStatus` (`CF999` when it does not answer in 10 s), `start_login(pin, timeout) -> LoginAttempt` (PTY child; the first authorize URL within 20 s), `submit_code(attempt, code)`, `stop(attempt)`; `LoginChild` also has `is_running() -> bool` and `output() -> str` (the tail of what the child printed, never logged or stored) — `LoginCoordinator`, `ReadAuthStatusUseCase`, `SumMetersUseCase` |
| `ClipboardApi` | `MacosClipboardApi` | `read() -> str \| None` (strict UTF-8 decode: `""` is an empty clipboard; `None` is unreadable, including invalid UTF-8 bytes) — `celestia login --clipboard` only |
| `SessionLockApi` | `FlockSessionLockApi` | `is_held(session_id) -> bool` (probes the `factory-exec` lock) |

## Enums (`enums/`)

One file each; the same strings as the `$defs` in
[`../06-data-modeling/_common.schema.json`](../06-data-modeling/_common.schema.json).

| Enum | Values |
| --- | --- |
| `Role` | `po`, `architect`, `delivery-manager`, `review-lead`, `operations-director`, `dev`, `validator` |
| `RunState` | `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged` |
| `StoryStatus` (BMAD) | `draft`, `ready-for-dev`, `in-progress`, `in-review`, `blocked`, `done` |
| `HelpStatus` | `open`, `answered`, `moved-up` |
| `HelpStep` | `lab`, `delivery-manager`, `higher` |
| `EscalationStatus` | `open`, `answered`, `default-used`, `closed` |
| `Grade` | `gold`, `silver`, `bronze` |
| `Verdict` | `approve`, `send-back` |
| `EndReason` | `epic-restart`, `story-end`, `runtime-update`, `signal-restart`, `window-closed`, `crash`, `lab-destroyed`, `stop` |
| `StoryKind` | `feature`, `fix`, `setup` |
| `Flow` | `quick`, `project` |
| `RequestAction` | `merge`, `grade`, `sync-staging`, `lab-create`, `lab-destroy`, `board-status`, `merge-proposal`, `refresh-refs` |
| `ResponseStatus` | `ok`, `invalid`, `refused`, `failed` ([`error-codes.md`](error-codes.md)) |

## Constants (`constants/`)

The spine's fixed timings and caps: [`configuration.md`](configuration.md) "Fixed timings and limits".
