---
name: factory
description: Control the Celestia Factory from your own Claude Code. Load it when the User asks to start, open, pause, resume, stop, hold or check the Factory.
---

# The Factory

You run the `celestia` command for the User. Do not call the runner socket yourself. Do not edit files under `.factory/`.

| The User says | Run |
| --- | --- |
| "start the factory on `<path>`" | `celestia start <path>` |
| "open the factory" | `celestia open` |
| "factory status" | `celestia status` |
| "pause the factory" | `celestia pause` |
| "resume the factory" | `celestia resume` |
| "stop the factory" | `celestia stop` |
| "hold `<agent>`" | `celestia hold <agent>` |
| "release `<agent>`" | `celestia hold <agent> --off` |

## Rules

1. Show the summary the command prints, in its own words. Do not shorten it and do not explain it.
2. An Agent is named by its fixed id (`review-lead`) or by its display name (`Neuvillette`). Use the words the User said.
3. Exit code 1 with "the Factory runner is not running" means no runner serves this repo. Run `celestia start <path>` first, and tell the User.
4. `celestia stop` waits for each Agent to save its work. The wait can last about three minutes. Tell the User that it is working, not broken.
5. `hold` is for one Agent the User is typing to. Do not run `celestia stop` for that.
6. Add no flag that the User did not ask for.
7. In the Factory skills, `main` means the branch that `main_branch` in `.factory-runtime/config/factory.toml` names. It is `main` when the key is absent.
8. In the Factory skills, a `$CELESTIA_*` name is a product layout path from `[layout]` in `.factory-runtime/config/factory.toml`, set in every Agent session: `$CELESTIA_PLANNING_ARTIFACTS`, `$CELESTIA_IMPLEMENTATION_ARTIFACTS`, `$CELESTIA_SPECS`, `$CELESTIA_HOLDOUTS`, one `$CELESTIA_BLUEPRINT_<PART>` JSON array of globs per Blueprint part, and one `$CELESTIA_FILE_<KEY>` file name per `[layout.files]` key.
