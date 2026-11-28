-- Signals:   none (robustness check cited in the README; not scored)
-- Question:  How much of a market's review growth comes from G2's own incentive campaigns?
-- Method:    Same attributed, non-seller reviews as P1 (foundation market_reviews, 1/k weights).
--            incentive = G2 gift-card invites, in-app/partner integrations, G2 Gives campaigns.
--            p1_organic = P1 recomputed on organic reviews only ("written entirely without invitation"),
--            relative to G2-wide organic growth, with the same prior minimum and pseudo-count as P1.
-- Assumes:   REVIEW_SOURCE strings as listed in output/discovery/review_source_by_window.csv.
-- Rejected:  Dropping incentive reviews from P1 outright: they are real buyers, and the
--            G2-wide ratio already divides out a uniform campaign effect; we disclose per market.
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
tagged AS (
    SELECT market_id, window_name, weight,
           CASE
               WHEN review_source LIKE '%written entirely without invitation%' THEN 'organic'
               WHEN review_source LIKE '%gift card%' OR review_source LIKE '%in-app%'
                 OR review_source LIKE '%g2 gives%' THEN 'incentive'
               ELSE 'other'
           END AS source_group
    FROM market_reviews
    WHERE window_name IS NOT NULL
),
per_market AS (
    SELECT market_id,
           SUM(IFF(window_name = 'recent', weight, 0))                              AS recent_all,
           SUM(IFF(window_name = 'recent' AND source_group = 'incentive', weight, 0)) AS recent_incentive,
           SUM(IFF(window_name = 'prior' AND source_group = 'incentive', weight, 0))  AS prior_incentive,
           SUM(IFF(window_name = 'prior', weight, 0))                               AS prior_all,
           SUM(IFF(window_name = 'recent' AND source_group = 'organic', weight, 0))  AS recent_organic,
           SUM(IFF(window_name = 'prior' AND source_group = 'organic', weight, 0))   AS prior_organic
    FROM tagged
    GROUP BY market_id
),
g2_organic AS (
    SELECT SUM(recent_organic) / NULLIF(SUM(prior_organic), 0) AS organic_ratio FROM per_market
)
SELECT pm.market_id,
       ROUND(pm.recent_incentive / NULLIF(pm.recent_all, 0), 4)                     AS incentive_share_recent,
       ROUND(pm.prior_incentive / NULLIF(pm.prior_all, 0), 4)                       AS incentive_share_prior,
       ROUND(pm.recent_organic)::int                                                AS recent_organic,
       ROUND(pm.prior_organic)::int                                                 AS prior_organic,
       ROUND(CASE WHEN pm.prior_organic >= 10
             THEN ((pm.recent_organic + 20 * g.organic_ratio)
                   / (pm.prior_organic + 20)) / g.organic_ratio END, 4) AS p1_organic,
       ROUND(g.organic_ratio, 4)                                                    AS g2_organic_ratio
FROM per_market pm CROSS JOIN g2_organic g
ORDER BY pm.market_id
