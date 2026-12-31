from enum import Enum, StrEnum


class Status(StrEnum):
    OK = "ok"
    INVALID = "invalid"
    REFUSED = "refused"
    FAILED = "failed"


EXIT_CODES: dict[Status, int] = {
    Status.OK: 0,
    Status.INVALID: 2,
    Status.REFUSED: 3,
    Status.FAILED: 1,
}


class ErrorCode(Enum):
    OK = ("CF000", Status.OK, "Done")
    INPUT_INVALID = (
        "CF101",
        Status.INVALID,
        (
            "The input does not match the command schema; fix the named field and call again; "
            "`celestia <command> --help` prints it"
        ),
    )
    RECORD_UNKNOWN = (
        "CF102",
        Status.INVALID,
        "No record or file with that name exists; list names with `celestia records tail`",
    )
    HOLDOUT_PATH_REFUSED = (
        "CF103",
        Status.REFUSED,
        "Holdout files are not served by Factory commands",
    )
    REQUEST_ID_REUSED = (
        "CF104",
        Status.INVALID,
        "This request id was used with different input; use a new request id",
    )
    ROLE_NOT_ALLOWED = ("CF201", Status.REFUSED, "Your Role cannot use this command")
    PROTECTED_PATH = (
        "CF202",
        Status.REFUSED,
        "This path is Protected for your Role and PR kind; propose the change through the right PR",
    )
    HOLDOUT_READ_DENIED = (
        "CF203",
        Status.REFUSED,
        "Holdout Scenarios are hidden from your Role",
    )
    GH_WRITE_DENIED = (
        "CF204",
        Status.REFUSED,
        "Write to GitHub through `celestia` commands, not `gh`",
    )
    NOT_CHANNEL_MEMBER = (
        "CF205",
        Status.REFUSED,
        "You are not a member of this Channel; ask its owner to add you",
    )
    BRANCH_NOT_OWN = ("CF206", Status.REFUSED, "You can push only your own branch")
    SESSION_NOT_FACTORY = (
        "CF207",
        Status.REFUSED,
        "This process is not inside a session the Factory runner started",
    )
    PANE_QUESTION_DENIED = (
        "CF208",
        Status.REFUSED,
        (
            "Ask the User on GitHub: the Plan PR for a split, or an Escalation the Delivery Manager "
            "raises; a question in your pane reaches nobody"
        ),
    )
    GUARD_UNPARSEABLE = (
        "CF209",
        Status.REFUSED,
        (
            "This command cannot be read by the guard; rewrite it in a form the guard can parse, "
            "or run the write through `celestia`"
        ),
    )
    OUTSIDE_WORKTREE = (
        "CF210",
        Status.REFUSED,
        "This path is outside your worktree; write only inside the worktree the runner gave you",
    )
    LOGIN_FILE_DENIED = (
        "CF211",
        Status.REFUSED,
        "The Claude Code login file belongs to the User; no session may read it",
    )
    KILL_BY_NAME_DENIED = (
        "CF212",
        Status.REFUSED,
        (
            "`pkill` and `killall` can stop the runner, other sessions and the User's programs. Stop your own "
            "background command with `TaskStop`. Else list with `pgrep`, its options before the pattern, read "
            "the list, and then use `kill <pid>`; never pass the output of `pgrep` to `kill`"
        ),
    )
    WHOLE_DISK_SEARCH_DENIED = (
        "CF213",
        Status.REFUSED,
        (
            "This searches the whole Mac, the User's whole home folder, photos or other apps' data, and macOS "
            "then asks the User for access; name a smaller folder, such as your worktree"
        ),
    )
    LOCK_TIMEOUT = (
        "CF301",
        Status.FAILED,
        "The record file is busy; call again with the same request id",
    )
    STATE_MOVE_INVALID = (
        "CF302",
        Status.REFUSED,
        "This state change is not allowed from the current state",
    )
    NOT_OWNER = ("CF303", Status.REFUSED, "Another Agent owns this record or state")
    REVIEW_NOT_READY = (
        "CF304",
        Status.REFUSED,
        "CI and the App Validator have not passed at this SHA",
    )
    GRADE_BLOCKS_MERGE = (
        "CF401",
        Status.REFUSED,
        "A Bronze Story PR never merges; or the grade of a Story PR waits for the User (`gold_approver`, `silver_approver`) and no Decision Record approves it, or a Plan PR has no Decision Record, at this SHA; or a `merge-proposal` PR waits for the User (`director_merges_proposals`, the approver key of its grade, or the label `Manual`)",
    )
    STALE_BASE = (
        "CF402",
        Status.REFUSED,
        "`staging` moved since the grade, or since a Plan PR's branch point; rebase, then validate, review and grade again, or record the User's answer again at the new head",
    )
    SHA_NOT_GRADED = ("CF403", Status.REFUSED, "This SHA has no grade; request `grade` first")
    DONE_DIFF_INVALID = (
        "CF404",
        Status.REFUSED,
        "The `done` commit changes more than status lines",
    )
    LAB_BUSY = ("CF405", Status.REFUSED, "The Lab still holds an active or parked Story")
    LAB_LIMIT = (
        "CF406",
        Status.REFUSED,
        "The Factory already runs the maximum number of Labs",
    )
    LAB_NAME_USED = (
        "CF407",
        Status.REFUSED,
        "A generated name was used before in this project; generate new names",
    )
    BUDGET_LIMIT = (
        "CF408",
        Status.REFUSED,
        "The daily budget is at 90 % or more; no new Story starts today",
    )
    PLAN_LIMIT = (
        "CF409",
        Status.REFUSED,
        "The plan rate limit is at 90 % or more; wait for the reset",
    )
    PAUSED = (
        "CF410",
        Status.REFUSED,
        "The Factory is paused; finish your current step and wait",
    )
    UNKNOWN_STORY = (
        "CF411",
        Status.REFUSED,
        "No Story with this Factory Story id is in `factory-plan.yaml`",
    )
    PLAN_PATH_REFUSED = (
        "CF412",
        Status.REFUSED,
        "A Plan, Retro or Wiki publish PR changes a path its kind may not carry, and the message names it: a Plan PR carries Ticket Tree files only, a Retro PR only retrospective outputs with one retrospective document and `sprint-status.yaml` kept, a Wiki publish PR only `factory_wiki_path`; move that change to its own PR",
    )
    STORY_NOT_READY = (
        "CF413",
        Status.REFUSED,
        "This Story is not ready to start; the message names the failed check: `approved_by`, a dependency that is not `done`, an overlapping `touches` list, another Lab that holds it, the Lab loop cap, the Review Cycle cap, the Lab's parked-Story cap, or a pending Epic restart of another work unit (`epic-restart`)",
    )
    VERDICT_SHA_NOT_HEAD = (
        "CF414",
        Status.REFUSED,
        "This SHA is not the PR head; review the head, or ask the DM to re-grade",
    )
    REVIEW_COMMENT_OPEN = (
        "CF415",
        Status.REFUSED,
        "A review comment of this PR is still open; the message names it. The Agent that owns the PR answers it, and the Review Lead settles it with `celestia comment` `resolves`",
    )
    GITHUB_UNAVAILABLE = (
        "CF501",
        Status.FAILED,
        "GitHub did not answer; call again with the same request id",
    )
    GITHUB_REJECTED = (
        "CF502",
        Status.FAILED,
        "GitHub refused the call; the message carries GitHub's reason",
    )
    PUSH_REJECTED = (
        "CF503",
        Status.FAILED,
        "The push was rejected; fetch, rebase and push again",
    )
    RUNNER_UNAVAILABLE = (
        "CF601",
        Status.FAILED,
        "The runner does not answer; run the command again in a minute",
    )
    SESSION_RUNNING = ("CF602", Status.REFUSED, "A live process already holds this session id")
    NAME_TAKEN = ("CF603", Status.REFUSED, "Another live session uses this display name")
    CONFIG_MISSING = (
        "CF604",
        Status.REFUSED,
        "A required setting or Blueprint part is missing; the message names it",
    )
    CLAUDE_VERSION_MISMATCH = (
        "CF605",
        Status.REFUSED,
        "`claude --version` differs from the pinned version",
    )
    SMOKE_TEST_FAILED = (
        "CF606",
        Status.FAILED,
        "The upgrade smoke test failed; Agents stay on the old version",
    )
    TOOL_CHECK_FAILED = (
        "CF607",
        Status.REFUSED,
        (
            "A required tool is missing or too old; install it with the printed `brew install` line "
            "and run the check again"
        ),
    )
    CONFIG_INVALID = (
        "CF608",
        Status.REFUSED,
        (
            "A setting has a wrong value, an unknown key, or a missing Profile or Term Set file; "
            "the message names the file and key; fix it by a PR and start again"
        ),
    )
    STAGING_CONFLICT = (
        "CF609",
        Status.REFUSED,
        (
            "`main` does not merge into `staging`: a product file conflicts; the message names the files; "
            "merge by hand, push `staging`, and start again"
        ),
    )
    PLAN_INVALID = (
        "CF610",
        Status.REFUSED,
        (
            "`factory-plan.yaml` breaks a rule: a duplicate Story or work-unit id, a `depends_on` that "
            "names no Story, a dependency cycle, a Story the plan lists before its dependency, a Story "
            "whose id or unit does not match its flow, a setup slug another Story holds, an ambiguous "
            "spec file, a Blueprint ref outside the `[layout]` Blueprint globs, or a schema violation; the "
            "message names the Story id, the slug, the cycle, or "
            "the JSON path; fix the plan in a Plan PR and read it again"
        ),
    )
    COMMAND_NOT_BUILT = (
        "CF611",
        Status.FAILED,
        "That command is not built yet; the message names the command, and a later Story adds it",
    )
    LOGIN_REQUIRED = (
        "CF612",
        Status.REFUSED,
        "Claude Code is not logged in; open the printed sign-in URL, then run `celestia login --code <code>`",
    )
    VIEW_FAILED = (
        "CF613",
        Status.FAILED,
        (
            "The iTerm2 view could not open; the message names the reason and the manual command, "
            "and shows no AppleScript text"
        ),
    )
    SKILL_MISSING = (
        "CF614",
        Status.REFUSED,
        (
            "A skill this Role needs is not installed in the product; install BMAD-METHOD 6.12.4 in "
            "`<path>` with `npx bmad-method@6.12.4 install`, then run the check again"
        ),
    )
    FACTORY_FILES_CHANGED = (
        "CF615",
        Status.REFUSED,
        (
            "The product changed Factory files that this install would replace; the message lists them, or "
            "counts them when the installed release kept no list; commit your work, install again with "
            "`--force`, then put back each change the release does not hold"
        ),
    )
    UNKNOWN = ("CF999", Status.FAILED, "Unexpected error; the runner log has the detail")

    def __init__(self, code: str, status: Status, message: str) -> None:
        self.code = code
        self.status = status
        self.message = message

    @property
    def exit_code(self) -> int:
        return EXIT_CODES[self.status]
