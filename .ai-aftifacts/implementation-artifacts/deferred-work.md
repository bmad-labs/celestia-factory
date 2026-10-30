- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: AGENTS.md gives two lint orders (line 25 "ruff check, then ruff format --check"; lines 240-241 the reverse).
  evidence: Both lines were written by Story 1.1; the fix edits an agent-context file.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: AGENTS.md lines 6, 293 and 317 still say no Factory code exists and the code tree is planned.
  evidence: Story 1.1 created the code tree; the fix edits an agent-context file.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: Pin the pytest and ruff versions used by the test and lint commands.
  evidence: `--with pytest` and `--with ruff` resolve the newest release each run, so lint or format results can change with no code change; the fix edits AGENTS.md.- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-3-validated-factory-settings.md`
  summary: Pin `jsonschema` in the test command, and declare it in the PEP 723 header of every app that loads config (runner, Story 1.6).
  evidence: medium. Three tests assert jsonschema's English messages; a new release can reword them. The fix edits AGENTS.md.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-4-blackboard-record-and-snapshot-store.md`
  summary: Story 1.6 wiring must call each record repository from one thread, or add an in-process lock; `tail` reads without the file lock and can race a rollover rename.
  evidence: medium. The in-memory request-id index is a plain dict; the runner has a socket server and timers.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-5-github-app-token-and-the-factory-state-branch.md`
  summary: A rebase conflict that repeats every loop gives CF503 each minute with no stop; raise an Escalation or a health problem after N loops.
  evidence: medium. Local `factory/state` commits would never reach GitHub. Escalations come in Epic 2; the runner health list in Story 1.6.
