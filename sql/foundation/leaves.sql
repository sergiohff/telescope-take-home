-- CTE fragment: leaves. Include after WITH. No dependencies.
-- A market is a G2 category with products and no child categories (contracts/definitions.md).
leaves AS (
    SELECT
        c.{{G2_CATEGORY.ID}}                                   AS market_id,
        c.{{G2_CATEGORY.NAME}}                                 AS market_name,
        c.{{G2_CATEGORY.PARENT_ID}}                            AS parent_id,
        p.{{G2_CATEGORY.NAME}}                                 AS parent_name,
        SPLIT_PART(c.{{G2_CATEGORY.PARENTRY}}, ' > ', 1)       AS top_level_name,
        CASE
            WHEN c.{{G2_CATEGORY.NAME}} ILIKE 'Other %' THEN 'other'
            WHEN c.{{G2_CATEGORY.PARENTRY}} ILIKE '%Services%' THEN 'services'
        END                                                    AS excluded_reason
    FROM {{G2_CATEGORY}} c
    LEFT JOIN {{G2_CATEGORY}} p
        ON p.{{G2_CATEGORY.ID}} = c.{{G2_CATEGORY.PARENT_ID}}
    WHERE NOT EXISTS (
            SELECT 1 FROM {{G2_CATEGORY}} child
            WHERE child.{{G2_CATEGORY.PARENT_ID}} = c.{{G2_CATEGORY.ID}}
        )
      AND EXISTS (
            SELECT 1 FROM {{G2_CATEGORY_PRODUCT}} cp
            WHERE cp.{{G2_CATEGORY_PRODUCT.CATEGORY_ID}} = c.{{G2_CATEGORY.ID}}
        )
)
