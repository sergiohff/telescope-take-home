-- Signals:   none (discovery check for the supervisor)
-- Question:  Does the vendor-solicited filter remove a stable share of reviews in both windows?
-- Method:    Count raw G2 reviews (no attribution) per window and REVIEW_SOURCE, with a flag
--            for the 'seller' rule used in foundation/market_reviews.sql.
-- Assumes:   SUBMITTED_AT is the review date; REVIEW_V5 (3.9M rows) is not a large table.
-- Rejected:  Checking only attributed counts: they mix the filter with leaf attribution.
SELECT
    CASE
        WHEN {{G2_REVIEW.SUBMITTED_DATE}}::date BETWEEN {{WINDOW.RECENT_START}} AND {{WINDOW.RECENT_END}} THEN 'recent'
        WHEN {{G2_REVIEW.SUBMITTED_DATE}}::date BETWEEN {{WINDOW.PRIOR_START}} AND {{WINDOW.PRIOR_END}} THEN 'prior'
    END                                                         AS window_name,
    {{G2_REVIEW.SOURCE}}                                        AS review_source,
    LOWER({{G2_REVIEW.SOURCE}}) LIKE '%seller%'                 AS is_seller,
    COUNT(*)                                                    AS n_reviews
FROM {{G2_REVIEW}}
WHERE {{G2_REVIEW.SUBMITTED_DATE}}::date BETWEEN {{WINDOW.PRIOR_START}} AND {{WINDOW.RECENT_END}}
GROUP BY 1, 2, 3
ORDER BY 1, 4 DESC
