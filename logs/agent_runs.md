# Agent runs

Written by the supervisor at every launch and return. Times are clock time (0:00 = first
warehouse query). This log is the source for docs/HOW_IT_WAS_BUILT.md.

## Pre-clock (built before the challenge started)
| Component | Built by | Reviewed by | Notes |
|---|---|---|---|
| Market design and contracts | supervisor with the developer | critic agent (read-only) | 6 serious + 4 minor findings applied in contracts/ |
| Runner, guard, MCP client | builder agent (opus) | supervisor | offline tests only |
| Scoring, report, notebook | builder agent (opus) | supervisor | tested on synthetic fixtures |
| Fake warehouse (test only) | builder agent (opus) | supervisor | never used for the deliverable |
| Foundation SQL drafts | supervisor | (on-clock run) | |

## On-clock
| Clock | Agent | Brief | Model | Status | Output | Accepted / rejected proposals |
|---|---|---|---|---|---|---|
