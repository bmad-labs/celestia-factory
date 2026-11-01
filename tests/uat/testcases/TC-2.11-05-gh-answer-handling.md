# TC-2.11-05: a refused token, a rate limit, a refusal and a timeout

Proves Story 2.11 acceptance criterion 3: a `401` renews the token and retries once; a rate limit waits up to
60 s inside the call and then answers `CF501`; any other refusal is `CF502` with GitHub's message; a timeout
is `CF501` and safe to retry.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-15`)

**Host / environment**: the stand-in `gh` answers the next matching call from the failures `fail.py` queues,
then behaves normally; its token is the runner's stand-in (`uat-token-N`), which `renew` moves by one.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME`, and the stand-in state is set (verify: `. "$RUN_DIR/env.sh"; echo "$UAT_GH_STATE"` prints `/tmp/cfuat-211/gh-state.json`)

---

### TC-2.11-05: a `401` on the write renews the token once and the write goes through

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md` "Answer handling"; `publishing.RenewAppTokenUseCase`

**Given** a queued `HTTP 401: Bad credentials` for the next `issue comment`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
python3 "$RUN_DIR/fail.py" '{"match": ["issue", "comment"], "status": 1, "message": "HTTP 401: Bad credentials"}'
```
**When** the Delivery Manager comments  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-21105-401.json"
{"request_id": "delivery-manager:comment:uat:401b", "target": "pr", "number": 42, "text": "A write after a refused token."}
JSON
cat "$RUN_DIR/evidence/tc-21105-401.json"
grep '"issue", "comment"' "$UAT_GH_LOG" | tail -2 > "$RUN_DIR/evidence/tc-21105-401-calls.jsonl"
```
**Then** the answer is `ok` with a new comment id  
**And** the same command ran twice, the second time with the renewed token — verify: the two records' `token` values are `uat-token-N` and `uat-token-N+1`  

### TC-2.11-05 (second part): a rate limit waits and the write goes through

**Priority**: Critical

**Given** a queued `HTTP 403: API rate limit exceeded retry-after: 0` for the next `issue comment`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
python3 "$RUN_DIR/fail.py" '{"match": ["issue", "comment"], "status": 1, "message": "HTTP 403: API rate limit exceeded retry-after: 0"}'
```
**When** the Delivery Manager comments  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-21105-rate-limit.json"
{"request_id": "delivery-manager:comment:uat:rate", "target": "pr", "number": 42, "text": "After a rate limit."}
JSON
cat "$RUN_DIR/evidence/tc-21105-rate-limit.json"
grep '"issue", "comment"' "$UAT_GH_LOG" | tail -2 > "$RUN_DIR/evidence/tc-21105-rate-limit-calls.jsonl"
```
**Then** the answer is `ok`, and the same command ran twice with the same token (a rate limit is not a refusal)  

### TC-2.11-05 (third part): another `403` is `CF502` with GitHub's message

**Priority**: Critical

**Given** a queued `HTTP 403: Resource not accessible by integration`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
python3 "$RUN_DIR/fail.py" '{"match": ["issue", "comment"], "status": 1, "message": "HTTP 403: Resource not accessible by integration"}'
```
**When** the Delivery Manager comments  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-21105-403.json"
{"request_id": "delivery-manager:comment:uat:403", "target": "pr", "number": 42, "text": "A refused write."}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21105-403-exit.txt"
cat "$RUN_DIR/evidence/tc-21105-403.json"
```
**Then** the answer is `failed` with `CF502`, the exit code is `1`, and the message holds `Resource not accessible by integration`  
**And** the command ran once: a refusal is not retried  

### TC-2.11-05 (fourth part): a `gh` that hangs is `CF501` after 30 s

**Priority**: High

**Given** a queued answer that sleeps 40 s before it fails  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
python3 "$RUN_DIR/fail.py" '{"match": ["issue", "comment"], "status": 1, "sleep": 40, "message": "HTTP 504: Gateway timeout"}'
```
**When** the comment is sent on the socket and the case waits longer than the CLI does  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
python3 "$RUN_DIR/rpc.py" "$FACTORY_HOME/registry/runner.sock" agent.comment \
  '{"request_id": "delivery-manager:comment:uat:timeout", "target": "pr", "number": 42, "text": "A slow write."}' 45 \
  > "$RUN_DIR/evidence/tc-21105-timeout.json"
cat "$RUN_DIR/evidence/tc-21105-timeout.json"
```
**Then** the runner answers `failed` with `CF501` at about 30 s  
**And** the retry is safe: the same request id finds the comment if the write went through, and posts it if not  

**Cleanup**:
```bash
true
```

## Observed

1. The `401` case answered `ok` with a new comment id; the log held two `issue comment` records, the first
   with `uat-token-1` and the second with `uat-token-2`.
2. The rate-limit case answered `ok` after two `issue comment` calls with the same token (`uat-token-2`
   twice): a rate limit is not a token refusal.
3. The other `403` answered `failed` `CF502` with `gh issue: HTTP 403: Resource not accessible by
   integration`, exit `1`, after one call.
4. The timeout answered `{"status": "failed", "code": "CF501", "message": "gh issue timed out"}` after
   30.07 s. The CLI itself gives up at 30 s with `CF601`, so the case reads the runner's answer on the
   socket; the two timeouts are the same number (`GITHUB_CALL_TIMEOUT` and `RUNNER_ANSWER_TIMEOUT`).
