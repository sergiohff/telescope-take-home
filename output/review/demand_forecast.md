# Model check B: does review growth persist? (out-of-time)

Markets: 761 non-excluded leaves with >= 50 attributed reviews in each of the
first three windows (W0 Oct22-Sep23, W1 Oct23-Sep24, W2 Oct24-Sep25; W3 Oct25-Sep26 is the test year).
Growth = log((R_t + 20*G) / (R_t-1 + 20)) - log(G), G = G2-wide ratio (same shrinkage as P1).

## Persistence (Spearman rank correlation between consecutive years)
- year 1 vs year 2: -0.115
- year 2 vs year 3: -0.162
- year 1 vs year 3 (no shared window, the fair test): -0.125
Consecutive years share a window, so noise in that window pushes their correlation negative.

## Forecast of year-3 growth, trained on year 1 -> 2 only (out of time)
| Model | Spearman with actual | RMSE | Top-decile hit rate |
|---|---|---|---|
| ridge | 0.148 | 0.441 | 14% |
| persistence | -0.162 | 0.612 | 9% |

Ridge coefficients (standardised features): intercept -0.003, growth -0.023, log_reviews -0.058, new_product_share -0.017, log_products -0.010

Of today's top 15, 9 have enough history; 8 of them already grew faster than
the median market a year earlier (year 2).
