# Architecture: what each piece does and why

One page to explain any file in the 45-minute review.

## Data flow

```
sql/foundation/*.sql   -> output/foundation/markets.csv     (what a market is)
sql/signals/<pillar>/  -> output/signals/<pillar>.csv       (one row per market x signal)
pipeline/score.py      -> scored_markets, shortlist, watchlist, robustness, report.md
walkthrough.ipynb      -> reads output/ only, never the warehouse
```

Every warehouse call goes through one path:
`SQL file -> sql_template (names) -> guard (safety) -> mcp_client (proxy) -> CSV + log`.

## The pieces

| File | What it does | Why it exists |
|---|---|---|
| `pipeline/config.py` | Table and column names, time windows, thresholds, weights | One place to fix names after discovery, and one place a partner changes weights |
| `pipeline/sql_template.py` | Replaces `{{G2_REVIEW.SUBMITTED_DATE}}`-style placeholders; inlines `-- @include` files | SQL never hard-codes names, and pillars reuse the foundation instead of copying it |
| `pipeline/guard.py` | Refuses writes, multi-statements, `SELECT *` on big tables, and unfiltered or unaggregated scans of the large tables; refuses oversized results | The brief forbids scanning the big tables, so the rule is enforced in code, not trusted to people or agents |
| `pipeline/mcp_client.py`, `mcp_results.py` | Speaks MCP (Model Context Protocol) over HTTP to the proxy: handshake, tool discovery, query, parses JSON/CSV/markdown results, one retry | The warehouse is only reachable through the MCP proxy; this makes it callable from plain code |
| `pipeline/query.py` | The runner: render, guard, run, write CSV, log every query with the agent name, archive the exact SQL | Auditability: every number traces to an agent, a file and the exact SQL |
| `pipeline/run_all.py` | Runs foundation, then every pillar's SQL, then scoring | The one command a reviewer runs to reproduce everything |
| `pipeline/registry.py` | The 25 signals as code: pillar, owner, direction, kind | Keeps agents' outputs and scoring in agreement |
| `pipeline/validate.py` | Checks each signal file against the registry | Catches a malformed agent output before it reaches the ranking |
| `pipeline/scoring.py` | Gates, percentiles, pillar scores, whitespace (the better of two paths), weights, robustness | The ranking logic, as pure functions |
| `pipeline/report*.py` | Writes report.md: why now, whitespace path, main risk, who to call | Turns scores into something a partner acts on |
| `sql/foundation/leaves.sql` | G2 leaf categories, parent, exclusions (Other, Services) | The definition of a market |
| `sql/foundation/market_reviews.sql` | Attributes each review to markets (1/k per leaf), drops vendor-solicited reviews, tags time windows | Multi-category suites can't inflate many markets; campaigns don't count as demand |
| `sql/foundation/vendor_company.sql` | G2 product to vendor to normalized domain to Harmonic company, one match per product | The only bridge from G2 to company data |
| `sql/foundation/v0_demand_core.sql` | G2-only signals: growth vs G2, buyer growth, top-3 share, new products, buyer mix | Safety net: a real ranking exists early even if later joins fail |

## Key choices to defend
- **Percentiles, not raw values:** signals on different scales become comparable, and outliers can't dominate.
- **Whitespace takes the better of two paths, then is re-ranked:** the thesis says "fragmented OR complacent incumbent". Re-ranking stops the max from inflating this pillar.
- **Exits measured at the parent category:** exits are too rare per leaf, and acquirers buy across neighbours.
- **min_n = 5:** no signal rests on fewer than 5 companies.
- **Null, never estimated:** missing data shows as missing in the report.

## Tests and the fake warehouse
- 137 offline tests cover the guard, templating, client parsing, scoring and the report.
- `tools/fake_mcp` is a local fake of the warehouse: synthetic data and planted patterns,
  with Snowflake SQL translated to DuckDB. It was used only to test the plumbing before the
  clock. It has nothing to do with the results.
