-- Signals:   T3_young_churn
-- Question:  How fast do young vendors in the top 30 markets lose employees (Revelio, last 12 months)?
-- Method:    Young vendors (company_vendors.csv) of the top 30 scored markets -> Revelio RCID via
--            COMPANY_REF.URL = vendor domain (primary-domain row, then largest COUNT). Churn = CHURN_1Y on the
--            whole-company row (CATEGORY_TYPE 'full company'). Per market: median over mapped vendors; null if < MIN_N.
-- Assumes:   Vendor domain equals Revelio URL (bare host); CHURN_1Y is the share of employees who left in the 12
--            months to the 202609 snapshot; vendors with null CHURN_1Y are dropped from n_basis.
-- Rejected:  LINKEDIN_URL fallback: company_vendors has no LinkedIn URL, and name matching is not exact.
-- Input:     --param vendor_pairs="'<domain> <market_id>', ..." built by pipeline/run_all.py from the current
--            ranking, so the guard sees an explicit list and a new ranking needs no hand edit.
WITH vendor_domains AS (
  SELECT SPLIT_PART(f.value::string, ' ', 1)                AS domain,
         TRY_TO_NUMBER(SPLIT_PART(f.value::string, ' ', 2))  AS market_id
  FROM TABLE(FLATTEN(INPUT => ARRAY_CONSTRUCT({{PARAM.vendor_pairs}}))) f
),
mapped AS (
  SELECT {{RV_COMPANY_REF.URL}} AS domain,
         {{RV_COMPANY_REF.RCID}} AS rcid,
         ROW_NUMBER() OVER (PARTITION BY {{RV_COMPANY_REF.URL}}
                            ORDER BY {{RV_COMPANY_REF.IS_DOMAIN_PRIMARY}} DESC NULLS LAST,
                                     {{RV_COMPANY_REF.EMPLOYEE_COUNT}} DESC NULLS LAST,
                                     {{RV_COMPANY_REF.RCID}}) AS pick
  FROM {{RV_COMPANY_REF}}
  WHERE {{RV_COMPANY_REF.URL}} IN (SELECT domain FROM vendor_domains)
),
vendor_rcid AS (
  SELECT vd.market_id, vd.domain, m.rcid
  FROM vendor_domains vd
  LEFT JOIN mapped m ON m.domain = vd.domain AND m.pick = 1
),
churn AS (
  SELECT {{RV_GROWTH.RCID}} AS rcid, {{RV_GROWTH.CHURN}} AS churn_1y
  FROM {{RV_GROWTH}}
  WHERE {{RV_GROWTH.RCID}} IN (SELECT rcid FROM mapped WHERE pick = 1)
    AND {{RV_GROWTH.CATEGORY_TYPE}} = 'full company'
),
per_market AS (
  SELECT vr.market_id,
         COUNT(*) AS n_vendors,
         COUNT(vr.rcid) AS n_mapped,
         COUNT(c.churn_1y) AS n_churn,
         MEDIAN(c.churn_1y) AS median_churn
  FROM vendor_rcid vr
  LEFT JOIN churn c ON c.rcid = vr.rcid
  GROUP BY vr.market_id
)
SELECT market_id::varchar AS market_id,
       'T3_young_churn' AS signal_id,
       CASE WHEN n_churn >= {{CONST.MIN_N}} THEN median_churn END AS value,
       n_churn AS n_basis,
       n_mapped || ' of ' || n_vendors || ' young vendors mapped to a Revelio RCID, ' || n_churn
         || ' with CHURN_1Y' || CASE WHEN n_churn < {{CONST.MIN_N}} THEN '; n_basis < min_n' ELSE '' END AS note
FROM per_market
ORDER BY market_id
