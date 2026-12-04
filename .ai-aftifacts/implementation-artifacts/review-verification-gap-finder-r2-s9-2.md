# Review — Verification Gap Finder, round 2, Story 9.2

Branch `fix/9-2-stdin-no-wait`, head `1fbab22`, base `003bdec`. Lens: verification gap only.
Commits under test: `216c66d` (fix and tests), `fb10afa` (UAT case), `1fbab22` (records).
Round-1 triage read from `triage-9-2-r1.md`.

Gates re-run at the reviewed head (working tree differs only in
`tests/uat/run/2026-11-10-01/product*` fixture files):

| Gate | Claim in the record | Re-run result |
| --- | --- | --- |
| `ruff format --check` | 1136 files already formatted | same |
| `ruff check` | All checks passed! | same |
| `pytest` | 6000 passed, 0 failed | 6000 passed in 416.11s |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail | 36 pass, 0 fail |
| targeted suites | 57 + 64 + 6 passed | 127 passed |

---

## Findings

### Object-form Term Set name is read in one accessor only; `display_name` still returns the mapping

- **Severity:** medium.
- **Changed surface:** `term-set.schema.json` now accepts `{name, pronouns}` for every id
  (`runtime/celestia/shared/config/schemas/term-set.schema.json:71-96`), and `_name_of` reads that form
  (`runtime/celestia/shared/domain/rules/display_names.py:40-42`). The sibling accessor was not changed:
  `runtime/celestia/shared/domain/entities/config.py:109` `return self.names[fixed_id]`, typed
  `-> str` and declared `names: Mapping[str, str]` at `config.py:101`.
- **Impacted consumer:** `runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:116`
  `display_name = command.display_name or config.term_set.display_name(command.agent_id)`. The value
  goes to `_check_free` at `:259` (`agent.name == display_name`, which is never true for a dict, so the
  NAME_TAKEN guard stops working), to the tmux window name at `:195`, and into a record field at `:239`.
  Two more readers take the raw mapping: `modules/delivery/usecases/execute_request_usecase.py:1608`
  (`[*config.term_set.names.values(), …]`, a dict lands in the reserved-name list) and
  `modules/control/usecases/set_hold_usecase.py:68`.
- **Supersession signal:** the schema sync in this branch makes the object form valid config, and
  `_name_of` exists in the same commit to read it. Both sites have the same contract: a fixed id gives
  one display name string.
- **Existing test evidence:** every `TermSet` in the suite uses string values —
  `shared/domain/entities/test_config.py:23` (`TEYVAT_NAMES`), `shared/config/test_load_config.py:68`
  `assert config.term_set.display_name("po") == "Nahida"`. The one object-form test,
  `shared/domain/rules/test_display_names.py:102-114`, calls `display_name_index` only. A
  `grep -rn "pronouns" --include="*.py" runtime/` returns that one test and the rule's docstring, so no
  test exercises `display_name` or the other two readers with a mapping value.
- **Missing verification:** no test loads or builds a Term Set whose entry is `{"name": …, "pronouns": …}`
  and asserts `TermSet.display_name(id)` returns the string.
- **Demonstration:** load a config with `[names] po = {name = "Nahida", pronouns = "she/her"}`; the
  schema accepts it, `display_name("po")` returns `{'name': 'Nahida', 'pronouns': 'she/her'}`, and none
  of the tests above fail because every one of them uses a plain string.
- **Consequence:** a User who sets pronouns gets a dict where a display name belongs. The session launch
  either writes a non-string record field or names the tmux window with a dict, and the duplicate-name
  guard silently stops matching. Story 9.10 makes this reachable for every User.
- **Disposition:** `patch` — add to `shared/domain/entities/test_config.py` a case
  `test_should_return_the_name_when_the_term_set_value_is_an_object`, arranging
  `TermSet(..., names={"po": {"name": "Nahida", "pronouns": "she/her"}})` and asserting
  `target.display_name("po") == "Nahida"`. Fix at the entity, not the rule: `display_names.py` already
  imports `config.py`, so the mapping check belongs on `TermSet` and `_name_of` should use it.

### "With any flag, stdin is not read" is not verified; the test counts only `TextIOWrapper.read`

- **Severity:** medium.
- **Changed surface:** the rule at `03-ingress-api/agent-commands.md:12` ("With any flag, stdin is not
  read") and AC1. The code path moved the read to `os.read`
  (`runtime/celestia/shared/transports/cli/agent_command.py:105-107`).
- **Impacted site:** `runtime/celestia/shared/transports/cli/agent_command.py:54-59` `params_from`;
  `apps/cli_app.py:381-383` `_object_from_stdin`.
- **Existing test evidence:** `test_agent_command.py:131` `assert source.read_calls == 0`, where
  `read_calls` is incremented only by `SilentStream.read` (`test_agent_command.py:32-34`). The flag path
  never calls that wrapper; a future `object_on_stdin(source, …)` call would drain with `os.read` and
  leave `read_calls` at 0. The other candidate,
  `test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given`
  (`test_agent_command.py:146-155`), only asserts the flags are the result, so a read-then-discard also
  passes it. The record leans on the same weak proof: spec line 43
  "`read_calls == 0` is the "never reads" proof".
- **Missing verification:** an assertion that the call touches no descriptor when a flag is present.
- **Demonstration:** change `params_from` to
  `flags = _flag_params(...); object_on_stdin(source, name); return flags`. On the silent pipe,
  `_stdin_text` runs `isatty`, `fileno`, `fstat`, `select` (not ready), and returns `None`; `read_calls`
  stays 0 and the params stay the flags. All four stdin tests stay green. Bytes in a pipe that carries
  data would be consumed and lost, which is exactly what the design row forbids.
- **Consequence:** a regression that drains the caller's stdin under flags ships green; a piped
  `cat x | celestia … --flag` loses `x` for the next command in the pipeline.
- **Disposition:** `patch` — make the AC1 stream fail on any access: give `SilentStream` a `fileno` that
  raises `AssertionError("a call with flags must not touch stdin")` (keep `isatty`), and keep the
  `join(2)` bound. The flags path calls neither, so the test still passes and now proves the rule.

### The 1 MiB stdin cap has no test at, below, or above the limit

- **Severity:** medium.
- **Changed surface:** `runtime/celestia/shared/transports/cli/agent_command.py:21`
  `STDIN_LIMIT = 1024 * 1024`, and the loop bound at `:103` `while total < STDIN_LIMIT`.
- **Impacted site:** every pipe and socket stdin, through `_drained_text` (`:99-117`).
- **Existing test evidence:** `grep -rn "STDIN_LIMIT" --include="*.py" runtime/` returns only the module
  itself. The pipe tests (`test_agent_command.py:212`, `:226`, `:265`) carry 9-19 bytes. The record says so
  itself: spec `:123-124` "**Not proven:** a stdin object above 1 MiB is refused at the cap rather than
  read."
- **Missing verification:** one case above the cap and one at the cap.
- **Demonstration:** raise `STDIN_LIMIT` to 1 GiB, or drop the bound to `while True` (safe only because
  `select` has a zero timeout), and the whole suite stays green: nothing observes the memory bound the
  commit subject claims ("bound stdin reads").
- **Consequence:** the headline bound is unpinned. A later edit that removes or mistunes it ships without
  a red test, and a large heredoc is drained into memory.
- **Disposition:** `patch` — in `test_agent_command.py`, add
  `test_should_refuse_when_a_pipe_carries_more_than_the_stdin_limit`: a writer thread puts one valid
  object padded past `STDIN_LIMIT` on a pipe, the assertion is `pytest.raises(InputError)`; and add
  `test_should_parse_when_a_pipe_carries_exactly_the_stdin_limit` (whitespace-padded object of exactly
  `STDIN_LIMIT` bytes → parsed). The writer must be a thread: a pipe holds 64 KiB, so a direct
  `os.write` of 1 MiB blocks.

### The Story record still describes a gate that does not exist (`_input_ready`)

- **Severity:** low.
- **Changed surface:** the record's account of the code, not the code.
- **Impacted site:** `.ai-aftifacts/implementation-artifacts/spec-9-2-a-celestia-call-never-waits-on-its-own-input.md:54-55`
  "- `object_on_stdin` gates in order: `isatty()` is True gives `None`; `_input_ready` is False gives
  `None`; only then `read()`. The JSON messages stay verbatim."
- **Existing test evidence:** `grep -rn "_input_ready"` matches only documents (`report-build-9-2.md`,
  `report-verify-9-2-r1.md`), never `runtime/`. The real gate is `_stdin_text` at
  `agent_command.py:76-96`, and its order is `isatty` → `fileno` → `S_ISREG` → drain.
- **Missing verification:** the record is the artifact a later reader trusts; it names a symbol that was
  removed before the reviewed head.
- **Demonstration:** a reader who follows spec line 54 looks for `_input_ready`, finds nothing, and cannot
  tell whether the readiness gate or the drain loop is the shipped rule.
- **Consequence:** the record and the code disagree on the one mechanism the Story is about.
- **Disposition:** `patch` — rewrite spec `:54-55` to name `_stdin_text`, its four branches, and
  `STDIN_LIMIT`; the AC-to-test row at `:43` should name the descriptor assertion from finding 2 as the
  proof, not `read_calls`.

---

## Other findings

- **Severity:** low. `agent_command.py:99-117` truncates silently at `STDIN_LIMIT` and then parses the
  prefix. An input longer than the cap is refused only because the cut prefix usually fails `json.loads`.
  If byte 1 MiB lands on the closing `}` of the object, the truncated payload is accepted and the rest of
  the stream is left unread — the opposite of the record's "refused at the cap rather than read"
  (spec `:123`). No test covers it. A refusal on `total == STDIN_LIMIT` with bytes still ready would make
  the claim true.

## Checks that found no gap

1. The bounded tests fail on a blocking call. `_call_within_two_seconds`
   (`test_agent_command.py:38-53`) asserts `not worker.is_alive()` after `join(2)`; `os.read` and `select`
   release the GIL, so a hung call leaves the thread alive and the assert fails. The 2 s bound is stricter
   than `RUNNER_ANSWER_TIMEOUT` (30 s, `shared/domain/constants/timings.py:74`).
2. The half-object bounded test proves both: refusal by type (`test_agent_command.py:279`) and the bound by
   `join(2)`; the exact message is pinned by the unbounded twin at `:226-242`. It asserts the type, not
   `outcome["value"]`, which is fine because `_call_within_two_seconds` has no success value to compare.
3. The regular-file test (`:199-209`) runs the production `stat.S_ISREG` → `source.read()` branch with a
   real file, no mock. The `select` branch is exercised by the pipe tests at `:212` (complete object) and
   `:226` (half object), both real descriptors.
4. The closed-pipe test (`:212-223`) closes the write end and asserts the full object
   `{"record": "diary"}`, so it proves parse, not just no-throw.
5. Cap: gap above, finding 3.
6. `display_names`: the plain string form is pinned by `test_display_names.py:26-46`, the object form by
   `:102-114`. The `they/them` fallback is CAP-10 and Story 9.10; `_name_of` never reads pronouns, and the
   schema makes `name` required, so a mapping without `name` cannot come from config. No gap here.
7. Record counts match the head: 6000/0, 36/0, 127 targeted, ruff 1136 + clean, all re-run. The only stale
   claim is `_input_ready` (finding 4), which sits in Implementation Notes, not `## Verification`.
8. `TC-2.1-03` now states the CAP-2 rule and its flags scenario expects `CF000`/exit 0, which is what the
   new code does; the case and the `test-plan.md` row are both NOT RUN and the old observed table is
   labelled as the old rule. No assertion remains that the new code would contradict.
