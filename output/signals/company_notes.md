# Company-dynamics pillar notes

## SQL files
- sql/signals/company/signals.sql: 7 signals x 1,946 non-excluded markets = 13,622 rows (output/signals/company.csv)
- sql/signals/company/vendors.sql: top-20 young vendors per market, 11,691 rows (output/signals/company_vendors.csv)
- Vendor set per market = distinct vendors of products with a last24 review (the foundation's active-product set), matched to Harmonic by domain. Each file reads COMPANY_DATA once, through a join from the market vendor URN set, grouped per URN.

## Coverage
- 1,780 of 1,946 markets have at least one matched vendor; 166 have none (rows emitted with null value and note "no matched vendors").
- Mean coverage (matched / active products, foundation) is 0.892; 167 markets are below 0.5, so G3_b2b / G4 gates skip there per definitions.

## Young-vendor count distribution (1,780 markets with matched vendors)
- median 3, mean 7.0, 75th pct 9, max 144; 430 markets have 0 young vendors; 753 have >= 5 (min_n).
- Medians for P3 / T1 / T2 are null below 5 young vendors with a non-null value: non-null counts P3 751, T1 730, T2 486 (engineering growth is missing more often).

## Units and artifacts
- Growth values are fractions, kept as fractions (0.125 = +12.5%). Young-vendor headcount growth in the vendor file: median 0.11, max 14.33 (+1,433%).
- Web-traffic growth has extreme outliers (single vendors up to +1,070% and beyond); market medians are robust: P3 median across markets -0.03, 99th pct 1.31, max 4.84. No winsorising applied.
- FOUNDED_DATE is empty; used COALESCE(YEAR(founded_date), founded_year). 3,888 of 64,207 market-vendor rows (6.1%) still have no founded year and cannot be young, which biases E1 slightly down. The per-market count is in each E1 note.
- G3_b2b_vendor_share median 0.98 and G4_software_vendor_share median 0.83: both gates discriminate little among matched vendors.
- L1_prior_exit_share: null everywhere, note "no source column in COMPANY_DATA" (n_basis = young vendors).
- vendors file: last_funding_date comes from COMPANY_DATA.LAST_ROUND_AT, which is hard-coded in vendors.sql because config.py has no key for it. Propose adding COMPANY_DATA.LAST_ROUND_AT.

## Closed / acquired young vendors
- Frozen young definition unchanged. Among the 11,691 listed young vendors (top 20 per market): active 11,119, acquired 526, closed 32, public 14 (company_status column in company_vendors.csv).
- 444 markets list at least one closed or acquired young vendor in their top 20 (max 3 per market). Signal medians still count them.

## Decisions
- Vendor set uses last24-active products, not all listed products: matches the foundation's coverage denominator (coverage mean 0.892).
- Medians over young vendors with a non-null value, with n_basis the count of non-null values: traffic growth is non-null for far fewer vendors than headcount, so using n_young would overstate P3 basis (P3 non-null in 751 markets vs 1,780 with young counts).
- Vendors ranked by headcount added (headcount - headcount/(1+growth)), not growth fraction: small companies doubling would dominate (young growth max 14.33).
- Kept closed/acquired vendors in signals: definition is frozen; 558 of 11,691 listed young vendors (4.8%).
