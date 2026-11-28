-- Signals:   L2_same_space_leader_share
-- Question:  Are young vendors led by people who already worked at a competitor in the same market?
-- Method:    Markets passing G1/G2 only. Young vendors (founded >= 2017, headcount 10-1000) of a market's active
--            products; current founder/C-level jobs at the vendor in Crunchbase JOBS; a hit = that person had a
--            past (not current) non-advisor job at a different vendor of the same market. Share of young vendors hit.
-- Assumes:   Vendor -> cb_uuid via COMPANY_FUNDING is right; Crunchbase JOBS covers executives of young startups
--            (26% of jobs lack a start date, so past jobs are taken as is_current = false, not by date).
-- Rejected:  Matching on person name across Harmonic/LinkedIn: no person table is available, uuid is exact.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
-- @include foundation/vendor_company.sql
,
gated_markets AS (
    SELECT mr.market_id
    FROM market_reviews mr
    JOIN leaves l ON l.market_id = mr.market_id AND l.excluded_reason IS NULL
    WHERE mr.window_name IS NOT NULL
    GROUP BY mr.market_id
    HAVING COUNT(DISTINCT mr.product_id) >= {{CONST.GATE_MIN_PRODUCTS}}
       AND SUM(mr.weight) >= {{CONST.GATE_MIN_REVIEWS_LAST24}}
),
market_vendors AS (
    SELECT DISTINCT mr.market_id, vc.harmonic_urn
    FROM market_reviews mr
    JOIN gated_markets gm ON gm.market_id = mr.market_id
    JOIN vendor_company vc ON vc.product_id = mr.product_id
    WHERE mr.window_name IS NOT NULL AND vc.harmonic_urn IS NOT NULL
),
vendor_uuid AS (
    SELECT mv.market_id, mv.harmonic_urn, cf.{{COMPANY_FUNDING.CB_UUID}} AS cb_uuid, cd.is_young
    FROM market_vendors mv
    JOIN {{COMPANY_FUNDING}} cf ON cf.{{COMPANY_FUNDING.URN}} = mv.harmonic_urn
    JOIN (SELECT {{COMPANY_DATA.URN}} AS urn,
                 ({{COMPANY_DATA.FOUNDED_YEAR}} >= {{CONST.YOUNG_FOUNDED_FROM_YEAR}}
                  AND {{COMPANY_DATA.HEADCOUNT}} BETWEEN {{CONST.YOUNG_HEADCOUNT_MIN}} AND {{CONST.YOUNG_HEADCOUNT_MAX}}) AS is_young
          FROM {{COMPANY_DATA}}
          WHERE {{COMPANY_DATA.URN}} IN (SELECT harmonic_urn FROM market_vendors)) cd ON cd.urn = mv.harmonic_urn
    WHERE cf.{{COMPANY_FUNDING.CB_UUID}} <> ''
),
current_leaders AS (
    SELECT DISTINCT j.{{CB_JOBS.ORG_UUID}} AS org_uuid, j.{{CB_JOBS.PERSON_UUID}} AS person_uuid
    FROM {{CB_JOBS}} j
    WHERE j.{{CB_JOBS.ORG_UUID}} IN (SELECT cb_uuid FROM vendor_uuid WHERE is_young)
      AND j.{{CB_JOBS.IS_CURRENT}}
      AND REGEXP_LIKE(LOWER(j.{{CB_JOBS.TITLE}}), '.*(founder|chief|\\bc[a-z]o\\b|president).*')
),
past_jobs AS (
    SELECT DISTINCT j.{{CB_JOBS.PERSON_UUID}} AS person_uuid, j.{{CB_JOBS.ORG_UUID}} AS org_uuid
    FROM {{CB_JOBS}} j
    WHERE j.{{CB_JOBS.PERSON_UUID}} IN (SELECT person_uuid FROM current_leaders)
      AND NOT j.{{CB_JOBS.IS_CURRENT}}
      AND NOT REGEXP_LIKE(LOWER(j.{{CB_JOBS.TITLE}}), '.*(advis|board|investor|mentor).*')
),
vendor_hits AS (
    SELECT DISTINCT yv.market_id, yv.harmonic_urn
    FROM vendor_uuid yv
    JOIN current_leaders cl ON cl.org_uuid = yv.cb_uuid
    JOIN past_jobs pj ON pj.person_uuid = cl.person_uuid AND pj.org_uuid <> yv.cb_uuid
    JOIN vendor_uuid rival ON rival.market_id = yv.market_id AND rival.cb_uuid = pj.org_uuid
    WHERE yv.is_young
),
market_young AS (
    SELECT market_id, COUNT(DISTINCT harmonic_urn) AS n_young FROM vendor_uuid WHERE is_young GROUP BY market_id
),
market_hits AS (
    SELECT market_id, COUNT(*) AS n_hit FROM vendor_hits GROUP BY market_id
)
SELECT gm.market_id, 'L2_same_space_leader_share' AS signal_id,
       IFF(COALESCE(my.n_young, 0) >= {{CONST.MIN_N}}, COALESCE(mh.n_hit, 0) / my.n_young, NULL) AS value,
       COALESCE(my.n_young, 0) AS n_basis,
       IFF(COALESCE(my.n_young, 0) >= {{CONST.MIN_N}}, COALESCE(mh.n_hit, 0) || ' of ' || my.n_young || ' young vendors',
           'n_basis ' || COALESCE(my.n_young, 0) || ' < min_n') AS note
FROM gated_markets gm
LEFT JOIN market_young my ON my.market_id = gm.market_id
LEFT JOIN market_hits mh ON mh.market_id = gm.market_id
ORDER BY gm.market_id
