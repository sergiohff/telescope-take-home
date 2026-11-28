# Wave 3: Revelio pass (2:15-2:45, model sonnet)

MODE: IMPLEMENT. Role: Revelio churn annotation for the top 30 markets only. Stop at 2:40.
Prepend briefs/_common.md.

Read: contracts/signal-output.md (T3_young_churn), output/scored_markets.csv (take the top 30
by rank), output/signals/company_vendors.csv (young vendors and domains for those markets),
output/discovery/crunchbase.md (the Revelio column names).

Your files:
- sql/signals/revelio/*.sql
- output/signals/revelio.csv
- output/signals/revelio_notes.md

Steps:
1. Map young vendors of the top 30 markets to RCIDs via COMPANY_REF_202609.URL (normalized
   domain), falling back to LINKEDIN_URL. Every query must filter on an explicit RCID or URL
   list (pass it with --param); the guard rejects anything else.
2. T3_young_churn: the median of the latest-12-month average churn per young vendor, per
   market. Null when fewer than CONST.MIN_N vendors are mapped.
3. Write revelio.csv and validate. This signal is an annotation; it is never scored.

In revelio_notes.md: the mapping rate, the churn column definition as confirmed (window,
numerator), and any caveat (modeled counts, nowcast months).
