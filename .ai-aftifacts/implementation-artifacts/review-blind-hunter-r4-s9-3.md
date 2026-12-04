# Blind Hunter review — Round 4, Story 9.3

Object: `git diff 079ffba..c0fd9e3`, branch `feat/9-3-build-result-waits`; context `074e9df..c0fd9e3`.
Lens: Blind Hunter only. Session `review-blind-hunter-r4-s9-3`. No code edited; probes ran from a
scratch file outside the repo.

Round-3 rows not re-reported: G1 (the new-session window is now real, `test_should_wait_its_own_window...`
fails on `079ffba` and passes here), G2 (a fault no longer moves the clock), G3, G4–G8. I read each fix
and agree, except where a finding below names the hole it leaves.

Focus: the attempt key (hook `session_id`, loop's newest `session.started`, `loop:<n>` fallback), the
fault semantics, the wait reset, and what the new key breaks.

Findings: 0 high, 2 medium, 3 low.

---

## 1. MEDIUM — the loop's attempt key ignores `story_id`, so another Story's Dev session can own the wait and the evidence

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:246-251`

```python
        started = [
            str(record.fields[SESSION_ID])
            for record in self._records.records(path)
            if record.kind == SESSION_STARTED and record.fields.get(SESSION_ID)
        ]
        return started[-1] if started else f"loop:{lab_loop}"
```

`_attempt` names the newest `session.started` of `f"{lab_id}-{DEV_AGENT}"` and never looks at the
record's `story_id`, which the launch writes for a Dev (`launch_session_handler.py:247-248`
`fields["story_id"] = command.story_id`, passed by `dispatch_story_usecase.py:310`). A Lab is not a
Story: `designs/README.md:165` caps a claim by "the Lab holds fewer than 2 other parked Stories", and
`designs/01-project-structure/modules.md:176` creates a Lab "Checks `max_labs`, name reuse
(`lab_name_free`), active or parked Stories". So `lab-<n>-dev` serves several Stories, and its
`sessions.jsonl` holds all of them.

The stale-run window is real: Story X's run stays `building` when its Dev dies before a verdict
(`reconcile_runs_usecase.py:93-103` re-dispatches it, but `LaunchSessionHandler._check_free`
(`launch_session_handler.py:255-260`) refuses while another Dev of the same display name is live). The
DM may dispatch Story Y into the same Lab first; then Y's session is the newest start and X's read is
keyed to it.

Verified with a probe (X's hook moved `bmad-build-auto-result-1.md`, then a `session.started` for
`story_id` `4-6` was appended, then the loop read X):

```
RESULT EVIDENCE: None
ATTEMPT RESOLVED: 8e2f3a4b5c6d7e8f90a1b2c3d4e5f60718293a4b
EVIDENCE MAP: {('4-5', '6f1c2d3e-...'): ['runs/4-5/bmad-build-auto-result-1.md']}
```

Two consequences: X's wait is anchored to Y's session, so every new Dev launch in that Lab restarts
X's `build_pr_wait_min` (X may never reach `blocked`); and X's moved evidence is dropped from X's
result record (`_kept_evidence` reads key `(X, Y-session)`, while the hook stored `(X, X-session)`)
and leaks in `_evidence`.

Smallest fix: give `_attempt(story_id, lab_id, lab_loop)` the Story and keep only records whose
`fields.get("story_id")` equals it (a record with no `story_id` cannot match a Dev attempt):
`if record.kind == SESSION_STARTED and record.fields.get("story_id") == story_id`.
`_session_started()` in the tests must then write `story_id`.

## 2. MEDIUM — a fault on the first read never starts the clock, so G2's case does not hold

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:274-278`

```python
        proof = self._pr_at_head(worktree, story_id, head)
        if proof is None:
            # A read fault is not "no PR": nothing is written and the clock keeps its first sighting.
            return None
        first_seen = self._first_seen.setdefault(key, now)
```

G2 required "a fault gives no verdict and leaves the clock running; a later successful read with no PR
after the window writes `blocked`". The fix removed the round-2 reset, but the clock is still set only
*after* a clean read: when the fault is the first sighting, there is no clock to keep, and the wait
starts a full `build_pr_wait_min` after the outage ends. The spec's own sentence
(`spec-9-3-...md:100-101` "a lasting outage still ends in `blocked` at the next successful read that
finds no PR") then does not hold either.

Probe: fault at `NOW` and at `+16`, clean read with no PR at `+20`:

```
RESULTS AFTER THE OUTAGE: []
FIRST_SEEN: {('4-5', '6f1c2d3e-...'): 2026-11-03 08:20}
```

The delivered test `test_should_write_the_blocked_result_when_a_read_fault_spans_the_wait_and_a_clean_read_finds_no_pr`
does not exercise this: it reads cleanly at `NOW` (line 669), so the fault only starts after the window
(16 min). A fault across the window from the first read is untested and fails.

Smallest fix: start the clock before the proof and never move it —
`first_seen = self._first_seen.setdefault(key, now)` above `proof = ...`; keep `return None` on a
fault. `pr_wait_outcome` already refuses to write `blocked` when the proof is true, so a PR that existed
during the outage still writes `in-review`.

## 3. LOW — the wait and evidence entries survive a run that leaves `building`, and no pass can reclaim them

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:191-192`, `:198-202`, `:291-293`

```python
        if run.state is not RunState.BUILDING or run.lab_id is None:
            return None
```

```python
    def _forget_wait(self, story_id: str, attempt: str) -> None:
        """Drop one attempt's wait: it wrote its result, left `in-review`, or ended."""
        self._first_seen.pop((story_id, attempt), None)
```

`_forget_wait` now drops one key, not every key of the Story (round 2 did the latter). An attempt is
never dropped when its run leaves `building` before a verdict (DM park/abort, a `blocked` DM move), or
when the read short-circuits at `has_result` for a head another attempt wrote. Each such attempt keeps
its `_first_seen` entry and, if its hook moved evidence, its `_evidence` list for the life of the
runner. Small in memory, but the spec's "the entry is dropped once the result is written" is the only
cleanup, and finding 1 adds an extra key per foreign session.

Smallest fix: on a non-`building` read, drop both maps for every key of that Story (the round-2 sweep)
before returning; drop the evidence in `_forget_wait` only where the attempt ends, not where a hook
read has no verdict yet (that path must keep it for the writing pass).

## 4. LOW — the attempt key is resolved in two places, and the fallback can never equal the hook's key

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:136`, `:187-188`, `:251`

```python
        outcome = self._read(session.story_id, records, prove=False, attempt=session.session_id)
```

```python
        `prove` is True only on the loop path: the hook answers in 2 s and never fetches or calls `gh`
        (`hooks.md:14`). `attempt` is the hook's own `session_id`; the loop names the newest Dev launch
        when the caller leaves it out (G1).
```

The hook uses the registry session id; the loop uses the newest `session.started`; the fallback is
`loop:<lab_loop>`. The last two are not the same key, so when no launch record names the session (the
fallback's whole reason to exist), the hook's evidence entry (`(story, <uuid>)`) can never be found by
the loop (`(story, loop:0)`) and the moved paths are dropped from the result and leaked, exactly the
T8 carry the spec relies on (`spec-9-3-...md:111-114`). The fallback is also the only key the
`_case`-based tests use, so most of the suite proves a key production does not use.

Smallest fix: one resolver both paths call — the hook passes its `session_id`
(`_attempt(story_id, lab_id, lab_loop, session_id=...)`), which answers that id when a started record
names it, else the newest for the Story, else the fallback.

## 5. LOW — the key is a session id, not a launch, so a resumed Dev (same id) would keep a dead attempt's clock

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:112`

```python
        self._first_seen: dict[tuple[str, str], datetime] = {}
```

`launch_session_handler.py:117-122` keeps `session_id = command.resume_session_id` for a resume, so a
resumed session writes a new `session.started` with the same id and the key does not change. No caller
resumes a Dev today — `relaunch.py:22-23` "None for a Dev Agent: ... only the reconcile can bring it
back, with a new session", and `start_factory_usecase.py:296` iterates `SHARED_ROLES` — so this is
latent, not live. But the fix's claim ("a re-dispatch waits its own time") rests on the id changing,
and the AD-1 launch function accepts a Dev resume without refusing it.

Smallest fix: key on the launch, not the session — the `session.started` record's `request_id` or id
(it carries the `:resume:<marker>` suffix), so a resumed launch is its own attempt. If that is too
wide for this Story, record the limitation in the spec's deferred list.

---

## Checked, no finding

- Two sessions with the same id: only a resume produces them, and a resume of a live Dev is refused by
  `_check_free`; see finding 5 for the latent clock carry.
- A session id that never appears in the log: the hook's id comes from the registry entry
  `launch_session_handler.py:155-166` writes after `_record_start`, so the record exists for a live
  session; only the fallback (finding 4) can diverge.
- Wait reset (G3): `test_should_restart_the_wait_when_the_spec_leaves_in_review_within_one_attempt`
  passes and would fail without `:220`/`:270`; the reset is real.
- Fault does not move the clock (`:278`), and a proven PR writes `in-review` after a fault; correct.
- Module suite at `c0fd9e3`: 59 passed.
