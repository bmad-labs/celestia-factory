from datetime import timedelta

# AD-13: at 90 % of the daily budget, or of a plan window, the runner refuses new claims.
CLAIM_STOP_SHARE = 0.90
# AD-13: at 100 % of the daily budget, every Agent finishes its step and waits.
STEP_STOP_SHARE = 1.00
# AD-13: a meter reading older than this is ignored by the guards, so a dead status line never
# holds a guard on. The status line refreshes every 30 s, so five minutes is ten missed refreshes.
METER_READING_MAX_AGE = timedelta(minutes=5)
# AD-13, FR-23: the shared-Agent cost of each day, kept in `budget.json` so a Story that merges a day
# later can still take its overhead share. A month covers the longest Story and its comparison peers.
COST_HISTORY_DAYS = 31
