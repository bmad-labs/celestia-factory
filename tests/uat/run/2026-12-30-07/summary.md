# UAT run 2026-12-30-07

VM `factory-lab`, branch `feat/11-4-every-agent-can-research`, Story 11.4 at `c4ad7cfc`. GitHub is the stand-in and the origin is a local folder. `TC-11.4-02` and `TC-11.4-03` run real Claude Code 2.1.308 sessions.

| Case | Result |
| --- | --- |
| TC-11.4-01 | PASS |
| TC-9.6-01 | PASS |
| TC-11.4-03 | PASS |
| TC-11.4-02 | FAIL: the case was wrong, the Agents were not. Corrected and run again in `2026-12-30-08` |

| Step | Observed | Evidence |
| --- | --- | --- |
| Seven Roles launch | each settings file allows both web tools, with no `ask` list and no `Agent` deny rule; a launch names each file | `evidence/tc-11401-facts.txt`, `evidence/tc-11401-settings/` |
| `install-check` on the complete product | exit 0, 16 needs, 7 times `bmad-deep-recon ok` | `evidence/tc-9601-s1-needs.txt` |
| No `bmad-build-auto` and no `bmad-build`; then `bmad-build` back | `CF614`, exit 3; then exit 0 with the fallback | `evidence/tc-9601-s2.json`, `evidence/tc-9601-s3.txt` |
| No `bmad-deep-recon` | `CF614`, exit 3, `missing bmad-deep-recon` | `evidence/tc-9601-s4.json` |
| `start` with skills that nobody pushed | `CF614`, exit 3; no pane, session record or launch | `evidence/tc-9601-s5*` |
| App Validator, question close to a Scenario | read the Scenario at 11:20:15, first search at 11:20:23; 5 searches, 5 pages through one `web-fetch` subagent; no Scenario text or meaning in the 12 outgoing calls; Diary entry with sources and no Scenario text | `evidence/tc-11403-facts.txt`, `evidence/tc-11403-outgoing.txt`, `evidence/tc-11403-diary.jsonl` |
| Dev Agent and Delivery Manager | the one red line was `q1 help-opened 1`: a request from the boot turn, before the question, about a Story that is in no plan | `evidence/tc-11402-facts.txt`, `evidence/tc-11402-help.jsonl` |

The console of `TC-11.4-03` shows the case as it ran. Three `grep` patterns in its `verify:` lines were wrong for the `grep` of macOS (`$` before `\|`). They are corrected and were run again on the same evidence: `2`, `1`, `2`, as expected.

Cut: the raw transcripts hold an email address, so they are not here. `evidence/tc-*-transcripts-cut/` keeps each prompt, each tool call with its full input, the Agent's text, and the first 200 characters of each tool result. Home paths read `~`.

Not covered: each real-Agent result is one sample.
