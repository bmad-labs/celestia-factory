# Triage — Story 9.2, round 1

Base commit `003bdec`; reviewed head `a5bd5cd`.
Sources: `report-verify-9-2-r1.md`, `review-blind-hunter-r1-s9-2.md`,
`review-edge-cases-hunter-r1-s9-2.md`, `review-verification-gap-finder-r1-s9-2.md`.

| Id | Source | Severity | Finding | Required fix |
| --- | --- | --- | --- | --- |
| T1 | edge | high | `agent_command.py:61-63`: `select` proves a byte is ready, not that `read()` returns; a pipe or socket that sends `{"n"` and stays open blocks in `read()`. | Read stdin without a blocking call on any non-regular stream: drain the bytes available now with `os.read` while `select` says ready, stop at a size cap; a regular file or a stream with no descriptor may still use `read()`. An incomplete object is `InputError`, never a wait. |
| T2 | gap | high | AC1 has no bounded-time observation; `read_calls == 0` proves no read, not that the call answers. | One test runs the call in a daemon thread with `join(2)` and asserts the thread finished and the call answered. It must cover both the flags path and the partial-pipe path. |
| T3 | gap, edge, verifier | high | The `select`-true branch has no test: `StringIO` takes the no-descriptor branch, so a wrong `select` list ships green. | Add a real temp file holding one JSON object, and a pipe or socketpair carrying a complete object then closed; both must parse. Keep the `StringIO` cases. |
| T4 | edge | medium | `display_names.py:35`: the synced `term-set.schema.json` accepts `{name, pronouns}`, and `display_name_index` raises `TypeError: unhashable type: 'dict'` on a mapping value. | Read both forms; a mapping yields its `name`. Do not implement pronouns here; Story 9.10 owns them. |
| T5 | blind | medium | Seven `skills/factory-*/SKILL.md` files still say "stdin wins when you give both". | State the design rule: with any flag, stdin is not read; with no flag, stdin is read only when ready. |
| T6 | verifier, gap | medium | `spec-9-2-…md` still reports `5984 passed, 9 failed`, never records the baseline repair, and claims "design is not edited" while the branch carries the design clauses. | Fill `## Verification` from the final gate run (5993/0), name commits `e620bc5` and `e6ad16c`, and state that the design row is read back, not edited by this Story. Make the UAT sentence precise: flags now beat stdin and the help line changed; the unit tests prove the rule. |
| T7 | edge | low | A closed stdin makes `isatty()` raise, so the call answers `CF999`. | Treat a closed or unreadable stream as no input. |
| T8 | blind | refuted | Blind H1: flags-first reverses Story 2.1 AC 3 and `TC-2.1-03`. | Not a defect: `agent-commands.md:12` and CAP-2 decide the rule, and 9.2 AC1 asks for it. `epics.md:883` and `TC-2.1-03` are stale. The verifier updates the case and the test plan; `epics.md` gets a correct-course clause (blocker: that plan edit needs the User's approval). |
| T9 | edge | accepted | `celestia cmd -- <<JSON` is refused; buffered-wrapper bytes are invisible to `select`. | Accepted: `--` is not a documented input form; the CLI reads stdin once per process, so no buffer exists. Record both in the Story notes. |
| T10 | blind | medium | `control.hold` keeps `hold` required, so `--clear-draft` cannot leave the hold flag unchanged. | Design amendment through `bmad-correct-course`: `hold` optional, at least one of `hold` / `clear_draft` required. Not this Story's code. |
| T11 | blind | medium | `TC-2.1-03` asserts the old rule and would fail on this branch. | Verifier updates the case and its `test-plan.md` row to the design rule after the build fix. |

## Not fixed in this round

- T8's `epics.md` clause: needs the User's approval; the product follows the design.
- T10, T11: owned by the correct-course and verifier sessions, not the builder.
