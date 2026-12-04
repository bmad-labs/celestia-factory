# Review — Edge Cases Hunter, round 2, Story 9.2

Branch `fix/9-2-stdin-no-wait`, head `1fbab22`, base `003bdec`.
Lens: edge cases only. Round-1 rows T1–T7 are checked, not re-reported unless a fix is wrong.

Method: read the new drain in `agent_command.py:76-117` and the display-name change in
`display_names.py:29-42`, then ran each listed scenario against the real module with a pipe, a
socketpair, a directory descriptor, a high descriptor and a buffered wrapper. Counts below are runs,
not estimates.

## Verdict on the round-1 fixes

| Row | State |
| --- | --- |
| T1 blocking read | Fixed for a silent stream. The drain introduces two new boundaries, F1 and F2. |
| T2 bounded-time test | Test present. Both paths are covered. |
| T3 select-true test | Test present (regular file, pipe closed, pipe open). |
| T4 `display_names` mapping | Fixed for the index. Sibling readers still assume a string (F5–F7). |
| T7 closed stdin | Fixed. `isatty()` on a closed `StringIO` returns None; test present. |

## Findings

### F1 — Silent `{}` when the pipe holds bytes that have not arrived yet

- **Severity:** high
- **Location:** `runtime/celestia/shared/transports/cli/agent_command.py:105-106`
- **Line:** `            if not select.select([descriptor], [], [], 0)[0]:` / `                break`
- **Scenario:** `printf '%s' "$JSON" | celestia escalation open`. The writer process has the bytes,
  but it has not been scheduled yet. The first `select` with timeout 0 answers "not ready", the loop
  breaks with zero chunks, `_stdin_text` returns `""`, `object_on_stdin` returns `None`, and
  `params_from` sends `{}` (`agent_command.py:59`). Five of five runs at 20 KiB returned no object
  (probe: `20000: ok 4/5 partial [-1]`). AC3 ("no data ready → `{}`") sanctions a silent stdin. It
  does not sanction a stdin whose writer is mid-write.
- **Why it matters:** `agent.escalation.open`, `agent.records.show`, `agent.memory.list`,
  `agent.worktree.list` and `agent.inbox` have no required field in `_api.json`. A dropped object is
  not refused: `escalation open` opens an empty Escalation, `records show` returns a default record.
  The Agent gets a success answer for a request it did not make.
- **Smallest fix:** a stream that starts arriving must not be declared silent. Read one chunk
  blocking-free, and only then treat later not-ready as truncation (F2). Or give the first `select`
  a small bounded timeout (for example 0.2 s) while `total == 0`. Bounded, so the Story's "never
  waits" still holds.
- **Real or theoretical:** real, observed.

### F2 — Any stdin object larger than the pipe buffer is truncated, and the 1 MiB cap is unreachable

- **Severity:** medium
- **Location:** `runtime/celestia/shared/transports/cli/agent_command.py:103-113`, cap at line 21
- **Line:** `    while total < STDIN_LIMIT:` and `            chunk = os.read(descriptor, min(_READ_CHUNK, STDIN_LIMIT - total))`
- **Scenario:** a writer sends one valid JSON object of 70 KiB, 100 KiB, 300 KiB or 1 MiB in one
  continuous write. A pipe holds about 64 KiB, so the writer blocks and refills. Each time the reader
  outruns the writer, `select` says not ready and the drain stops mid-object. Measured: 70 KiB 1/5
  parsed, 100 KiB 1/5, 300 KiB 1/5, 1 MiB 0/5. The answer is `CF101 The <name> input is not JSON`,
  which names the wrong fault.
- **Why it matters:** `STDIN_LIMIT` advertises 1 MiB, and the drain cannot deliver it over a pipe.
  The cap also silently cuts a larger object at 1 MiB and reports it as invalid JSON.
- **Smallest fix:** after the first chunk, treat a not-ready `select` as "writer still busy", not as
  end of input: wait on the same descriptor with a small timeout (for example 50 ms) while
  `total < STDIN_LIMIT`. Report a size overflow as its own message, not "not JSON".
- **Real or theoretical:** real, observed. A heredoc is a regular file, so the common Agent path is
  safe; a pipe with a large body is not.

### F3 — A descriptor at or above `FD_SETSIZE` is swallowed as "no input"

- **Severity:** low
- **Location:** `runtime/celestia/shared/transports/cli/agent_command.py:105-109`
- **Line:** `        except OSError, ValueError:`
- **Scenario:** stdin is duplicated to a descriptor of 1024 or more (`0<&2000`, a long-lived shell
  with many open files). `select.select` raises `ValueError: filedescriptor out of range in select`.
  The handler breaks the loop and returns `""`, so the call runs with `{}` (probe: `fd 2000 ->
  None`).
- **Why it matters:** a loud boundary error becomes a silent default call. Rare for the CLI, which
  opens few descriptors.
- **Smallest fix:** keep `ValueError` out of the break list, or convert it to
  `InputError(f"The {name} input could not be read")`. A stream that cannot be polled is not an
  empty stream.
- **Real or theoretical:** real, observed; low likelihood.

### F4 — A directory descriptor reads as no input

- **Severity:** low
- **Location:** `runtime/celestia/shared/transports/cli/agent_command.py:92-96,110`
- **Line:** `        if stat.S_ISREG(os.fstat(descriptor).st_mode):`
- **Scenario:** `celestia records show < .` The descriptor is a directory, so the regular-file
  branch is skipped. `select` reports ready, `os.read` raises `OSError: EISDIR`, the handler breaks
  and the call runs with `{}` (probe: `dir fd -> None`).
- **Why it matters:** a mistyped redirection turns into a successful call with defaults. The same
  swallow hides a read error on any non-regular file.
- **Smallest fix:** distinguish end-of-input from a read fault. Break on `b""` and on
  `BlockingIOError`; raise `InputError` on any other `OSError`.
- **Real or theoretical:** real, observed; a user mistake, not an Agent path.

### F5 — `TermSet.display_name` returns the whole mapping, so a launch crashes

- **Severity:** medium
- **Location:** `runtime/celestia/shared/domain/entities/config.py:109` (and line 116)
- **Line:** `            return self.names[fixed_id]`
- **Scenario:** the schema this branch ships (`term-set.schema.json`, `nameEntry`) permits
  `po = {name = "Nahida", pronouns = "she/her"}`. `display_name_index` now reads that form, but
  `display_name` returns the dict. Probe: `display_name('po') -> {'name': 'Nahida', 'pronouns':
  'she/her'}`. `launch_session_handler.py:116` passes it to `SessionLaunch.display_name`, which
  `claude_cli_process_api.py:88` puts into the argv list as `--name`, and the registry record at
  `launch_session_handler.py:239` stores it as the session name.
- **Why it matters:** the object form is now legal config, so a Role with pronouns cannot start: the
  argv element is a dict and the process spawn raises `TypeError`. The fix applied in
  `display_names.py` reached one reader of the widened type and missed this one.
- **Smallest fix:** one reader for the entry, used by both: `TermSet.display_name` returns
  `_name_of(self.names[fixed_id])`, or the entity normalises `names` to strings at construction.
  Add the object-form case to `test_load_config.py:68`.
- **Real or theoretical:** real and latent. No shipped Term Set uses the object form yet.

### F6 — A Lab may take a Term Set display name when that entry is an object

- **Severity:** medium
- **Location:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1608`
- **Line:** `        names = [*config.term_set.names.values(), *(role.value for role in Role)]`
- **Scenario:** the reserved list holds `{"name": "Nahida", "pronouns": "she/her"}` instead of
  `"Nahida"`. `lab_name_free` (`lab_slot.py:67`) compares keys, so a generated Lab name `Nahida` is
  free and is accepted. `display_name_index` then maps `Nahida` twice and
  `names.update(_lab_names(...))` lets the Lab win.
- **Why it matters:** `lab_name_free`'s own docstring names this outcome ("`display_names.py` maps a
  name to one id, last one wins"). `SendMessage Nahida` then reaches the Lab member, not the PO.
- **Smallest fix:** reserve `_name_of(...)` values in `_reserved_names`, or normalise the Term Set
  names once and pass strings everywhere (F5's fix covers both).
- **Real or theoretical:** real and latent, same precondition as F5.

### F7 — `control.hold` cannot resolve a Role by display name when the entry is an object

- **Severity:** low
- **Location:** `runtime/celestia/modules/control/usecases/set_hold_usecase.py:68` and `:83`
- **Line:** `    return next((fixed_id for fixed_id, name in names.items() if name == given), None)`
- **Scenario:** `celestia hold Nahida`. `_names()` returns the raw mapping, so `name` is a dict and
  never equals the given string. `_resolve` then raises the unknown-name refusal for a Role that the
  Term Set does name. `_display_name(...)` at line 88 would also print the dict into the summary.
- **Why it matters:** the User's hold command refuses a valid name, and the summary can read
  `{'name': 'Nahida'} is on hold.`
- **Smallest fix:** `return {fixed_id: _name_of(name) for fixed_id, name in ...items()}` in `_names`.
- **Real or theoretical:** real and latent, same precondition as F5.

### F8 — `_name_of` raises on a mapping that has no string `name`

- **Severity:** low
- **Location:** `runtime/celestia/shared/domain/rules/display_names.py:42`
- **Line:** `    return name["name"] if isinstance(name, Mapping) else name`
- **Scenario:** `{"name": 5}` puts the key `5` in a `dict[str, str]`; `{}` raises `KeyError "name"`;
  `{"name": {"x": 1}}` raises `TypeError: unhashable type: 'dict'`.
- **Why it matters:** these shapes cannot pass `_validate` at load (`nameEntry` requires a string
  `name`), so only a directly built `TermSet` reaches them — tests build one, and a future caller
  may. The declared type is `str | Mapping[str, str]`; a non-string `name` is outside it and is
  still admitted.
- **Smallest fix:** return `""` for anything that is not a `str`, and let `_is_agent`/the caller
  drop it; or annotate `Mapping[str, object]` and check `isinstance(value, str)`.
- **Real or theoretical:** theoretical.

### F9 — A Term Set entry missing from `names` makes a Lab naming crash

- **Severity:** low
- **Location:** `runtime/celestia/shared/domain/entities/config.py:116`
- **Line:** `        return f"{self.names['lab']} {lab_number} {_LAB_MEMBER_TITLES[member]}"`
- **Scenario:** a `TermSet` built without `lab` (a test fixture, or a hand-built config).
  `display_name("lab-1-dev")` raises `KeyError: 'lab'`. Line 109 also raises for a missing role id.
- **Why it matters:** the schema requires all nine keys, so the config path cannot produce it. The
  entity still allows it, and the failure is a `KeyError` rather than a domain error.
- **Smallest fix:** none needed for this Story. Record the assumption in the entity docstring, or
  validate the key set in `__post_init__`.
- **Real or theoretical:** theoretical, and pre-existing on the base commit.

### F10 — The drain always decodes UTF-8, while the no-descriptor path uses the stream encoding

- **Severity:** low
- **Location:** `runtime/celestia/shared/transports/cli/agent_command.py:115`
- **Line:** `        return b"".join(chunks).decode("utf-8")`
- **Scenario:** stdin is a pipe opened with another encoding (`PYTHONIOENCODING=latin-1`), and the
  object holds a non-ASCII display name. `source.read()` on `agent_command.py:88` decodes with the
  stream's encoding; the drain fails with `UnicodeDecodeError` and answers `CF101 "not JSON"`.
- **Why it matters:** two input paths give two results for one stream. The message names the wrong
  fault.
- **Smallest fix:** `decode(getattr(source, "encoding", None) or "utf-8", errors="replace")`, or pass
  the encoding into `_drained_text`.
- **Real or theoretical:** theoretical; the Agent shell does not set `PYTHONIOENCODING`.

### F11 — A body over `STDIN_LIMIT` is reported as invalid JSON

- **Severity:** low
- **Location:** `runtime/celestia/shared/transports/cli/agent_command.py:21,103`
- **Line:** `STDIN_LIMIT = 1024 * 1024`
- **Scenario:** a valid 1.1 MiB object is cut at 1 MiB and `json.loads` refuses it. The answer is
  `CF101 The <name> input is not JSON`.
- **Why it matters:** the caller cannot tell an oversized body from a malformed one, and the cap is
  not stated in `--help`.
- **Smallest fix:** when `total == STDIN_LIMIT` and the object does not parse, answer with a size
  message that names `STDIN_LIMIT`. Mention the cap in `help_text`.
- **Real or theoretical:** real but unreachable today, because F2 truncates first.

## Checked and handled

- Descriptor ready but `os.read` returns `b""` (EOF): loop breaks, no wait.
- `BlockingIOError` from a non-blocking descriptor: caught by `except OSError, ValueError`.
- `select` on a regular file: the `S_ISREG` branch returns before `select`; a temp-file object parses.
- `fileno()` on a stream without one: `io.UnsupportedOperation` falls back to `read()`.
- `isatty()` on a closed stream: `ValueError` returns None; test present.
- A socket that closes mid-object: `InputError "not JSON"`, verified with a socketpair.
- A tty that is not `sys.stdin`: `isatty()` returns None; the shell's own tty is never read.
- A `TextIOWrapper` over a pipe whose buffer was already read: bytes are invisible to `os.read`, so
  the call answers `{}`. Already accepted as T9; the CLI reads stdin once, so no second read exists.
- Flags-first ordering, a bare string entry, and a missing role in the map: no path is unguarded
  beyond F9.

## Deletion check

The diff retires "stdin wins when both are given" (`agent_command.py:54-59`). That contract is
replaced on purpose by AC1 and `agent-commands.md`; `help_text` and the seven
`skills/factory-*/SKILL.md` files state the new rule. No orphaned caller. Nothing to add.

## Counts

| Severity | Findings |
| --- | --- |
| high | 1 (F1) |
| medium | 3 (F2, F5, F6) |
| low | 7 (F3, F4, F7, F8, F9, F10, F11) |

Real and observed: F1, F2, F3, F4. Real and latent, behind the object-form Term Set: F5, F6, F7.
Theoretical: F8, F9, F10, F11.
