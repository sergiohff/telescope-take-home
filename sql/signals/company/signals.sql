-- Signals:   P3_vendor_traffic_growth, E1_young_vendor_share, T1_young_headcount_growth,
--            T2_young_eng_growth, L1_prior_exit_share, G3_b2b_vendor_share, G4_software_vendor_share
-- Question:  How young, fast-growing, B2B and software-heavy is the vendor set of each market?
-- Method:    Vendors = products with a review in last24 (same set as foundation coverage), matched to
--            Harmonic by domain, one row per distinct vendor URN. Young = founded >= 2017 (YEAR of
--            FOUNDED_DATE, else FOUNDED_YEAR) and headcount 10-1000. Medians are over young vendors
--            with a non-null growth value; growth stays a fraction. Null when basis < MIN_N.
-- Assumes:   Growth columns are fractions (0.125 = +12.5%); a vendor in k leaves counts fully in each.
-- Rejected:  Averaging growth: web-traffic growth has outliers up to +1070% (10.7), so the median is used.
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
    WHERE mr.window_name IS NOT NULL
      AND vc.harmonic_urn IS NOT NULL
),
vendor_facts AS (
    SELECT
        cd.{{COMPANY_DATA.URN}}                                   AS harmonic_urn,
        MAX(COALESCE(YEAR(cd.{{COMPANY_DATA.FOUNDED_DATE}}), cd.{{COMPANY_DATA.FOUNDED_YEAR}})) AS founded_year,
        MAX(cd.{{COMPANY_DATA.HEADCOUNT}})                        AS headcount,
        MAX(cd.{{COMPANY_DATA.HEADCOUNT_GROWTH_365D}})            AS headcount_growth,
        MAX(cd.{{COMPANY_DATA.ENG_GROWTH_365D}})                  AS eng_growth,
        MAX(cd.{{COMPANY_DATA.TRAFFIC_GROWTH_365D}})              AS traffic_growth,
        MAX(CASE WHEN cd.{{COMPANY_DATA.CUSTOMER_TYPE}} = 'B2B' THEN 1 ELSE 0 END) AS is_b2b,
        MAX(CASE WHEN cd.{{COMPANY_DATA.IS_SOFTWARE}} THEN 1 ELSE 0 END)           AS is_software,
        MAX(LOWER(cd.{{COMPANY_DATA.STAGE}}))                     AS stage
    FROM {{COMPANY_DATA}} cd
    JOIN (SELECT DISTINCT harmonic_urn FROM market_vendors) mv
        ON mv.harmonic_urn = cd.{{COMPANY_DATA.URN}}
    GROUP BY cd.{{COMPANY_DATA.URN}}
),
vendor_raised AS (
    SELECT cf.{{COMPANY_FUNDING.URN}} AS harmonic_urn, MAX(cf.{{COMPANY_FUNDING.TOTAL_FUNDING_USD}}) AS raised_usd
    FROM {{COMPANY_FUNDING}} cf
    WHERE cf.{{COMPANY_FUNDING.URN}} IN (SELECT harmonic_urn FROM market_vendors)
    GROUP BY 1
),
young_flagged AS (
    SELECT mv.market_id, vf.*,
        (vf.founded_year >= {{CONST.YOUNG_FOUNDED_FROM_YEAR}}
         AND vf.headcount BETWEEN {{CONST.YOUNG_HEADCOUNT_MIN}} AND {{CONST.YOUNG_HEADCOUNT_MAX}}) AS is_young,
        -- Funded-scale-up cap (config.YOUNG_FUNDED_CAP_ON), E1 only: Legora (Series E, $1.4B) is
        -- young but not an early-stage entrant. T1/T2/P3 keep every young vendor, because scale-up
        -- hiring is the "category supports scaling businesses" evidence, and capping them thinned
        -- bases below MIN_N (a null then raised totals through renormalisation).
        ({{CONST.YOUNG_FUNDED_CAP_ON}} = 1
         AND (COALESCE(vf.stage, '') IN ('series_c', 'series_d', 'series_e', 'series_late',
                                         'private_equity', 'post_ipo')
              OR COALESCE(vr.raised_usd, 0) >= {{CONST.YOUNG_MAX_FUNDING_USD}}))         AS is_funded_scaleup
    FROM market_vendors mv
    JOIN vendor_facts vf ON vf.harmonic_urn = mv.harmonic_urn
    LEFT JOIN vendor_raised vr ON vr.harmonic_urn = mv.harmonic_urn
),
market_stats AS (
    SELECT
        market_id,
        COUNT(*)                                                  AS n_matched,
        SUM(is_b2b)                                               AS n_b2b,
        SUM(is_software)                                          AS n_software,
        COUNT_IF(founded_year IS NULL)                            AS n_no_founded,
        COUNT_IF(is_young)                                        AS n_young,
        COUNT_IF(is_young AND NOT is_funded_scaleup)              AS n_early_stage,
        MEDIAN(IFF(is_young, headcount_growth, NULL))             AS med_headcount_growth,
        COUNT_IF(is_young AND headcount_growth IS NOT NULL)       AS n_headcount,
        MEDIAN(IFF(is_young, eng_growth, NULL))                   AS med_eng_growth,
        COUNT_IF(is_young AND eng_growth IS NOT NULL)             AS n_eng,
        MEDIAN(IFF(is_young, traffic_growth, NULL))               AS med_traffic_growth,
        COUNT_IF(is_young AND traffic_growth IS NOT NULL)         AS n_traffic
    FROM young_flagged
    GROUP BY market_id
),
long_rows AS (
    SELECT l.market_id, s.signal_id,
        CASE s.signal_id
            WHEN 'E1_young_vendor_share'       THEN ms.n_early_stage / NULLIF(ms.n_matched, 0)
            WHEN 'G3_b2b_vendor_share'         THEN ms.n_b2b / NULLIF(ms.n_matched, 0)
            WHEN 'G4_software_vendor_share'    THEN ms.n_software / NULLIF(ms.n_matched, 0)
            WHEN 'P3_vendor_traffic_growth'    THEN IFF(ms.n_traffic >= {{CONST.MIN_N}}, ms.med_traffic_growth, NULL)
            WHEN 'T1_young_headcount_growth'   THEN IFF(ms.n_headcount >= {{CONST.MIN_N}}, ms.med_headcount_growth, NULL)
            WHEN 'T2_young_eng_growth'         THEN IFF(ms.n_eng >= {{CONST.MIN_N}}, ms.med_eng_growth, NULL)
        END AS value,
        CASE s.signal_id
            WHEN 'P3_vendor_traffic_growth'    THEN ms.n_traffic
            WHEN 'T1_young_headcount_growth'   THEN ms.n_headcount
            WHEN 'T2_young_eng_growth'         THEN ms.n_eng
            WHEN 'L1_prior_exit_share'         THEN ms.n_young
            ELSE ms.n_matched
        END AS n_basis,
        CASE
            WHEN s.signal_id = 'L1_prior_exit_share' THEN 'no source column in COMPANY_DATA'
            WHEN ms.n_matched IS NULL THEN 'no matched vendors'
            WHEN s.signal_id = 'P3_vendor_traffic_growth' AND ms.n_traffic < {{CONST.MIN_N}} THEN 'n_basis < min_n'
            WHEN s.signal_id = 'T1_young_headcount_growth' AND ms.n_headcount < {{CONST.MIN_N}} THEN 'n_basis < min_n'
            WHEN s.signal_id = 'T2_young_eng_growth' AND ms.n_eng < {{CONST.MIN_N}} THEN 'n_basis < min_n'
            WHEN s.signal_id = 'E1_young_vendor_share' AND ms.n_no_founded > 0
                 THEN ms.n_no_founded || ' of ' || ms.n_matched || ' matched vendors lack founded year'
            ELSE ''
        END AS note
    FROM leaves l
    CROSS JOIN (SELECT column1 AS signal_id FROM VALUES
        ('E1_young_vendor_share'), ('G3_b2b_vendor_share'), ('G4_software_vendor_share'),
        ('P3_vendor_traffic_growth'), ('T1_young_headcount_growth'), ('T2_young_eng_growth'),
        ('L1_prior_exit_share')) s
    LEFT JOIN market_stats ms ON ms.market_id = l.market_id
    WHERE l.excluded_reason IS NULL
)
SELECT market_id, signal_id, value, COALESCE(n_basis, 0) AS n_basis, note
FROM long_rows
ORDER BY market_id, signal_id
