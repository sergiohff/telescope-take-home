-- Signals:   none (discovery check for the supervisor)
-- Question:  Which COMPANY_STATUS values do G2-matched companies carry, and how often?
-- Method:    Join COMPANY_DATA only from the G2 vendor URN set (vendor_company include),
--            count distinct matched companies per status. No unfiltered scan of COMPANY_DATA.
-- Assumes:   vendor_company yields one HARMONIC_URN per G2 product.
-- Rejected:  GROUP BY over all of COMPANY_DATA: a 65M-row scan the brief forbids.
WITH
-- @include foundation/vendor_company.sql
,
matched AS (
    SELECT DISTINCT harmonic_urn FROM vendor_company WHERE harmonic_urn IS NOT NULL
)
SELECT
    cd.{{COMPANY_DATA.STATUS}}                                  AS company_status,
    COUNT(*)                                                    AS n_companies
FROM matched m
JOIN {{COMPANY_DATA}} cd
    ON cd.{{COMPANY_DATA.URN}} = m.harmonic_urn
GROUP BY 1
ORDER BY 2 DESC
