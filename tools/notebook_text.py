"""Markdown cells of walkthrough.ipynb: a short presentation of the result."""

INTRO = """# Which B2B software markets can a new entrant still win?

Telescope can only diligence a handful of markets at a time, so the question is which B2B software markets a new entrant can still win, and there is no answer key to learn that from directly. We started from four sources: G2 (products, categories and about a million buyer reviews in the last two years), Harmonic (companies), Crunchbase (funding rounds and exits) and Revelio (workforce; explored, but left out of the model because it is a 2026 snapshot and would leak into training), and turned them into one row per market, aggregated inside the warehouse so no company-level data was kept. A market is a G2 leaf category: 2,394 of them, 1,946 after dropping catch-all "Other" and services categories. Each review is split across the categories its product belongs to, so one big suite cannot inflate ten markets; reviews the vendor solicited are removed, because they measure campaigns rather than demand; and vendors are matched to companies by their web domain, and companies to their funding history. Four scope gates then keep only markets we can measure and that fit the thesis: enough products (10+) and reviews (100+ in two years) to trust the numbers, business buyers rather than individuals, and software vendors. That leaves 783 markets. Instead of guessing how much each signal should matter, we let history decide: a ridge regression learns which signals, as of September 2024, preceded early-stage rounds (pre-seed to Series A) over the next two years. Validated on parent categories it never saw (rank correlation 0.52), it finds that early-stage activity and new entrants matter and review growth does not, and a time-series check confirms that growth does not persist from one year to the next. Applied to today's data, the model ranks 770 markets; 1,000 refits on resampled data keep 11 of the top 15 in place at least 80% of the time. Each market is shown with its whitespace, the thesis's "room for a new winner", and the young companies to call."""

ANSWER = """## 0. The answer

The five markets at the top of the list, with the signal that drives each score and how often the market stays in the top 15 when the model is refit on resampled data."""

DATA = """## 1. The data and what we did with it

| Source | What it gives us |
|---|---|
| G2 | Products, categories and buyer reviews (about a million in the last two years) |
| Harmonic | Companies: stage, headcount, web domain |
| Crunchbase | Funding rounds and exits |
| Revelio | Workforce data; explored, not used (2026 snapshot, would leak) |

- **Markets:** each G2 leaf category is a market, after removing catch-all "Other" and services categories.
- **Review split:** a review counts 1/k in each of the k categories its product belongs to, so a suite cannot inflate many markets.
- **Seller-invited reviews removed:** they measure campaigns, not demand.
- **Company match:** vendors are matched to companies by web domain, and companies to their funding history."""

GATES = """## 2. Scope gates

| Gate | Rule | Why |
|---|---|---|
| G1 | 10 or more active products | Enough products to measure competition |
| G2 | 100 or more reviews in 24 months | Enough reviews to trust the numbers |
| G3 | Solo-buyer share at most 20% and B2B vendors at least 60% | Business buyers, not individuals |
| G4 | Software vendors at least 60% | The thesis is about software companies |

There is no growth gate, because growth does not persist (section 4)."""

GATES_CHART = """How to read it: each bar is the number of markets left after one more gate is applied, from top to bottom."""

WEIGHTS = """## 3. How the weights were learned

We use a ridge regression because there are only about 900 usable markets and the signals are correlated, and its coefficients stay readable (Hoerl and Kennard, 1970). It is trained on 905 markets as of September 2024; the target is early-stage rounds per product from October 2024 to September 2026.

How to read the first chart: each bar is how much a signal moved the score, and the line is the 90% interval across 1,000 refits; an interval that crosses zero means the sign is not reliable."""

BACKTEST = """We validate on parent categories the model never saw, because sibling categories share vendors and a random split would leak (Roberts et al., 2017).

How to read the second chart: each dot is a market; the closer the dots sit to a rising diagonal, the better the model predicted the later funding activity."""

GROWTH = """## 4. Why growth does not count

The obvious assumption was that fast-growing markets keep growing, so we checked it over time.

How to read it: each dot is a market, with growth in year 2 on the horizontal axis and growth in year 3 on the vertical axis. A persistent signal would slope upward; this cloud does not."""

TRUST = """## 5. How much to trust the list

The weights are estimates, so we refit the model 1,000 times on resampled data and count how often each market lands in the top 15.

How to read it: a bar near 100% means the market is in the top 15 in almost every refit."""

SHORTLIST = """## 6. The shortlist

How to read the first chart: the model scores of all ranked markets, highest first; the top 15 are highlighted. The table lists them, followed by the young companies to call in the top 3 markets."""

LIMITS = """## 7. Limits and next steps

- The label is a proxy: capital is not success, and rounds predict rounds.
- One training window; next, a second window and gradient boosting.
- Talent and leadership are left out because the 2026 snapshots would leak into the training.
- Crunchbase coverage is partial.
- Next demand signal: G2 buyer intent."""

APPENDIX = """## Appendix

**Signal dictionary** (the five model features, all as of the training date)

| Feature | How it is computed |
|---|---|
| Review growth vs G2 | Log growth of reviews from the prior to the latest 12-month window, shrunk by 20 reviews and relative to the G2-wide ratio |
| Review volume | Log of reviews in the latest 12-month window |
| Share of new products | Share of the market's active products that are new |
| Early-stage rounds per product | Pre-seed, seed, angel and Series A rounds in the prior two years, among the market's vendors, divided by active products |
| Exits in the parent category | Log of exits before the training date in the parent category |

**Query facts**"""


# ---------------------------------------------------------------------------------------
# Walkthrough extension: showing the work
# ---------------------------------------------------------------------------------------

DATA_INTRO = """## 1. The data we had

Four sources, joined through one chain: a G2 product has a vendor, the vendor has a website, the normalised domain finds the company in Harmonic, and Harmonic's identifiers carry the Crunchbase id that opens the funding rounds. G2 is the demand side (what buyers review); Harmonic, Crunchbase and Revelio describe the companies selling into each market.

The table below lists the warehouse tables the pipeline actually reads, with their fully qualified names taken from `pipeline/config.py`, and what each one contributes."""

DATA_FLOW = """**How to read it:** grey boxes are the four sources; blue is data preparation and the scope gates (sections 2-3); orange is the model that learns the weights (sections 4-5); green is the ranking and how far to trust it (sections 6-8). Every number in the boxes is read from this run's outputs."""

ETIQUETTE = """**Warehouse etiquette.** The warehouse is shared and the company table is large, so every query goes through a read-only guard that rejects unfiltered scans of big tables, forbids writes, and caps result size; all queries are aggregated in SQL so no company-level data is pulled out. The next cell runs that guard offline on two examples, and the one after shows the query log."""

PREP_INTRO = """## 2. Data preparation

Three SQL steps (`sql/foundation/`), run inside the warehouse, turn the raw tables into one row per market:

- **Markets are leaf categories.** G2 organises products in a tree; a leaf has products and no child categories, the most specific place a buyer shops. Catch-all "Other" leaves and everything under a Services ancestor are excluded: 2,394 leaves become 1,946 markets.
- **Reviews are split and cleaned.** A product listed in k categories counts 1/k in each, so one large suite cannot inflate ten markets. Reviews the vendor invited are removed (roughly four in ten): they measure a vendor's review campaign, not buyer demand. Reviews are bucketed into 12-month windows ending in September.
- **Vendors are matched to companies.** G2 has no company id, so the normalised web domain is the bridge to Harmonic, and from there to Crunchbase funding history. When several companies claim one domain, exactly one is kept per product, so no vendor is counted twice. Unmatched vendors lower a market's `coverage`."""

LEAVES_MD = """**Step 1: markets are leaf categories.** G2 organises products in a tree. A leaf is a category that has products and no child categories, which is the most specific place a buyer would shop. The path of ancestors is stored as a dotted list of ids (`PARENTRY`, root first), so "is under Services" means one of those ids is a Services category. Catch-all "Other" leaves and everything under Services are marked `excluded_reason`, because they are not a coherent product market. 2,394 leaves become 1,946 markets."""

REVIEWS_MD = """**Step 2: reviews, split and cleaned.** A product listed in k categories would otherwise count fully in all of them, so a large suite could inflate ten markets at once. Each review therefore weighs 1/k in each leaf (the `leaf_count` line). Reviews that the vendor invited are removed: they measure how hard a vendor ran a review campaign, not how many buyers wanted the product. Roughly four in ten reviews are removed this way (counts are noted in the SQL comment). Reviews are then bucketed into 12-month windows ending in September, the grain used for every time comparison."""

VENDOR_MD = """**Step 3: vendors to companies.** G2 has no company id, so the web domain is the only bridge. The regex strips the protocol, `www.` and any path so `https://www.acme.com/pricing` and `acme.com` meet. Several companies can claim the same domain, so the `QUALIFY` keeps exactly one company per product, and a shared domain cannot count a vendor twice. Unmatched vendors stay in the market table and lower its `coverage`."""

MARKETS_MD = """The result of the three steps is the market table: one row per leaf with its product count, review count and the share of products matched to a company (`coverage`). Reading the `describe` output: the median leaf has 17 active products and about 72 reviews in two years, while the largest reach 465 products and 6,800 reviews. That long tail is why the gates below use absolute minimums (enough to measure) rather than percentiles."""

GATES_INTRO = """## 3. Scope gates, applied visibly

A gate answers one question: can we trust a number from this market, and does it fit the thesis? The thresholds below are the values the pipeline used."""

GATES_WHY = """- **G1, at least 10 active products:** with fewer, there is no competition to measure.
- **G2, at least 100 reviews in 24 months:** below that, shares and growth are mostly noise.
- **G3, business buyers:** solo-buyer share at most 20% and B2B vendors at least 60%, so we do not rank consumer-like markets.
- **G4, software vendors at least 60%:** the thesis is about software companies, not services.
- **No growth gate.** It was dropped after the time-series test in section 5."""

GATES_FUNNEL_MD = """Applying the gates one after the other on the `gate_G1` to `gate_G4` columns reproduces the funnel. A skipped gate (thin vendor coverage) does not remove a market."""

GATES_SOURCE_MD = """The largest markets each gate removed: a sanity check that the gates cut what we meant to cut."""

RIDGE_INTRO = """## 4. The model that learns the weights

There is no answer key for "a market a new entrant can still win", and hand-picked weights would just encode our opinion. So we ask history: which signals measured in September 2024 preceded the most early-stage activity over the next two years?

**Target.** Early-stage rounds (pre-seed to Series A) per active product, October 2024 to September 2026, on a log scale. It is the closest observable outcome to "new companies attracted capital here". **Leakage rule.** Only data dated before October 2024 may enter the features. Harmonic headcount and traffic and Revelio are 2026 snapshots, so they are excluded from training."""

FEATURES_MD = """**The five features** (all from `review/backtest.py`):

| Feature | How it is computed |
|---|---|
| growth_w1 | Log review growth, shrunk by 20 reviews and relative to G2 overall |
| log_reviews_w1 | Log of reviews in the latest 12-month window |
| new_product_share_w1 | Share of active products that are new |
| early_rounds_per_product | Early-stage rounds of the market's vendors in the prior two years, per product |
| log_parent_exits | Log of exits in the parent category before the training date |"""

WHY_RIDGE = """**Why ridge regression.** We have about 900 markets and five correlated signals. Ordinary least squares would give unstable coefficients; ridge adds an L2 penalty that shrinks them toward zero, with the closed form beta = (X'X + lambda I)^-1 X'y (Hoerl and Kennard, 1970). It is fast, has no tuning tricks and its coefficients read directly as weights, which a black box would not give us. The cell below fits it in plain numpy on standardised features."""

CV_MD = """**How it was validated.** A model scored on its own training data always looks good, so we use 5-fold cross-validation, and the folds are grouped by parent category: sibling categories share vendors, and a random split would put near-copies of a test market in the training set and flatter the score (Roberts et al., 2017). The prediction for every market comes from a model that never saw its parent category. We rank both the prediction and the outcome and correlate the ranks (Spearman)."""

CV_SCATTER_MD = """Each dot is one market. A rising cloud means the held-out prediction orders markets roughly as the later funding did; it is far from perfect, and a rank correlation around 0.5 is the honest size of the signal."""

WEIGHTS_MD = """The bars show the weights the production model learned, with 90% bootstrap intervals from 1,000 refits."""

WEIGHTS_READ = """**Plain reading.** Early-stage rounds per product carries about 61% of the weight: capital goes where capital already went. Review volume and new entrants add a little. Review growth is slightly negative and its interval touches zero, so it contributes essentially nothing, which section 5 explains."""

GROWTH_INTRO = """## 5. Why growth does not count

The obvious assumption is that a market growing fast keeps growing, so growth should be the first signal. We tested it with a **Spearman rank correlation between each market's growth in one year and its growth in another**, on the time series of reviews per 12-month window. One trap: consecutive years share a window (year 2 growth is W1 to W2, year 1 growth is W0 to W1), and noise in the shared window pushes their correlation negative by construction. The fair test compares years that share no window, year 1 against year 3. Growth is computed exactly as in `review/demand_forecast.py`: shrunk toward G2's overall ratio with a pseudo-count of 20 reviews, then relative to G2."""

GROWTH_CONC = """The scatter plots year 2 against year 3 growth, with the model's top 15 in red. A persistent signal would slope upward; instead growth reverts to the mean. A forecasting check agrees: predicting next year's growth as "same as this year" (the naive persistence baseline) scores a Spearman of -0.16 on the held-out year, and a ridge forecaster trained on the earlier years reaches only 0.15 (`output/review/demand_forecast.md`). That is why growth is not a gate and why the model gives it a weight near zero."""

RANK_INTRO = """## 6. Ranking today's markets

The same model is applied to the same five features measured today. `sql/model/current_features.sql` is the backtest query with every window shifted two years, so the features describe October 2025 to September 2026 instead of the training period. The ranking covers the 783 in-scope markets, of which 770 have enough recent reviews to be scored."""

RANK_CHART = """Each bar is one market, sorted by model score; the top 15 are in red. The drop after the first few markets shows how much separation there is between the leaders and the rest."""

TRUST_INTRO = """## 7. How much to trust it

The weights are estimates from one training window, so the ranking inherits their uncertainty. We resample parent categories with replacement, refit the model 1,000 times, and count how often each market stays in the top 15. A market that is in the top 15 in nearly every refit does not depend on a lucky set of weights."""

SHORTLIST_INTRO = """## 8. The shortlist

The top 15, with plain column names. **Top-3 vendor share** is the whitespace check, the thesis's room for a new winner: the share of the market's reviews held by its three largest vendors, so lower means more room. It sits next to each market on purpose: the model favours markets where capital already flows, and this column says whether an incumbent already owns the market. Read the two together."""

WHO_MD = """**Who to call.** For the top 3 markets, the three vendors that added the most headcount in the last year, with their stage. Stage is shown because some are already Series B or C and are not early-stage targets."""

LIMITS2 = """## 9. Limits and next steps

- **Proxy label:** capital is not success, and it is reflexive: money follows where money went.
- **One training window:** next, a second window for a true out-of-time test, and gradient boosting against ridge.
- **Talent and leadership are not in the model:** they exist only as 2026 snapshots and would leak.
- **Partial Crunchbase coverage:** some vendors have no matched funding history.
- **Next demand signal:** G2 buyer intent.
- **Whitespace as a feature** rather than a column beside the score."""

APPENDIX2 = """## Appendix

**Methods at a glance**

| Method | Where | Why it is used | Reference |
|---|---|---|---|
| Ridge regression (L2-penalised linear model) | Section 4 | Learns the weights from history; stable with ~900 markets and correlated signals; coefficients read as weights | Hoerl & Kennard (1970), *Technometrics* 12(1) |
| Grouped 5-fold cross-validation, by parent category | Section 4 | Validates on categories the model never saw; sibling categories share vendors, so a random split would leak | Roberts et al. (2017), *Ecography* 40(8) |
| Spearman rank correlation of year-over-year growth | Section 5 | Tests whether growth persists, comparing years with no shared window | Spearman (1904) |
| Bootstrap refits (parent categories resampled, 1,000 times) | Section 7 | Measures how much the top 15 depends on the exact learned weights | Efron (1979) |

- Method summary: `README.md`. How AI was used to build this: `docs/HOW_IT_WAS_BUILT.md`.
- Reproduce everything: `make all`. The first, hand-weighted version is kept for the record in `archive/hand-weighted-v1/`."""
