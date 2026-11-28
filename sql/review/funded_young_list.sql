-- Signals:   none (face-validity review)
-- Question:  Which young vendors of the top-20 markets count as heavily funded (named examples)?
-- Method:    Same vendor set and young definition as sql/signals/company/signals.sql; adds total funding from
--            the funding table via the vendor URN set. Funded = stage series_c/d/e/late, private_equity, post_ipo
--            OR total funding >= 100M USD. "Excl" = young vendors not funded (E1 numerator and medians only).
-- Assumes:   Stage strings are lowercase in COMPANY_DATA.FUNDING_STAGE (company_vendors.csv shows upper case, so compared with LOWER).
-- Rejected:  Listing every young vendor: only funded ones are needed as examples.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
-- @include foundation/vendor_company.sql
,
market_vendors AS (
    SELECT DISTINCT mr.market_id, vc.vendor_id, vc.harmonic_urn
    FROM market_reviews mr
    JOIN vendor_company vc ON vc.product_id = mr.product_id
    WHERE mr.window_name IS NOT NULL AND vc.harmonic_urn IS NOT NULL
      AND mr.market_id IN (1009692,1009064,1010585,1012436,1080,1652,1012865,257,1005889,90,1082,411,1580,2873,1010786,1011644,1013461,2387,1014089,1797)
),
funding AS (
    SELECT cf.{{COMPANY_FUNDING.URN}} AS harmonic_urn, MAX(cf.{{COMPANY_FUNDING.TOTAL_FUNDING_USD}}) AS total_funding_usd
    FROM {{COMPANY_FUNDING}} cf
    JOIN (SELECT DISTINCT harmonic_urn FROM market_vendors) mv ON mv.harmonic_urn = cf.{{COMPANY_FUNDING.URN}}
    GROUP BY cf.{{COMPANY_FUNDING.URN}}
),
vendor_facts AS (
    SELECT cd.{{COMPANY_DATA.URN}} AS harmonic_urn,
        MAX(COALESCE(YEAR(cd.{{COMPANY_DATA.FOUNDED_DATE}}), cd.{{COMPANY_DATA.FOUNDED_YEAR}})) AS founded_year,
        MAX(cd.{{COMPANY_DATA.HEADCOUNT}}) AS headcount,
        MAX(cd.{{COMPANY_DATA.HEADCOUNT_GROWTH_365D}}) AS headcount_growth,
        MAX(cd.{{COMPANY_DATA.ENG_GROWTH_365D}}) AS eng_growth,
        MAX(LOWER(cd.{{COMPANY_DATA.STAGE}})) AS stage
    FROM {{COMPANY_DATA}} cd
    JOIN (SELECT DISTINCT harmonic_urn FROM market_vendors) mv ON mv.harmonic_urn = cd.{{COMPANY_DATA.URN}}
    GROUP BY cd.{{COMPANY_DATA.URN}}
),
flagged AS (
    SELECT mv.market_id, vf.harmonic_urn, vf.headcount_growth, vf.eng_growth, vf.stage, f.total_funding_usd,
        (vf.founded_year >= {{CONST.YOUNG_FOUNDED_FROM_YEAR}}
         AND vf.headcount BETWEEN {{CONST.YOUNG_HEADCOUNT_MIN}} AND {{CONST.YOUNG_HEADCOUNT_MAX}}) AS is_young,
        (vf.stage IN ('series_c','series_d','series_e','series_late','private_equity','post_ipo')
         OR COALESCE(f.total_funding_usd, 0) >= 100000000) AS is_funded
    FROM market_vendors mv
    JOIN vendor_facts vf ON vf.harmonic_urn = mv.harmonic_urn
    LEFT JOIN funding f ON f.harmonic_urn = mv.harmonic_urn
)
SELECT market_id, harmonic_urn, stage, total_funding_usd, headcount_growth
FROM flagged
WHERE is_young AND is_funded
ORDER BY market_id, total_funding_usd DESC NULLS LAST
