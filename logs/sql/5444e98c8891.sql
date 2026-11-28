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
vend AS (
  SELECT DISTINCT vc.vendor_id, LOWER(TRIM(vc.vendor_name)) AS nm, vc.harmonic_urn
  FROM vendor_company vc WHERE vc.vendor_name IS NOT NULL
),
vf AS (
  SELECT v.*, (cf.EXIT_TYPE IN ('acquired','ipo')
        AND cf.EXITED_AT BETWEEN '2016-10-01'::date AND '2026-09-30'::date) AS mart_exit
  FROM vend v LEFT JOIN TELESCOPE_PROD.MARTS.COMPANY_FUNDING cf ON cf.HARMONIC_URN = v.harmonic_urn
),
orgs AS (
  SELECT o.UUID AS org_uuid, LOWER(TRIM(o."identifier":value::string)) AS nm
  FROM CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.ORGANIZATIONS o
  WHERE LOWER(TRIM(o."identifier":value::string)) IN (SELECT nm FROM vend)
),
acq AS (
  SELECT DISTINCT "acquiree_identifier":uuid::string AS org_uuid
  FROM CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.ACQUISITIONS WHERE "announced_on":value::date BETWEEN '2016-10-01'::date AND '2026-09-30'::date
)
SELECT COUNT(DISTINCT vf.vendor_id) AS vendors,
       COUNT(DISTINCT IFF(vf.harmonic_urn IS NULL, vf.vendor_id, NULL)) AS unmatched_vendors,
       COUNT(DISTINCT IFF(a.org_uuid IS NOT NULL, vf.vendor_id, NULL)) AS name_hits_acquired,
       COUNT(DISTINCT IFF(a.org_uuid IS NOT NULL AND NOT COALESCE(vf.mart_exit,FALSE), vf.vendor_id, NULL)) AS acquired_not_flagged,
       COUNT(DISTINCT IFF(a.org_uuid IS NOT NULL AND vf.harmonic_urn IS NULL, vf.vendor_id, NULL)) AS acquired_unmatched
FROM vf JOIN orgs o ON o.nm = vf.nm LEFT JOIN acq a ON a.org_uuid = o.org_uuid
