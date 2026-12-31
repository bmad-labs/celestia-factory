# Error Codes

Codes are `CF<NNN>`, grouped by hundreds (D7), sequential inside each group, never reused. Every runner socket result
(Agent commands, control, hooks) and every `celestia` CLI output uses one shape:

- Success: `{"status": "ok", "code": "CF000", "message": "<short>", "data": {...}}`
- Failure: `{"status": "<invalid | refused | failed>", "code": "CF<NNN>", "message": "<sentence>"}` — no `data`.

A message is one sentence an Agent can act on: what was wrong, and what to do next.

| Status | Code | Name | Message | Raised by |
| --- | --- | --- | --- | --- |
| ok | CF000 | `OK` | Done | every call |
| invalid | CF101 | `INPUT_INVALID` | The input does not match the command schema; fix the named field and call again; `celestia <command> --help` prints it | every method |
| invalid | CF102 | `RECORD_UNKNOWN` | No record or file with that name exists; list names with `celestia records tail` | `celestia records tail`, `celestia records search`, `celestia records show` |
| refused | CF103 | `HOLDOUT_PATH_REFUSED` | Holdout files are not served by Factory commands | every command that takes a path or text ref |
| invalid | CF104 | `REQUEST_ID_REUSED` | This request id was used with different input; use a new request id | every write command |
| refused | CF201 | `ROLE_NOT_ALLOWED` | Your Role cannot use this command | every Agent command |
| refused | CF202 | `PROTECTED_PATH` | This path is Protected for your Role and PR kind; propose the change through the right PR | `PreToolUse` hook (AD-9) |
| refused | CF203 | `HOLDOUT_READ_DENIED` | Holdout Scenarios are hidden from your Role | `PreToolUse` hook (AD-10) |
| refused | CF204 | `GH_WRITE_DENIED` | Write to GitHub through `celestia` commands, not `gh` | `PreToolUse` hook (D12) |
| refused | CF205 | `NOT_CHANNEL_MEMBER` | You are not a member of this Channel; ask its owner to add you | `celestia channel post` |
| refused | CF206 | `BRANCH_NOT_OWN` | You can push only your own branch | `celestia push` |
| refused | CF207 | `SESSION_NOT_FACTORY` | This process is not inside a session the Factory runner started | `SessionStart` hook, `hook.session-start`, every `agent.*` call from an unregistered process tree |
| refused | CF208 | `PANE_QUESTION_DENIED` | Ask the User on GitHub: the Plan PR for a split, or an Escalation the Delivery Manager raises; a question in your pane reaches nobody | `PreToolUse` hook (CAP-11, J6) |
| refused | CF209 | `GUARD_UNPARSEABLE` | This command cannot be read by the guard; rewrite it in a form the guard can parse, or run the write through `celestia` | `PreToolUse` hook (AD-10) |
| refused | CF210 | `OUTSIDE_WORKTREE` | This path is outside your worktree; write only inside the worktree the runner gave you | `PreToolUse` hook (AD-9) |
| refused | CF211 | `LOGIN_FILE_DENIED` | The Claude Code login file belongs to the User; no session may read it | `PreToolUse` hook (AD-25) |
| refused | CF212 | `KILL_BY_NAME_DENIED` | `pkill` and `killall` can stop the runner, other sessions and the User's programs. Stop your own background command with `TaskStop`. Else list with `pgrep`, its options before the pattern, read the list, and then use `kill <pid>`; never pass the output of `pgrep` to `kill` | `PreToolUse` hook (AD-9) |
| refused | CF213 | `WHOLE_DISK_SEARCH_DENIED` | This searches the whole Mac, the User's whole home folder, photos or other apps' data, and macOS then asks the User for access; name a smaller folder, such as your worktree | `PreToolUse` hook (AD-9) |
| failed | CF301 | `LOCK_TIMEOUT` | The record file is busy; call again with the same request id | `JsonlRecordRepository` (every write) |
| refused | CF302 | `STATE_MOVE_INVALID` | This state change is not allowed from the current state | `celestia run set`, `celestia help-request *`, `celestia escalation open`, runner |
| refused | CF303 | `NOT_OWNER` | Another Agent owns this record or state | every write |
| refused | CF304 | `REVIEW_NOT_READY` | CI and the App Validator have not passed at this SHA | `celestia run set reviewing`, `celestia review verdict`, `grade`, `merge-proposal` |
| refused | CF401 | `GRADE_BLOCKS_MERGE` | A Bronze Story PR never merges; or the grade of a Story PR waits for the User (`gold_approver`, `silver_approver`) and no Decision Record approves it, or a Plan PR has no Decision Record, at this SHA; or a `merge-proposal` PR waits for the User (`director_merges_proposals`, the approver key of its grade, or the label `Manual`) | `merge`, `merge-proposal` |
| refused | CF402 | `STALE_BASE` | `staging` moved since the grade, or since a Plan PR's branch point; rebase, then validate, review and grade again, or record the User's answer again at the new head | `merge` |
| refused | CF403 | `SHA_NOT_GRADED` | This SHA has no grade; request `grade` first | `merge` |
| refused | CF404 | `DONE_DIFF_INVALID` | The `done` commit changes more than status lines | `merge` |
| refused | CF405 | `LAB_BUSY` | The Lab still holds an active or parked Story | `lab-destroy` |
| refused | CF406 | `LAB_LIMIT` | The Factory already runs the maximum number of Labs | `lab-create` |
| refused | CF407 | `LAB_NAME_USED` | A generated name was used before in this project; generate new names | `lab-create` |
| refused | CF408 | `BUDGET_LIMIT` | The daily budget is at 90 % or more; no new Story starts today | `celestia run set claimed`, `can_claim` |
| refused | CF409 | `PLAN_LIMIT` | The plan rate limit is at 90 % or more; wait for the reset | `celestia run set claimed`, `can_claim` |
| refused | CF410 | `PAUSED` | The Factory is paused; finish your current step and wait | `celestia run set`, `celestia request` |
| refused | CF411 | `UNKNOWN_STORY` | No Story with this Factory Story id is in `factory-plan.yaml` | `celestia board status`, `celestia request`, the plan read |
| refused | CF412 | `PLAN_PATH_REFUSED` | A Plan, Retro or Wiki publish PR changes a path its kind may not carry, and the message names it: a Plan PR carries Ticket Tree files only, a Retro PR only retrospective outputs with one retrospective document and `sprint-status.yaml` kept, a Wiki publish PR only `factory_wiki_path`; move that change to its own PR | `merge` (Plan PR, Retro PR), `plan_pr_only`, `retro_pr_only`, `PublishWikiCommand` (`wiki_publish_only`) |
| refused | CF413 | `STORY_NOT_READY` | This Story is not ready to start; the message names the failed check: `approved_by`, a dependency that is not `done`, an overlapping `touches` list, another Lab that holds it, the Lab loop cap, the Review Cycle cap, the Lab's parked-Story cap, or a pending Epic restart of another work unit (`epic-restart`) | `celestia run set claimed`, `can_claim` |
| refused | CF414 | `VERDICT_SHA_NOT_HEAD` | This SHA is not the PR head; review the head, or ask the DM to re-grade | `celestia review verdict` |
| refused | CF415 | `REVIEW_COMMENT_OPEN` | A review comment of this PR is still open; the message names it. The Agent that owns the PR answers it, and the Review Lead settles it with `celestia comment` `resolves` | `celestia review verdict` (`approve`), `grade`, `merge` (Story, Plan and Retro PR), `merge-proposal` |
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer; call again with the same request id | `GitHubGhApi` |
| failed | CF502 | `GITHUB_REJECTED` | GitHub refused the call; the message carries GitHub's reason | `GitHubGhApi` |
| failed | CF503 | `PUSH_REJECTED` | The push was rejected; fetch, rebase and push again | `celestia push`, runner |
| failed | CF601 | `RUNNER_UNAVAILABLE` | The runner does not answer; run the command again in a minute | hooks (spool), CLI |
| refused | CF602 | `SESSION_RUNNING` | A live process already holds this session id | `launch` |
| refused | CF603 | `NAME_TAKEN` | Another live session uses this display name | `launch` |
| refused | CF604 | `CONFIG_MISSING` | A required setting or Blueprint part is missing; the message names it | `start` |
| refused | CF605 | `CLAUDE_VERSION_MISMATCH` | `claude --version` differs from the pinned version | `start`, `launch` |
| failed | CF606 | `SMOKE_TEST_FAILED` | The upgrade smoke test failed; Agents stay on the old version | `start`, upgrade |
| refused | CF607 | `TOOL_CHECK_FAILED` | A required tool is missing or too old; install it with the printed `brew install` line and run the check again | `celestia install-check`, installer |
| refused | CF608 | `CONFIG_INVALID` | A setting has a wrong value, an unknown key, or a missing Profile or Term Set file; the message names the file and key; fix it by a PR and start again | `start`, deploy |
| refused | CF609 | `STAGING_CONFLICT` | `main` does not merge into `staging`: a product file conflicts; the message names the files; merge by hand, push `staging`, and start again | `start` |
| refused | CF610 | `PLAN_INVALID` | `factory-plan.yaml` breaks a rule: a duplicate Story or work-unit id, a `depends_on` that names no Story, a dependency cycle, a Story the plan lists before its dependency, a Story whose id or unit does not match its flow, a setup slug another Story holds, an ambiguous spec file, a Blueprint ref outside the `[layout]` Blueprint globs, or a schema violation; the message names the Story id, the slug, the cycle, or the JSON path; fix the plan in a Plan PR and read it again | runner plan read, `SyncBoardCommand` |
| failed | CF611 | `COMMAND_NOT_BUILT` | That command is not built yet; the message names the command, and a later Story adds it | runner socket, for an `agent.*` method no module serves yet |
| refused | CF612 | `LOGIN_REQUIRED` | Claude Code is not logged in; open the printed sign-in URL, then run `celestia login --code <code>` | `start`, launch, `celestia login`; `celestia auth` with no runner, whose message names `celestia start` because the URL exists only while the runner holds a login child |
| failed | CF613 | `VIEW_FAILED` | The iTerm2 view could not open; the message names the reason and the manual command, and shows no AppleScript text | `celestia open`, `celestia start` |
| refused | CF614 | `SKILL_MISSING` | A skill this Role needs is not installed in the product; install BMAD-METHOD 6.12.4 in `<path>` with `npx bmad-method@6.12.4 install`, then run the check again | `celestia install-check`, `celestia start` |
| refused | CF615 | `FACTORY_FILES_CHANGED` | The product changed Factory files that this install would replace; the message lists them, or counts them when the installed release kept no list; commit your work, install again with `--force`, then put back each change the release does not hold | installer |
| failed | CF999 | `UNKNOWN` | Unexpected error; the runner log has the detail | any unhandled error |

A missing Skill is `CF614`; a missing tool stays `CF607`. The message names the skill, the product path and the command.

## Status mapping

| Status | Meaning | JSON-RPC (runner socket) | `celestia` exit code |
| --- | --- | --- | --- |
| `ok` | Done | `result` | 0 |
| `invalid` | The caller's input is wrong | `result` | 2 |
| `refused` | A rule or a precondition says no | `result` | 3 |
| `failed` | Something outside the caller broke | `result` | 1 |

JSON-RPC `error` objects are used only for protocol faults (parse error, unknown method). Every Factory outcome travels
in `result`.
