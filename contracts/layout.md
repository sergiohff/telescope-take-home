# Contract: layout, ownership and waves (frozen)

> **Pre-clock design document, kept as history.** The scope gates and signal definitions here are still used; the pillar scoring and weights were replaced by the learned ranking (`review/model_ranking.py`, see README).

## Folders
```
telescope-take-home/
  README.md                    supervisor
  pipeline/                    built pre-clock: client, runner, guard, log, scoring, report
    config.py                  supervisor (weights, TUNE values, column-name map)
    query.py                   runner: `uv run python -m pipeline.query <file.sql>`
  sql/
    foundation/                supervisor (wave 1)
    signals/demand/            demand-competition agent
    signals/company/           company-dynamics agent
    signals/capital/           capital-exits agent
    signals/revelio/           revelio agent
  output/                      generated; foundation/ by supervisor, signals/<pillar>.* by owners
  walkthrough.ipynb            built pre-clock; re-run on the clock by the supervisor
  briefs/                      one ready-to-paste brief per agent
  contracts/                   frozen; supervisor-only edits
  tools/fake_mcp/              local fake server for pre-clock tests
  logs/query_log.csv           written by the runner only
  logs/clock.md                start time, checkpoints, end time (supervisor)
  cache/                       git-ignored small aggregates; `make clean-cache`
  prep/                        pre-clock research (read-only on the clock)
```

## SQL reuse
- Pillar SQL reuses foundation logic through the runner's include directive:
  `-- @include foundation/<file>.sql`. It inlines a named CTE such as `market_reviews` or `vendor_company`.
- Pillars never copy foundation SQL into their own folder. A needed change goes to the supervisor.
- Column names come from `pipeline/config.py` placeholders (`{{G2.REVIEW_DATE}}`), so
  discovery patches one map instead of every file.

## Waves (on the clock)
| Wave | Clock | Units (parallel) | Exit condition |
|---|---|---|---|
| 0 | 0:00-0:15 | discovery-g2, discovery-companies, discovery-crunchbase | column map in `pipeline/config.py` confirmed |
| 1 | 0:15-0:45 | supervisor: foundation | markets.csv, funnel.csv, G2-only v0 ranked CSV |
| 2 | 0:45-2:15 | demand, company, capital | each `output/signals/<pillar>.csv` validates against the registry |
| 3 | 2:15-2:45 | synthesizer, revelio | shortlist.csv, report.md, tension rules written |
| 4 | 2:45-3:00 | critic (read-only) | findings triaged by the supervisor |
| - | 3:00-3:45 | supervisor | fixes, final run, notebook re-run, README, commit |
| - | 3:45-4:00 | buffer | queries stop at 4:00 |

Parallel cap: 3 agents at a time (EngineOS policy), so wave 3 is 2 agents.
If wave 2 is late: at 2:15 the synthesizer starts with whatever signals have validated,
and late pillars are marked missing in the report, never faked.

## Ownership rules
- An agent writes only its own folders and files listed above. Reading anything is fine.
- Only the supervisor edits contracts/, pipeline/config.py, sql/foundation/ and README.md, and makes commits.
- An agent that needs something outside its scope reports it under `out_of_scope` in its return.
- Every agent returns: what ran (SQL files, row counts), the output path, data problems found
  with numbers, and any proposed definition change.
