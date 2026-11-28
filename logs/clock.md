# Clock

All times in BRT (UTC-3). Filled in by the supervisor on the clock.

Developer said "go" at 2026-11-28 13:52:16 BRT. Hard stop for all queries: 17:52 BRT.

| Event | Target (BRT) | Time |
|---|---|---|
| Start (first warehouse query) | 13:52 | 13:52 (go; wave 0 launched) |
| 0:15 schema confirmed | 14:07 | 13:56 (all 3 discovery returns patched into config.py) |
| 1:30 G2-only ranked CSV | 15:22 | 14:01 (run_all: 1,946 markets after exclusions, output/shortlist.csv) |
| 3:00 feature freeze | 16:52 | 16:31 (hand-weighted scoring frozen at G2 = 100); 16:40 developer decision: the learned ranking (review/model_ranking.py) replaces it |
| 3:45 README final and committed | 17:37 | 16:50 (README and notebook rewritten on the approved narrative; commit proposed to the developer) |
| End (last warehouse query) | 17:52 | 16:40:00 (sql/model/current_features.sql; 201 queries in total) |
