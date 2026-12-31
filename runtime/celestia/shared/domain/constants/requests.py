"""The `requests.jsonl` log and the kinds one request writes (AD-16)."""

from celestia.shared.domain.enums.role import Role

REQUESTS_LOG = "requests.jsonl"
SUBMITTED = "request.submitted"
DONE = "request.done"
REFUSED = "request.refused"
MERGE = "merge"
GRADE = "grade"
SYNC_STAGING = "sync-staging"
MERGE_PROPOSAL = "merge-proposal"
REFRESH_REFS = "refresh-refs"
# The Role that asks for each action; every action not named here is the Delivery Manager's.
ACTION_ROLES = {MERGE_PROPOSAL: Role.OPERATIONS_DIRECTOR, REFRESH_REFS: Role.PO}
