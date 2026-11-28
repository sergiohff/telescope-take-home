# Market design: definition, gates, signals, ranking

> **Pre-clock design document, kept as history.** The scope gates and signal definitions here are still used; the pillar scoring and weights were replaced by the learned ranking (`review/model_ranking.py`, see README).

Pre-clock design, 2026-11-26. Column names are hypotheses from `schema-reference.md`;
the formulas don't depend on them. Every threshold is a tunable that the code prints in its output.

> **Superseded where they differ** by `contracts/` (2026-11-28). The contracts apply the critic's review:
> - the whitespace max is re-ranked
> - 1/k review attribution
> - min_n = 5
> - top-3 share replaces the concentration index (the index is kept as a shown annotation)
> - the greenfield switching bucket
> - L1 moved to pass 1 and pass-2 signals are annotations
> - the $5M funding floor for exit multiples
> - the watchlist track
>
> Read this file for the reasoning, and `contracts/` for the rules.

Time anchor: the G2 snapshot is October 2026.
- **Recent window** = 2025-10-01 to 2026-09-30.
- **Prior window** = 2024-10-01 to 2025-09-30.
- **Concentration window** = the last 24 months.

---

## 1. What a "market" is

**Market = a G2 leaf category.**

Why G2 categories:
- They're defined by what the software does and maintained by G2 analysts, and they're the only unit where **demand** (reviews, buyer segments) and **competition** (who gets the reviews, who loses users) are both visible.
- G2 puts products only in leaf categories, so leaves are the unit where competition actually happens.

Rejected alternatives:
- **Harmonic market verticals:** 19 broad sectors (e.g. "Business Services"). Too coarse to tell where a new entrant can win.
- **Crunchbase categories:** self-reported and multi-label. A company tags itself with whatever helps fundraising, so they're noisy.
- **Clustering company descriptions with embeddings:** a reasonable next step, but it can't be validated within 4 hours and it would be hard to defend in a walkthrough.

How the data connects to a market:
```
category (leaf) <- CATEGORY_PRODUCT -> PRODUCT -> VENDOR -> domain
  -> COMPANY_IDENTIFIERS (domain, rank 1) -> HARMONIC_URN -> COMPANY_DATA
                                                          -> COMPANY_FUNDING -> CB_UUID -> Crunchbase
```

- **Multi-category products:** G2 places a product in every category it qualifies for. If the review carries `review_for_categories` (the categories the reviewer says they used it for), attribute the review only to those. Otherwise attribute it to every category of the product. The code reports which mode was used.
- **The parent category** is carried as context: it groups markets for the partner, and it's where exit history is measured (section 3.7).

Excluded categories (before any gate):
- Names starting with "Other " (G2 catch-alls).
- Services categories (G2 lists service providers in their own branch), detected through the parent path.
- Roll-up/composite categories, if the taxonomy flags them; otherwise deduplicate leaves that share more than 90% of their products.

---

## 2. Qualification gates (pass/fail, applied before ranking)

A market must pass all of these. Each gate answers one question and states its threshold.

| # | Gate | Rule (default) | Why |
|---|---|---|---|
| G1 | Big enough to read | ≥ 10 products with ≥ 1 review in the last 24 months | Matches G2's own minimum for creating a category |
| G2 | Enough evidence | ≥ 150 reviews in the last 24 months | Below this, shares and trends are noise |
| G3 | Business buyer | ≤ 20% of recent reviews with company size "Myself Only", AND ≥ 60% of matched vendors with Harmonic customer type B2B | "Genuinely B2B, not a hobbyist category" |
| G4 | Software | ≥ 60% of matched vendors with Harmonic technology type Software, Data Analytics or AI | Matches Harmonic's own "B2B SaaS" preset |
| G5 | Not fading | Relative pull P1 ≥ 0.9 (see 3.1) | The thesis says "expanding, not flat or fading". Set slightly below 1.0 so a gate doesn't decide the top ranks |

Matching coverage is **not** a gate. It's a confidence column: the share of the category's products matched to a Harmonic company. Markets below 50% coverage are kept, but flagged "low confidence" in the shortlist.

---

## 3. Signals, one block per thesis point

**Notation:**
- R = review count in a window.
- "Young vendor" = founded 2017 or later AND headcount between 10 and 1,000. These are "the interesting players". Big conglomerates (Microsoft, Salesforce) are excluded from company-side signals because their headcount says nothing about the category.
- Each signal is computed per market and then turned into a percentile among qualified markets (section 4).

### 3.1 Market pull: buyer interest is expanding
- **P1 relative review growth** = (R_recent / R_prior) for the market ÷ (R_recent / R_prior) for all of G2.
  - Dividing by all of G2 removes the platform's own growth and its review campaigns.
  - Excludes `review_source = 'vendor'` (vendor-solicited reviews).
- **P2 buyer breadth growth** = distinct reviewer companies (recent) ÷ distinct reviewer companies (prior), divided the same way by the G2-wide figure.
  - Harder to inflate than raw counts: one vendor campaign can produce 200 reviews but not 200 new buyer companies.
- **P3 vendor traffic growth** = median 365-day web traffic % change of the market's young vendors (Harmonic). This is demand seen from the supply side.
- **Pull = mean percentile of P1, P2, P3.**

### 3.2 Room for a new winner: fragmented OR a complacent incumbent
The thesis offers two paths, so this pillar takes the **max** of two sub-scores rather than the average. One strong path is enough.

**Fragmentation path**
- **W1** = 1 − concentration index. The index is the sum of each vendor's squared share of reviews over 24 months (grouped by vendor, not product).
- **W2** = 1 − the combined review share of the top 3 vendors.
- Fragmentation = mean percentile of W1 and W2.

**Complacency path** (the incumbents are the top 3 vendors by 24-month reviews)
- **W3 rating decay** = incumbents' mean star rating in the prior window minus the recent window (positive = getting worse). Also computed on NPS; report both, score on stars.
- **W4 direction doubt** = share of incumbents' recent reviews answering "No" to "is the product going in the right direction".
- **W5 net switching away** = reviews in the market that name an incumbent as the previous product, minus incumbent reviews that switched from something else, divided by incumbent reviews.
  - Positive = incumbents are losing users.
  - "Switched from" is a product name, so map it to PRODUCT by normalized name; unmatched names are counted and reported.
- Complacency = mean percentile of W3, W4, W5.

**Whitespace = max(Fragmentation, Complacency).** Which path won is shown in the output, because it changes the pitch.

**Bonus evidence** (shown, not scored): the share of switch-ins that land on young vendors. That's the direct "is a new entrant actually taking share" signal. It's left out of the score because it's sparse in most markets.

### 3.3 Emerging, not saturated
- **E1 young-vendor share** = young vendors ÷ all matched vendors in the market.
- **E2 new products** = products whose first review falls in the last 24 months ÷ products active in the last 24 months.
- **E3 early funding activity** = seed through Series B rounds in the last 24 months among the market's vendors (Crunchbase funding rounds via the Crunchbase ID mapping), per active product.
- **Emerging = mean percentile of E1, E2, E3.**
- Saturation is the low end of this pillar. There's no separate penalty: consolidation already shows up as low W1/W2.

### 3.4 Ability to retain talent
- **T1** = median 365-day headcount % change of young vendors.
- **T2** = median 365-day engineering headcount % change of young vendors. Product investment, not just sales hiring.
- **T3 (pass 2, shortlist only)** = median Revelio churn of young vendors. Lower is better. Uses Telescope's `CHURN_*` columns, whose definition is confirmed on the clock.
  - Revelio is queried only for the shortlist's company IDs, which respects the "never scan" rule.
- **Talent = mean percentile of T1, T2 (+ T3 when available).**

### 3.5 Strong leadership (pass 2, shortlist only)
- **L1** = share of young vendors whose leadership has a Harmonic highlight of "Prior Exit" or a strong-alumni type. This is cheap: it's a column on the company table.
- **L2 (if time allows)** = share of young vendors with at least one current exec whose earlier Crunchbase job was at another vendor in the **same G2 category**. That's literally "experience in the space".
- Leadership is shown and lightly weighted. At market level it's the noisiest pillar, because it says more about individual companies than about the market.

### 3.6 The right kind of buyer
- It's a gate (G3, G4), plus one ranked signal:
- **B1** = share of recent reviews from Mid-Market and Enterprise buyers. Higher = more contract value per customer.

### 3.7 Potential for exit (measured at the PARENT category)
Exits are rare per leaf, and acquirers buy across neighbouring leaves, so this pillar uses the parent category over the last 10 years (2016-10 to 2026-09).
- **X1** = vendors in the parent category that were acquired or went public (from `EXIT_TYPE`/`EXITED_AT` in the funding mart, cross-checked with Crunchbase acquisitions and IPOs), divided by the vendors in the parent.
- **X2** = median of disclosed acquisition price ÷ the acquired company's total funding (an exit multiple). The number of disclosed prices is shown next to it, because most prices aren't disclosed.
- **X3** = distinct acquirers. Many buyers means a competitive M&A market, not one big buyer.
- **Exit = mean percentile of X1, X2, X3.** If fewer than 3 prices are disclosed, X2 is dropped for that market.

---

## 4. Ranking

1. **Percentile within qualified markets** for each signal. This makes signals on different scales comparable and keeps outliers from dominating.
2. **Pillar score** = mean of its signal percentiles (except Whitespace, which takes the max of its two paths).
3. **Market score** = weighted sum:

| Pillar | Weight | Reasoning |
|---|---|---|
| Whitespace | 0.25 | The core question: can a new entrant still win? |
| Pull | 0.20 | Without growing demand, whitespace is just a small market |
| Emerging | 0.20 | New players appearing means the window is open now |
| Exit | 0.15 | The payoff, but backward-looking |
| Talent | 0.10 | Evidence that real companies can scale here; noisy at market level |
| Buyer (B1) | 0.05 | Already gated; this only separates good from great |
| Leadership | 0.05 | Shortlist only, the noisiest pillar |

4. **Two passes**, to respect the warehouse and the clock:
   - **Pass 1:** G2 + Harmonic + funding mart for every category, giving a top 30.
   - **Pass 2:** Revelio + Crunchbase people/jobs for those 30 only, then re-rank and produce the final shortlist of 10-15.
5. **Robustness check** (a walkthrough talking point): re-rank with equal weights and with each pillar dropped in turn.
   - Report how many of the top 15 stay in the top 15 under every variant.
   - Markets that survive every variant are marked "robust". Partners should trust those first.

---

## 5. What a partner gets on Monday

One table (CSV + rendered markdown) of the 10-15 markets, one row each:
- Rank, market (leaf), parent category, score, and the robust / low-confidence flags.
- The six pillar scores (0-100).
- **Why now:** the 2-3 strongest signals written as plain words, e.g. "reviews +64% vs G2 +18%; top-3 hold 31%; 4 seed/A rounds in 24 months".
- **Whitespace path:** fragmented or complacent incumbent. If complacent, name the incumbent and its rating drop.
- **Main risk:** the weakest pillar, in words.
- **Who to call:** the 3-5 young vendors with the highest headcount growth in the market, with their stage and last funding date.

That turns a list of markets into this week's meetings.

---

## 6. Known pitfalls (README material)

- **G2 review campaigns:** vendors run incentivized pushes before G2's quarterly reports. Mitigated by dividing by G2-wide growth (P1), counting distinct buyer companies (P2) and excluding vendor-sourced reviews.
- **G2 coverage bias:** skewed toward US and SMB buyers and toward vendors that court reviews. Enterprise-only and vertical markets are under-reviewed, so they lose on volume signals while possibly being great markets.
- **Domain matching:** large vendors with many products share one domain, and subsidiaries have their own domains. Hence the young-vendor filter on company-side signals, and coverage shown as confidence.
- **Survivorship:** dead vendors stop getting reviews and drop out of the 24-month window. Exits only count companies that exited, not the ones that failed.
- **Brand-new markets:** a market younger than 2 years has no prior window, so P1 is undefined. Such markets are listed separately as "too new to rank", not dropped silently.
- **Harmonic's 2-year window and Revelio's churn** are Telescope-derived. Their definitions are confirmed on the clock before use.

## 7. Deliberately left out (README material)
- **G2 buyer intent** (192M rows): the strongest demand signal in theory, but expensive and needs careful sampling. It's the first item for "with more time".
- **Embedding-based market clustering**, and the feature-question data.
- **Pricing signals** (`annual_cost` bands): interesting for contract size, but sparse.
- **Any model trained on past outcomes:** there's no answer key, so the weights are a stated opinion, not a fitted result.
