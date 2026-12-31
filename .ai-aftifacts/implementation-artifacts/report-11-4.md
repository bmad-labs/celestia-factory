# Report: Story 11.4, every Agent can research

## Result

Built, reviewed and patched. Commit `af2cbfb9ce30d3399ed13020b4d7646b89f34540` on `feat/11-4-every-agent-can-research`. Not pushed, not merged. UAT cases written, NOT RUN.

## Criteria and tests

Paths are under `runtime/celestia/`. `SR` = `shared/files/repositories/test_shared_skill_research.py`.

| Criterion | Unit test | UAT |
| --- | --- | --- |
| 1. All seven Roles run `WebSearch` and `WebFetch` with no refusal | `shared/domain/rules/test_render_settings.py:199` (pinned list), `:212` (every template) | `TC-11.4-01`; `TC-11.4-02` `web refused False` |
| 2. A small question: the Agent researches, no Help Request | `SR:83` | `TC-11.4-02` `q1` |
| 3. Bigger research: Help Request, DM subagent, answer with sources | `SR:83`, `SR:107`, `SR:118` | `TC-11.4-02` `q2` |
| 4. No Holdout Scenario text in a search or a web address | `SR:137` | none |
| 5. The install check names a missing `bmad-deep-recon` | `shared/domain/rules/test_skill_check.py:294` (pin), `:334` | none |

All seven skills also hold one identical method (`SR:32`) before `## Ask for help` (`SR:55`). The five shared Roles hold one identical research rule (`SR:67`).

The hook tests use `CronCreate` as the refused tool (`modules/guarding/usecases/test_answer_permission_request_usecase.py:122`).

## `bmad-deep-recon`: what the skill text relies on

Both exist in the installed skill. Read, not run.

| Need | Where |
| --- | --- |
| Headless mode: it does not ask | `.claude/skills/bmad-deep-recon/SKILL.md:65-67` |
| A value the caller passes is used as it is | `.claude/skills/bmad-deep-recon/SKILL.md:38` |
| Output folder setting `research_output_path` | `.claude/skills/bmad-deep-recon/customize.toml:33` |
| `quick` preset, set in the request | `.claude/skills/bmad-deep-recon/customize.toml:40-47` |

## Review

Lenses: Blind Hunter (opus, high), Edge Cases Hunter (opus, high), Verification Gap Finder (sonnet, medium). Verification Gap Finder found no gap. The full table is in the spec, `## Review Triage Log`.

Patched:

- Medium: the research rules did not reach the subagents that `bmad-deep-recon` starts.
- Medium: the holdout rule did not cover a paraphrase of a Scenario.
- Medium: `TC-11.4-02` did not search the DM worktree for research files.
- Medium: `TC-11.4-02` could fail on a correct Dev web call made after the answer.
- Low: a small question ran a `standard` research. It is now `quick`.
- Low: DM steps said nothing about a request that moved up.
- Low: setup guide did not say that search words go to outside services.
- Low: the design `permissions.allow` row did not name `Read`, `Grep`, `Glob`.
- Low: `TC-11.4-01` waited a fixed 10 s; `TC-11.4-02` rewrote `sessions.json` in place; cleanup could match another Claude session.

Rejected:

| Finding | Reason |
| --- | --- |
| A DM restart loses the running research | The runner gives the request back when the wait ends. The fix adds a restart step |
| "No answer found" closes the request | The plan approval asks for this reply. The Lab Agent can open a new request |
| Small research with no answer has no way out | `## Ask for help` still applies (3 failed tries, missing tool) |
| No UAT for a real App Validator or a partner pass-on | More real sessions cost more. Listed below as not verified |
| `start-agent.sh` accepts 2 or 3 arguments | Harness only, scripted calls |
| The harness Dev has a Term Set name, not the Lab name | No case step uses the name |

Deferred: none.

## Checks

| Check | Result |
| --- | --- |
| `ruff format --check`, `ruff check` | clean |
| Python, all tests | 9303 passed |
| Installer tests | 124 passed |
| `check_settings`, `check_api`, `check_data`, `check_records_negative`, `check_gh`, `check_hooks_negative`, `check_states` | pass |

## Not verified

- `TC-11.4-01` and `TC-11.4-02` NOT RUN. The VM was not touched.
- No real Agent has read the new skill text. Only skill text controls the choice of way, the search words and the holdout rule.
- No case runs a real App Validator or a partner that passes a `Research:` request on.
- `TC-11.4-01` takes its claim setup from `TC-4.3-01`, last passed 2026-11-03. A newer claim check can refuse it.
- `TC-11.4-02` starts the private tmux server through launchd before the runner. Not proven.
- Design renderers and diagram checks not run.

## Found, not changed

- `tests/uat/harness/story-3-7/claude-stand-in.py` does not answer `claude auth status` (read, not run). Older cases that launch Agents, for example `TC-4.3-01`, can fail. The two new cases answer it in their own setup.
- `validate_json.py` on `designs/05-claude-code-integration` reports `BAD 1` at `hook-io.examples.json[13]`. File not touched.
- `runtime/celestia/shared/api/impl/claude_smoke_probes.py:143` has its own allow list with no web tools. It is not a Role settings file.
- `designs/05-claude-code-integration/settings/dev.settings.json` already held example paths with a real home folder name. Only the two entries changed.
