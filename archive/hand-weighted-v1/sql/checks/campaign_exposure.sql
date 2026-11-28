-- Signals:   none (robustness check cited in the README; not scored)
-- Question:  How much of a market's review growth comes from G2's own incentive campaigns?
-- Method:    Same attributed, non-seller reviews as P1 (foundation market_reviews, 1/k weights).
--            incentive = G2 gift-card invites, in-app/partner integrations, G2 Gives campaigns.
--            p1_organic = P1 recomputed on organic reviews only ("written entirely without invitation"),
--            relative to G2-wide organic growth, with the same prior minimum and pseudo-count as P1.
-- Assumes:   REVIEW_SOURCE strings as listed in output/discovery/review_source_by_window.csv.
-- Rejected:  Dropping incentive reviews from P1 outright: they are real buyers, and the
--            G2-wide ratio already divides out a uniform campaign effect; we disclose per market.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
tagged AS (
    SELECT market_id, window_name, weight,
           CASE
               WHEN review_source LIKE '%written entirely without invitation%' THEN 'organic'
               WHEN review_source LIKE '%gift card%' OR review_source LIKE '%in-app%'
                 OR review_source LIKE '%g2 gives%' THEN 'incentive'
               ELSE 'other'
           END AS source_group
    FROM market_reviews
    WHERE window_name IS NOT NULL
),
per_market AS (
    SELECT market_id,
           SUM(IFF(window_name = 'recent', weight, 0))                              AS recent_all,
           SUM(IFF(window_name = 'recent' AND source_group = 'incentive', weight, 0)) AS recent_incentive,
           SUM(IFF(window_name = 'prior' AND source_group = 'incentive', weight, 0))  AS prior_incentive,
           SUM(IFF(window_name = 'prior', weight, 0))                               AS prior_all,
           SUM(IFF(window_name = 'recent' AND source_group = 'organic', weight, 0))  AS recent_organic,
           SUM(IFF(window_name = 'prior' AND source_group = 'organic', weight, 0))   AS prior_organic
    FROM tagged
    GROUP BY market_id
),
g2_organic AS (
    SELECT SUM(recent_organic) / NULLIF(SUM(prior_organic), 0) AS organic_ratio FROM per_market
)
SELECT pm.market_id,
       ROUND(pm.recent_incentive / NULLIF(pm.recent_all, 0), 4)                     AS incentive_share_recent,
       ROUND(pm.prior_incentive / NULLIF(pm.prior_all, 0), 4)                       AS incentive_share_prior,
       ROUND(pm.recent_organic)::int                                                AS recent_organic,
       ROUND(pm.prior_organic)::int                                                 AS prior_organic,
       ROUND(CASE WHEN pm.prior_organic >= {{CONST.GROWTH_MIN_PRIOR}}
             THEN ((pm.recent_organic + {{CONST.GROWTH_PSEUDO_COUNT}} * g.organic_ratio)
                   / (pm.prior_organic + {{CONST.GROWTH_PSEUDO_COUNT}})) / g.organic_ratio END, 4) AS p1_organic,
       ROUND(g.organic_ratio, 4)                                                    AS g2_organic_ratio
FROM per_market pm CROSS JOIN g2_organic g
ORDER BY pm.market_id
