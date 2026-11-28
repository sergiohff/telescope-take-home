-- Signals:   P1_review_growth_rel, P2_buyer_breadth_growth_rel, B1_mid_ent_share, G3_solo_share, E2_new_product_share
-- Question:  Is review volume and buyer breadth growing faster than G2 overall, who buys, and how many products are new?
-- Method:    Fractional (1/k) review weights, non-seller-solicited reviews (foundation market_reviews). Recent vs prior
--            window ratio per market divided by the same ratio over all G2 (market_reviews, all leaves). Buyer = lowercased
--            company name. B1/G3 are shares of recent weighted reviews. E2 = products first reviewed in last24 / products active in last24.
-- Assumes:   Reviews' product is in k leaves; buyer_key populated on ~33% of reviews, so P2 uses a biased-but-consistent subset.
-- Rejected:  Counting distinct reviews per category from REVIEW_FOR_CATEGORIES names: comma-split is lossy (10 names contain commas).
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
        SUM(CASE WHEN first_review >= '2024-10-01'::date THEN 1 ELSE 0 END) AS new_products
    FROM product_first_review
    WHERE active_last24 = 1
    GROUP BY market_id
)
-- Supervisor decisions: (1) a growth ratio needs a prior base of >= 10 (weighted reviews / buyers);
-- below that the market is "too new to rank" (one prior review gave ratios like 311x).
-- (2) Above it, the ratio is shrunk with a pseudo-count of 20 toward the G2-wide ratio, so a
-- thin base drifts to "grows like G2" (relative value 1), not to 0 or to infinity.
SELECT pm.market_id, 'P1_review_growth_rel' AS signal_id,
       CASE WHEN pm.reviews_prior >= 10
            THEN ((pm.reviews_recent + 20 * g.review_ratio)
                  / (pm.reviews_prior + 20)) / g.review_ratio END AS value,
       ROUND(pm.reviews_recent)::int AS n_basis,
       CASE WHEN pm.reviews_prior < 10 THEN 'prior-window reviews below the minimum' END AS note
FROM per_market pm CROSS JOIN g2_wide g
UNION ALL
SELECT pm.market_id, 'P2_buyer_breadth_growth_rel',
       CASE WHEN pm.buyers_prior >= 10
            THEN ((pm.buyers_recent + 20 * g.buyer_ratio)
                  / (pm.buyers_prior + 20)) / g.buyer_ratio END,
       pm.buyers_recent,
       CASE WHEN pm.buyers_prior < 10 THEN 'prior-window buyers below the minimum' END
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
