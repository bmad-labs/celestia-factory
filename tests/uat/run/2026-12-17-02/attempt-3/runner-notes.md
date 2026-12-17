# TC-1.20-01 run 2026-12-17-02 (runner notes)
Preconditions: 4/4 PASS. Setup: commit deployed to main (1d748d12.. before, local HEAD b59d6a55), start 19s, stop 197s.
Setup And: FAIL. runtime.json sha 5fc765b9 (differs from before 807655c6) but the runner process after start still ran runtime/807655c6/.../runner_app.py; grep -c for runtime/5fc765b9 = 0. Stopped per rule 4. Parts A, B, C NOT RUN.
