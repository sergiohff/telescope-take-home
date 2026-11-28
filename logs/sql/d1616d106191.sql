-- Signals:   none (model check B: out-of-time test of the demand signal; not scored)
-- Question:  Does a market's review growth in one year predict its growth the next year?
-- Method:    Same attributed, non-seller reviews as P1 (foundation market_reviews, 1/k weights),
--            bucketed into four 12-month windows ending Sep 30: W0 2022-10..2023-09,
--            W1 2023-10..2024-09, W2 = prior, W3 = recent. Per market: weighted reviews, products
--            reviewed, and products whose first review falls in the window. One row per leaf.
-- Assumes:   review_date covers 2022-10 onward; windows W2/W3 match config PRIOR/RECENT.
-- Rejected:  Monthly series: too sparse per leaf for most markets; yearly windows match P1.
WITH
-- begin include foundation/leaves.sql
-- CTE fragment: leaves. Include after WITH. No dependencies.
-- A market is a G2 category with products and no child categories (contracts/definitions.md).
leaves AS (
    SELECT
        c.CATEGORY_ID                                   AS market_id,
        c.NAME                                 AS market_name,
        c.PARENT_ID                            AS parent_id,
        p.NAME                                 AS parent_name,
        root.NAME                              AS top_level_name,
        -- PARENTRY is a dot-separated id path, root first, ending in the category's own id
        -- (e.g. 83.84.21.610), so "under Services" means any ancestor id names Services.
        CASE
            WHEN c.NAME ILIKE 'Other %' THEN 'other'
            WHEN svc.category_id IS NOT NULL THEN 'services'
        END                                                    AS excluded_reason
    FROM ARCHIVE_G2.STANDARD.CATEGORY c
    LEFT JOIN ARCHIVE_G2.STANDARD.CATEGORY p
        ON p.CATEGORY_ID = c.PARENT_ID
    LEFT JOIN ARCHIVE_G2.STANDARD.CATEGORY root
        ON root.CATEGORY_ID = TRY_TO_NUMBER(SPLIT_PART(c.PARENTRY, '.', 1))
    -- Snowflake rejects a correlated EXISTS inside CASE, so ancestry is a derived table.
    LEFT JOIN (
        SELECT DISTINCT c2.CATEGORY_ID AS category_id
        FROM ARCHIVE_G2.STANDARD.CATEGORY c2
        JOIN ARCHIVE_G2.STANDARD.CATEGORY anc
            ON anc.NAME ILIKE '%Services%'
           AND POSITION('.' || anc.CATEGORY_ID || '.' IN '.' || c2.PARENTRY || '.') > 0
    ) svc
        ON svc.category_id = c.CATEGORY_ID
    WHERE NOT EXISTS (
            SELECT 1 FROM ARCHIVE_G2.STANDARD.CATEGORY child
            WHERE child.PARENT_ID = c.CATEGORY_ID
        )
      AND EXISTS (
            SELECT 1 FROM ARCHIVE_G2.STANDARD.CATEGORY_PRODUCT cp
            WHERE cp.CATEGORY_ID = c.CATEGORY_ID
        )
)
-- end include foundation/leaves.sql
,
-- begin include foundation/market_reviews.sql
-- CTE fragments: product_leaves, market_reviews. Requires: leaves.
-- Attribution mode "fractional": a review of a product in k leaves counts 1/k in each, so a
-- multi-category suite cannot inflate every market it sits in. Vendor-solicited reviews are
-- excluded because they track campaigns, not buyer demand.
product_leaves AS (
    SELECT
        cp.PRODUCT_ID                  AS product_id,
        cp.CATEGORY_ID                 AS market_id,
        COUNT(*) OVER (PARTITION BY cp.PRODUCT_ID) AS leaf_count
    FROM ARCHIVE_G2.STANDARD.CATEGORY_PRODUCT cp
    JOIN leaves l
        ON l.market_id = cp.CATEGORY_ID
),
market_reviews AS (
    SELECT
        r.SURVEY_RESPONSE_ID                                     AS review_id,
        pl.product_id                                          AS product_id,
        pl.market_id                                           AS market_id,
        1.0 / pl.leaf_count                                    AS weight,
        r.SUBMITTED_AT::date                   AS review_date,
        CASE
            WHEN r.SUBMITTED_AT::date BETWEEN '2025-10-01'::date AND '2026-09-30'::date THEN 'recent'
            WHEN r.SUBMITTED_AT::date BETWEEN '2024-10-01'::date AND '2025-09-30'::date THEN 'prior'
        END                                                    AS window_name,
        r.STAR_RATING                            AS star_rating,
        r.NPS                                    AS nps,
        r.IS_THIS_PRODUCT_HEADED_IN_THE_RIGHT_DIRECTION                        AS right_direction,
        r.DID_YOU_SWITCH_FROM_ANOTHER_SOFTWARE                               AS switched,
        r.WHICH_SOFTWARE_DID_YOU_SWITCH_FROM                      AS previous_solution,
        r.COMPANY_SEGMENT                                AS buyer_segment,
        r.COMPANY_SIZE                           AS buyer_size,
        LOWER(r.REVIEW_SOURCE)                          AS review_source,
        -- No buyer-domain column exists; the company name is the only buyer key (33% populated).
        LOWER(NULLIF(TRIM(r.COMPANY), ''))  AS buyer_key
    FROM ARCHIVE_G2.STANDARD.REVIEW_V5 r
    JOIN product_leaves pl
        ON pl.product_id = r.PRODUCT_ID
    -- REVIEW_SOURCE has no literal 'vendor' value. Vendor-solicited = 'Invitation from a seller
    -- or affiliate...' and 'G2 Invite. On behalf of seller...'. A bare '%seller%' would also drop
    -- the organic source ('written entirely without invitation ... from G2, a seller, ...').
    -- Removes 190,682 of 429,863 prior and 229,442 of 582,819 recent reviews
    -- (output/discovery/review_source_by_window.csv).
    WHERE NOT (COALESCE(LOWER(r.REVIEW_SOURCE), '') LIKE 'invitation from a seller%'
            OR COALESCE(LOWER(r.REVIEW_SOURCE), '') LIKE '%on behalf of seller%')
)
-- end include foundation/market_reviews.sql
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
            WHEN review_date BETWEEN '2024-10-01'::date AND '2025-09-30'::date THEN 2
            WHEN review_date BETWEEN '2025-10-01'::date AND '2026-09-30'::date THEN 3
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
            WHEN first_review BETWEEN '2024-10-01'::date AND '2025-09-30'::date THEN 2
            WHEN first_review BETWEEN '2025-10-01'::date AND '2026-09-30'::date THEN 3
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
