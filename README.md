# Where should Telescope spend its time? Ranking B2B SaaS markets

> Draft. Final version is written at the end of the timebox (see logs/clock.md).

## Run it

Requirements: [uv](https://docs.astral.sh/uv/) and the interview MCP token.

```bash
uv sync
export PIPELINE_MCP_URL=https://mcp-proxy.dev.telescope.vc/snowflake
export MCP_BEARER_TOKEN=<token>          # or put MCP_BEARER_TOKEN=... in a .env file
uv run python -m pipeline.run_all        # foundation, every pillar, scoring, report
```

Outputs land in `output/`:
- `report.md`: the partner-facing shortlist
- `shortlist.csv`, `watchlist.csv`, `scored_markets.csv` and `robustness.csv`
- `signals/*.csv`: every signal per market, with its basis and caveats

The notebook `walkthrough.ipynb` reads those files and never queries the warehouse.

## How a market is defined
TBD (final README). Short version: a cleaned G2 leaf category. See contracts/definitions.md.

## How qualification and ranking work
TBD. See contracts/definitions.md and contracts/signal-output.md.

## What I left out, what I'd do next
TBD.

## What surprised, blocked or misled me in the data
TBD.

## How AI was used
TBD. See docs/HOW_IT_WAS_BUILT.md and logs/agent_runs.md.

## Warehouse etiquette
- Every query goes through `pipeline/query.py`. Its guard refuses unfiltered or unaggregated
  queries on the large tables, and refuses any write.
- Every query is logged in `logs/query_log.csv` (time, agent, file, SQL fingerprint, rows),
  and the exact SQL is kept in `logs/sql/`.
- Results are aggregated to market level inside the warehouse; no raw rows are kept.
