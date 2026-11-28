-- Signals:   none (discovery check for the supervisor)
-- Question:  Does the vendor-solicited filter remove a stable share of reviews in both windows?
-- Method:    Count raw G2 reviews (no attribution) per window and REVIEW_SOURCE, with a flag
--            for the 'seller' rule used in foundation/market_reviews.sql.
-- Assumes:   SUBMITTED_AT is the review date; REVIEW_V5 (3.9M rows) is not a large table.
-- Rejected:  Checking only attributed counts: they mix the filter with leaf attribution.
SELECT
    CASE
        WHEN SUBMITTED_AT::date BETWEEN '2025-10-01'::date AND '2026-09-30'::date THEN 'recent'
        WHEN SUBMITTED_AT::date BETWEEN '2024-10-01'::date AND '2025-09-30'::date THEN 'prior'
    END                                                         AS window_name,
    REVIEW_SOURCE                                        AS review_source,
    LOWER(REVIEW_SOURCE) LIKE '%seller%'                 AS is_seller,
    COUNT(*)                                                    AS n_reviews
FROM ARCHIVE_G2.STANDARD.REVIEW_V5
WHERE SUBMITTED_AT::date BETWEEN '2024-10-01'::date AND '2026-09-30'::date
GROUP BY 1, 2, 3
ORDER BY 1, 4 DESC
