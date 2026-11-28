-- G2-only safety net (checkpoint 1:30): the core demand signals in the long format, written
-- to output/signals/demand.csv before the demand agent starts. The demand agent owns and
-- overwrites that file in wave 2.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
g2_wide AS (
    SELECT
        SUM(CASE WHEN window_name = 'recent' THEN weight END)
            / NULLIF(SUM(CASE WHEN window_name = 'prior' THEN weight END), 0)  AS review_ratio,
        COUNT(DISTINCT CASE WHEN window_name = 'recent' THEN buyer_key END) * 1.0
            / NULLIF(COUNT(DISTINCT CASE WHEN window_name = 'prior' THEN buyer_key END), 0) AS buyer_ratio
    FROM market_reviews
),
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
first_reviews AS (
    SELECT market_id, product_id, MIN(review_date) AS first_review
    FROM market_reviews
    GROUP BY market_id, product_id
),
new_products AS (
    SELECT
        f.market_id,
        COUNT(*)                                                                AS active_products,
        SUM(CASE WHEN f.first_review >= {{WINDOW.LAST24_START}} THEN 1 ELSE 0 END) AS new_products
    FROM first_reviews f
    WHERE f.product_id IN (
        SELECT product_id FROM market_reviews mr
        WHERE mr.market_id = f.market_id AND mr.window_name IS NOT NULL
    )
    GROUP BY f.market_id
),
vendor_share AS (
    SELECT
        mr.market_id,
        p.{{G2_PRODUCT.VENDOR_ID}}                                              AS vendor_id,
        SUM(mr.weight)                                                          AS vendor_reviews
    FROM market_reviews mr
    JOIN {{G2_PRODUCT}} p
        ON p.{{G2_PRODUCT.ID}} = mr.product_id
    WHERE mr.window_name IS NOT NULL
    GROUP BY mr.market_id, p.{{G2_PRODUCT.VENDOR_ID}}
),
top3 AS (
    SELECT
        market_id,
        SUM(CASE WHEN vendor_rank <= 3 THEN vendor_reviews ELSE 0 END) / NULLIF(SUM(vendor_reviews), 0) AS top3_share,
        SUM(vendor_reviews)                                                     AS total_reviews
    FROM (
        SELECT
            market_id,
            vendor_reviews,
            ROW_NUMBER() OVER (PARTITION BY market_id ORDER BY vendor_reviews DESC) AS vendor_rank
        FROM vendor_share
    ) ranked
    GROUP BY market_id
)
SELECT pm.market_id, 'P1_review_growth_rel' AS signal_id,
       (pm.reviews_recent / NULLIF(pm.reviews_prior, 0)) / g.review_ratio AS value,
       ROUND(pm.reviews_recent)::int AS n_basis,
       CASE WHEN pm.reviews_prior = 0 THEN 'no prior-window reviews' END AS note
FROM per_market pm CROSS JOIN g2_wide g
UNION ALL
SELECT pm.market_id, 'P2_buyer_breadth_growth_rel',
       (pm.buyers_recent * 1.0 / NULLIF(pm.buyers_prior, 0)) / g.buyer_ratio,
       pm.buyers_recent,
       CASE WHEN pm.buyers_prior = 0 THEN 'no prior-window buyers' END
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
UNION ALL
SELECT market_id, 'W_top3_share',
       top3_share, ROUND(total_reviews)::int, NULL
FROM top3
