- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: Decide whether the installer copies `test_*.py` files into `<product>/.factory-runtime/`; `utils/test_error_codes.py` reads `error-codes.md` from the planning folder and would fail there.
  evidence: maybe-false, would be medium. Settle it in Story 1.2 by listing what the installer copies from `runtime/`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: AGENTS.md gives two lint orders (line 25 "ruff check, then ruff format --check"; lines 240-241 the reverse).
  evidence: Both lines were written by Story 1.1; the fix edits an agent-context file.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: AGENTS.md lines 6, 293 and 317 still say no Factory code exists and the code tree is planned.
  evidence: Story 1.1 created the code tree; the fix edits an agent-context file.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: Pin the pytest and ruff versions used by the test and lint commands.
  evidence: `--with pytest` and `--with ruff` resolve the newest release each run, so lint or format results can change with no code change; the fix edits AGENTS.md.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: Decide how the Node installer (Story 1.2) gets the same tool list and minimums as `constants/tools.py`, and how it reports a missing `uv` when the Python check cannot run.
  evidence: The tool list exists only in Python; Story 1.2 AC says the installer runs the Story 1.1 tool check first.
