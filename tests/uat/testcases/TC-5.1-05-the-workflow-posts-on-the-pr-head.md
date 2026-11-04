# TC-5.1-05: The workflow posts on the PR head

Proves Story 5.1 acceptance criterion 1's transport half (`epics.md:1476`, AD-18 `:500`): the Protected
workflow runs on a `pull_request` for `main` and `staging`, checks out the PR head and the merge base, runs
the app, and posts every body it wrote on `github.event.pull_request.head.sha` with `checks: write`.

**Status**: BLOCKED — GitHub Actions cannot be enabled on the scratch repo inside the guest, so the posted
check-run list on a real PR head has static proof only:
`tests/workflows/test_factory_quality_workflow.py` reads the YAML and asserts the trigger, the permissions,
the merge base, the base worktree, the posting loop and the four check-run names.

**Host / environment**: a GitHub repository with Actions enabled, a pull request to `main` or `staging`, and
the `factory-quality.yml` file on that PR's base branch. This is the User's own repo or a scratch repo the
User owns, never the guest's scratch tree (`AGENTS.md` §15).

## Preconditions

- [ ] The repo carries `workflows/factory-quality.yml` installed into `.github/workflows/` (verify: `test -f .github/workflows/factory-quality.yml; echo $?` prints `0`)  
- [ ] The repo's Actions are enabled and allow `GITHUB_TOKEN` to write checks (verify: Settings → Actions → General → Workflow permissions reads "Read and write permissions", or the job's `permissions:` block is honoured)  
- [ ] A pull request to `main` or `staging` is open (verify: `gh pr view --json number,headRefOid,baseRefName`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.1-05: the check runs land on the PR head SHA

**Priority**: High
**Design Ref**: `workflows/factory-quality.yml`; `04-egress-api/github.md:36-37`; AD-18, AD-23 Setup row

**Given** an open PR whose head SHA is recorded  
```bash
export RUN_DIR
HEAD_SHA=$(gh pr view --json headRefOid --jq .headRefOid)
BASE_REF=$(gh pr view --json baseRefName --jq .baseRefName)
echo "head=$HEAD_SHA base=$BASE_REF" | tee "$RUN_DIR/evidence/tc-5105-pr.txt"
```  
**When** the PR's `factory-quality` workflow run finishes  
```bash
export RUN_DIR
gh run list --workflow factory-quality --limit 1 --json databaseId,headSha,conclusion \
  | tee "$RUN_DIR/evidence/tc-5105-run.json"
```  
**Then** one run exists for that head SHA — verify: `python3 -c 'import json,sys; runs=json.load(open(sys.argv[1])); print(runs[0]["headSha"])' "$RUN_DIR/evidence/tc-5105-run.json"` prints the head SHA  
**And** eight check runs sit on that SHA, one gate and one carrier among them — verify: the python block prints `checks 8`, `gate success` and a carrier conclusion  
```bash
export RUN_DIR
python3 - "$HEAD_SHA" "$(gh repo view --json nameWithOwner --jq .nameWithOwner)" <<'PY'
import json, subprocess, sys

sha, repo = sys.argv[1], sys.argv[2]
raw = subprocess.run(
    ["gh", "api", f"repos/{repo}/commits/{sha}/check-runs", "--paginate"],
    capture_output=True, text=True, check=True,
).stdout
runs = {run["name"]: run for run in json.loads(raw)["check_runs"]}
print("checks", len(runs), sorted(runs))
print("gate", runs["factory-quality"]["conclusion"])
print("carrier", runs["quality-weakened"]["conclusion"])
assert {"factory-quality", "factory-quality/tests", "quality-weakened"} <= set(runs)
assert runs["factory-quality"]["conclusion"] in {"success", "failure"}
assert runs["quality-weakened"]["conclusion"] in {"success", "neutral"}
PY
```  
**And** a loosened contract in the PR makes the carrier `neutral` and leaves the gate `success` — verify: rerun the same block after pushing a lowered `threshold` to the PR branch and read `carrier neutral`  

**Cleanup**:
```bash
gh run list --workflow factory-quality --limit 1 --json databaseId --jq '.[0].databaseId' \
  > "$RUN_DIR/evidence/tc-5105-run-id.txt"
```
