-- CTE fragment: vendor_company. No dependencies.
-- One row per G2 product: its vendor and the Harmonic company matched on the normalized
-- domain. G2 has no company id, so the domain is the only bridge (contracts/definitions.md).
-- Several companies can claim the same rank-1 domain; the QUALIFY keeps one per product so
-- a shared domain cannot double-count a vendor.
vendor_company AS (
    SELECT
        p.{{G2_PRODUCT.ID}}                                    AS product_id,
        p.{{G2_PRODUCT.VENDOR_ID}}                             AS vendor_id,
        v.{{G2_VENDOR.NAME}}                                   AS vendor_name,
        -- G2 stores missing text as '', not NULL, so NULLIF lets a blank vendor website fall
        -- back to the product domain (critic finding).
        REGEXP_REPLACE(
            LOWER(TRIM(COALESCE(NULLIF(TRIM(v.{{G2_VENDOR.COMPANY_WEBSITE}}), ''), p.{{G2_PRODUCT.DOMAIN}}))),
            '^([a-z]+://)?(www\\.)?([^/:?#]+).*$', '\\3'
        )                                                      AS domain,
        ci.{{COMPANY_IDENTIFIERS.URN}}                         AS harmonic_urn
    FROM {{G2_PRODUCT}} p
    LEFT JOIN {{G2_VENDOR}} v
        ON v.{{G2_VENDOR.ID}} = p.{{G2_PRODUCT.VENDOR_ID}}
    LEFT JOIN {{COMPANY_IDENTIFIERS}} ci
        ON ci.{{COMPANY_IDENTIFIERS.TYPE}} = 'domain'
       AND ci.{{COMPANY_IDENTIFIERS.RANK}} = 1
       AND REGEXP_REPLACE(LOWER(TRIM(ci.{{COMPANY_IDENTIFIERS.VALUE}})),
                          '^([a-z]+://)?(www\\.)?([^/:?#]+).*$', '\\3')
         = REGEXP_REPLACE(
               LOWER(TRIM(COALESCE(NULLIF(TRIM(v.{{G2_VENDOR.COMPANY_WEBSITE}}), ''), p.{{G2_PRODUCT.DOMAIN}}))),
               '^([a-z]+://)?(www\\.)?([^/:?#]+).*$', '\\3'
           )
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY p.{{G2_PRODUCT.ID}}
        ORDER BY ci.{{COMPANY_IDENTIFIERS.URN}}
    ) = 1
)
