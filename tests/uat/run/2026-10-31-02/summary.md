# UAT run 2026-10-31-02 — Stories 1.1, 1.4, 1.6, 1.10

**Cases**: the twelve runnable cases of Stories 1.1, 1.4, 1.6 and 1.10.
**Environment**: real CLI and hook processes, real tools on `PATH`, scratch homes and `.factory` stores under
`tests/uat/run/2026-10-31-02`, the Factory's private tmux server where a case needs a pane.
**Not used**: GitHub, keychain, the User's product repo, iTerm2, a real Claude Code turn.

| Case | Verdict | Note |
| --- | --- | --- |
| TC-1.1-01 repo tree | PASS | after fixing the case: `for path in` shadowed `PATH` in zsh |
| TC-1.1-02 install-check passes | PASS | 5 tools, `All 5 tools pass.` |
| TC-1.1-03 too-old tool refuses | PASS | `CF607`, exit 3, no `brew` call |
| TC-1.4-01 append writes one line | PASS | after fixing the case: `"model"` appears twice in the schema |
| TC-1.4-02 request id | PASS | same id returns the first record; other fields `CF104` |
| TC-1.4-03 rollover and snapshot | PASS | 20 001 lines across the archive; snapshot archive kept |
| TC-1.6-01 status on the socket | PASS | plain sentence and `--json` object |
| TC-1.6-02 runner down | PASS | `CF601`, exit 1, both forms |
| TC-1.6-03 protocol and callers | PASS | `-32700`, `-32601`, `CF207`, `control.status` ok |
| TC-1.10-01 Protected write denied | PASS | `CF202`, one `guard.alert`, file not created |
| TC-1.10-02 gh write denied, read allowed | PASS | `CF204`, one alert, read silent |
| TC-1.10-03 project guard | PASS | after fixing the case: the shim is built, no Factory home |

## Case defects found and fixed

1. **`TC-1.1-01` shadowed `PATH`.** In zsh `path` is tied to `PATH`; the loop left `PATH` as the last element
   and every later command failed with 127. The loop variable is now `design_path`.
2. **`TC-1.4-01` expected the wrong grep count.** `"model"` appears twice in `P_SESSION_STARTED` (the
   `required` list and `properties`). The check now matches `"model": {`.
3. **Nine installer invocations ran in the wrong folder.** `installer/cli.mjs` installs into
   `process.cwd()`, so a case that did not `cd "$PRODUCT"` would have written `.factory-runtime/`,
   `.claude/skills/`, `_bmad/custom/` and `.github/workflows/` into this real repo. Every such block now
   does `mkdir -p "$PRODUCT"` and `( cd "$PRODUCT" && node ... )`. The one run that hit this
   (`TC-1.6-01`) was executed with the corrected folder, and every assertion ran unmodified.
4. **`TC-1.10-03` expected a runner-built home.** The guard does not need one. The case now builds the shim
   exactly as the runner writes it.

## Observations for the Stories

- The runner's `config is invalid` problem appears in every run that starts a runner without a product
  config. It changes no answer; the cases treat it as expected noise.
- `celestia status` on a runner with no config is healthy and reports `Running. No Agent runs yet.`
