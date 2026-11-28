-- Signals:   none (discovery check for the supervisor)
-- Question:  Which COMPANY_STATUS values do G2-matched companies carry, and how often?
-- Method:    Join COMPANY_DATA only from the G2 vendor URN set (vendor_company include),
--            count distinct matched companies per status. No unfiltered scan of COMPANY_DATA.
-- Assumes:   vendor_company yields one HARMONIC_URN per G2 product.
-- Rejected:  GROUP BY over all of COMPANY_DATA: a 65M-row scan the brief forbids.
WITH
-- begin include foundation/vendor_company.sql
-- CTE fragment: vendor_company. No dependencies.
-- One row per G2 product: its vendor and the Harmonic company matched on the normalized
-- domain. G2 has no company id, so the domain is the only bridge (contracts/definitions.md).
-- Several companies can claim the same rank-1 domain; the QUALIFY keeps one per product so
-- a shared domain cannot double-count a vendor.
vendor_company AS (
    SELECT
        p.ID                                    AS product_id,
        p.VENDOR_ID                             AS vendor_id,
        v.NAME                                   AS vendor_name,
        REGEXP_REPLACE(
            LOWER(TRIM(COALESCE(v.COMPANY_WEBSITE, p.DOMAIN))),
            '^([a-z]+://)?(www\\.)?([^/:?#]+).*$', '\\3'
        )                                                      AS domain,
        ci.HARMONIC_URN                         AS harmonic_urn
    FROM ARCHIVE_G2.STANDARD.PRODUCT p
    LEFT JOIN ARCHIVE_G2.STANDARD.VENDOR v
        ON v.ID = p.VENDOR_ID
    LEFT JOIN TELESCOPE_PROD.MARTS.COMPANY_IDENTIFIERS ci
        ON ci.IDENTIFIER_TYPE = 'domain'
       AND ci.VALUE_RANK = 1
       AND REGEXP_REPLACE(LOWER(TRIM(ci.IDENTIFIER_VALUE)),
                          '^([a-z]+://)?(www\\.)?([^/:?#]+).*$', '\\3')
         = REGEXP_REPLACE(
               LOWER(TRIM(COALESCE(v.COMPANY_WEBSITE, p.DOMAIN))),
               '^([a-z]+://)?(www\\.)?([^/:?#]+).*$', '\\3'
           )
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY p.ID
        ORDER BY ci.HARMONIC_URN
    ) = 1
)
-- end include foundation/vendor_company.sql
,
matched AS (
    SELECT DISTINCT harmonic_urn FROM vendor_company WHERE harmonic_urn IS NOT NULL
)
SELECT
    cd.COMPANY_STATUS                                  AS company_status,
    COUNT(*)                                                    AS n_companies
FROM matched m
JOIN TELESCOPE_PROD.MARTS.COMPANY_DATA cd
    ON cd.HARMONIC_URN = m.harmonic_urn
GROUP BY 1
ORDER BY 2 DESC
