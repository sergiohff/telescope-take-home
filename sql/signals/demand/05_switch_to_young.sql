-- Signals:   A_switch_to_young_share
-- Question:  What share of buyers who switched landed on a young vendor (founded 2017+, 10-1,000 staff)?
-- Method:    Last24 non-seller switch reviews (switched = 'Yes', previous solution non-empty), 1/k weights, mapped
--            product -> vendor -> Harmonic company by normalized domain (foundation vendor_company). Share = young / all switch reviews.
--            Null when switch reviews < CONST.MIN_N. Note reports the share of switch reviews whose vendor has no Harmonic match.
-- Assumes:   Unmatched vendors count as not young in the numerator but stay in the denominator (frozen definition), so low coverage biases down.
-- Rejected:  Matched-vendors-only denominator: it silently changes the frozen definition; the unmatched share is disclosed instead.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
-- @include foundation/vendor_company.sql
,
switch_reviews AS (
    SELECT market_id, product_id, weight
    FROM market_reviews
    WHERE window_name IS NOT NULL AND switched = 'Yes' AND NULLIF(previous_solution, '') IS NOT NULL
),
landed AS (
    SELECT
        s.market_id,
        s.weight,
        vc.harmonic_urn,
        CASE WHEN cd.{{COMPANY_DATA.FOUNDED_YEAR}} >= {{CONST.YOUNG_FOUNDED_FROM_YEAR}}
              AND cd.{{COMPANY_DATA.HEADCOUNT}} BETWEEN {{CONST.YOUNG_HEADCOUNT_MIN}} AND {{CONST.YOUNG_HEADCOUNT_MAX}}
             THEN 1 ELSE 0 END                                              AS is_young
    FROM switch_reviews s
    JOIN vendor_company vc ON vc.product_id = s.product_id
    LEFT JOIN {{COMPANY_DATA}} cd ON cd.{{COMPANY_DATA.URN}} = vc.harmonic_urn
),
per_market AS (
    SELECT market_id,
           SUM(weight)                                                      AS switch_reviews,
           SUM(CASE WHEN is_young = 1 THEN weight ELSE 0 END)               AS young_reviews,
           SUM(CASE WHEN harmonic_urn IS NULL THEN weight ELSE 0 END)       AS unmatched_reviews
    FROM landed
    GROUP BY market_id
)
SELECT market_id, 'A_switch_to_young_share' AS signal_id,
       CASE WHEN switch_reviews >= {{CONST.MIN_N}} THEN young_reviews / switch_reviews END AS value,
       ROUND(switch_reviews)::int AS n_basis,
       CASE WHEN switch_reviews < {{CONST.MIN_N}} THEN 'switch reviews < min_n'
            ELSE ROUND(100 * unmatched_reviews / switch_reviews)::int || '% of switch reviews unmatched to Harmonic' END AS note
FROM per_market
