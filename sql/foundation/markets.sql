-- Output: output/foundation/markets.csv (contracts/signal-output.md "Foundation outputs").
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
-- @include foundation/vendor_company.sql
,
review_stats AS (
    SELECT
        market_id,
        COUNT(DISTINCT CASE WHEN window_name IS NOT NULL THEN product_id END) AS n_products_last24,
        SUM(CASE WHEN window_name IS NOT NULL THEN weight ELSE 0 END)         AS n_reviews_last24,
        MIN(review_date)                                                     AS first_review_date
    FROM market_reviews
    GROUP BY market_id
),
active_products AS (
    SELECT DISTINCT market_id, product_id
    FROM market_reviews
    WHERE window_name IS NOT NULL
),
coverage_stats AS (
    SELECT
        ap.market_id,
        AVG(CASE WHEN vc.harmonic_urn IS NOT NULL THEN 1.0 ELSE 0.0 END) AS coverage
    FROM active_products ap
    LEFT JOIN vendor_company vc
        ON vc.product_id = ap.product_id
    GROUP BY ap.market_id
)
SELECT
    l.market_id,
    l.market_name,
    l.parent_id,
    l.parent_name,
    l.top_level_name,
    l.excluded_reason,
    COALESCE(rs.n_products_last24, 0)  AS n_products_last24,
    COALESCE(rs.n_reviews_last24, 0)   AS n_reviews_last24,
    COALESCE(cs.coverage, 0)           AS coverage,
    rs.first_review_date
FROM leaves l
LEFT JOIN review_stats rs
    ON rs.market_id = l.market_id
LEFT JOIN coverage_stats cs
    ON cs.market_id = l.market_id
ORDER BY n_reviews_last24 DESC
