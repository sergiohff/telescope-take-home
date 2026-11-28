# Architecture: what each piece does and why

One page to explain any file in the 45-minute review.

## Data flow (`make all`)

```
make run-all   sql/foundation/*.sql    -> output/foundation/markets.csv   (what a market is)
               sql/signals/<pillar>/   -> output/signals/<pillar>.csv     (gate inputs, top-3 share, vendors)
               pipeline/score.py       -> output/foundation/gates.csv     (scope gates G1-G4)
make rank      sql/review/*.sql, sql/model/current_features.sql -> output/review/, output/model/   (3 aggregated queries)
               review/backtest.py      training table: features as of Sep 2024 -> early-stage rounds to Sep 2026
               review/demand_forecast.py   growth persistence test (Spearman across years)
               review/model_ranking.py ridge learns the weights, ranks today's in-scope markets, 1,000 bootstrap refits
                                       -> output/model/ranking.csv, weights.csv, summary.md
make notebook  walkthrough.ipynb       -> reads output/ only, never the warehouse; exported to output/walkthrough.html
```

Every warehouse call goes through one path:
`SQL file -> sql_template (names) -> guard (safety) -> mcp_client (proxy) -> CSV + log`.

## The pieces

| File | What it does | Why it exists |
|---|---|---|
| `pipeline/config.py` | Table and column names, time windows, gate thresholds | One place to fix names after discovery and to read every threshold |
| `pipeline/sql_template.py` | Replaces `{{G2_REVIEW.SUBMITTED_DATE}}`-style placeholders; inlines `-- @include` files | SQL never hard-codes names, and every query reuses the foundation instead of copying it |
| `pipeline/guard.py` | Refuses writes, multi-statements, `SELECT *` on big tables, and unfiltered or unaggregated scans of the large tables; refuses oversized results | The brief forbids scanning the big tables, so the rule is enforced in code, not trusted to people or agents |
| `pipeline/mcp_client.py`, `mcp_results.py` | Speaks MCP (Model Context Protocol) over HTTP to the proxy: handshake, tool discovery, query, pages results, one retry | The warehouse is only reachable through the MCP proxy; this makes it callable from plain code |
| `pipeline/query.py` | The runner: render, guard, run, write CSV, log every query with the agent name, archive the exact SQL | Auditability: every number traces to an agent, a file and the exact SQL |
| `pipeline/run_all.py` | Foundation, then the signal SQL, then the scope gates | Reproduces every input of the model from SQL |
| `pipeline/score.py`, `scoring.py` | `run_gates` applies G1-G4 per market and writes `gates.csv` | Scope is a pass/fail decision, kept apart from ranking |
| `sql/foundation/leaves.sql` | G2 leaf categories, parent, exclusions (Other, Services) | The definition of a market |
| `sql/foundation/market_reviews.sql` | Attributes each review to markets (1/k per leaf), drops vendor-solicited reviews, tags time windows | Multi-category suites can't inflate many markets; campaigns don't count as demand |
| `sql/foundation/vendor_company.sql` | G2 product to vendor to normalised domain to Harmonic company, one match per product | The only bridge from G2 to company data |
| `sql/review/review_growth_history.sql` | Reviews, products and new products per market for four 12-month windows | Growth features and the persistence test |
| `sql/review/backtest_labels.sql` | Early-stage rounds before and after Oct 2024, parent exits before Oct 2024 | The training label and capital features, with no look-ahead |
| `sql/model/current_features.sql` | The same features measured today (every window shifted two years) | What the trained model scores |
| `review/model_ranking.py` | Ridge fit, grouped validation, today's ranking, bootstrap stability | The ranking: weights learned from history, not set by hand |

## Key choices to defend
- **Learned weights, not hand-set ones:** there is no answer key, so the model learns which signals preceded early-stage capital.
- **No leakage:** training features use only data dated before Oct 2024; Harmonic headcount/traffic and Revelio are 2026 snapshots, so they stay out.
- **Grouped validation:** sibling categories share vendors, so folds are split by parent category.
- **No growth gate:** review growth does not persist (Spearman across years is negative), so it neither gates nor carries weight.
- **Whitespace beside the score:** the top-3 vendor share is shown next to each market, because the model favours where capital already flows.

## Tests and the fake warehouse
- Offline tests cover the guard, templating, client parsing, gates and the notebook build (`uv run pytest -q`).
- `tools/fake_mcp` is a local fake of the warehouse used only to test the plumbing before the clock;
  its tests are skipped because its column names predate discovery. It has nothing to do with the results.
- The first, hand-weighted version (pillar scores, report, reviews) is kept in `archive/hand-weighted-v1/`.
