# Backtest with a proxy label (model A)

Sample: 905 non-excluded leaf markets with >= 50 weighted G2 reviews in W1 (2023-10..2024-09) and >= 1 active product; 146 parent groups.
Label: log1p(100 x early-stage rounds (pre_seed, seed, angel, series_a) announced 2024-10-01..2026-09-30 among the market's W1-active vendors / W1-active products). Crunchbase via vendor_company -> COMPANY_FUNDING.CB_UUID.
Features (as of 2024-09-30): growth W0->W1 (shrunk 20 reviews, relative to G2-wide ratio), log reviews W1, new-product share W1, early rounds 2022-10..2024-09 per product, log1p parent-level exits before 2024-10.
Deviation from the handoff: features use W0->W1, not W1->W2, because W2 starts 2024-10-01 and would overlap the label window. Top-3 share was not queried, so it is absent.

## Results (Spearman with the label)

- Hand-weighted equal-weight score (pull = growth; emerging = mean of new-product share and early rounds; exit = parent exits): 0.269
- Ridge (lambda 1.0), 5-fold CV grouped by parent_id, out-of-fold: 0.524
- Same two without the lagged early-rounds feature: hand 0.167, ridge OOF 0.217

Single features: growth_w1 0.070; log_reviews_w1 0.153; new_product_share_w1 0.211; early_rounds_per_product 0.537; log_parent_exits 0.071

## Ridge coefficients (standardised features, refit on all data; label units = log1p scale)

| feature | coefficient |
|---|---|
| growth_w1 | -0.055 |
| log_reviews_w1 | 0.112 |
| new_product_share_w1 | 0.066 |
| early_rounds_per_product | 0.450 |
| log_parent_exits | 0.050 |

Our hand weights are equal (growth 1, emerging 1 split over two features, exit 1). Compare the signs and sizes above: a large early-rounds coefficient means the data mostly rewards persistence of venture activity, not the demand signals.

## Caveats

- The label is a proxy for a good market, not a measurement of it.
- One label window only: no true out-of-time replication; CV is across parent groups, not across time.
- Venture activity is reflexive: lagged rounds predict future rounds, and our score contains an early-rounds term, so part of the fit is circular.
- Crunchbase coverage is partial and uneven by market; unmatched vendors count as zero rounds. Rounds are credited to every market of a vendor (no 1/k split).
- Parent exits are counted at parent level and repeated for sibling leaves; the vendor set is fixed to W1-active products.
- Markets with few products give noisy rates (small denominators).
