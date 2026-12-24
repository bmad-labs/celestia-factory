"""Guard alerts: the rules a deny reports and the target length `P_ALERT` takes (AD-9, D12)."""

RULE_PROTECTED_PATH = "protected-path"
RULE_HOLDOUT_READ = "holdout-read"
RULE_GH_WRITE = "gh-write"
RULE_NOT_FACTORY_SESSION = "not-factory-session"
# `P_ALERT.rule`, and the request object of `03-ingress-api/rpc/hook.alert`.
ALERT_RULES = frozenset({RULE_PROTECTED_PATH, RULE_HOLDOUT_READ, RULE_GH_WRITE, RULE_NOT_FACTORY_SESSION})
# `P_ALERT.target.maxLength`; a longer path is cut, so the alert is still written.
ALERT_TARGET_LIMIT = 300
