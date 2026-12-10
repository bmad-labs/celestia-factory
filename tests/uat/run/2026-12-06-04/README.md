# Run 2026-12-06-04 — Story 9.19 pre-build probes

Host `factory-lab` (Tart, headless), Claude Code 2.1.308, run in the guest GUI session through
`launchctl asuser 501`. No court ran. `run-probes.sh` is the script; `guest-output/` holds the panes,
transcripts and hook logs copied from the guest.

| Probe | Result | Evidence |
| --- | --- | --- |
| Stop `{"decision":"block","reason":…}` feeds the reason back, cap 8 | PASS — 9 hook runs, 8 continuations, no tool call | `guest-output/p1/hook.jsonl`, `transcript.jsonl`, `pane-60s.txt` |
| `--disallowedTools AskUserQuestion` in an interactive tmux session | PASS — tool absent, no dialog, no tool call, `status: idle` | `guest-output/p2/transcript.jsonl`, `pane.txt`, `agents-43s.json` |
| Doorbell `FileChanged asyncRewake` cannot loop | PASS — one wake per file write, no self-sustaining loop over 16 writes | `guest-output/p3/file-changed-input.jsonl`, `transcript.jsonl`, `pane-b.txt` |

Nuance: a rewrite of the same bytes still wakes once, because `FileChanged` fires on the write. The bell is
append-only, so this suppresses nothing the Factory relies on.

The results are recorded in `.ai-aftifacts/implementation-artifacts/spec-9-19-every-turn-ends-with-an-outcome.md`
under `## Verification`.
