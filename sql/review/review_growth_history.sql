-- Signals:   none (model check B: out-of-time test of the demand signal; not scored)
-- Question:  Does a market's review growth in one year predict its growth the next year?
-- Method:    Same attributed, non-seller reviews as P1 (foundation market_reviews, 1/k weights),
--            bucketed into four 12-month windows ending Sep 30: W0 2022-10..2023-09,
--            W1 2023-10..2024-09, W2 = prior, W3 = recent. Per market: weighted reviews, products
--            reviewed, and products whose first review falls in the window. One row per leaf.
-- Assumes:   review_date covers 2022-10 onward; windows W2/W3 match config PRIOR/RECENT.
-- Rejected:  Monthly series: too sparse per leaf for most markets; yearly windows match P1.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
windowed AS (
    SELECT
        market_id,
        product_id,
        weight,
        review_date,
        CASE
            WHEN review_date BETWEEN '2022-10-01'::date AND '2023-09-30'::date THEN 0
            WHEN review_date BETWEEN '2023-10-01'::date AND '2024-09-30'::date THEN 1
            WHEN review_date BETWEEN {{WINDOW.PRIOR_START}} AND {{WINDOW.PRIOR_END}} THEN 2
            WHEN review_date BETWEEN {{WINDOW.RECENT_START}} AND {{WINDOW.RECENT_END}} THEN 3
        END AS window_index
    FROM market_reviews
),
first_reviews AS (
    SELECT market_id, product_id, MIN(review_date) AS first_review
    FROM market_reviews
    GROUP BY market_id, product_id
),
first_windows AS (
    SELECT
        market_id,
        CASE
            WHEN first_review BETWEEN '2022-10-01'::date AND '2023-09-30'::date THEN 0
            WHEN first_review BETWEEN '2023-10-01'::date AND '2024-09-30'::date THEN 1
            WHEN first_review BETWEEN {{WINDOW.PRIOR_START}} AND {{WINDOW.PRIOR_END}} THEN 2
            WHEN first_review BETWEEN {{WINDOW.RECENT_START}} AND {{WINDOW.RECENT_END}} THEN 3
        END AS window_index
    FROM first_reviews
),
reviews_per_window AS (
    SELECT
        market_id,
        SUM(CASE WHEN window_index = 0 THEN weight ELSE 0 END)                   AS reviews_w0,
        SUM(CASE WHEN window_index = 1 THEN weight ELSE 0 END)                   AS reviews_w1,
        SUM(CASE WHEN window_index = 2 THEN weight ELSE 0 END)                   AS reviews_w2,
        SUM(CASE WHEN window_index = 3 THEN weight ELSE 0 END)                   AS reviews_w3,
        COUNT(DISTINCT CASE WHEN window_index = 0 THEN product_id END)           AS products_w0,
        COUNT(DISTINCT CASE WHEN window_index = 1 THEN product_id END)           AS products_w1,
        COUNT(DISTINCT CASE WHEN window_index = 2 THEN product_id END)           AS products_w2,
        COUNT(DISTINCT CASE WHEN window_index = 3 THEN product_id END)           AS products_w3
    FROM windowed
    GROUP BY market_id
),
new_per_window AS (
    SELECT
        market_id,
        SUM(CASE WHEN window_index = 0 THEN 1 ELSE 0 END)                        AS new_products_w0,
        SUM(CASE WHEN window_index = 1 THEN 1 ELSE 0 END)                        AS new_products_w1,
        SUM(CASE WHEN window_index = 2 THEN 1 ELSE 0 END)                        AS new_products_w2,
        SUM(CASE WHEN window_index = 3 THEN 1 ELSE 0 END)                        AS new_products_w3
    FROM first_windows
    GROUP BY market_id
)
SELECT
    l.market_id,
    l.excluded_reason,
    r.reviews_w0, r.reviews_w1, r.reviews_w2, r.reviews_w3,
    r.products_w0, r.products_w1, r.products_w2, r.products_w3,
    n.new_products_w0, n.new_products_w1, n.new_products_w2, n.new_products_w3
FROM leaves l
LEFT JOIN reviews_per_window r
    ON r.market_id = l.market_id
LEFT JOIN new_per_window n
    ON n.market_id = l.market_id
ORDER BY l.market_id
