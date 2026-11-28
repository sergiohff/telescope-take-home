-- CTE fragment: leaves. Include after WITH. No dependencies.
-- A market is a G2 category with products and no child categories (contracts/definitions.md).
leaves AS (
    SELECT
        c.{{G2_CATEGORY.ID}}                                   AS market_id,
        c.{{G2_CATEGORY.NAME}}                                 AS market_name,
        c.{{G2_CATEGORY.PARENT_ID}}                            AS parent_id,
        p.{{G2_CATEGORY.NAME}}                                 AS parent_name,
        root.{{G2_CATEGORY.NAME}}                              AS top_level_name,
        -- PARENTRY is a dot-separated id path, root first, ending in the category's own id
        -- (e.g. 83.84.21.610), so "under Services" means any ancestor id names Services.
        CASE
            WHEN c.{{G2_CATEGORY.NAME}} ILIKE 'Other %' THEN 'other'
            WHEN svc.category_id IS NOT NULL THEN 'services'
        END                                                    AS excluded_reason
    FROM {{G2_CATEGORY}} c
    LEFT JOIN {{G2_CATEGORY}} p
        ON p.{{G2_CATEGORY.ID}} = c.{{G2_CATEGORY.PARENT_ID}}
    LEFT JOIN {{G2_CATEGORY}} root
        ON root.{{G2_CATEGORY.ID}} = TRY_TO_NUMBER(SPLIT_PART(c.{{G2_CATEGORY.PARENTRY}}, '.', 1))
    -- Snowflake rejects a correlated EXISTS inside CASE, so ancestry is a derived table.
    LEFT JOIN (
        SELECT DISTINCT c2.{{G2_CATEGORY.ID}} AS category_id
        FROM {{G2_CATEGORY}} c2
        JOIN {{G2_CATEGORY}} anc
            ON anc.{{G2_CATEGORY.NAME}} ILIKE '%Services%'
           AND POSITION('.' || anc.{{G2_CATEGORY.ID}} || '.' IN '.' || c2.{{G2_CATEGORY.PARENTRY}} || '.') > 0
    ) svc
        ON svc.category_id = c.{{G2_CATEGORY.ID}}
    WHERE NOT EXISTS (
            SELECT 1 FROM {{G2_CATEGORY}} child
            WHERE child.{{G2_CATEGORY.PARENT_ID}} = c.{{G2_CATEGORY.ID}}
        )
      AND EXISTS (
            SELECT 1 FROM {{G2_CATEGORY_PRODUCT}} cp
            WHERE cp.{{G2_CATEGORY_PRODUCT.CATEGORY_ID}} = c.{{G2_CATEGORY.ID}}
        )
)
