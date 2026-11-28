# Where should Telescope spend its time? Ranking B2B software markets

Telescope can only diligence a handful of markets at a time, so the question is which B2B software markets a new entrant can still win, and there is no answer key to learn that from directly. We started from four sources: G2 (products, categories and about a million buyer reviews in the last two years), Harmonic (companies), Crunchbase (funding rounds and exits) and Revelio (workforce; explored, but left out of the model because it is a 2026 snapshot and would leak into training), and turned them into one row per market, aggregated inside the warehouse so no company-level data was kept. A market is a G2 leaf category: 2,394 of them, 1,946 after dropping catch-all "Other" and services categories. Each review is split across the categories its product belongs to, so one big suite cannot inflate ten markets; reviews the vendor solicited are removed, because they measure campaigns rather than demand; and vendors are matched to companies by their web domain, and companies to their funding history. Four scope gates then keep only markets we can measure and that fit the thesis: enough products (10+) and reviews (100+ in two years) to trust the numbers, business buyers rather than individuals, and software vendors. That leaves 783 markets. Instead of guessing how much each signal should matter, we let history decide: a ridge regression learns which signals, as of September 2024, preceded early-stage rounds (pre-seed to Series A) over the next two years. Validated on parent categories it never saw (rank correlation 0.52), it finds that early-stage activity and new entrants matter and review growth does not, and a time-series check confirms that growth does not persist from one year to the next. Applied to today's data, the model ranks 770 markets; 1,000 refits on resampled data keep 11 of the top 15 in place at least 80% of the time. Each market is shown with its whitespace, the thesis's "room for a new winner", and the young companies to call.

**Top 5** (whitespace = share of reviews held by the 3 largest vendors; the median ranked market is 50%, lower means more room)
1. **AI SDK** (Generative AI): heavy early-stage funding per product and a large, young review base; top 3 hold 50%.
2. **Unified APIs** (Development): many early rounds across few products, despite a review dip; top 3 hold 41%.
3. **Financial Reconciliation** (Accounting & Finance): about one early-stage round for every three products; top 3 hold 48%.
4. **Secure Code Review** (DevSecOps): strong early funding and growing reviews; top 3 hold 44%.
5. **AI Proposal Generator Tools** (Artificial Intelligence): many early rounds and the most room of the five; top 3 hold 36%.

All five stay in the top 15 in 100% of the 1,000 refits.

Outputs: `output/model/ranking.csv` (full ranking), `output/model/summary.md` (weights, validation, top 15), `output/walkthrough.html` and `walkthrough.ipynb` (the story, reads `output/` only).

## Run it

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

**Review without warehouse access.** Open `output/walkthrough.html` (the executed notebook, code visible), or re-run the
offline part from the shipped market-level outputs:

```bash
uv sync
make notebook     # re-executes walkthrough.ipynb from output/ only (no warehouse)
uv run pytest -q  # offline tests; 17 skipped: fake-warehouse tests whose column names predate discovery
```

Re-running offline reproduces every number and chart. The "who to call" names come from a company-level file that
is not shipped (the brief asks not to retain copies of the data); `make all` regenerates it.

**Full run against the warehouse:**

```bash
# .env (git-ignored): MCP_BEARER_TOKEN=<token>  PIPELINE_MCP_URL=<proxy url>
make all          # run-all (SQL -> output/), rank (learned model), notebook (walkthrough.ipynb + html)
```

## Data and preparation

Sources: G2 (products, categories, reviews), Harmonic (companies), Crunchbase (rounds, exits); Revelio (workforce) was explored but left out of the model (2026 snapshot, would leak). Four prep steps:
1. Market = G2 leaf category (2,394 -> 1,946 after dropping "Other" and services categories).
2. Reviews split 1/k across a product's k categories; vendor-solicited reviews dropped.
3. Vendors matched to companies by web domain; companies matched to funding history.
4. Everything aggregated to one row per market inside the warehouse; row-level files are git-ignored.

## Scope gates

Pass/fail answers "can we measure it and is it in scope?"; the model answers "how attractive?".

| Gate | Rule | Why | Markets left |
|---|---|---|---|
| G1 | 10+ products with a review in the last 24 months | enough competitors to measure concentration | 1,287 |
| G2 | 100+ reviews in the last 24 months | enough volume to trust the rates | 924 |
| G3 | business buyers: solo buyers at most 20% of reviews, B2B vendors at least 60% | thesis is B2B | 828 |
| G4 | software vendors at least 60% | thesis is software | 783 |

There is no growth gate: growth does not persist (see below), so filtering on it would select noise. Ranking also requires 50+ reviews in the last year, which leaves 770 markets.

## The ranking

**Why ridge.** About 900 training markets and correlated signals: ridge shrinks them stably and its coefficients stay readable (Hoerl and Kennard 1970, Technometrics 12(1):55-67).

**Setup.** Features as of Sep 2024 for 905 markets; target is early-stage rounds per product, Oct 2024 - Sep 2026. The fitted model is then applied to today's features.

**Learned weights** (standardised; `output/model/weights.csv`):

| Signal | Weight | Share | 90% bootstrap interval |
|---|---|---|---|
| Early-stage rounds per product | +0.450 | 61% | +0.387 to +0.503 |
| Review volume | +0.112 | 15% | +0.073 to +0.150 |
| Share of new products | +0.066 | 9% | +0.022 to +0.115 |
| Review growth vs G2 | -0.055 | 8% | -0.106 to -0.004 |
| Exits in the parent category | +0.050 | 7% | -0.006 to +0.108 |

**Validation.** Cross-validation is grouped by parent category, so a market is never scored by a model that saw its siblings (neighbouring markets are correlated; random folds would overstate accuracy; Roberts et al. 2017, Ecography 40(8):913-929). Out-of-fold rank correlation: 0.524.

**Time-series check** (`output/review/demand_forecast.md`, 761 markets): review growth reverts. Rank correlation between consecutive years is -0.12 and -0.16, and -0.13 between years that share no window.

**Stability** (`output/model/summary.md`): 1,000 refits on resampled data keep 11 of today's top 15 in the top 15 at least 80% of the time.

## Caveats

- The label is a proxy: capital is not success. It is also reflexive (rounds predict rounds). Early-stage rounds carry 61% of the weight, so the model favours where capital already flows; that is why whitespace is shown next to each market.
- One training window, so the validation is out-of-sample by category, not truly out of time.
- Crunchbase coverage is partial.
- Talent and leadership are not in the model: their 2026 snapshots would leak the outcome.

## Next steps

1. A second training window (true out-of-time test).
2. Gradient boosting compared with ridge.
3. Whitespace (top-3 share) as a feature.
4. G2 buyer intent as a forward-looking demand signal.

## What surprised, blocked or misled us

- **Our first assumption was wrong.** We set weights by hand with review growth weighted high; the data contradicted it (growth reverts: rank correlation -0.12 and -0.16 between consecutive years, -0.13 between years that share no window), so the weights are learned instead.
- **The proxy returned only the first page** (6,552 of 13,166 rows), silently. The client now pages and refuses partial results.
- **`PARENTRY` is an id path, not names.** Root names and the services exclusion were rebuilt from the dot-separated ids.
- **No "vendor" review source exists**, and a first seller filter (`%seller%`) also dropped organic reviews; it now matches the invitation text only.
- **No leadership columns** in the company data, so leadership could not be used.
- **G2 incentive campaigns** inflate review counts in some markets; vendor-solicited reviews are removed, and the rest is flagged.
- **Domain matching can pick the wrong company**: Pepper (Answer Engine Optimization) matched a Series A, 868-person company last funded in 2022. Flagged, not dropped.

## Warehouse etiquette

Every query goes through `pipeline/query.py`, whose guard refuses writes, multi-statements and unfiltered scans of large tables. `logs/query_log.csv` records 201 queries by 12 agents (189 ok, 12 errors); the exact SQL is archived in `logs/sql/`. Results are aggregated to market level in the warehouse; row-level files are git-ignored; the token lives only in `.env`.

## How AI was used

A supervisor session with sonnet worker agents for discovery, signals and drafting, and read-only critic and methodology reviewers. Contracts and briefs were frozen before the clock; the supervisor read every SQL file before merging; the developer made the scope calls, asked for learned weights over hand-set ones, and approved every commit. Details: [docs/HOW_IT_WAS_BUILT.md](docs/HOW_IT_WAS_BUILT.md) and `logs/agent_runs.md`.
