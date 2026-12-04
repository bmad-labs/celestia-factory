# Review — Edge Cases Hunter, round 3, Story 9.2

Branch `fix/9-2-stdin-no-wait`, head `a89bd8f`, base `003bdec`.
Lens: edge cases only. Round-2 rows are checked, not re-reported unless the fix is wrong.

Method: read the new drain (`runtime/celestia/shared/transports/cli/agent_command.py:86-147`) and the
Term Set normalization (`config.py`, `load_config.py`, `display_names.py`), then ran each scenario
against the real module on Python 3.14.6 with a pipe writer thread. Counts are runs, not estimates.

## Verdict on the round-2 fixes in this lens

| Row | State |
| --- | --- |
| R1 first-byte wait | Fixed. 50 ms and 150 ms late writers parse. A 250 ms start is still a silent `{}` (0.201 s, measured); that is the boundary R1 prescribed, so it is not re-reported. |
| R2 multi-chunk object | Fixed. 100 KiB parses; 1 MiB in one write parsed 10 of 10. |
| R3 size refusal and cap test | Fixed for a pipe. The cap is not applied on the regular-file path: E2. |
| R4/R6 one name reader | Fixed. `display_names` returns strings, `_reserved_names` and `_names()` read it, `CF608` on a nameless entry, tests for each. No reader of a raw value remains. |
| R7 encoding, unreadable descriptor | Fixed. `encoding` is used, a directory fd is `None` and tested. The `BlockingIOError` half is E4. |

## Findings

### E1 — A writer that pauses longer than the quiet window is refused as "not JSON"

- **Severity:** medium
- **Location:** `runtime/celestia/shared/transports/cli/agent_command.py:30` and `:131-132`
- **Line:** `STDIN_QUIET_WAIT = 0.1` / `        if not ready:` / `            break`
- **Scenario:** a producer writes one object in three chunks with 150 ms between them
  (`demo | celestia records tail`, a slow `jq`, a script that flushes per line). The second poll waits
  100 ms, sees nothing, breaks, and the buffer holds `{"record": "di`. `json.loads` refuses it and
  `object_on_stdin` answers `CF101 The records tail input is not JSON`
  (`agent_command.py:80`). Measured 3 of 3 runs: `InputError: The records tail input is not JSON`.
  The same stop is reached by the total bound: a prefix, then a 6 s silence, answered `CF101 not JSON`
  after 5.0 s (measured). Nothing is silent — the call is refused — but a valid object is refused,
  and the message names a fault the caller did not make.
- **Why it matters:** the drain exists to read a chunked pipe. The first-byte wait (200 ms) is the
  only window tuned for a slow *start*; the inter-chunk window is five times smaller, so the same
  writer passes when it starts late and fails when it pauses. The test
  `test_should_refuse_a_prefix_when_an_open_socket_holds_half_an_object` pins the `not JSON` text, so
  the message cannot change without it.
- **Smallest fix:** raise `STDIN_QUIET_WAIT` to 0.5 s (still under `STDIN_TOTAL_WAIT`, still inside the
  test's 2 s bound, and it costs nothing on the silent path, which is bounded by the first-byte wait).
  Optional second step: have `_drained_text` report whether it saw EOF, so a stop without EOF answers
  "the input stopped before the object was complete" instead of "not JSON".
- **Real or theoretical:** real, observed.

### E2 — The 1 MiB cap does not apply when stdin is a regular file

- **Severity:** low
- **Location:** `runtime/celestia/shared/transports/cli/agent_command.py:102-104`
- **Line:** `            return source.read()`
- **Scenario:** `celestia records tail < big.json` — a heredoc or a redirection is a regular file, so
  `_stdin_text` returns `source.read()` with no size check. A 2 MiB object was parsed and accepted
  (`len(pad) == 2097152`, measured); a 1 MiB object is accepted on both paths, so the cap boundary at
  exactly 1 MiB is consistent, and just above it the two paths disagree: the pipe answers `CF101 larger
  than the stdin limit`, the file is read whole.
- **Why it matters:** R3's contract is "refuse over-cap input with a clear `InputError`". The Agent's
  common path is the redirection, so the one path the cap was written for is the one that enforces it.
  The cost is only unbounded memory on a bad file, but a `--help` reader is told the cap exists.
- **Smallest fix:** `return source.read(STDIN_LIMIT + 1)` and raise the same size `InputError` when
  `len(text) > STDIN_LIMIT`; add a regular-file case one byte over the cap.
- **Real or theoretical:** real, observed.

### E3 — The poll event mask is discarded, so `POLLERR`/`POLLNVAL` read as "no input"

- **Severity:** low
- **Location:** `runtime/celestia/shared/transports/cli/agent_command.py:128` and `:133-136`
- **Line:** `            ready = poller.poll(min(wait, remaining) * 1000)`
- **Scenario:** the loop tests only that `ready` is non-empty. A `POLLNVAL` (the descriptor went away
  between `os.fstat` and the read) or a `POLLERR` (a socket stdin with an error) enters `os.read`,
  which raises `OSError`; the handler returns `None`, `object_on_stdin` returns `None`, and
  `params_from` sends `{}`. Probed with a `poll` that reports `POLLNVAL`: the call answered `None`.
  `POLLHUP` is the harmless member: `os.read` then returns `b""` and the loop breaks correctly.
- **Why it matters:** a failed input turns into a successful call with defaults on the five commands
  that have no required field (`escalation open`, `records show`, `memory list`, `worktree list`,
  `inbox`). That is R1's harm shape, on a rarer trigger.
- **Smallest fix:** read `event` from the pair; on `POLLNVAL` or `POLLERR` raise
  `InputError(f"The {name} input could not be read")`; on `POLLHUP` break as at EOF.
- **Real or theoretical:** theoretical. Needs the descriptor to fail between `fstat` and the read.

### E4 — `os.read` raising `BlockingIOError` returns "no input" instead of retrying

- **Severity:** low
- **Location:** `runtime/celestia/shared/transports/cli/agent_command.py:134-136`
- **Line:** `        except OSError:` / `            return None`
- **Scenario:** stdin is non-blocking (a socket some parent set `O_NONBLOCK` on) and `poll` reports
  readable but no byte is available when `os.read` runs. `BlockingIOError` is an `OSError`, so the call
  answers `None` and the CLI sends `{}`. Probed by raising it once: the call returned `None` after one
  read, with the object still in the pipe. `EINTR` needs no handling: Python 3.14 retries it (PEP 475).
- **Why it matters:** a transient "try again" becomes a skipped request. The quiet-window logic already
  exists to wait; this path should use it.
- **Smallest fix:** `except BlockingIOError: continue` before the general `except OSError`.
- **Real or theoretical:** theoretical on a blocking fd; real only for a non-blocking stdin.

### E5 — A Term Set built outside the loader still raises on a missing role id or a missing `lab`

- **Severity:** low
- **Location:** `runtime/celestia/shared/domain/entities/config.py:128-137`
- **Line:** `        return f"{names['lab']} {lab_number} {_LAB_MEMBER_TITLES[member]}"` and
  `            raise ValueError(f"{fixed_id!r} is not a fixed id")`
- **Scenario:** `TermSet(names={"lab": "Squad"})` → `display_name("po")` raises
  `ValueError: 'po' is not a fixed id`; `TermSet(names={"po": "Nahida"})` → `display_name("lab-1-dev")`
  raises `KeyError: 'lab'` (both measured). The schema requires all nine keys and the loader normalizes
  every value, so no config file reaches this; a test fixture or a future direct caller does.
- **Why it matters:** only that R4/R6's rule is "no crash on any *accepted* config", which holds. The
  entity still accepts the shape and fails later with a raw `ValueError`/`KeyError`.
- **Smallest fix:** none required for this Story. Either state the key-set assumption in the docstring
  or fall back to `fixed_id` when the name is absent.
- **Real or theoretical:** theoretical, and pre-existing on the base commit.

### E6 — A `lab.created` record without `lab_id` crashes `_reserved_names`

- **Severity:** low
- **Location:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1610`
- **Line:** `        slots += [str(record.fields["lab_id"]) for record in records if record.kind == LAB_CREATED]`
- **Scenario:** a `labs.jsonl` line of kind `lab.created` with no `lab_id` — a hand edit, or a record
  from an older format — makes `celestia lab create` raise `KeyError: 'lab_id'`, which the CLI reports
  as `CF500`. `display_names._lab_names` guards the same field with `isinstance(lab_id, str)` and
  skips it; records read from disk are not schema-validated (`jsonl_record_repository.py:110`), so a
  bad line survives to here.
- **Why it matters:** the sibling reader on the changed line is guarded, this one is not, and the
  failure is an unhandled crash rather than the refusal shape the Story asks for. The missing
  `lab_name`/`dev_name`/`validator_name` fields are already guarded by `used_names` and `_lab_names`.
- **Smallest fix:** `str(record.fields.get("lab_id", ""))`, or skip a non-string `lab_id` as
  `_lab_names` does; the empty slot adds only `"", "-dev", "-validator"`, which shadow nothing real.
- **Real or theoretical:** real only on a corrupt or older record; the schema requires the field, so
  the product cannot write it.

## Checked and handled

| Scenario | Result |
| --- | --- |
| Writer pauses 150 ms between chunks | E1. |
| Writer sends 1 MiB in one write | Parses, 10 of 10. |
| `poll` returns `POLLHUP` after data | Data read, then `b""` breaks the loop; parsed, 3 of 3. |
| `poll` returns `POLLERR`/`POLLNVAL` | E3. |
| Closed write end after data | Parsed at once, 0.0 s, 3 of 3. |
| Pipe with exactly zero bytes then close | `POLLHUP` at once, `None` at 0.0 s, 3 of 3 — no wait spent. |
| Total deadline reached mid-object | E1's second scenario: bounded at 5.0 s, refused. |
| `os.read` raising `BlockingIOError` / `EINTR` | E4 for `BlockingIOError`; `EINTR` retried by Python. |
| `source.encoding` is `None` | `getattr(...) or "utf-8"`; latin-1 pipe test passes. |
| Directory fd | `poll` ready, `read` `EISDIR`, `None`; test present; R7 accepted this. |
| `poll` on a regular file | Not reached: `S_ISREG` returns before `_drained_text`. |
| Cap at exactly 1 MiB / one byte less / one byte over | Pipe: parsed / parsed / `CF101 larger than the stdin limit`; tests present. |
| Term Set value whose `name` is not a string | Refused `CF608` at load (test); direct construction reads `""` (test). |
| Term Set value with extra keys | `additionalProperties: false` on the object form → `CF608` at load; direct construction ignores them. |
| `lab.created` missing `lab`, `dev` or `validator` name | `_lab_names` and `used_names` use `.get` + `isinstance` and skip it; `_lab_names` request guard refuses a blank `names.lab`. |
| Role id not in the set | Schema requires all nine; `display_name_index` filters by `Role` and `LAB_AGENT`. E5 covers direct construction. |

## Counts

| Severity | Findings |
| --- | --- |
| high | 0 |
| medium | 1 (E1) |
| low | 5 (E2, E3, E4, E5, E6) |

Real and observed: E1, E2. Real only on a bad record: E6. Theoretical: E3, E4, E5.
