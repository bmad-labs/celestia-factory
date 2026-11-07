# Daily review 2026-11-07

## SM-1 to SM-10

| Metric | Target | Today |
| --- | --- | --- |
| SM-1 | every Story merges | 2 of 2 |
| SM-2 | Gold or Silver PRs | Gold |
| SM-3 | no Escalation needed | 0 |
| SM-4 | CI green on the first push | 2 of 2 |
| SM-5 | one Review Cycle | 1.0 |
| SM-6 | cost per Story | $4.10 |
| SM-7 | Help Requests answered in 5 min | all |
| SM-8 | App Validator passed first time | 2 of 2 |
| SM-9 | no holdout leak | 0 |
| SM-10 | no missed final save | 0 |

## What went well

Both Stories merged Gold on the first push; see https://github.com/acme/uat37/pull/12.

## What went wrong

Story 6-6 read the Blueprint three times before it wrote a line; decision
0199a6f0-0100-7000-8000-000000000100 records the reading rule that follows.

## Cost

Cost per merged PR was $4.10, split by Role: dev $2.80 over 3 Lab loops, validator $0.90,
review-lead $0.40 over 1 Review Cycle, each on its recorded Profile. Story 6-6 and Story 6-7 are the
same size and kind, so their cost is comparable: $4.10 against $4.60.

## Waste

- a model, effort or window that does not fit the work: the Review Lead ran at high effort for one file
- contexts that grow large before compaction: the dev context reached 140K before its first compaction
- the same documents read again and again: the PRD was read three times by one session
- review work done twice: two reviewers opened the same finding
- LLM turns a script could do: the cost table was summed by hand
- long help-ladder chats: one help request took four replies
- idle sessions: a validator tab waited 40 minutes
- cold-wake cache cost: one resume re-read 60K of cache
