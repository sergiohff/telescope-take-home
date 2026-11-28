-- Signals:   W_leader_net_switch_out, A_greenfield_switch_share
-- Question:  Are incumbents bleeding buyers to other products, and are switchers coming from spreadsheets rather than products?
-- Method:    Last24, non-seller reviews, 1/k weights. Incumbents = top 3 vendors by last24 reviews. Switch-out = reviews anywhere
--            whose SWITCH_FROM_PRODUCT_ID is an incumbent product (credited to that product's market, 1/k). Switch-in = incumbent
--            reviews with switched = 'Yes'. Net = (out - in) / incumbent reviews; null if incumbent reviews < CONST.MIN_N.
--            Greenfield share = switch reviews (switched = 'Yes', previous solution non-empty) naming a greenfield term.
-- Assumes:   SWITCH_FROM_PRODUCT_ID (351,684 rows) is a reliable id; switches between two products of one vendor are not removed.
-- Rejected:  Matching PREVIOUS_SOLUTION names to PRODUCT.NAME: ambiguous (duplicate names), the id column covers it exactly.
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
vendor_reviews AS (
    SELECT mr.*, p.VENDOR_ID AS vendor_id
    FROM market_reviews mr
    JOIN ARCHIVE_G2.STANDARD.PRODUCT p ON p.ID = mr.product_id
    WHERE mr.window_name IS NOT NULL
),
vendor_rank AS (
    SELECT market_id, vendor_id,
           ROW_NUMBER() OVER (PARTITION BY market_id ORDER BY SUM(weight) DESC) AS vendor_rank
    FROM vendor_reviews
    GROUP BY market_id, vendor_id
),
incumbent_totals AS (
    SELECT vr.market_id,
           SUM(vr.weight)                                                   AS incumbent_reviews,
           SUM(CASE WHEN vr.switched = 'Yes' THEN vr.weight ELSE 0 END)     AS switch_ins
    FROM vendor_reviews vr
    JOIN vendor_rank r ON r.market_id = vr.market_id AND r.vendor_id = vr.vendor_id AND r.vendor_rank <= 3
    GROUP BY vr.market_id
),
incumbent_products AS (
    SELECT pl.product_id, pl.market_id, 1.0 / pl.leaf_count AS weight
    FROM product_leaves pl
    JOIN ARCHIVE_G2.STANDARD.PRODUCT p ON p.ID = pl.product_id
    JOIN vendor_rank r ON r.market_id = pl.market_id AND r.vendor_id = p.VENDOR_ID AND r.vendor_rank <= 3
),
switch_outs AS (
    SELECT ip.market_id, SUM(ip.weight) AS switch_outs
    FROM ARCHIVE_G2.STANDARD.REVIEW_V5 r
    JOIN incumbent_products ip ON ip.product_id = TRY_TO_NUMBER(r.SWITCH_FROM_PRODUCT_ID)
    WHERE r.SUBMITTED_AT::date BETWEEN '2024-10-01'::date AND '2026-09-30'::date
      -- Same vendor-solicited rule as foundation/market_reviews.sql.
      AND NOT (COALESCE(LOWER(r.REVIEW_SOURCE), '') LIKE 'invitation from a seller%'
            OR COALESCE(LOWER(r.REVIEW_SOURCE), '') LIKE '%on behalf of seller%')
    GROUP BY ip.market_id
),
greenfield AS (
    SELECT
        market_id,
        SUM(weight)                                                         AS switch_reviews,
        SUM(CASE WHEN RLIKE(prev, '.*\\b(spreadsheets?|excel|google sheets|in-house|in house|inhouse|homegrown|home grown|manual|paper|none|nothing|email)\\b.*') THEN weight ELSE 0 END)      AS greenfield_reviews
    FROM (
        SELECT market_id, weight, LOWER(REGEXP_REPLACE(previous_solution, '[^a-zA-Z0-9 -]', '')) AS prev
        FROM market_reviews
        WHERE window_name IS NOT NULL AND switched = 'Yes' AND NULLIF(previous_solution, '') IS NOT NULL
    )
    GROUP BY market_id
)
SELECT t.market_id, 'W_leader_net_switch_out' AS signal_id,
       CASE WHEN t.incumbent_reviews >= 5
            THEN (COALESCE(o.switch_outs, 0) - t.switch_ins) / t.incumbent_reviews END AS value,
       ROUND(t.incumbent_reviews)::int AS n_basis,
       CASE WHEN t.incumbent_reviews < 5 THEN 'incumbent reviews < min_n' END AS note
FROM incumbent_totals t
LEFT JOIN switch_outs o ON o.market_id = t.market_id
UNION ALL
SELECT market_id, 'A_greenfield_switch_share',
       CASE WHEN switch_reviews >= 5 THEN greenfield_reviews / switch_reviews END,
       ROUND(switch_reviews)::int,
       CASE WHEN switch_reviews < 5 THEN 'switch reviews < min_n' END
FROM greenfield
