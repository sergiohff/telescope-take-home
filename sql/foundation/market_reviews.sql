-- CTE fragments: product_leaves, market_reviews. Requires: leaves.
-- Attribution mode "fractional": a review of a product in k leaves counts 1/k in each, so a
-- multi-category suite cannot inflate every market it sits in. Vendor-solicited reviews are
-- excluded because they track campaigns, not buyer demand.
product_leaves AS (
    SELECT
        cp.{{G2_CATEGORY_PRODUCT.PRODUCT_ID}}                  AS product_id,
        cp.{{G2_CATEGORY_PRODUCT.CATEGORY_ID}}                 AS market_id,
        COUNT(*) OVER (PARTITION BY cp.{{G2_CATEGORY_PRODUCT.PRODUCT_ID}}) AS leaf_count
    FROM {{G2_CATEGORY_PRODUCT}} cp
    JOIN leaves l
        ON l.market_id = cp.{{G2_CATEGORY_PRODUCT.CATEGORY_ID}}
),
market_reviews AS (
    SELECT
        r.{{G2_REVIEW.ID}}                                     AS review_id,
        pl.product_id                                          AS product_id,
        pl.market_id                                           AS market_id,
        1.0 / pl.leaf_count                                    AS weight,
        r.{{G2_REVIEW.SUBMITTED_DATE}}::date                   AS review_date,
        CASE
            WHEN r.{{G2_REVIEW.SUBMITTED_DATE}}::date BETWEEN {{WINDOW.RECENT_START}} AND {{WINDOW.RECENT_END}} THEN 'recent'
            WHEN r.{{G2_REVIEW.SUBMITTED_DATE}}::date BETWEEN {{WINDOW.PRIOR_START}} AND {{WINDOW.PRIOR_END}} THEN 'prior'
        END                                                    AS window_name,
        r.{{G2_REVIEW.STAR_RATING}}                            AS star_rating,
        r.{{G2_REVIEW.NPS}}                                    AS nps,
        r.{{G2_REVIEW.RIGHT_DIRECTION}}                        AS right_direction,
        r.{{G2_REVIEW.SWITCHED}}                               AS switched,
        r.{{G2_REVIEW.PREVIOUS_SOLUTION}}                      AS previous_solution,
        r.{{G2_REVIEW.SEGMENT}}                                AS buyer_segment,
        r.{{G2_REVIEW.COMPANY_SIZE}}                           AS buyer_size,
        LOWER(r.{{G2_REVIEW.SOURCE}})                          AS review_source,
        -- No buyer-domain column exists; the company name is the only buyer key (33% populated).
        LOWER(NULLIF(TRIM(r.{{G2_REVIEW.BUYER_COMPANY}}), ''))  AS buyer_key
    FROM {{G2_REVIEW}} r
    JOIN product_leaves pl
        ON pl.product_id = r.{{G2_REVIEW.PRODUCT_ID}}
    -- REVIEW_SOURCE has no literal 'vendor' value. Vendor-solicited = 'Invitation from a seller
    -- or affiliate...' and 'G2 Invite. On behalf of seller...'. A bare '%seller%' would also drop
    -- the organic source ('written entirely without invitation ... from G2, a seller, ...').
    -- Removes 190,682 of 429,863 prior and 229,442 of 582,819 recent reviews
    -- (output/discovery/review_source_by_window.csv).
    WHERE NOT (COALESCE(LOWER(r.{{G2_REVIEW.SOURCE}}), '') LIKE 'invitation from a seller%'
            OR COALESCE(LOWER(r.{{G2_REVIEW.SOURCE}}), '') LIKE '%on behalf of seller%')
)
