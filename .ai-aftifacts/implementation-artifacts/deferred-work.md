- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: AGENTS.md gives two lint orders (line 25 "ruff check, then ruff format --check"; lines 240-241 the reverse).
  evidence: Both lines were written by Story 1.1; the fix edits an agent-context file.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: AGENTS.md lines 6, 293 and 317 still say no Factory code exists and the code tree is planned.
  evidence: Story 1.1 created the code tree; the fix edits an agent-context file.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: Pin the pytest and ruff versions used by the test and lint commands.
  evidence: `--with pytest` and `--with ruff` resolve the newest release each run, so lint or format results can change with no code change; the fix edits AGENTS.md.