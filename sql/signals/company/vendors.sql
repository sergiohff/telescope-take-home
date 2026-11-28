-- Signals:   (vendor detail for the report, not a signal file)
-- Question:  Which young vendors does each market contain, ranked by hiring momentum?
-- Method:    Same vendor set and young definition as signals.sql; young vendors per market ranked by
--            headcount added in 365 days (headcount x growth fraction), top 20 kept. Stage and last funding date
--            (LAST_ROUND_AT) come from COMPANY_DATA.
-- Assumes:   FUNDING_STAGE and LAST_ROUND_AT are populated on COMPANY_DATA (null shown as empty).
-- Rejected:  Ranking by growth fraction: a 10-person company doubling outranks a 300-person one adding 100.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
-- @include foundation/vendor_company.sql
,
market_vendors AS (
    SELECT DISTINCT mr.market_id, vc.vendor_id, vc.vendor_name, vc.domain, vc.harmonic_urn
    FROM market_reviews mr
    JOIN vendor_company vc ON vc.product_id = mr.product_id
    WHERE mr.window_name IS NOT NULL
      AND vc.harmonic_urn IS NOT NULL
),
vendor_facts AS (
    SELECT
        cd.{{COMPANY_DATA.URN}}                                   AS harmonic_urn,
        MAX(COALESCE(YEAR(cd.{{COMPANY_DATA.FOUNDED_DATE}}), cd.{{COMPANY_DATA.FOUNDED_YEAR}})) AS founded_year,
        MAX(cd.{{COMPANY_DATA.HEADCOUNT}})                        AS headcount,
        MAX(cd.{{COMPANY_DATA.HEADCOUNT_GROWTH_365D}})            AS headcount_growth,
        MAX(cd.{{COMPANY_DATA.STAGE}})                            AS funding_stage,
        MAX(cd.{{COMPANY_DATA.STATUS}})                           AS company_status,
        MAX(cd.{{COMPANY_DATA.LAST_ROUND_AT}})                    AS last_funding_date
    FROM {{COMPANY_DATA}} cd
    JOIN (SELECT DISTINCT harmonic_urn FROM market_vendors) mv
        ON mv.harmonic_urn = cd.{{COMPANY_DATA.URN}}
    GROUP BY cd.{{COMPANY_DATA.URN}}
)
SELECT
    mv.market_id, mv.vendor_name, mv.domain, mv.harmonic_urn,
    vf.founded_year, vf.headcount, vf.headcount_growth AS headcount_growth_365d,
    ROUND(vf.headcount - vf.headcount / NULLIF(1 + vf.headcount_growth, 0)) AS headcount_added_365d,
    vf.funding_stage AS stage, vf.company_status, vf.last_funding_date
FROM market_vendors mv
JOIN vendor_facts vf ON vf.harmonic_urn = mv.harmonic_urn
WHERE vf.founded_year >= {{CONST.YOUNG_FOUNDED_FROM_YEAR}}
  AND vf.headcount BETWEEN {{CONST.YOUNG_HEADCOUNT_MIN}} AND {{CONST.YOUNG_HEADCOUNT_MAX}}
QUALIFY ROW_NUMBER() OVER (PARTITION BY mv.market_id
        ORDER BY headcount_added_365d DESC NULLS LAST, mv.vendor_id) <= 20
ORDER BY mv.market_id, headcount_added_365d DESC NULLS LAST
