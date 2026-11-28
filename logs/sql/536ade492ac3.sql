-- Signals:   W_leader_rating_decay, W_leader_direction_no
-- Question:  Are the incumbents (top 3 vendors) losing their buyers' goodwill?
-- Method:    Incumbents = top 3 vendors by weighted last24 non-seller reviews. Decay = weighted mean stars prior minus recent.
--            Direction_no = weighted share of recent incumbent reviews answering "No" among those with a non-empty answer
--            (Yes / No / I don't know). Both null when incumbent weighted reviews < CONST.MIN_N in either window.
-- Assumes:   RIGHT_DIRECTION '' means not asked, so it is excluded from the denominator (1,000,440 empty of 3.9M).
-- Rejected:  Denominator of all recent reviews: it would reward markets where the question is simply asked less often.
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
       CASE WHEN LEAST(n_recent, n_prior) >= 5 THEN stars_prior - stars_recent END AS value,
       ROUND(n_recent + n_prior)::int AS n_basis,
       CASE WHEN LEAST(n_recent, n_prior) < 5 THEN 'incumbent reviews < min_n in a window' END AS note
FROM per_market
UNION ALL
SELECT market_id, 'W_leader_direction_no',
       CASE WHEN LEAST(n_recent, n_prior) >= 5 THEN dir_no / NULLIF(dir_answered, 0) END,
       ROUND(n_recent)::int,
       CASE WHEN LEAST(n_recent, n_prior) < 5 THEN 'incumbent reviews < min_n in a window'
            WHEN dir_answered = 0 THEN 'no direction answers' END
FROM per_market
