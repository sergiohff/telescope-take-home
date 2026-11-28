-- Signals:   P1_review_growth_rel, P2_buyer_breadth_growth_rel, B1_mid_ent_share, G3_solo_share, E2_new_product_share
-- Question:  Is review volume and buyer breadth growing faster than G2 overall, who buys, and how many products are new?
-- Method:    Fractional (1/k) review weights, non-seller-solicited reviews (foundation market_reviews). Recent vs prior
--            window ratio per market divided by the same ratio over all G2 (market_reviews, all leaves). Buyer = lowercased
--            company name. B1/G3 are shares of recent weighted reviews. E2 = products first reviewed in last24 / products active in last24.
-- Assumes:   Reviews' product is in k leaves; buyer_key populated on ~33% of reviews, so P2 uses a biased-but-consistent subset.
-- Rejected:  Counting distinct reviews per category from REVIEW_FOR_CATEGORIES names: comma-split is lossy (10 names contain commas).
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
per_market AS (
    SELECT
        market_id,
        SUM(CASE WHEN window_name = 'recent' THEN weight ELSE 0 END)                AS reviews_recent,
        SUM(CASE WHEN window_name = 'prior' THEN weight ELSE 0 END)                 AS reviews_prior,
        COUNT(DISTINCT CASE WHEN window_name = 'recent' THEN buyer_key END)         AS buyers_recent,
        COUNT(DISTINCT CASE WHEN window_name = 'prior' THEN buyer_key END)          AS buyers_prior,
        SUM(CASE WHEN window_name = 'recent'
                  AND buyer_segment IN ('Mid Market', 'Mid-Market', 'Enterprise') THEN weight ELSE 0 END) AS reviews_mid_ent,
        SUM(CASE WHEN window_name = 'recent'
                  AND buyer_size ILIKE 'Myself%' THEN weight ELSE 0 END)            AS reviews_solo
    FROM market_reviews
    GROUP BY market_id
),
-- The G2-wide baseline is summed over markets so it counts exactly what a market counts: a buyer
-- reviewing in 3 markets is 3 buyer-market pairs here too (critic finding: a once-per-G2 distinct
-- count made P2 look ~1.4x too high).
g2_wide AS (
    SELECT
        SUM(reviews_recent) / NULLIF(SUM(reviews_prior), 0)                     AS review_ratio,
        SUM(buyers_recent) * 1.0 / NULLIF(SUM(buyers_prior), 0)                 AS buyer_ratio
    FROM per_market
),
product_first_review AS (
    SELECT
        market_id,
        product_id,
        MIN(review_date)                                                        AS first_review,
        MAX(CASE WHEN window_name IS NOT NULL THEN 1 ELSE 0 END)                AS active_last24
    FROM market_reviews
    GROUP BY market_id, product_id
),
new_products AS (
    SELECT
        market_id,
        COUNT(*)                                                                AS active_products,
        SUM(CASE WHEN first_review >= {{WINDOW.LAST24_START}} THEN 1 ELSE 0 END) AS new_products
    FROM product_first_review
    WHERE active_last24 = 1
    GROUP BY market_id
)
-- Supervisor decisions: (1) a growth ratio needs a prior base of >= 10 (weighted reviews / buyers);
-- below that the market is "too new to rank" (one prior review gave ratios like 311x).
-- (2) Above it, the ratio is shrunk with a pseudo-count of 20 toward the G2-wide ratio, so a
-- thin base drifts to "grows like G2" (relative value 1), not to 0 or to infinity.
SELECT pm.market_id, 'P1_review_growth_rel' AS signal_id,
       CASE WHEN pm.reviews_prior >= {{CONST.GROWTH_MIN_PRIOR}}
            THEN ((pm.reviews_recent + {{CONST.GROWTH_PSEUDO_COUNT}} * g.review_ratio)
                  / (pm.reviews_prior + {{CONST.GROWTH_PSEUDO_COUNT}})) / g.review_ratio END AS value,
       ROUND(pm.reviews_recent)::int AS n_basis,
       CASE WHEN pm.reviews_prior < {{CONST.GROWTH_MIN_PRIOR}} THEN 'prior-window reviews below the minimum' END AS note
FROM per_market pm CROSS JOIN g2_wide g
UNION ALL
SELECT pm.market_id, 'P2_buyer_breadth_growth_rel',
       CASE WHEN pm.buyers_prior >= {{CONST.GROWTH_MIN_PRIOR}}
            THEN ((pm.buyers_recent + {{CONST.GROWTH_PSEUDO_COUNT}} * g.buyer_ratio)
                  / (pm.buyers_prior + {{CONST.GROWTH_PSEUDO_COUNT}})) / g.buyer_ratio END,
       pm.buyers_recent,
       CASE WHEN pm.buyers_prior < {{CONST.GROWTH_MIN_PRIOR}} THEN 'prior-window buyers below the minimum' END
FROM per_market pm CROSS JOIN g2_wide g
UNION ALL
SELECT market_id, 'B1_mid_ent_share',
       reviews_mid_ent / NULLIF(reviews_recent, 0), ROUND(reviews_recent)::int, NULL
FROM per_market
UNION ALL
SELECT market_id, 'G3_solo_share',
       reviews_solo / NULLIF(reviews_recent, 0), ROUND(reviews_recent)::int, NULL
FROM per_market
UNION ALL
SELECT market_id, 'E2_new_product_share',
       new_products * 1.0 / NULLIF(active_products, 0), active_products, NULL
FROM new_products
