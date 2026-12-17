# TC-1.20-01 runner notes
Preconditions 4/4 PASS. Setup And PASS (ps count 2; both stops print Stopped). Parts A, B, C: all Then/And PASS.
Part C first run failed at the push step: zsh read "$ARCH_SHA:refs" as the :r modifier. Fixed to "${ARCH_SHA}:refs/..." and re-ran Part C; first run evidence kept as attempt-c1-*.
Timings: see evidence/tc-12001-start-times.txt (start about 18-20 s, stop about 192-196 s).
Runtime sha 5fc765b9 before and after Setup (no deploy diff, no push in Setup). PR 223 squash-merged, merge commit 391a7fcd.
