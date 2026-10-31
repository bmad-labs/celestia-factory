# UAT run 2026-11-01-03 — Stories 1.2, 1.3, 1.7, 1.8, 1.9, 1.11

**Cases**: TC-1.2-01 .. TC-1.2-03, TC-1.3-01 .. TC-1.3-04, TC-1.7-01, TC-1.7-02,
TC-1.8-03, TC-1.9-01, TC-1.11-03
**Environment**: scratch work dir `/tmp/cfuat-1101-03/run` (products, blueprints and drivers),
scratch Factory homes `/tmp/cfuat-tc-1-7-01`, `/tmp/cfuat-tc-1-7-02`, `/tmp/cfuat-1803`,
`/tmp/cfuat-1103`, real `node` installer runs, real `runner_app.py` processes, real
`factory_exec.py` lock, the Factory's private tmux server `-L celestia`.
**Tools**: uv 0.11.21, node v24.16.0, tmux 3.6b, gh 2.103.0, claude 2.1.308; `All 5 tools pass.`
**Not used**: GitHub, keychain, the User's product repo, Claude Code turns, iTerm2, the User's own
tmux server.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-1.2-01 first install writes the runtime | PASS | `evidence/tc-1201-*` |
| TC-1.2-02 re-install keeps the User config | PASS | `evidence/tc-1202-*` |
| TC-1.2-03 install stops on a failed tool check | PASS | `evidence/tc-1203-refused.out` |
| TC-1.3-01 settings load as one typed Config | PASS | `evidence/tc-1301-*` |
| TC-1.3-02 empty required setting refuses with CF604 | PASS | `evidence/tc-1302-*` |
| TC-1.3-03 invalid settings refuse with CF608 (03, 03b) | PASS | `evidence/tc-1303-*` |
| TC-1.3-04 display names from the Term Set (04, 04b) | PASS | `evidence/tc-1304-*` |
| TC-1.7-01 Blueprint without a PRD or technical design is refused | PASS | `evidence/tc-1701-*` |
| TC-1.7-02 `claude` version drift refuses the start | PASS | `evidence/tc-1702-*` |
| TC-1.8-03 one process per session id, pane pid is that process | PASS | `evidence/tc-0803-*` |
| TC-1.9-01 no `factory` session prints the attach command | BLOCKED | `evidence/tc-0901-blocked.txt` |
| TC-1.11-03 two failed Agent lists open one health problem | PASS | `evidence/tc-1103-*` |

## TC-1.2-01 — steps observed

Empty product folder. `node installer/cli.mjs install --stack python` exited 0 and printed
`Installed Celestia Factory 0.1.0 into …`, `All 5 tools pass.`, the python preset line, and the
iTerm2 advice once. `.factory-runtime/VERSION` = `0.1.0`; seven `factory-*` skills; `_bmad/custom/`
and `.github/workflows/` exist; 11 `*.toml` under `config/`; `app_start_command = "uv run main.py"`;
`quality.toml` holds `uv run ruff check`; no `test_*.py` or `conftest.py` copied; `celestia-guard`
in `.claude/settings.json` once.

The install printed one extra line, not asserted by the case: the product folder has no git origin,
so no `bin/celestia` shim was written and the message gives the `uv run … cli_app.py` form instead.

## TC-1.2-02 — steps observed

First install with `--stack node`; the case changed `max_labs` to 2, added
`.factory-runtime/celestia/old_module.py`, and added `.claude/skills/my-own-skill/SKILL.md`.
Second install with `--stack python` exited 0 and printed
`quality.toml and factory.toml exist, so --stack python was not used.` and `Kept 10 config files you
already have.` After it: `max_labs = 2` kept, `quality.toml` still holds `npm run lint` and not
`uv run ruff check`, `old_module.py` gone, the User skill kept, seven `factory-*` skills, the iTerm2
advice printed 0 times.

## TC-1.2-03 — steps observed

A shim `tmux` printed `tmux 3.6a`. The install exited 3, printed
`tmux: found 3.6a, minimum 3.6b, too old. Install: brew install tmux` and
`CF607: Install stopped: the tool check did not pass. Nothing was copied.` The product folder
stayed empty (0 entries).

## TC-1.3-01 — steps observed

`load_config` on the installed `node` config with the six keys filled printed
`7 5 5 123456 npm run dev claude-opus-5-5 high teyvat npm run lint` and `exit=0`.

## TC-1.3-02 — steps observed

`github_app_id` left at `""`; the schema wants an integer there. The load printed
`CF604|factory.toml: required settings are empty: github_app_id`, and `is not of type` appeared
0 times, so the empty-key check ran before the type check.

## TC-1.3-03 — steps observed

`allow_main_merge = true` printed
`CF608|factory.toml: allow_main_merge is post-MVP; the MVP needs false`, with `post-MVP` once.
A pristine copy plus an unknown key `budget = 5` printed
`CF608|factory.toml: Additional properties are not allowed ('budget' was unexpected)`.

## TC-1.3-04 — steps observed

Default config: `teyvat ['Nahida', 'Zhongli', 'Domain Keeper', 'Neuvillette', 'Asmoday',
'Domain 1 Dev Agent', 'Domain 1 App Validator']`. With `active_term_set = "enterprise"`:
`enterprise ['Product Owner', 'Solution Architect', 'Delivery Manager', 'Review Lead',
'Operations Director', 'Squad 1 Dev Agent', 'Squad 1 App Validator']`. Both loads exited 0.

## TC-1.7-01 — steps observed

Blueprint held `intent/brief.md` and `architecture/spine.md` only. The runner served the scratch
home; `celestia start` exited 3 and printed
`The Blueprint at …/blueprint-1-7-01 has no PRD, no technical design; add them and start again`.
`--json` printed `refused CF604`. No `gate/` and no `work/` folder appeared in the home.

## TC-1.7-02 — steps observed

Complete Blueprint; the installed config pins `2.1.308`; a stand-in
`/tmp/cfuat-tc-1-7-02/tools/claude/2.1.308/claude` printed `2.1.312`. `celestia start` exited 3 and
printed `…/tools/claude/2.1.308/claude --version gave version 2.1.312, not the pinned 2.1.308;
install the pinned version there and start again`. `--json` printed `refused CF605`. No clone, and
no `bin/celestia` shim.

## TC-1.8-03 — steps observed

tmux opened window `@9`; its pane pid was the launched process, `ps -o command=` printed
`/bin/sleep 60`, and `tmux list-panes` printed the same pid. `factory-exec` read and deleted the
launch env file, the session lock stayed held, and a second `factory-exec` for the same id exited 3
with `CF602 a live process already holds session <id>` on stderr and nothing on stdout.

## TC-1.11-03 — steps observed

The scratch runtime's config loaded and named the pin `2.1.308`. No Factory-owned `claude` existed,
so `claude agents --json` failed. After two ticks: `registry/health.json` held one problem,
`claude-agents`, with the message `claude agents --json failed 3 times in a row: …`; the registry
still read `[('po', 'idle')]`; no `gate/state/.factory/agents/po/sessions.jsonl`; no
`the resume was refused` line; the runner logged `claude agents --json failed` 3 times; the socket
still answered.

## TC-1.9-01 — BLOCKED

The case needs no tmux session `factory` on the private server, and its Given kills that session.
On this Mac the private server holds a live Factory session: six windows, five of them running
`claude` (cwd `~/.celestia/bmad-labs-celestia-factory-test/work/<role>`, started 00:31, alive at
02:23). Killing the session would end the User's live Agents, and the product's tmux server name is
the constant `celestia`, so the case cannot use another server.

**Missing harness**: a private tmux server with no live Factory, or the User running the case while
no Factory is up. Evidence of the blocking state: `evidence/tc-0901-blocked.txt`.

## Findings

1. **Case fixed — TC-1.7-02.** The pin check
   `grep -cE '^claude_code_version = "2.1.308"$'` printed 0, because the installed line ends with
   the comment `# pinned; start refuses on drift (CF605)`. The `$` anchor was wrong. Changed to
   `grep -cE '^claude_code_version = "2\.1\.308"'`, which prints 1.
2. **Case fixed — TC-1.8-03.** The case passed a bare `sleep` as the launched command. The first
   attempt gave `factory-exec: cannot run sleep: [Errno 2] No such file or directory: 'sleep'` and
   exit 2, and the tmux window closed at once. Cause: `factory_exec.py` replaces itself with
   `os.execve`, which does not search `PATH`; the product's own test launches `/bin/sleep`, and the
   real launch always passes the absolute Factory-owned `claude` path. The case now passes
   `/bin/sleep 60` and checks `^(/bin/)?sleep 60$` in `ps`. Kept first-attempt output as
   `evidence/tc-0803-*.first-attempt.txt`.
3. **Case fixed — TC-1.11-03.** The precondition used `test -x runner_app.py`, but the file is mode
   644 and is always run as `uv run … python <script>`. The check printed 1 on an unmodified copy.
   Changed to `test -f`, which prints 0.
4. **Pitfall for the next run.** TC-1.7-01 and TC-1.7-02 rely on `FACTORY_HOME` staying exported
   between their code blocks. Run in a fresh shell, `celestia start` reads the product repo's
   `origin` first and refuses with
   `Run celestia inside the product repo: its origin remote must be a github.com repo` (exit 2).
   Export `FACTORY_HOME` in every block that calls the CLI.
5. **The product behaviour matched every other assertion** in the eleven runnable cases; no product
   change was made.

## Teardown

Every case ran its cleanup after PASS. No case left a product repo, blueprint, driver, scratch
home (`/tmp/cfuat-tc-1-7-01`, `/tmp/cfuat-tc-1-7-02`, `/tmp/cfuat-1803`, `/tmp/cfuat-1103`), runner
process or tmux window. `/tmp/cfuat-1101-03` holds this run's scratch work and no secret. The
private tmux server still holds its six pre-existing windows, unchanged.
