-- Signals:   none (face-validity review)
-- Question:  How many attributed reviews per top-20 market are seller-invited (excluded by the pipeline), last24?
-- Method:    Copy of foundation market_reviews attribution (1/k weights, last24) WITHOUT the seller filter;
--            seller-invited = same rule as the pipeline. One aggregated row per market.
-- Assumes:   Top-20 market ids from output/scored_markets.csv (rank 1-20, run of 14:53).
-- Rejected:  Including the include file: it already drops seller reviews, so the excluded count is unreachable that way.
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
product_leaves AS (
    SELECT cp.PRODUCT_ID AS product_id, cp.CATEGORY_ID AS market_id,
           COUNT(*) OVER (PARTITION BY cp.PRODUCT_ID) AS leaf_count
    FROM ARCHIVE_G2.STANDARD.CATEGORY_PRODUCT cp
    JOIN leaves l ON l.market_id = cp.CATEGORY_ID
    WHERE l.market_id IN (1009692,1009064,1010585,1012436,1080,1652,1012865,257,1005889,90,1082,411,1580,2873,1010786,1011644,1013461,2387,1014089,1797)
)
SELECT pl.market_id,
       SUM(1.0 / pl.leaf_count) AS all_reviews_last24,
       SUM(IFF(COALESCE(LOWER(r.REVIEW_SOURCE), '') LIKE 'invitation from a seller%'
            OR COALESCE(LOWER(r.REVIEW_SOURCE), '') LIKE '%on behalf of seller%', 1.0 / pl.leaf_count, 0)) AS seller_reviews_last24
FROM ARCHIVE_G2.STANDARD.REVIEW_V5 r
JOIN product_leaves pl ON pl.product_id = r.PRODUCT_ID
WHERE r.SUBMITTED_AT::date BETWEEN '2024-10-01'::date AND '2026-09-30'::date
GROUP BY pl.market_id
ORDER BY pl.market_id
