-- Signals:   W_leader_rating_decay, W_leader_direction_no
-- Question:  Are the incumbents (top 3 vendors) losing their buyers' goodwill?
-- Method:    Incumbents = top 3 vendors by weighted last24 non-seller reviews. Decay = weighted mean stars prior minus recent.
--            Direction_no = weighted share of recent incumbent reviews answering "No" among those with a non-empty answer
--            (Yes / No / I don't know). Both null when incumbent weighted reviews < CONST.MIN_N in either window.
-- Assumes:   RIGHT_DIRECTION '' means not asked, so it is excluded from the denominator (1,000,440 empty of 3.9M).
-- Rejected:  Denominator of all recent reviews: it would reward markets where the question is simply asked less often.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
vendor_reviews AS (
    SELECT mr.*, p.{{G2_PRODUCT.VENDOR_ID}} AS vendor_id
    FROM market_reviews mr
    JOIN {{G2_PRODUCT}} p ON p.{{G2_PRODUCT.ID}} = mr.product_id
    WHERE mr.window_name IS NOT NULL
),
vendor_rank AS (
    SELECT market_id, vendor_id,
           ROW_NUMBER() OVER (PARTITION BY market_id ORDER BY SUM(weight) DESC) AS vendor_rank
    FROM vendor_reviews
    GROUP BY market_id, vendor_id
),
incumbent_reviews AS (
    SELECT vr.*
    FROM vendor_reviews vr
    JOIN vendor_rank r ON r.market_id = vr.market_id AND r.vendor_id = vr.vendor_id AND r.vendor_rank <= 3
),
per_market AS (
    SELECT
        market_id,
        SUM(CASE WHEN window_name = 'recent' THEN weight ELSE 0 END)                 AS n_recent,
        SUM(CASE WHEN window_name = 'prior' THEN weight ELSE 0 END)                  AS n_prior,
        SUM(CASE WHEN window_name = 'recent' THEN weight * star_rating END)
            / NULLIF(SUM(CASE WHEN window_name = 'recent' AND star_rating IS NOT NULL THEN weight END), 0) AS stars_recent,
        SUM(CASE WHEN window_name = 'prior' THEN weight * star_rating END)
            / NULLIF(SUM(CASE WHEN window_name = 'prior' AND star_rating IS NOT NULL THEN weight END), 0)  AS stars_prior,
        SUM(CASE WHEN window_name = 'recent' AND right_direction = 'No' THEN weight ELSE 0 END) AS dir_no,
        SUM(CASE WHEN window_name = 'recent' AND NULLIF(right_direction, '') IS NOT NULL THEN weight ELSE 0 END) AS dir_answered
    FROM incumbent_reviews
    GROUP BY market_id
)
SELECT market_id, 'W_leader_rating_decay' AS signal_id,
       CASE WHEN LEAST(n_recent, n_prior) >= {{CONST.MIN_N}} THEN stars_prior - stars_recent END AS value,
       ROUND(n_recent + n_prior)::int AS n_basis,
       CASE WHEN LEAST(n_recent, n_prior) < {{CONST.MIN_N}} THEN 'incumbent reviews < min_n in a window' END AS note
FROM per_market
UNION ALL
SELECT market_id, 'W_leader_direction_no',
       CASE WHEN LEAST(n_recent, n_prior) >= {{CONST.MIN_N}} THEN dir_no / NULLIF(dir_answered, 0) END,
       ROUND(n_recent)::int,
       CASE WHEN LEAST(n_recent, n_prior) < {{CONST.MIN_N}} THEN 'incumbent reviews < min_n in a window'
            WHEN dir_answered = 0 THEN 'no direction answers' END
FROM per_market
