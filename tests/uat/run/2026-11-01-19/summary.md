# UAT run 2026-11-01-19 — Story 2.6 Lab Wikis and Wiki Proposals

**Cases**: TC-2.6-01 .. TC-2.6-06 PASS.
**Environment**: a scratch home `/tmp/cfuat-26/home` served by the real `runner_app.py` from a scratch
copy of the checkout's `runtime/` at `/tmp/cfuat-26/runtime` (`--repo acme/uat26`). The copy's `config/`
holds a filled `factory.toml` (the python preset's `quality.toml`) and its `AppTokenOnFirstUse` answers a
stand-in token, so no keychain and no network are touched. Each case's shell registers itself with
`write-session.py`, so the runner binds the caller by its process tree (AD-2). A stand-in `gh` first on
`PATH` answers `gh pr view`, `gh issue view --json author` and the check-runs call from
`/tmp/cfuat-26/gh-state.json`, and logs every call to `evidence/gh-calls.jsonl`. `seed.py` writes the one
`decision.recorded` the lesson cases name and the stand-in GitHub's three PRs, two authors and two check
runs. `run-cases.sh` ran the six cases in order; `setup.py` laid the home out and `start-runner.sh`
started the runner.
**Not used**: GitHub, the App key and keychain, the product repo, the User's tmux server and iTerm2, any
launchd job, any Claude Code turn, the Factory Wiki publish (Epic 7).

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.6-01 three writes create, replace, archive, log and list the Lab Wiki pages | PASS | `evidence/tc-2601-first.json`, `-second.json`, `-replace.json`, `tc-2601-page.md`, `tc-2601-archive.md`, `tc-2601-log.md`, `tc-2601-index.md` |
| TC-2.6-02 another Lab, `po`, the Factory Wiki, an absolute page, a dotted page and `closes` are refused | PASS | `evidence/tc-2602-own.json`, `-other-lab.json`, `-po.json`, `-factory.json`, `-absolute.json`, `-dotted.json`, `-closes.json` |
| TC-2.6-03 the proposal file, one `wiki.proposed`, its retry, and two holdout refusals | PASS | `evidence/tc-2603-propose.json`, `-retry.json`, `-holdout.json`, `-holdout-ref.json`, `tc-2603-proposal.md`, `tc-2603-index.jsonl` |
| TC-2.6-04 a lesson with no evidence, a dead decision id, and the real Decision Record | PASS | `evidence/tc-2604-no-evidence.json`, `-dead-decision.json`, `-decision.json`, `tc-2604-lessons.md` |
| TC-2.6-05 the User's issue, the bot's issue, an open PR, a merged PR and a failed check | PASS | `evidence/tc-2605-user-issue.json`, `-bot-issue.json`, `-open-pr.json`, `-merged-pr.json`, `-failed-checks.json`, `gh-calls.jsonl` |
| TC-2.6-06 the seven Role skills and the renderer's `--check` | PASS | `evidence/tc-2606-skills.txt`, `evidence/tc-2606-render.txt` |

## What each case showed

- **TC-2.6-01**: the three writes answered `labs/lab-1/wiki/testing/seed-user.md`,
  `labs/lab-1/wiki/notes.md` and the same page again, each exit 0. The first write created `wiki/`,
  `wiki/testing/`, `log.md` and `index.md`. After the replacement the page held the new text and
  `archive/testing/seed-user.20261101T044058474608Z.md` held the version it replaced. `log.md` held
  exactly three stamped lines, one per write; `index.md` listed `notes.md` and `testing/seed-user.md`.
- **TC-2.6-02**: Lab 2's Dev was refused `CF201` "lab-1 is not your Lab's Wiki; a Lab Wiki takes that
  Lab's Agents and the Delivery Manager"; `po` was refused `CF201` "Your Role cannot use this command";
  the Delivery Manager's `wiki: factory` was refused `CF201` "The Factory Wiki is the Librarian's; send a
  Wiki Proposal with `celestia wiki propose`"; `/etc/hosts.md` and `../outside.md` were `CF101` on
  `page`; `closes` was `CF101` "only the Factory Wiki closes Wiki Proposals". No refused call changed a
  page and none created `wiki/x.md`, `wiki/closed.md` or `.factory/wiki/`.
- **TC-2.6-03**: the proposal answered record `01a19569-291c-7159-9867-4a7e85dc870d` and
  `wiki-proposals/seed-user.md`; the file held the topic, the body and one `## Evidence` list; the index
  held one `wiki.proposed`; the retry answered the same record id and wrote no second line. Both holdout
  calls were `CF103` "Holdout files are not served by Factory commands", and neither file was written.
- **TC-2.6-04**: the lesson with no link was `CF101` naming `Lesson` and the three evidence kinds; the
  dead id was `CF101` naming the id; the seeded Decision Record id was accepted and the page held the
  lesson with its link. Neither refused call wrote a page.
- **TC-2.6-05**: issue 57 (`octocat`) was accepted, issue 58 (`celestia-factory[bot]`) was `CF101` "not
  an issue the User filed", PR 43 (`OPEN`) and PR 44 (merged, one failing check) were `CF101` "not a
  merged PR that passed all checks", and PR 42 (merged, one successful check) was accepted. The `gh` log
  held the two issue reads, the three PR reads and the two check-run reads, each on `acme/uat26`, and no
  write.
- **TC-2.6-06**: all seven Role skills held the same `## Wiki` section naming `celestia wiki propose` and
  the three evidence kinds; the Dev, Validator and Delivery Manager skills also named
  `celestia wiki write`. `uv run --no-project tools/render_agent_commands.py --check` printed nothing and
  exited 0.

## Harness gate

- **Control**: YES — the real `celestia` CLI sends each call over the runner socket, and a shell
  registered as an Agent is bound by its process tree.
- **Observation**: YES — the pages, the archive, `log.md`, `index.md`, the proposal file, the record, the
  exit codes and the `gh` log are read back from disk.
