-- Signals:   E3_early_rounds_per_product
-- Question:  How much early-stage money is flowing into this market's vendors right now?
-- Method:    Active products = products with >= 1 non-seller review in last24 (foundation attribution). For each
--            market, the distinct vendors of those products (matched to Crunchbase via cb_uuid) and their
--            pre_seed/seed/angel/series_a/series_b rounds announced in last24, divided by active products.
-- Assumes:   Rounds are attributed to every market a vendor sits in (no 1/k split); unmatched vendors have no
--            rounds, so low-coverage markets are biased down (coverage is in markets.csv).
-- Rejected:  Dollar amount raised per product: raised_usd is null on 30% of rounds, the round count is not.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
-- @include foundation/vendor_company.sql
,
active_products AS (
    SELECT DISTINCT market_id, product_id
    FROM market_reviews
    WHERE window_name IS NOT NULL
),
market_vendors AS (
    SELECT DISTINCT ap.market_id, vc.harmonic_urn
    FROM active_products ap
    JOIN vendor_company vc ON vc.product_id = ap.product_id
    WHERE vc.harmonic_urn IS NOT NULL
),
vendor_rounds AS (
    SELECT mv.market_id, mv.harmonic_urn, COUNT(DISTINCT f.round_key) AS n_rounds
    FROM market_vendors mv
    JOIN (SELECT harmonic_urn, cb_uuid FROM (
              SELECT cf.{{COMPANY_FUNDING.URN}} AS harmonic_urn, cf.{{COMPANY_FUNDING.CB_UUID}} AS cb_uuid
              FROM {{COMPANY_FUNDING}} cf
              WHERE cf.{{COMPANY_FUNDING.URN}} IN (SELECT harmonic_urn FROM market_vendors)
                AND cf.{{COMPANY_FUNDING.CB_UUID}} <> ''
          )) m ON m.harmonic_urn = mv.harmonic_urn
    JOIN (SELECT r.{{CB_FUNDING_ROUNDS.ORG_UUID}} AS org_uuid,
                 r.{{CB_FUNDING_ROUNDS.ORG_UUID}} || r.{{CB_FUNDING_ROUNDS.INVESTMENT_TYPE}}
                     || r.{{CB_FUNDING_ROUNDS.ANNOUNCED_ON}}::string AS round_key
          FROM {{CB_FUNDING_ROUNDS}} r
          WHERE r.{{CB_FUNDING_ROUNDS.INVESTMENT_TYPE}} IN ('pre_seed', 'seed', 'angel', 'series_a', 'series_b')
            AND r.{{CB_FUNDING_ROUNDS.ANNOUNCED_ON}} BETWEEN {{WINDOW.PRIOR_START}} AND {{WINDOW.RECENT_END}}) f
        ON f.org_uuid = m.cb_uuid
    GROUP BY mv.market_id, mv.harmonic_urn
),
market_rounds AS (
    SELECT market_id, SUM(n_rounds) AS n_rounds, COUNT(*) AS n_funded_vendors
    FROM vendor_rounds
    GROUP BY market_id
),
market_products AS (
    SELECT market_id, COUNT(*) AS n_products FROM active_products GROUP BY market_id
)
SELECT l.market_id, 'E3_early_rounds_per_product' AS signal_id,
       IFF(mp.n_products >= {{CONST.MIN_N}}, COALESCE(mr.n_rounds, 0) / mp.n_products, NULL) AS value,
       COALESCE(mp.n_products, 0) AS n_basis,
       IFF(mp.n_products >= {{CONST.MIN_N}},
           COALESCE(mr.n_rounds, 0) || ' rounds, ' || COALESCE(mr.n_funded_vendors, 0) || ' funded vendors',
           'n_basis ' || COALESCE(mp.n_products, 0) || ' < min_n') AS note
FROM leaves l
LEFT JOIN market_products mp ON mp.market_id = l.market_id
LEFT JOIN market_rounds mr ON mr.market_id = l.market_id
WHERE l.excluded_reason IS NULL
ORDER BY l.market_id
